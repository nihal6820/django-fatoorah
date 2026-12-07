"""ZATCA QR code content and images.

Phase 1 (generation phase) needs tags 1-5.
Phase 2 (integration phase) adds tags 6-9, which come from signing the
invoice with your ZATCA-issued certificate (the cryptographic stamp).
"""

from __future__ import annotations

import base64
import io
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Optional, Union

from .models import money
from .tlv import encode_tlv_base64
from .validators import validate_vat_number

if TYPE_CHECKING:  # pragma: no cover
    from .models import Invoice

# Tag numbers from the ZATCA e-invoicing specification.
TAG_SELLER_NAME = 1
TAG_VAT_NUMBER = 2
TAG_TIMESTAMP = 3
TAG_INVOICE_TOTAL = 4
TAG_VAT_TOTAL = 5
TAG_INVOICE_HASH = 6
TAG_SIGNATURE = 7
TAG_PUBLIC_KEY = 8
TAG_CERT_SIGNATURE = 9


def _format_timestamp(value: Union[datetime, str]) -> str:
    if isinstance(value, str):
        return value
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def _format_amount(value) -> str:
    return f"{money(value):.2f}"


def phase1_qr(
    seller_name: str,
    vat_number: str,
    timestamp: Union[datetime, str],
    total_with_vat: Union[Decimal, float, str],
    vat_total: Union[Decimal, float, str],
) -> str:
    """Return the Base64 QR text for a Phase 1 (simplified) e-invoice.

    Timezone-aware datetimes are written in UTC with a trailing ``Z``.
    Naive datetimes are written as-is.
    """
    vat_number = validate_vat_number(vat_number)
    return encode_tlv_base64(
        [
            (TAG_SELLER_NAME, seller_name),
            (TAG_VAT_NUMBER, vat_number),
            (TAG_TIMESTAMP, _format_timestamp(timestamp)),
            (TAG_INVOICE_TOTAL, _format_amount(total_with_vat)),
            (TAG_VAT_TOTAL, _format_amount(vat_total)),
        ]
    )


def phase2_qr(
    seller_name: str,
    vat_number: str,
    timestamp: Union[datetime, str],
    total_with_vat: Union[Decimal, float, str],
    vat_total: Union[Decimal, float, str],
    invoice_hash: str,
    signature: Union[str, bytes],
    public_key: bytes,
    certificate_signature: Optional[bytes] = None,
) -> str:
    """Return the Base64 QR text for a Phase 2 e-invoice.

    ``invoice_hash`` and ``signature`` are the Base64 strings from signing.
    ``public_key`` is the DER-encoded public key from your certificate.
    ``certificate_signature`` (tag 9) is required for simplified invoices.
    """
    vat_number = validate_vat_number(vat_number)
    fields = [
        (TAG_SELLER_NAME, seller_name),
        (TAG_VAT_NUMBER, vat_number),
        (TAG_TIMESTAMP, _format_timestamp(timestamp)),
        (TAG_INVOICE_TOTAL, _format_amount(total_with_vat)),
        (TAG_VAT_TOTAL, _format_amount(vat_total)),
        (TAG_INVOICE_HASH, invoice_hash),
        (TAG_SIGNATURE, signature),
        (TAG_PUBLIC_KEY, public_key),
    ]
    if certificate_signature is not None:
        fields.append((TAG_CERT_SIGNATURE, certificate_signature))
    return encode_tlv_base64(fields)


def invoice_qr(invoice: "Invoice") -> str:
    """Phase 1 QR text built from an :class:`~fatoorah.models.Invoice`."""
    return phase1_qr(
        seller_name=invoice.seller.name,
        vat_number=invoice.seller.vat_number,
        timestamp=invoice.timestamp,
        total_with_vat=invoice.total_with_vat,
        vat_total=invoice.vat_total,
    )


# ---- images ----------------------------------------------------------------

def qr_svg(data: str, box_size: int = 10, border: int = 4) -> str:
    """Render QR text as an SVG string (no Pillow needed)."""
    import qrcode
    import qrcode.image.svg

    img = qrcode.make(
        data,
        image_factory=qrcode.image.svg.SvgPathImage,
        box_size=box_size,
        border=border,
    )
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode("utf-8")


def qr_svg_data_uri(data: str, **kwargs) -> str:
    """SVG as a ``data:`` URI, ready for an ``<img src="...">``."""
    svg = qr_svg(data, **kwargs)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def qr_png(data: str, box_size: int = 10, border: int = 4) -> bytes:
    """Render QR text as PNG bytes. Needs Pillow: ``pip install django-fatoorah[png]``."""
    import qrcode

    img = qrcode.make(data, box_size=box_size, border=border)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
