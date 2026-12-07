from datetime import datetime
from decimal import Decimal

import pytest

from fatoorah import Address, Invoice, InvoiceKind, LineItem, Party


@pytest.fixture
def seller():
    return Party(
        name="Hala Cafe",
        vat_number="310122393500003",
        crn="1010010000",
        address=Address(
            street="Prince Sultan Road",
            building_number="1234",
            district="Al Rawdah",
            city="Jeddah",
            postal_code="23435",
        ),
    )


@pytest.fixture
def invoice(seller):
    return Invoice(
        number="INV-0001",
        uuid="3cf5ee18-ee25-44ea-a444-2c37ba7f28be",
        issued_at=datetime(2026, 12, 8, 13, 45, 0),
        seller=seller,
        lines=[
            LineItem(name="Spanish Latte", quantity=2, unit_price=Decimal("15.00")),
            LineItem(name="Croissant", quantity=1, unit_price=Decimal("9.50")),
        ],
        kind=InvoiceKind.SIMPLIFIED,
    )
