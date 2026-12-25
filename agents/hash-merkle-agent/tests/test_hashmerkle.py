import contextlib
import hashlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hashmerkle.cli import main
from hashmerkle.guard import InputError, reject_secret_shaped
from hashmerkle.hashes import digest, hash_all, hash_input
from hashmerkle.keccak import keccak256
from hashmerkle.merkle import merkle_proof, merkle_root, merkle_verify

KECCAK_EMPTY = ("c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045"
                "d85a470")
KECCAK_ABC = ("4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12"
              "d6c45")


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


class HashTests(unittest.TestCase):
    def test_keccak_empty_vector(self):
        self.assertEqual(keccak256(b"").hex(), KECCAK_EMPTY)

    def test_keccak_abc_vector(self):
        self.assertEqual(keccak256(b"abc").hex(), KECCAK_ABC)

    def test_keccak_is_not_sha3(self):
        self.assertNotEqual(keccak256(b"abc").hex(),
                            hashlib.sha3_256(b"abc").hexdigest())

    def test_keccak_multiblock(self):
        # >136-byte input crosses the rate boundary; digest stays 32 bytes
        # and differs from sha3.
        data = b"x" * 500
        self.assertEqual(len(keccak256(data)), 32)
        self.assertNotEqual(keccak256(data), hashlib.sha3_256(data).digest())

    def test_sha256_and_double(self):
        self.assertEqual(digest("sha256", b"abc").hex(),
                         hashlib.sha256(b"abc").hexdigest())
        self.assertEqual(
            digest("double-sha256", b"abc").hex(),
            hashlib.sha256(hashlib.sha256(b"abc").digest()).hexdigest())

    def test_hash_all_labels_difference(self):
        out = hash_all(text="hello")
        self.assertNotEqual(out["digests"]["sha3-256"],
                            out["digests"]["keccak256"])

    def test_bad_algorithm_and_input(self):
        with self.assertRaises(InputError):
            digest("md5", b"x")
        with self.assertRaises(InputError):
            hash_input("sha256")  # neither text nor hex
        with self.assertRaises(InputError):
            hash_input("sha256", text="a", hex_data="00")


class MerkleTests(unittest.TestCase):
    def test_single_leaf_root_is_leaf_hash(self):
        out = merkle_root(leaves=["only"])
        self.assertEqual(out["root_hex"],
                         hashlib.sha256(b"only").hexdigest())
        self.assertEqual(out["depth"], 0)

    def test_proof_roundtrip_odd_count(self):
        leaves = ["a", "b", "c", "d", "e"]  # odd -> duplication exercised
        root = merkle_root(leaves=leaves)["root_hex"]
        for i, leaf in enumerate(leaves):
            proof = merkle_proof(i, leaves=leaves)
            self.assertTrue(merkle_verify(
                leaf=leaf, proof=proof["proof"], root_hex=root)["valid"])

    def test_tampered_leaf_fails(self):
        leaves = ["a", "b", "c"]
        root = merkle_root(leaves=leaves)["root_hex"]
        proof = merkle_proof(0, leaves=leaves)
        self.assertFalse(merkle_verify(
            leaf="evil", proof=proof["proof"], root_hex=root)["valid"])

    def test_leaf_hashes_input_and_bad_index(self):
        hashes = [hashlib.sha256(x.encode()).hexdigest()
                  for x in ("a", "b")]
        self.assertEqual(merkle_root(leaf_hashes=hashes)["leaf_count"], 2)
        with self.assertRaises(InputError):
            merkle_proof(5, leaves=["a"])
        with self.assertRaises(InputError):
            merkle_root(leaves=[])


class CliAndGuardTests(unittest.TestCase):
    def test_demo_synthetic(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertTrue(out["verify"]["valid"])
        self.assertEqual(out["keccak256_empty"]["digest_hex"], KECCAK_EMPTY)

    def test_cli_hash_and_error_exit2(self):
        code, out = run_cli(["hash", "--algorithm", "keccak256",
                             "--text", ""])
        self.assertEqual((code, out["digest_hex"]), (0, KECCAK_EMPTY))
        code, out = run_cli(["hash", "--hex", "zz"])
        self.assertEqual(code, 2)
        self.assertIn("error", out)

    def test_secret_refused_without_echo(self):
        secret = "private_key=deadbeefcafe"
        with self.assertRaises(InputError) as ctx:
            reject_secret_shaped(secret)
        self.assertNotIn("deadbeefcafe", str(ctx.exception))
        code, out = run_cli(["hash", "--text",
                             " ".join(["abandon"] * 12)])
        self.assertEqual(code, 2)  # seed-phrase shape


if __name__ == "__main__":
    unittest.main()
