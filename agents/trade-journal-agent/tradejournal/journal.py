"""Journal ingest + analytics. Everything derives from the supplied
journal; absent fields make metrics unavailable, never invented."""
from __future__ import annotations
import csv, io, json, statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

class IngestError(ValueError):
    pass

# Published mistake taxonomy: canonical tag -> accepted synonyms.
TAXONOMY = {
    "fomo_chase": {"fomo", "chased", "chasing", "late_entry", "chase"},
    "oversized": {"too_big", "size_too_big", "over_sized", "position_too_large"},
    "no_stop": {"no_stoploss", "missing_stop", "no_stop_loss", "stopless"},
    "moved_stop": {"stop_moved", "widened_stop", "moved_stoploss"},
    "revenge_trade": {"revenge", "tilt", "tilted", "angry_trade"},
    "overtrading": {"too_many_trades", "over_trading", "boredom_trade"},
    "early_exit": {"exited_early", "cut_winner", "sold_too_early"},
    "held_loser": {"held_too_long", "hope_trade", "bagheld"},
    "ignored_plan": {"off_plan", "no_plan", "plan_ignored", "impulse"},
    "news_gamble": {"earnings_gamble", "news_trade", "binary_event"},
    "averaged_down": {"averaging_down", "added_to_loser", "martingale"},
    "wrong_timeframe": {"timeframe_mismatch", "tf_mismatch"},
}
_SYNONYM = {syn: canon for canon, syns in TAXONOMY.items() for syn in syns}

def normalize_tag(tag):
    t = str(tag).strip().lower().replace(" ", "_").replace("-", "_")
    if t in TAXONOMY:
        return t, True
    if t in _SYNONYM:
        return _SYNONYM[t], True
    return t, False   # unknown: kept as-is, flagged unmapped

ALIASES = {
    "date": {"date", "time", "timestamp", "entry_date", "day", "closed"},
    "symbol": {"symbol", "ticker", "instrument", "asset"},
    "setup": {"setup", "strategy", "pattern", "playbook"},
    "side": {"side", "direction", "long_short"},
    "entry": {"entry", "entry_price", "open_price"},
    "exit": {"exit", "exit_price", "close_price"},
    "qty": {"qty", "quantity", "shares", "size", "contracts"},
    "pnl": {"pnl", "profit", "pl", "net_pnl", "realized_pnl", "result"},
    "tags": {"tags", "mistakes", "mistake_tags", "errors", "labels"},
    "rules_followed": {"rules_followed", "rules_met", "checklist_passed"},
    "rules_total": {"rules_total", "rules_checked", "checklist_total"},
    "adherence": {"adherence", "adherence_score", "rule_adherence"},
    "notes": {"notes", "note", "comment", "journal"},
}

def _norm(h):
    return str(h).strip().lower().replace(" ", "_").replace("-", "_")

def _f(v):
    try:
        return float(str(v).replace(",", "").replace("$", "").replace("%", ""))
    except (TypeError, ValueError):
        return None

def _parse_tags(raw):
    if raw in (None, ""):
        return [], []
    if isinstance(raw, list):
        items = raw
    else:
        items = str(raw).replace("|", ";").replace(",", ";").split(";")
    tags, unmapped = [], []
    for item in items:
        if not str(item).strip():
            continue
        canon, mapped = normalize_tag(item)
        tags.append(canon)
        if not mapped:
            unmapped.append(canon)
    return tags, unmapped

def load_journal(path):
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "SYNTHETIC" in text[:2000].upper()
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("_synthetic") or data.get("synthetic"))
            data = data.get("trades") or data.get("data") or []
        rows = data if isinstance(data, list) else []
    else:
        lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
        if not lines:
            raise IngestError("empty CSV")
        delim = max([",", ";", "\t", "|"], key=lambda d: lines[0].count(d))
        rows = list(csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delim))
    if not rows:
        raise IngestError("no trades in file")
    headers = {_norm(h): h for h in rows[0].keys() if h is not None}
    mapping = {f: next((headers[a] for a in al if a in headers), None)
               for f, al in ALIASES.items()}
    if not mapping["pnl"] and not (mapping["entry"] and mapping["exit"] and mapping["qty"]):
        raise IngestError("journal needs a pnl column, or entry+exit+qty to "
                          f"derive it; columns: {list(headers.values())}")
    trades, skipped, unmapped_all = [], 0, set()
    for row in rows:
        def get(field):
            col = mapping[field]
            return row.get(col) if col else None
        pnl, pnl_source = _f(get("pnl")), "journal"
        if pnl is None:
            entry, exit_, qty = _f(get("entry")), _f(get("exit")), _f(get("qty"))
            side = str(get("side") or "long").strip().lower()
            if None not in (entry, exit_, qty):
                direction = -1 if side in ("short", "sell", "s") else 1
                pnl = (exit_ - entry) * qty * direction
                pnl_source = "derived_from_entry_exit_qty_side"
        if pnl is None:
            skipped += 1
            continue
        tags, unmapped = _parse_tags(get("tags"))
        unmapped_all.update(unmapped)
        followed, total = _f(get("rules_followed")), _f(get("rules_total"))
        adherence = _f(get("adherence"))
        if adherence is None and followed is not None and total:
            adherence = followed / total
        if adherence is not None and adherence > 1:   # percent form
            adherence = adherence / 100.0
        raw_date = get("date")
        trades.append({
            "date": str(raw_date).strip()[:10] if raw_date else None,
            "symbol": (str(get("symbol")).strip() if get("symbol") else None),
            "setup": (str(get("setup")).strip() if get("setup") else None),
            "side": (str(get("side")).strip().lower() if get("side") else None),
            "pnl": round(pnl, 2), "pnl_source": pnl_source,
            "tags": tags, "adherence": adherence,
        })
    if not trades:
        raise IngestError("no trades with usable P&L")
    if all(t["date"] for t in trades):
        trades.sort(key=lambda t: t["date"])
    return {"trades": trades, "mapping": mapping, "synthetic": synthetic,
            "rows_read": len(rows), "skipped_no_pnl": skipped,
            "unmapped_tags": sorted(unmapped_all)}

def _stats(pnls):
    if not pnls:
        return {"value": None, "available": False, "reason": "no trades"}
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win, gross_loss = sum(wins), -sum(losses)
    return {"trades": len(pnls), "net_pnl": round(sum(pnls), 2),
            "win_rate": round(len(wins) / len(pnls), 4),
            "avg_win": round(statistics.mean(wins), 2) if wins else None,
            "avg_loss": round(statistics.mean(losses), 2) if losses else None,
            "expectancy_per_trade": round(statistics.mean(pnls), 2),
            "profit_factor": (round(gross_win / gross_loss, 4)
                              if gross_loss > 0 else None),
            "best": max(pnls), "worst": min(pnls),
            "small_sample": len(pnls) < 30}

def _group(trades, key_fn):
    groups = defaultdict(list)
    for t in trades:
        for key in key_fn(t):
            if key:
                groups[key].append(t["pnl"])
    return {k: _stats(v) for k, v in sorted(groups.items(),
                                            key=lambda kv: -len(kv[1]))}

def analyze(journal):
    trades = journal["trades"]
    pnls = [t["pnl"] for t in trades]
    dates = sorted(t["date"] for t in trades if t["date"])
    # equity curve (cumulative P&L; starting equity not assumed)
    curve, cum, peak, max_dd = [], 0.0, 0.0, 0.0
    for t in trades:
        cum += t["pnl"]
        peak = max(peak, cum)
        max_dd = max(max_dd, peak - cum)
        curve.append({"date": t["date"], "trade_pnl": t["pnl"],
                      "cumulative_pnl": round(cum, 2)})
    adherence_vals = [t["adherence"] for t in trades if t["adherence"] is not None]
    if adherence_vals:
        adherent = [t["pnl"] for t in trades
                    if t["adherence"] is not None and t["adherence"] >= 0.999]
        non_adherent = [t["pnl"] for t in trades
                        if t["adherence"] is not None and t["adherence"] < 0.999]
        adherence = {"available": True,
                     "trades_scored": len(adherence_vals),
                     "mean_adherence": round(statistics.mean(adherence_vals), 4),
                     "fully_adherent_share": round(len(adherent) / len(adherence_vals), 4),
                     "fully_adherent_stats": _stats(adherent),
                     "rule_breaking_stats": _stats(non_adherent),
                     "note": "descriptive split of this journal; correlation, "
                             "not proof adherence caused the difference"}
    else:
        adherence = {"value": None, "available": False,
                     "reason": "no rules_followed/rules_total or adherence "
                               "column supplied"}
    def weekday(t):
        if not t["date"]:
            return []
        try:
            return [date.fromisoformat(t["date"]).strftime("%a")]
        except ValueError:
            return []
    def month(t):
        return [t["date"][:7]] if t["date"] else []
    mistake_cost = {}
    for tag, st in _group(trades, lambda t: t["tags"]).items():
        mistake_cost[tag] = st
    return {
        "coverage": {
            "trades_imported": len(trades), "rows_read": journal["rows_read"],
            "skipped_no_pnl": journal["skipped_no_pnl"],
            "date_range": [dates[0], dates[-1]] if dates else None,
            "mapped_fields": {k: v for k, v in journal["mapping"].items() if v},
            "missing_fields": [k for k, v in journal["mapping"].items() if not v],
            "pnl_sources": sorted({t["pnl_source"] for t in trades}),
            "unmapped_tags_kept_as_is": journal["unmapped_tags"],
            "synthetic_sample": journal["synthetic"],
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example journal, "
                           "not Erik's trades" if journal["synthetic"] else
                           "user-supplied journal (provenance not verified)"),
        },
        "overall": _stats(pnls),
        "equity_curve_cumulative_pnl": curve,
        "max_drawdown_usd_on_cumulative_pnl": round(max_dd, 2),
        "rule_adherence": adherence,
        "performance_by_setup": _group(trades, lambda t: [t["setup"]]),
        "performance_by_mistake_tag": mistake_cost,
        "performance_by_weekday": _group(trades, weekday),
        "performance_by_month": _group(trades, month),
        "performance_by_symbol": _group(trades, lambda t: [t["symbol"]]),
        "taxonomy": {k: sorted(v) for k, v in TAXONOMY.items()},
        "disclaimer": ("Paper/education only. Analysis of the supplied journal "
                       "sample; past journal stats do not predict future "
                       "results. No trades placed, no advice, no profit promise."),
    }
