import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dextrader.amm import (InputError, amount_in_for_out, compare_routes,
                           quote, reject_secret_shaped, route_quote)
from dextrader.cli import main
from dextrader.dexscreener import parse_pair
from dextrader.paper import (build_unsigned_tx, check_exits, live_gate,
                             new_state, paper_buy, paper_sell, report)
from dextrader.risk import assess

GOOD = {"symbol": "DEMO", "price_usd": 0.1, "liquidity_usd": 250000,
        "age_hours": 720, "sell_check_passed": True,
        "mint_authority_revoked": True, "freeze_authority_revoked": True,
        "lp_locked_or_burned": True, "top_holder_percent": 8}
POOL = {"reserve_in": 125000, "reserve_out": 1250000, "fee": 0.003}


class AmmTests(unittest.TestCase):
    def test_quote_math(self):
        q = quote(1000, 1000, 100, fee=0.003)
        self.assertAlmostEqual(q["amount_out"], 90.66, places=1)
        self.assertGreater(q["k_after"], q["k_before"])  # fee grows k
        self.assertLess(q["min_received"], q["amount_out"])

    def test_price_impact_grows_with_size(self):
        small = quote(100000, 100000, 100)
        big = quote(100000, 100000, 20000)
        self.assertGreater(big["price_impact_percent"],
                           small["price_impact_percent"])

    def test_exact_out_roundtrip(self):
        amt_in = amount_in_for_out(1000, 1000, 50)
        q = quote(1000, 1000, amt_in)
        self.assertAlmostEqual(q["amount_out"], 50, places=6)

    def test_exact_out_impossible(self):
        with self.assertRaises(InputError):
            amount_in_for_out(1000, 1000, 1000)

    def test_route_and_compare(self):
        routes = [
            {"name": "direct", "hops": [
                {"reserve_in": 1000, "reserve_out": 1000}]},
            {"name": "two-hop", "hops": [
                {"reserve_in": 10000, "reserve_out": 10000},
                {"reserve_in": 10000, "reserve_out": 10000}]},
        ]
        out = compare_routes(routes, 100)
        self.assertEqual(out["best_route"], "two-hop")
        self.assertEqual(route_quote(routes[1]["hops"], 100)["hop_count"], 2)

    def test_bad_inputs(self):
        with self.assertRaises(InputError):
            quote(0, 1000, 10)
        with self.assertRaises(InputError):
            quote(1000, 1000, -5)

    def test_secret_refused_without_echo(self):
        with self.assertRaises(InputError) as ctx:
            reject_secret_shaped("private_key: abcdef", "input")
        self.assertNotIn("abcdef", str(ctx.exception))
        with self.assertRaises(InputError):
            reject_secret_shaped(" ".join(["word"] * 12), "input")


class RiskTests(unittest.TestCase):
    def test_good_token_passes(self):
        self.assertEqual(assess(GOOD)["verdict"], "pass")

    def test_honeypot_refused(self):
        self.assertEqual(
            assess({**GOOD, "sell_check_passed": False})["verdict"], "refuse")

    def test_missing_data_refuses(self):
        v = assess({"symbol": "X", "liquidity_usd": 999999})
        self.assertEqual(v["verdict"], "refuse")
        self.assertIn("sell_check_passed", v["missing"])

    def test_floors_and_authorities(self):
        for patch in ({"liquidity_usd": 100}, {"age_hours": 1},
                      {"mint_authority_revoked": False},
                      {"freeze_authority_revoked": False},
                      {"lp_locked_or_burned": False},
                      {"sell_tax_percent": 50}):
            self.assertEqual(assess({**GOOD, **patch})["verdict"], "refuse",
                             patch)

    def test_flags_not_refusals(self):
        v = assess({**GOOD, "top_holder_percent": 60,
                    "volume_24h_usd": 5000000})
        self.assertEqual(v["verdict"], "pass")
        self.assertEqual(len(v["flags"]), 2)


class PaperTests(unittest.TestCase):
    def test_buy_sell_pnl(self):
        s = new_state()
        buy = paper_buy(s, GOOD, POOL, 50.0, 0.1)
        self.assertTrue(buy["filled"])
        sell = paper_sell(s, "DEMO", 0.15)
        self.assertTrue(sell["filled"])
        self.assertGreater(sell["pnl_usd"], 0)
        self.assertEqual(report(s)["closed_trades"], 1)

    def test_risk_gate_blocks_buy(self):
        s = new_state()
        out = paper_buy(s, {**GOOD, "sell_check_passed": False}, POOL, 50, 0.1)
        self.assertFalse(out["filled"])
        self.assertEqual(s["cash_usd"], 1000.0)

    def test_per_trade_cap(self):
        s = new_state()
        out = paper_buy(s, GOOD, POOL, 500.0, 0.1)  # cap is 5% of 1000
        self.assertFalse(out["filled"])
        self.assertIn("cap", out["reason"])

    def test_exits_stop_tp_trailing(self):
        s = new_state()
        paper_buy(s, GOOD, POOL, 50.0, 0.1)
        acts = check_exits(s, {"DEMO": 0.145})  # +45% -> take profit
        self.assertEqual(acts[0]["reason"], "take_profit")
        s2 = new_state()
        paper_buy(s2, GOOD, POOL, 50.0, 0.1)
        acts = check_exits(s2, {"DEMO": 0.07})  # -30% -> stop
        self.assertEqual(acts[0]["reason"], "stop_loss")
        s3 = new_state({"take_profit_percent": 200.0})
        paper_buy(s3, GOOD, POOL, 50.0, 0.1)
        check_exits(s3, {"DEMO": 0.16})          # peak, hold
        acts = check_exits(s3, {"DEMO": 0.103})  # >35% off peak, still green
        self.assertEqual(acts[0].get("reason"), "trailing_stop")

    def test_missing_price_unavailable(self):
        s = new_state()
        paper_buy(s, GOOD, POOL, 50.0, 0.1)
        self.assertEqual(check_exits(s, {})[0]["action"], "unavailable")

    def test_daily_lockout(self):
        s = new_state({"daily_loss_limit_percent": 1.0,
                       "per_trade_cap_percent": 50.0})
        paper_buy(s, GOOD, POOL, 400.0, 0.1)
        paper_sell(s, "DEMO", 0.05)  # big loss -> lockout
        self.assertTrue(s["locked_out"])
        out = paper_buy(s, GOOD, POOL, 10.0, 0.1)
        self.assertFalse(out["filled"])

    def test_live_gate_and_unsigned(self):
        s = new_state()
        self.assertFalse(live_gate(s)["paper_gate_met"])
        out = build_unsigned_tx(s, {"action": "swap"})
        self.assertFalse(out["built"])
        self.assertFalse(out["signed"])
        self.assertFalse(out["sent"])


class AdapterCliTests(unittest.TestCase):
    def test_dexscreener_parse_missing_safety(self):
        payload = {"pairs": [{"baseToken": {"symbol": "X"},
                              "priceUsd": "1.5",
                              "liquidity": {"usd": 100000},
                              "volume": {"h24": 5000},
                              "dexId": "raydium", "chainId": "solana"}]}
        out = parse_pair(payload)
        self.assertEqual(out["symbol"], "X")
        self.assertIsNone(out["sell_check_passed"])  # gate will refuse
        self.assertEqual(assess(out)["verdict"], "refuse")

    def test_cli_demo_and_errors(self, capsys=None):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["quote", "--reserve-in", "0",
                               "--reserve-out", "1", "--amount-in", "1"]), 2)
        self.assertEqual(main(["risk", "/nonexistent.json"]), 2)


if __name__ == "__main__":
    unittest.main()
