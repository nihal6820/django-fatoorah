"""Plain dataclasses describing an invoice, plus the VAT maths.

These are not Django models; they work in any Python project. Build them
from your own Django models (see the README for an example).
"""

from __future__ import annotations

import uuid as _uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Dict, List, Optional, Tuple

from .validators import validate_vat_number

TWO_PLACES = Decimal("0.01")


def money(value) -> Decimal:
    """Round to 2 decimal places, half-up (the way ZATCA expects)."""
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class InvoiceKind(str, Enum):
    """Standard = B2B tax invoice. Simplified = B2C (e.g. a restaurant receipt)."""

    STANDARD = "0100000"
    SIMPLIFIED = "0200000"


class DocumentType(str, Enum):
    INVOICE = "388"
    DEBIT_NOTE = "383"
    CREDIT_NOTE = "381"


class TaxCategory(str, Enum):
    STANDARD = "S"  # 15%
    ZERO_RATED = "Z"
    EXEMPT = "E"
    OUT_OF_SCOPE = "O"


@dataclass
class Address:
    street: str
    building_number: str
    city: str
    postal_code: str
    district: str = ""
    additional_number: str = ""
    country_code: str = "SA"


@dataclass
class Party:
    """A seller or buyer."""

    name: str
    vat_number: str = ""
    address: Optional[Address] = None
    crn: str = ""  # Commercial Registration number (seller ID, scheme "CRN")


@dataclass
class LineItem:
    name: str
    quantity: Decimal
    unit_price: Decimal  # price per unit, excluding VAT
    tax_category: TaxCategory = TaxCategory.STANDARD
    vat_rate: Decimal = Decimal("15")
    exemption_reason_code: str = ""  # required for Z / E / O
    exemption_reason: str = ""
    unit_code: str = "PCE"

    def __post_init__(self):
        self.quantity = Decimal(str(self.quantity))
        self.unit_price = Decimal(str(self.unit_price))
        self.vat_rate = Decimal(str(self.vat_rate))
        if self.tax_category != TaxCategory.STANDARD:
            self.vat_rate = Decimal("0")

    @property
    def net_amount(self) -> Decimal:
        return money(self.quantity * self.unit_price)

    @property
    def vat_amount(self) -> Decimal:
        return money(self.net_amount * self.vat_rate / 100)

    @property
    def total_amount(self) -> Decimal:
        return self.net_amount + self.vat_amount


@dataclass
class TaxSubtotal:
    category: TaxCategory
    rate: Decimal
    taxable_amount: Decimal
    tax_amount: Decimal
    exemption_reason_code: str = ""
    exemption_reason: str = ""


# Initial "previous invoice hash" for the very first invoice of a device:
# Base64 of the hex SHA-256 of the string "0", as defined by ZATCA.
FIRST_INVOICE_PIH = (
    "NWZlY2ViNjZmZmM4NmYzOGQ5NTI3ODZjNmQ2OTZjNzljMmRiYzIzOWRkNGU5MWI0NjcyOWQ3M2EyN2ZiNTdlOQ=="
)


@dataclass
class Invoice:
    number: str
    issued_at: datetime
    seller: Party
    lines: List[LineItem]
    buyer: Optional[Party] = None
    kind: InvoiceKind = InvoiceKind.SIMPLIFIED
    document_type: DocumentType = DocumentType.INVOICE
    currency: str = "SAR"
    uuid: str = field(default_factory=lambda: str(_uuid.uuid4()))
    counter: int = 1  # ICV: invoice counter value, increases by 1 per invoice
    previous_hash: str = FIRST_INVOICE_PIH  # PIH
    payment_means_code: str = "10"  # 10 = cash, 30 = credit transfer, 48 = card
    delivery_date: Optional[date] = None
    # For credit/debit notes: the original invoice number and the reason.
    billing_reference: str = ""
    note_reason: str = ""

    def __post_init__(self):
        validate_vat_number(self.seller.vat_number)
        if not self.lines:
            raise ValueError("An invoice needs at least one line item.")
        if self.kind == InvoiceKind.STANDARD and self.buyer is None:
            raise ValueError("Standard (B2B) invoices need a buyer.")
        if self.document_type != DocumentType.INVOICE and not (
            self.billing_reference and self.note_reason
        ):
            raise ValueError("Credit and debit notes need billing_reference and note_reason.")
        for line in self.lines:
            if line.tax_category != TaxCategory.STANDARD and not line.exemption_reason_code:
                raise ValueError(
                    f"Line '{line.name}' is {line.tax_category.value}-rated and needs an "
                    "exemption_reason_code (e.g. VATEX-SA-32)."
                )

    # ---- dates -------------------------------------------------------
    @property
    def issue_date(self) -> str:
        return self.issued_at.strftime("%Y-%m-%d")

    @property
    def issue_time(self) -> str:
        return self.issued_at.strftime("%H:%M:%S")

    @property
    def timestamp(self) -> str:
        """Issue date and time as used in the QR code (matches the XML)."""
        return f"{self.issue_date}T{self.issue_time}"

    # ---- totals ------------------------------------------------------
    def tax_subtotals(self) -> List[TaxSubtotal]:
        groups: Dict[Tuple, List[LineItem]] = {}
        for line in self.lines:
            key = (line.tax_category, line.vat_rate, line.exemption_reason_code, line.exemption_reason)
            groups.setdefault(key, []).append(line)
        result = []
        for (cat, rate, code, reason), lines in groups.items():
            taxable = sum((l.net_amount for l in lines), Decimal("0.00"))
            result.append(
                TaxSubtotal(
                    category=cat,
                    rate=rate,
                    taxable_amount=money(taxable),
                    tax_amount=money(taxable * rate / 100),
                    exemption_reason_code=code,
                    exemption_reason=reason,
                )
            )
        return result

    @property
    def line_total(self) -> Decimal:
        return money(sum((l.net_amount for l in self.lines), Decimal("0")))

    @property
    def vat_total(self) -> Decimal:
        return money(sum((s.tax_amount for s in self.tax_subtotals()), Decimal("0")))

    @property
    def total_with_vat(self) -> Decimal:
        return self.line_total + self.vat_total
