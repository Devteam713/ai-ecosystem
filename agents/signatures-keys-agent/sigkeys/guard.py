"""Secret-shaped input refusal + shared input helpers.

This agent never takes, stores, or echoes a private key, seed phrase, or
credential. Secret-shaped input is refused without echo. Bare hashes /
signature scalars / public keys are legitimate inputs for crypto tooling
and are NOT refused by shape alone; labeled secrets, PEM blocks, extended
private keys (xprv...), WIF keys, seed-phrase shape, and secret-named
JSON fields are.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


class InputError(ValueError):
    """Bad user input; CLI maps this to exit 2 without a traceback."""


SECRET_RE = re.compile(
    r"(sk_live_|sk_test_|ghp_|github_pat_|AKIA[0-9A-Z]{16}|xox[bap]-|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|api[_-]?key\s*[:=]\s*\S+|"
    r"password\s*[:=]\s*\S+|bearer\s+[A-Za-z0-9._-]{16,}|"
    r"\bxprv[0-9A-Za-z]{20,}\b|"
    r"\b[5KL][1-9A-HJ-NP-Za-km-z]{50,51}\b|"
    r"(?:seed(?:[_ ]?phrase)?|mnemonic|private[_ ]?key|secret[_ ]?key|wif)"
    r"\s*[:=])", re.I)

SECRET_KEYS = {"private_key", "privatekey", "priv_key", "seed", "seed_phrase",
               "mnemonic", "xprv", "wif", "secret_key", "signing_key"}


def reject_secret_shaped(text, where="input"):
    if text and isinstance(text, str) and SECRET_RE.search(text):
        raise InputError(
            f"secret-shaped value in {where} refused (not echoed); "
            "this agent never takes seeds, private keys, or credentials")
    # Bare seed-phrase shape: 12/15/18/21/24 lowercase words and nothing else.
    if text and isinstance(text, str):
        words = text.strip().split()
        if len(words) in (12, 15, 18, 21, 24) and all(
                w.isalpha() and w.islower() for w in words):
            raise InputError(
                f"seed-phrase-shaped value in {where} refused (not echoed); "
                "never enter a seed phrase anywhere but your own wallet")


def reject_secret_keys(obj, where="input"):
    """Refuse JSON carrying secret-named fields, at any depth."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and k.strip().lower() in SECRET_KEYS:
                raise InputError(
                    f"secret field in {where} refused (not echoed); "
                    "this agent never takes seeds or private keys")
            reject_secret_keys(v, where)
    elif isinstance(obj, list):
        for v in obj:
            reject_secret_keys(v, where)


def load_json_file(path):
    reject_secret_shaped(path, "path")
    try:
        text = Path(path).read_text()
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror or exc}")
    if not text.strip():
        raise InputError(f"{path} is empty")
    reject_secret_shaped(text, path)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(f"{path} is not valid JSON: {exc.msg}")
    reject_secret_keys(data, path)
    return data


def parse_hex(text, name, length=None):
    reject_secret_shaped(text, name)
    if not isinstance(text, str):
        raise InputError(f"{name} must be a hex string")
    t = text.strip()
    if t.lower().startswith("0x"):
        t = t[2:]
    if not t or len(t) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", t):
        raise InputError(f"{name} must be even-length hex")
    raw = bytes.fromhex(t)
    if length is not None and len(raw) != length:
        raise InputError(f"{name} must be {length} bytes ({length * 2} hex chars)")
    return raw
