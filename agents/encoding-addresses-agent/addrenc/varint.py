"""Bitcoin-style variable-length integers (CompactSize)."""
from __future__ import annotations

from .guard import InputError, parse_hex


def varint_encode(value):
    if not isinstance(value, int) or value < 0 or value >= 1 << 64:
        raise InputError("value must be an integer in [0, 2^64)")
    if value < 0xFD:
        raw = bytes([value])
    elif value <= 0xFFFF:
        raw = b"\xfd" + value.to_bytes(2, "little")
    elif value <= 0xFFFFFFFF:
        raw = b"\xfe" + value.to_bytes(4, "little")
    else:
        raw = b"\xff" + value.to_bytes(8, "little")
    return {"value": value, "encoded_hex": raw.hex(),
            "byte_length": len(raw), "encoding": "Bitcoin CompactSize"}


def varint_decode(hex_data):
    raw = parse_hex(hex_data, "varint hex")
    first = raw[0]
    if first < 0xFD:
        value, used = first, 1
    elif first == 0xFD:
        if len(raw) < 3:
            raise InputError("truncated varint (0xFD needs 2 more bytes)")
        value, used = int.from_bytes(raw[1:3], "little"), 3
        if value < 0xFD:
            raise InputError("non-canonical varint: value fits in 1 byte")
    elif first == 0xFE:
        if len(raw) < 5:
            raise InputError("truncated varint (0xFE needs 4 more bytes)")
        value, used = int.from_bytes(raw[1:5], "little"), 5
        if value <= 0xFFFF:
            raise InputError("non-canonical varint: value fits in 0xFD form")
    else:
        if len(raw) < 9:
            raise InputError("truncated varint (0xFF needs 8 more bytes)")
        value, used = int.from_bytes(raw[1:9], "little"), 9
        if value <= 0xFFFFFFFF:
            raise InputError("non-canonical varint: value fits in 0xFE form")
    return {"value": value, "bytes_consumed": used,
            "trailing_bytes": len(raw) - used,
            "encoding": "Bitcoin CompactSize"}
