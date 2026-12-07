"""TLV (Tag-Length-Value) encoding for ZATCA e-invoice QR codes.

Each field is written as: 1 byte tag, 1 byte length, then the value bytes.
The whole byte string is then Base64-encoded and that text goes in the QR code.
"""

from __future__ import annotations

import base64
from typing import Iterable, Tuple, Union

Value = Union[str, bytes]


class TLVError(ValueError):
    """Raised when a TLV field cannot be encoded or decoded."""


def _to_bytes(value: Value) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8")
    raise TLVError(f"TLV values must be str or bytes, got {type(value).__name__}")


def encode_tlv(fields: Iterable[Tuple[int, Value]]) -> bytes:
    """Encode (tag, value) pairs to raw TLV bytes.

    Strings are encoded as UTF-8, so Arabic seller names work. The length is
    the number of bytes, not characters.
    """
    out = bytearray()
    for tag, value in fields:
        if not 1 <= tag <= 255:
            raise TLVError(f"Tag must be between 1 and 255, got {tag}")
        data = _to_bytes(value)
        if len(data) > 255:
            raise TLVError(f"Value for tag {tag} is {len(data)} bytes; the maximum is 255")
        out.append(tag)
        out.append(len(data))
        out.extend(data)
    return bytes(out)


def encode_tlv_base64(fields: Iterable[Tuple[int, Value]]) -> str:
    """Encode (tag, value) pairs to the Base64 text that goes in the QR code."""
    return base64.b64encode(encode_tlv(fields)).decode("ascii")


def decode_tlv(data: Union[str, bytes]) -> dict:
    """Decode a Base64 string (or raw TLV bytes) into ``{tag: bytes}``.

    Handy for testing and for checking QR codes made by other systems.
    """
    if isinstance(data, str):
        try:
            raw = base64.b64decode(data, validate=True)
        except Exception as exc:  # binascii.Error
            raise TLVError("Not valid Base64") from exc
    else:
        raw = data

    result: dict = {}
    i = 0
    while i < len(raw):
        if i + 2 > len(raw):
            raise TLVError("Truncated TLV header")
        tag, length = raw[i], raw[i + 1]
        i += 2
        if i + length > len(raw):
            raise TLVError(f"Truncated value for tag {tag}")
        result[tag] = raw[i : i + length]
        i += length
    return result
