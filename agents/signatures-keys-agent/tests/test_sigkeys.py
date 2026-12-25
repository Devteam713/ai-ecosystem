import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sigkeys.cli import main
from sigkeys.concepts import explain
from sigkeys.guard import InputError, reject_secret_keys
from sigkeys.secp256k1 import (N_ORDER, parse_public_key,
                               public_key_fingerprint, verify_ecdsa)

# Textbook vector: public key = generator point G, msg hash = sha256("hello").
PUB = "0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"
Z = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
R = "c6047f9441ed7d6d3045406e95c07cd85c778e4b8cef3ca7abac09b95c709ee5"
S_HIGH = "f97b66a750cf103dab96bdccadbd2fba991e44c72def8fa0ef414dd460193c25"


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


class VerifyTests(unittest.TestCase):
    def test_valid_signature_high_s_flagged(self):
        out = verify_ecdsa(PUB, Z, R, S_HIGH)
        self.assertTrue(out["valid"])
        self.assertTrue(out["s_malleability"]["s_is_high"])
        self.assertFalse(out["s_malleability"]["low_s_rule_bip146"])
        self.assertFalse(out["signed"])

    def test_low_s_counterpart_also_valid(self):
        s_low = format(N_ORDER - int(S_HIGH, 16), "064x")
        out = verify_ecdsa(PUB, Z, R, s_low)
        self.assertTrue(out["valid"])  # malleability, demonstrated
        self.assertTrue(out["s_malleability"]["low_s_rule_bip146"])

    def test_tampered_hash_invalid(self):
        bad_z = "00" + Z[2:]
        self.assertFalse(verify_ecdsa(PUB, bad_z, R, S_HIGH)["valid"])

    def test_wrong_pubkey_invalid(self):
        other = ("02c6047f9441ed7d6d3045406e95c07cd85c778e4b8cef3ca7abac"
                 "09b95c709ee5")  # 2G compressed
        self.assertFalse(verify_ecdsa(other, Z, R, S_HIGH)["valid"])

    def test_scalar_range_checked(self):
        with self.assertRaises(InputError):
            verify_ecdsa(PUB, Z, "00" * 32, S_HIGH)
        with self.assertRaises(InputError):
            verify_ecdsa(PUB, Z, R, format(N_ORDER, "064x"))

    def test_uncompressed_pubkey(self):
        fp = public_key_fingerprint(PUB)
        out = verify_ecdsa(fp["uncompressed_hex"], Z, R, S_HIGH)
        self.assertTrue(out["valid"])
        self.assertEqual(fp["compressed_hex"], PUB)

    def test_off_curve_pubkey_refused(self):
        bad = "04" + "00" * 32 + "00" * 32
        with self.assertRaises(InputError):
            parse_public_key(bad)

    def test_private_key_shaped_refused(self):
        with self.assertRaises(InputError) as ctx:
            parse_public_key("11" * 32)  # bare 32 bytes
        self.assertIn("private-key shaped", str(ctx.exception))


class ConceptsAndCliTests(unittest.TestCase):
    def test_explain_topics(self):
        self.assertIn("ecdsa", explain()["topics"])
        self.assertEqual(explain("S Malleability")["topic"],
                         "s-malleability")
        with self.assertRaises(InputError):
            explain("not-a-topic")

    def test_demo_synthetic(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertTrue(out["verify"]["valid"])
        self.assertTrue(out["verify_only"])
        self.assertFalse(out["signed"])

    def test_cli_verify_flags(self):
        code, out = run_cli(["verify", "--public-key", PUB,
                             "--msg-hash", Z, "--r", R, "--s", S_HIGH])
        self.assertEqual(code, 0)
        self.assertTrue(out["valid"])

    def test_cli_missing_and_secret_exit2_no_echo(self):
        code, _ = run_cli(["verify", "--public-key", PUB])
        self.assertEqual(code, 2)
        code, out = run_cli(["fingerprint", "--public-key",
                             "private_key=deadbeefcafe"])
        self.assertEqual(code, 2)
        self.assertNotIn("deadbeefcafe", json.dumps(out))
        code, _ = run_cli(["explain", " ".join(["abandon"] * 12)])
        self.assertEqual(code, 2)  # seed-phrase shape

    def test_secret_json_field_refused(self):
        with self.assertRaises(InputError):
            reject_secret_keys({"public_key": PUB, "private_key": "x"})


if __name__ == "__main__":
    unittest.main()
