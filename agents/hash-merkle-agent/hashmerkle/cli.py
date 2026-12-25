"""CLI: python3 -m hashmerkle <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback.
Secret-shaped input refused without echo."""
from __future__ import annotations

import argparse
import re
import json
import sys

from .guard import InputError, load_json_file, reject_secret_shaped
from .hashes import ALGORITHMS, hash_all, hash_input
from .merkle import merkle_proof, merkle_root, merkle_verify

NOTE = ("Offline hash/Merkle computation over supplied input. "
        "sha3-256 (FIPS) != keccak256. Merkle odd-node convention is "
        "labeled in output. No keys, no network.")


def _leaves(args):
    if args.file:
        data = load_json_file(args.file)
        if isinstance(data, dict):
            return data.get("leaves"), data.get("leaf_hashes")
        return data, None
    if args.leaves:
        for leaf in args.leaves:
            reject_secret_shaped(leaf, "leaf")
        return args.leaves, None
    raise InputError("supply --file or --leaves")


def main(argv=None):

    # Refuse secret-shaped argv before argparse can echo it in usage errors.
    _argv = list(sys.argv[1:] if argv is None else argv)
    _joined = " ".join(_argv)
    if re.search(r"(?i)(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]|sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|-----BEGIN", _joined):
        print(json.dumps({"error": "secret-shaped input refused", "echoed": False}))
        return 2
    p = argparse.ArgumentParser(prog="hashmerkle",
                                description="Hashes + Merkle trees (offline).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("hash", help="hash --text or --hex")
    sp.add_argument("--algorithm", choices=ALGORITHMS, default="sha256")
    sp.add_argument("--text", default=None)
    sp.add_argument("--hex", default=None)
    sp = sub.add_parser("hash-all", help="all four digests of one input")
    sp.add_argument("--text", default=None)
    sp.add_argument("--hex", default=None)
    for name in ("root", "proof"):
        sp = sub.add_parser(name, help=f"Merkle {name}")
        sp.add_argument("--file", default=None,
                        help='JSON {"leaves": [...]} or {"leaf_hashes": [...]}')
        sp.add_argument("--leaves", nargs="+", default=None)
        if name == "proof":
            sp.add_argument("--index", type=int, required=True)
    sp = sub.add_parser("verify", help="verify proof JSON file")
    sp.add_argument("file", help='{"leaf"|"leaf_hash", "proof", "root_hex"}')
    sub.add_parser("demo", help="labeled synthetic demo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "hash":
            out = hash_input(args.algorithm, args.text, args.hex)
        elif args.cmd == "hash-all":
            out = hash_all(args.text, args.hex)
        elif args.cmd == "root":
            leaves, hashes = _leaves(args)
            out = merkle_root(leaves, hashes)
        elif args.cmd == "proof":
            leaves, hashes = _leaves(args)
            out = merkle_proof(args.index, leaves, hashes)
        elif args.cmd == "verify":
            d = load_json_file(args.file)
            if not isinstance(d, dict):
                raise InputError("verify file must be a JSON object")
            out = merkle_verify(d.get("leaf"), d.get("leaf_hash"),
                                d.get("proof"), d.get("root_hex"))
        elif args.cmd == "demo":
            leaves = ["synthetic-leaf-alpha", "synthetic-leaf-beta",
                      "synthetic-leaf-gamma"]
            root = merkle_root(leaves=leaves)
            proof = merkle_proof(1, leaves=leaves)
            out = {"synthetic": True,
                   "label": "SYNTHETIC demo leaves -- not real data",
                   "keccak256_empty": hash_input("keccak256", text=""),
                   "root": root, "proof_index_1": proof,
                   "verify": merkle_verify(leaf=leaves[1],
                                           proof=proof["proof"],
                                           root_hex=root["root_hex"])}
        else:  # pragma: no cover
            raise InputError(f"unknown command {args.cmd}")
    except InputError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    except Exception as exc:  # no traceback, no echo of input values
        print(json.dumps({"error": f"input error ({type(exc).__name__})"}))
        return 2
    print(json.dumps({**out, "note": NOTE}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
