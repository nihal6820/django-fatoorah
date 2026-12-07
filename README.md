# django-fatoorah

**ZATCA e-invoicing (Fatoora) for Python and Django.** Generate the QR code and the UBL 2.1 XML that Saudi e-invoices need, with correct VAT maths.

[![Tests](https://github.com/nihal6820/django-fatoorah/actions/workflows/ci.yml/badge.svg)](https://github.com/nihal6820/django-fatoorah/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/django-fatoorah)](https://pypi.org/project/django-fatoorah/)

مكتبة بايثون وجانغو لإنشاء رمز QR وملف XML للفواتير الإلكترونية وفق متطلبات هيئة الزكاة والضريبة والجمارك (فاتورة).

---

## Features

- ✅ **Phase 1 QR codes** (seller, VAT number, time, total, VAT), tested against ZATCA's published example
- ✅ **Phase 2 QR encoder** (tags 6–9: hash, signature, public key, certificate signature)
- ✅ **UBL 2.1 invoice XML** for simplified (B2C) and standard (B2B) invoices, plus credit and debit notes
- ✅ **Invoice hash** for the previous-invoice-hash (PIH) chain
- ✅ **VAT maths**, including zero-rated, exempt and out-of-scope lines
- ✅ **Validators** for Saudi VAT numbers and CR numbers
- ✅ **Django template tags** to drop a QR code into any invoice page
- ✅ Works without Django too, as a plain Python library
- ✅ Arabic seller names supported

## Install

```bash
pip install django-fatoorah
```

## Quick start: a Phase 1 QR code

```python
from fatoorah import phase1_qr, qr_svg

qr_text = phase1_qr(
    seller_name="Hala Cafe",
    vat_number="310122393500003",
    timestamp="2026-12-08T13:45:00Z",
    total_with_vat="115.00",
    vat_total="15.00",
)
svg = qr_svg(qr_text)  # save this or put it in your page
```

## A full invoice

```python
from datetime import datetime
from fatoorah import Address, Invoice, LineItem, Party, invoice_qr, invoice_xml_string, invoice_hash

seller = Party(
    name="Hala Cafe",
    vat_number="310122393500003",
    crn="1010010000",
    address=Address(street="Prince Sultan Road", building_number="1234",
                    district="Al Rawdah", city="Jeddah", postal_code="23435"),
)

invoice = Invoice(
    number="INV-0001",
    issued_at=datetime.now(),
    seller=seller,
    lines=[
        LineItem(name="Spanish Latte", quantity=2, unit_price="15.00"),
        LineItem(name="Croissant", quantity=1, unit_price="9.50"),
    ],
)

invoice.total_with_vat   # Decimal('45.43')
qr = invoice_qr(invoice)
xml = invoice_xml_string(invoice, qr=qr)
this_hash = invoice_hash(xml)   # store it: the next invoice's previous_hash
```

For the **next** invoice, pass `counter=2` and `previous_hash=this_hash`.

### B2B (standard) invoices

```python
from fatoorah import InvoiceKind

Invoice(..., kind=InvoiceKind.STANDARD, buyer=Party(name="Client Co", vat_number="300000000000003"))
```

### Zero-rated or exempt lines

```python
from fatoorah import TaxCategory

LineItem("Medicine", 1, 20, tax_category=TaxCategory.ZERO_RATED,
         exemption_reason_code="VATEX-SA-35", exemption_reason="Medicines")
```

### Credit notes

```python
from fatoorah import DocumentType

Invoice(..., document_type=DocumentType.CREDIT_NOTE,
        billing_reference="INV-0001", note_reason="Item returned")
```

## Django

Add the app:

```python
INSTALLED_APPS = [..., "fatoorah"]
```

Give your model a method that returns a `fatoorah.Invoice`:

```python
class Order(models.Model):
    ...
    def to_fatoorah(self):
        return Invoice(number=self.number, issued_at=self.created_at,
                       seller=MY_SELLER, lines=[...])
```

Then in a template:

```django
{% load fatoorah %}
{% zatca_qr order.to_fatoorah %}
{% zatca_qr order.to_fatoorah size=140 %}
<img src="{{ order.to_fatoorah|zatca_qr_uri }}">
```

Validators for your models and forms:

```python
from fatoorah.django_validators import vat_number_validator, crn_validator

vat_number = models.CharField(max_length=15, validators=[vat_number_validator])
```

## Phase 1 vs Phase 2

| | Phase 1 (since Dec 2021) | Phase 2 (in waves since 2023) |
|---|---|---|
| QR code | Tags 1–5 ✅ | Tags 1–9 ✅ (you supply the signing output) |
| XML | Optional | Required ✅ (unsigned) |
| Digital signature | — | 🚧 planned |
| Send to ZATCA API | — | 🚧 planned |

This library does not yet **sign** invoices or talk to the ZATCA API. If you are in a Phase 2 wave, use this for the XML and QR, then sign with the ZATCA SDK or your own signing code. Always check your output with the official ZATCA SDK / compliance tools before going live.

## Roadmap

- [ ] XAdES signing with your ZATCA certificate
- [ ] CSR generation and onboarding helpers
- [ ] Clearance and reporting API client
- [ ] Django model mixin with automatic counter and hash chain
- [ ] Document-level discounts and charges

Contributions welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Disclaimer

This is an independent open-source project, not affiliated with or endorsed by ZATCA. You are responsible for checking that your invoices meet current ZATCA rules.

## License

MIT
