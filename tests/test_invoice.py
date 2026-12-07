from datetime import date, datetime
from decimal import Decimal

import pytest
from lxml import etree

from fatoorah import (
    DocumentType,
    Invoice,
    InvoiceKind,
    LineItem,
    Party,
    TaxCategory,
    build_invoice_xml,
    invoice_hash,
    invoice_qr,
    invoice_xml_string,
    is_valid_crn,
    is_valid_vat_number,
)
from fatoorah.ubl import CAC, CBC


def test_totals(invoice):
    assert invoice.line_total == Decimal("39.50")
    assert invoice.vat_total == Decimal("5.93")
    assert invoice.total_with_vat == Decimal("45.43")


def test_validators():
    assert is_valid_vat_number("310122393500003")
    assert not is_valid_vat_number("210122393500003")
    assert not is_valid_vat_number("31012239350000")
    assert is_valid_crn("1010010000")
    assert not is_valid_crn("10100")


def test_xml_structure(invoice):
    root = build_invoice_xml(invoice)
    assert root.findtext(CBC + "ProfileID") == "reporting:1.0"
    assert root.find(CBC + "InvoiceTypeCode").get("name") == "0200000"
    assert root.findtext(CBC + "InvoiceTypeCode") == "388"
    payable = root.find(CAC + "LegalMonetaryTotal").findtext(CBC + "PayableAmount")
    assert payable == "45.43"
    assert len(root.findall(CAC + "InvoiceLine")) == 2
    # UBL requires this element order
    order = [etree.QName(el).localname for el in root]
    expected = [
        "ProfileID", "ID", "UUID", "IssueDate", "IssueTime", "InvoiceTypeCode",
        "DocumentCurrencyCode", "TaxCurrencyCode", "AdditionalDocumentReference",
        "AdditionalDocumentReference", "AccountingSupplierParty",
        "AccountingCustomerParty", "PaymentMeans", "TaxTotal", "TaxTotal",
        "LegalMonetaryTotal", "InvoiceLine", "InvoiceLine",
    ]
    assert order == expected


def test_xml_string_is_parseable(invoice):
    text = invoice_xml_string(invoice, qr=invoice_qr(invoice))
    assert text.startswith("<?xml")
    etree.fromstring(text.encode())


def test_hash_ignores_qr_and_formatting(invoice):
    plain = invoice_hash(build_invoice_xml(invoice))
    with_qr = invoice_hash(invoice_xml_string(invoice, qr=invoice_qr(invoice), pretty=False))
    assert plain == with_qr
    assert len(plain) == 44  # Base64 of 32 bytes


def test_hash_changes_with_content(invoice):
    before = invoice_hash(build_invoice_xml(invoice))
    invoice.lines[0].quantity = Decimal("3")
    assert invoice_hash(build_invoice_xml(invoice)) != before


def test_hash_chain(invoice, seller):
    first_hash = invoice_hash(build_invoice_xml(invoice))
    second = Invoice(
        number="INV-0002",
        issued_at=datetime(2026, 12, 8, 14, 0),
        seller=seller,
        lines=[LineItem("Water", 1, 2)],
        counter=2,
        previous_hash=first_hash,
    )
    root = build_invoice_xml(second)
    pih = [r for r in root.findall(CAC + "AdditionalDocumentReference") if r.findtext(CBC + "ID") == "PIH"][0]
    assert pih.find(CAC + "Attachment").findtext(CBC + "EmbeddedDocumentBinaryObject") == first_hash


def test_standard_invoice_needs_buyer(seller):
    with pytest.raises(ValueError):
        Invoice("INV-9", datetime(2026, 1, 1), seller, [LineItem("A", 1, 1)], kind=InvoiceKind.STANDARD)


def test_standard_invoice_xml(seller):
    buyer = Party(name="Qaid Logistics", vat_number="300000000000003")
    inv = Invoice(
        "INV-10", datetime(2026, 1, 1, 9, 0), seller, [LineItem("Delivery", 1, 100)],
        buyer=buyer, kind=InvoiceKind.STANDARD, delivery_date=date(2026, 1, 1),
        payment_means_code="30",
    )
    root = build_invoice_xml(inv)
    assert root.find(CBC + "InvoiceTypeCode").get("name") == "0100000"
    assert root.find(CAC + "Delivery") is not None
    name = root.find(CAC + "AccountingCustomerParty").find(f"{CAC}Party/{CAC}PartyLegalEntity/{CBC}RegistrationName")
    assert name.text == "Qaid Logistics"


def test_zero_rated_needs_reason(seller):
    with pytest.raises(ValueError):
        Invoice("INV-11", datetime(2026, 1, 1), seller,
                [LineItem("Export", 1, 100, tax_category=TaxCategory.ZERO_RATED)])


def test_mixed_tax_categories(seller):
    inv = Invoice(
        "INV-12", datetime(2026, 1, 1), seller,
        [
            LineItem("Coffee", 1, 10),
            LineItem("Medicine", 1, 20, tax_category=TaxCategory.ZERO_RATED,
                     exemption_reason_code="VATEX-SA-35", exemption_reason="Medicines"),
        ],
    )
    subs = inv.tax_subtotals()
    assert len(subs) == 2
    assert inv.vat_total == Decimal("1.50")
    assert inv.total_with_vat == Decimal("31.50")


def test_credit_note(seller):
    with pytest.raises(ValueError):
        Invoice("CN-1", datetime(2026, 1, 1), seller, [LineItem("A", 1, 1)],
                document_type=DocumentType.CREDIT_NOTE)
    cn = Invoice("CN-1", datetime(2026, 1, 1), seller, [LineItem("A", 1, 1)],
                 document_type=DocumentType.CREDIT_NOTE,
                 billing_reference="INV-0001", note_reason="Item returned")
    root = build_invoice_xml(cn)
    assert root.findtext(CBC + "InvoiceTypeCode") == "381"
    assert root.find(CAC + "BillingReference") is not None
