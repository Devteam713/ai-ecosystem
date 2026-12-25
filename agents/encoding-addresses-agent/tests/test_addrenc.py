import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from addrenc.base58 import base58check_decode, base58check_encode
from addrenc.bech32 import bech32_decode
from addrenc.cli import main
from addrenc.detect import detect_address
from addrenc.eip55 import eip55_checksum, eip55_validate
from addrenc.guard import InputError
from addrenc.varint import varint_decode, varint_encode

EIP55 = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"  # EIP-55 spec vector
BECH32 = "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4"  # BIP173 vector
GENESIS = "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"  # public, well-known


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


class Base58Tests(unittest.TestCase):
    def test_roundtrip(self):
        enc = base58check_encode("00", "00" * 20)["encoded"]
        dec = base58check_decode(enc)
        self.assertTrue(dec["valid_checksum"])
        self.assertEqual(dec["version_hex"], "00")
        self.assertEqual(dec["payload_hex"], "00" * 20)

    def test_genesis_address_valid_p2pkh(self):
        dec = base58check_decode(GENESIS)
        self.assertTrue(dec["valid_checksum"])
        self.assertEqual(dec["version_hex"], "00")

    def test_corrupted_checksum_invalid(self):
        enc = base58check_encode("00", "11" * 20)["encoded"]
        bad = enc[:-1] + ("1" if enc[-1] != "1" else "2")
        self.assertFalse(base58check_decode(bad)["valid_checksum"])

    def test_invalid_alphabet(self):
        with self.assertRaises(InputError):
            base58check_decode("0OIl-not-base58")


class Bech32Tests(unittest.TestCase):
    def test_bip173_vector(self):
        out = bech32_decode(BECH32)
        self.assertTrue(out["valid_checksum"])
        self.assertEqual(out["hrp"], "bc")
        self.assertEqual(out["data_values"][0], 0)  # witness v0

    def test_corrupted_bech32_invalid(self):
        bad = BECH32[:-1] + ("q" if BECH32[-1] != "q" else "p")
        self.assertFalse(bech32_decode(bad)["valid_checksum"])

    def test_mixed_case_refused(self):
        with self.assertRaises(InputError):
            bech32_decode("bc1Qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4")


class Eip55Tests(unittest.TestCase):
    def test_spec_vector(self):
        out = eip55_validate(EIP55)
        self.assertTrue(out["has_eip55_checksum"])
        self.assertTrue(out["valid_checksum"])
        self.assertEqual(eip55_checksum(EIP55.lower())["checksummed"],
                         EIP55)

    def test_lowercase_has_no_checksum(self):
        out = eip55_validate(EIP55.lower())
        self.assertFalse(out["has_eip55_checksum"])
        self.assertIsNone(out["valid_checksum"])  # unavailable, not true

    def test_wrong_case_invalid(self):
        bad = "0x5AAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
        self.assertFalse(eip55_validate(bad)["valid_checksum"])


class VarintTests(unittest.TestCase):
    def test_roundtrip_boundaries(self):
        for v in (0, 252, 253, 65535, 65536, 2 ** 32, 2 ** 64 - 1):
            enc = varint_encode(v)["encoded_hex"]
            self.assertEqual(varint_decode(enc)["value"], v)

    def test_noncanonical_rejected(self):
        with self.assertRaises(InputError):
            varint_decode("fdfc00")  # 252 in 0xFD form


class DetectAndCliTests(unittest.TestCase):
    def test_detect_types(self):
        self.assertIn("ethereum", detect_address(EIP55)
                      ["candidates"][0]["type"])
        self.assertIn("bech32", detect_address(BECH32)
                      ["candidates"][0]["type"])
        self.assertIn("P2PKH", detect_address(GENESIS)
                      ["candidates"][0]["type"])
        self.assertEqual(detect_address("hello world")["input_shape"],
                         "unrecognized")

    def test_demo_and_cli(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertTrue(out["eip55"]["valid_checksum"])
        code, _ = run_cli(["eip55", "0x1234"])
        self.assertEqual(code, 2)

    def test_secret_refused_no_echo(self):
        code, out = run_cli(["detect", "private_key=deadbeefcafe"])
        self.assertEqual(code, 2)
        self.assertNotIn("deadbeefcafe", json.dumps(out))
        with self.assertRaises(InputError):
            detect_address(" ".join(["abandon"] * 12))


if __name__ == "__main__":
    unittest.main()
