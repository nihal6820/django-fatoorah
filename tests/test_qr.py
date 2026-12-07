import base64
import hashlib
from datetime import datetime, timezone

import pytest

from fatoorah import (
    FIRST_INVOICE_PIH,
    TLVError,
    decode_tlv,
    encode_tlv,
    invoice_qr,
    phase1_qr,
    phase2_qr,
    qr_svg,
    qr_svg_data_uri,
)

# Worked example published in ZATCA's e-invoicing guidance.
ZATCA_EXAMPLE = (
    "AQxCb2JzIFJlY29yZHMCDzMxMDEyMjM5MzUwMDAwMwMUMjAyMi0wNC0yNVQxNTozMDowMFoEBzEwMDAuMDAFBjE1MC4wMA=="
)


def test_matches_zatca_published_example():
    qr = phase1_qr(
        seller_name="Bobs Records",
        vat_number="310122393500003",
        timestamp="2022-04-25T15:30:00Z",
        total_with_vat="1000",
        vat_total="150",
    )
    assert qr == ZATCA_EXAMPLE


def test_aware_datetime_is_written_in_utc():
    ts = datetime(2022, 4, 25, 15, 30, tzinfo=timezone.utc)
    assert phase1_qr("Bobs Records", "310122393500003", ts, 1000, 150) == ZATCA_EXAMPLE


def test_arabic_name_length_is_in_bytes():
    name = "مقهى هلا"
    raw = encode_tlv([(1, name)])
    assert raw[1] == len(name.encode("utf-8"))
    assert decode_tlv(raw)[1].decode("utf-8") == name


def test_decode_round_trip():
    fields = decode_tlv(ZATCA_EXAMPLE)
    assert fields[1] == b"Bobs Records"
    assert fields[4] == b"1000.00"
    assert fields[5] == b"150.00"


def test_value_too_long():
    with pytest.raises(TLVError):
        encode_tlv([(1, "x" * 256)])


def test_bad_vat_number_rejected():
    with pytest.raises(ValueError):
        phase1_qr("Shop", "123", "2022-01-01T00:00:00Z", 10, 1.5)


def test_phase2_has_tags_6_to_9():
    qr = phase2_qr(
        "Bobs Records", "310122393500003", "2022-04-25T15:30:00", 1000, 150,
        invoice_hash="aGFzaA==", signature="c2ln", public_key=b"\x30\x56",
        certificate_signature=b"\x30\x45",
    )
    fields = decode_tlv(qr)
    assert sorted(fields) == list(range(1, 10))
    assert fields[8] == b"\x30\x56"


def test_invoice_qr(invoice):
    fields = decode_tlv(invoice_qr(invoice))
    assert fields[1] == b"Hala Cafe"
    assert fields[3] == b"2026-12-08T13:45:00"
    assert fields[4] == b"45.43"
    assert fields[5] == b"5.93"


def test_svg_output():
    svg = qr_svg(ZATCA_EXAMPLE)
    assert svg.lstrip().startswith("<?xml") or "<svg" in svg
    assert qr_svg_data_uri(ZATCA_EXAMPLE).startswith("data:image/svg+xml;base64,")


def test_first_invoice_pih_constant():
    expected = base64.b64encode(hashlib.sha256(b"0").hexdigest().encode()).decode()
    assert FIRST_INVOICE_PIH == expected
