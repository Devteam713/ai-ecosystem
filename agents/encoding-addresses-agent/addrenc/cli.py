"""CLI: python3 -m addrenc <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback.
Secret-shaped input refused without echo. No key handling, no network."""
from __future__ import annotations

import argparse
import re
import json
import sys

from .base58 import base58check_decode, base58check_encode
from .bech32 import bech32_decode
from .detect import detect_address
from .eip55 import eip55_checksum, eip55_validate
from .guard import InputError, reject_secret_shaped
from .varint import varint_decode, varint_encode

NOTE = ("Encoding/checksum computation over supplied strings. A valid "
        "checksum means well-formed, not controlled/funded/safe. No "
        "key handling, no network.")
# EIP-55 spec example address (public test vector from the EIP itself).
DEMO_ADDR = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
DEMO_BECH32 = "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4"  # BIP173 vector


def main(argv=None):

    # Refuse secret-shaped argv before argparse can echo it in usage errors.
    _argv = list(sys.argv[1:] if argv is None else argv)
    _joined = " ".join(_argv)
    if re.search(r"(?i)(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]|sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|-----BEGIN", _joined):
        print(json.dumps({"error": "secret-shaped input refused", "echoed": False}))
        return 2
    p = argparse.ArgumentParser(prog="addrenc",
                                description="Address encodings/checksums.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("base58-encode")
    sp.add_argument("--version", required=True, help="version byte(s) hex")
    sp.add_argument("--payload", required=True, help="payload hex")
    sp = sub.add_parser("base58-decode")
    sp.add_argument("text")
    sp = sub.add_parser("bech32-decode")
    sp.add_argument("text")
    sp = sub.add_parser("eip55")
    sp.add_argument("address")
    sp = sub.add_parser("varint-encode")
    sp.add_argument("--value", type=int, required=True)
    sp = sub.add_parser("varint-decode")
    sp.add_argument("hex")
    sp = sub.add_parser("detect")
    sp.add_argument("address")
    sub.add_parser("demo", help="labeled synthetic/public-vector demo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "base58-encode":
            out = base58check_encode(args.version, args.payload)
        elif args.cmd == "base58-decode":
            out = base58check_decode(args.text)
        elif args.cmd == "bech32-decode":
            out = bech32_decode(args.text)
        elif args.cmd == "eip55":
            reject_secret_shaped(args.address, "address")
            out = {"validate": eip55_validate(args.address),
                   "checksum": eip55_checksum(args.address)}
        elif args.cmd == "varint-encode":
            out = varint_encode(args.value)
        elif args.cmd == "varint-decode":
            out = varint_decode(args.hex)
        elif args.cmd == "detect":
            out = detect_address(args.address)
        elif args.cmd == "demo":
            out = {"synthetic": True,
                   "label": "Public spec test vectors (EIP-55/BIP173) + "
                            "synthetic payload -- not Erik's addresses",
                   "eip55": eip55_validate(DEMO_ADDR),
                   "bech32": bech32_decode(DEMO_BECH32),
                   "base58check": base58check_encode(
                       "00", "0000000000000000000000000000000000000000"),
                   "varint": varint_encode(253),
                   "detect": detect_address(DEMO_ADDR)}
        else:  # pragma: no cover
            raise InputError(f"unknown command {args.cmd}")
    except InputError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    except Exception as exc:
        print(json.dumps({"error": f"input error ({type(exc).__name__})"}))
        return 2
    print(json.dumps({**out, "note": NOTE}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
