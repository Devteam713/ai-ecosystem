"""CLI: python3 -m sigkeys <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback.
VERIFY-ONLY: no signing, no private keys/seeds ever (refused, no echo)."""
from __future__ import annotations

import argparse
import re
import json
import sys
from pathlib import Path

from .concepts import explain
from .guard import InputError, load_json_file, reject_secret_shaped
from .secp256k1 import public_key_fingerprint, verify_ecdsa

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
NOTE = ("Verify-only: this agent never generates, accepts, stores, or "
        "echoes a private key or seed, and cannot sign. A valid "
        "signature proves key-holder signed the hash, not identity.")


def main(argv=None):

    # Refuse secret-shaped argv before argparse can echo it in usage errors.
    _argv = list(sys.argv[1:] if argv is None else argv)
    _joined = " ".join(_argv)
    if re.search(r"(?i)(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]|sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|-----BEGIN", _joined):
        print(json.dumps({"error": "secret-shaped input refused", "echoed": False}))
        return 2
    p = argparse.ArgumentParser(
        prog="sigkeys",
        description="Verify-only secp256k1 ECDSA + key concepts.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("verify", help="verify (pubkey, msg_hash, r, s)")
    sp.add_argument("--public-key", default=None)
    sp.add_argument("--msg-hash", default=None)
    sp.add_argument("--r", default=None)
    sp.add_argument("--s", default=None)
    sp.add_argument("--file", default=None,
                    help='JSON {"public_key","msg_hash","r","s"}')
    sp = sub.add_parser("fingerprint", help="public-key fingerprint")
    sp.add_argument("--public-key", required=True)
    sp = sub.add_parser("explain", help="key/signature concepts")
    sp.add_argument("topic", nargs="?", default=None)
    sub.add_parser("demo", help="labeled synthetic demo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "verify":
            if args.file:
                d = load_json_file(args.file)
                if not isinstance(d, dict):
                    raise InputError("verify file must be a JSON object")
                vals = [d.get(k) for k in
                        ("public_key", "msg_hash", "r", "s")]
            else:
                vals = [args.public_key, args.msg_hash, args.r, args.s]
            if any(v is None for v in vals):
                raise InputError("verify needs public_key, msg_hash, r, s "
                                 "(flags or --file)")
            for v in vals:
                reject_secret_shaped(v, "verify input")
            out = verify_ecdsa(*vals)
        elif args.cmd == "fingerprint":
            reject_secret_shaped(args.public_key, "public_key")
            out = public_key_fingerprint(args.public_key)
        elif args.cmd == "explain":
            out = explain(args.topic)
        elif args.cmd == "demo":
            d = load_json_file(str(EXAMPLES / "synthetic_signature.json"))
            out = {"synthetic": True,
                   "label": "SYNTHETIC textbook test vector -- not a "
                            "real wallet or identity",
                   "verify": verify_ecdsa(d["public_key"], d["msg_hash"],
                                          d["r"], d["s"]),
                   "fingerprint": public_key_fingerprint(d["public_key"]),
                   "concept": explain("s-malleability")}
        else:  # pragma: no cover
            raise InputError(f"unknown command {args.cmd}")
    except InputError as exc:
        print(json.dumps({"error": str(exc), "verify_only": True}))
        return 2
    except Exception as exc:
        print(json.dumps({"error": f"input error ({type(exc).__name__})",
                          "verify_only": True}))
        return 2
    print(json.dumps({**out, "verify_only": True, "signed": False,
                      "note": NOTE}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
