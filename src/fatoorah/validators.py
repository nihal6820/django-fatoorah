"""Validators for Saudi identifiers used on e-invoices.

These are plain Python and raise ``ValueError``. For Django forms and model
fields, use the wrappers in :mod:`fatoorah.django_validators`.
"""

from __future__ import annotations

import re

_VAT_RE = re.compile(r"^3\d{13}3$")
_CRN_RE = re.compile(r"^\d{10}$")


def is_valid_vat_number(value: str) -> bool:
    """A Saudi VAT registration number is 15 digits, starting and ending with 3."""
    return bool(_VAT_RE.match(str(value or "").strip()))


def validate_vat_number(value: str) -> str:
    value = str(value or "").strip()
    if not is_valid_vat_number(value):
        raise ValueError(
            "Saudi VAT numbers must be 15 digits and start and end with 3 "
            "(e.g. 310122393500003)."
        )
    return value


def is_valid_crn(value: str) -> bool:
    """A Saudi Commercial Registration number (CRN) is 10 digits."""
    return bool(_CRN_RE.match(str(value or "").strip()))


def validate_crn(value: str) -> str:
    value = str(value or "").strip()
    if not is_valid_crn(value):
        raise ValueError("Commercial Registration numbers must be exactly 10 digits.")
    return value
