"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .base58 import base58check_decode, base58check_encode
from .bech32 import bech32_decode
from .detect import detect_address
from .eip55 import eip55_validate
from .varint import varint_decode, varint_encode

SYSTEM_PROMPT = """You are the encoding + addresses agent (Crypto
Algorithms Team).
- Base58Check, bech32 (BIP173), EIP-55, varint, address-type detection
  over supplied strings. No key handling, no network.
- A valid checksum means well-formed only -- never claim control,
  funding, or safety to send to.
- All-lower/all-upper hex has no EIP-55 checksum: validity unavailable,
  not true. Bech32m (BIP350) is not BIP173 bech32.
- Secret-shaped input (incl. WIF/xprv) refused without echo. Missing
  data unavailable. Synthetic/vector data labeled as such."""


def base58_encode_tool(version_hex: str, payload_hex: str) -> str:
    """Base58Check-encode version+payload hex."""
    return json.dumps(base58check_encode(version_hex, payload_hex),
                      default=str)


def base58_decode_tool(text: str) -> str:
    """Decode + checksum-validate a base58check string."""
    return json.dumps(base58check_decode(text), default=str)


def bech32_decode_tool(text: str) -> str:
    """Decode + checksum-validate bech32 (BIP173)."""
    return json.dumps(bech32_decode(text), default=str)


def eip55_validate_tool(address: str) -> str:
    """Validate an EIP-55 checksummed address."""
    return json.dumps(eip55_validate(address), default=str)


def varint_tool(value: int = -1, hex_data: str = "") -> str:
    """Encode a varint (value >= 0) or decode hex_data."""
    if hex_data:
        return json.dumps(varint_decode(hex_data), default=str)
    return json.dumps(varint_encode(value), default=str)


def detect_address_tool(address: str) -> str:
    """Detect address encoding type + checksum status."""
    return json.dumps(detect_address(address), default=str)


try:
    from langchain_core.tools import tool
    base58_encode_tool = tool(base58_encode_tool)
    base58_decode_tool = tool(base58_decode_tool)
    bech32_decode_tool = tool(bech32_decode_tool)
    eip55_validate_tool = tool(eip55_validate_tool)
    varint_tool = tool(varint_tool)
    detect_address_tool = tool(detect_address_tool)
except ImportError:
    pass

TOOLS = [base58_encode_tool, base58_decode_tool, bech32_decode_tool,
         eip55_validate_tool, varint_tool, detect_address_tool]
