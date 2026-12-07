"""Build ZATCA UBL 2.1 invoice XML and compute the invoice hash.

The XML produced here is *unsigned*. In Phase 2 you sign it with your
ZATCA certificate before reporting/clearing it. Signing is planned for a
later release; see the README roadmap.
"""

from __future__ import annotations

import base64
import hashlib
from typing import Optional

from lxml import etree

from .models import DocumentType, Invoice, InvoiceKind, Party, TaxCategory

NS = {
    None: "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
}
CAC = "{%s}" % NS["cac"]
CBC = "{%s}" % NS["cbc"]
EXT = "{%s}" % NS["ext"]


def _sub(parent, tag: str, text=None, **attrs):
    el = etree.SubElement(parent, tag, {k: str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def _amount(parent, tag, value, currency):
    return _sub(parent, CBC + tag, f"{value:.2f}", currencyID=currency)


def _party(parent, wrapper: str, party: Party, is_seller: bool):
    w = _sub(parent, CAC + wrapper)
    p = _sub(w, CAC + "Party")
    if is_seller and party.crn:
        pid = _sub(p, CAC + "PartyIdentification")
        _sub(pid, CBC + "ID", party.crn, schemeID="CRN")
    a = party.address
    if a is not None:
        addr = _sub(p, CAC + "PostalAddress")
        _sub(addr, CBC + "StreetName", a.street)
        if a.additional_number:
            _sub(addr, CBC + "AdditionalStreetName", a.additional_number)
        _sub(addr, CBC + "BuildingNumber", a.building_number)
        if a.district:
            _sub(addr, CBC + "CitySubdivisionName", a.district)
        _sub(addr, CBC + "CityName", a.city)
        _sub(addr, CBC + "PostalZone", a.postal_code)
        c = _sub(addr, CAC + "Country")
        _sub(c, CBC + "IdentificationCode", a.country_code)
    if party.vat_number:
        pts = _sub(p, CAC + "PartyTaxScheme")
        _sub(pts, CBC + "CompanyID", party.vat_number)
        ts = _sub(pts, CAC + "TaxScheme")
        _sub(ts, CBC + "ID", "VAT")
    ple = _sub(p, CAC + "PartyLegalEntity")
    _sub(ple, CBC + "RegistrationName", party.name)


def _tax_category(parent, category: TaxCategory, rate, reason_code="", reason=""):
    tc = _sub(parent, CAC + "TaxCategory")
    _sub(tc, CBC + "ID", category.value, schemeID="UN/ECE 5305", schemeAgencyID="6")
    _sub(tc, CBC + "Percent", f"{rate:.2f}")
    if reason_code:
        _sub(tc, CBC + "TaxExemptionReasonCode", reason_code)
    if reason:
        _sub(tc, CBC + "TaxExemptionReason", reason)
    ts = _sub(tc, CAC + "TaxScheme")
    _sub(ts, CBC + "ID", "VAT", schemeID="UN/ECE 5153", schemeAgencyID="6")


def build_invoice_xml(invoice: Invoice, qr: Optional[str] = None) -> etree._Element:
    """Return the invoice as an lxml element (UBL 2.1, ZATCA profile).

    If ``qr`` is given, it is embedded as the ``QR`` additional document
    reference, as Phase 2 requires.
    """
    cur = invoice.currency
    root = etree.Element("Invoice", nsmap=NS)

    _sub(root, CBC + "ProfileID", "reporting:1.0")
    _sub(root, CBC + "ID", invoice.number)
    _sub(root, CBC + "UUID", invoice.uuid)
    _sub(root, CBC + "IssueDate", invoice.issue_date)
    _sub(root, CBC + "IssueTime", invoice.issue_time)
    _sub(root, CBC + "InvoiceTypeCode", invoice.document_type.value, name=invoice.kind.value)
    _sub(root, CBC + "DocumentCurrencyCode", cur)
    _sub(root, CBC + "TaxCurrencyCode", cur)

    if invoice.document_type != DocumentType.INVOICE:
        br = _sub(root, CAC + "BillingReference")
        idr = _sub(br, CAC + "InvoiceDocumentReference")
        _sub(idr, CBC + "ID", invoice.billing_reference)

    icv = _sub(root, CAC + "AdditionalDocumentReference")
    _sub(icv, CBC + "ID", "ICV")
    _sub(icv, CBC + "UUID", invoice.counter)

    pih = _sub(root, CAC + "AdditionalDocumentReference")
    _sub(pih, CBC + "ID", "PIH")
    att = _sub(pih, CAC + "Attachment")
    _sub(att, CBC + "EmbeddedDocumentBinaryObject", invoice.previous_hash, mimeCode="text/plain")

    if qr is not None:
        q = _sub(root, CAC + "AdditionalDocumentReference")
        _sub(q, CBC + "ID", "QR")
        att = _sub(q, CAC + "Attachment")
        _sub(att, CBC + "EmbeddedDocumentBinaryObject", qr, mimeCode="text/plain")

    _party(root, "AccountingSupplierParty", invoice.seller, is_seller=True)
    if invoice.buyer is not None:
        _party(root, "AccountingCustomerParty", invoice.buyer, is_seller=False)
    else:
        _sub(root, CAC + "AccountingCustomerParty")

    if invoice.delivery_date is not None:
        d = _sub(root, CAC + "Delivery")
        _sub(d, CBC + "ActualDeliveryDate", invoice.delivery_date.isoformat())

    pm = _sub(root, CAC + "PaymentMeans")
    _sub(pm, CBC + "PaymentMeansCode", invoice.payment_means_code)
    if invoice.note_reason:
        _sub(pm, CBC + "InstructionNote", invoice.note_reason)

    # Two TaxTotal blocks: the first is in the tax currency, the second
    # carries the breakdown by category.
    tt = _sub(root, CAC + "TaxTotal")
    _amount(tt, "TaxAmount", invoice.vat_total, cur)
    tt = _sub(root, CAC + "TaxTotal")
    _amount(tt, "TaxAmount", invoice.vat_total, cur)
    for st in invoice.tax_subtotals():
        s = _sub(tt, CAC + "TaxSubtotal")
        _amount(s, "TaxableAmount", st.taxable_amount, cur)
        _amount(s, "TaxAmount", st.tax_amount, cur)
        _tax_category(s, st.category, st.rate, st.exemption_reason_code, st.exemption_reason)

    lmt = _sub(root, CAC + "LegalMonetaryTotal")
    _amount(lmt, "LineExtensionAmount", invoice.line_total, cur)
    _amount(lmt, "TaxExclusiveAmount", invoice.line_total, cur)
    _amount(lmt, "TaxInclusiveAmount", invoice.total_with_vat, cur)
    _amount(lmt, "AllowanceTotalAmount", 0, cur)
    _amount(lmt, "PrepaidAmount", 0, cur)
    _amount(lmt, "PayableAmount", invoice.total_with_vat, cur)

    for i, line in enumerate(invoice.lines, start=1):
        il = _sub(root, CAC + "InvoiceLine")
        _sub(il, CBC + "ID", i)
        _sub(il, CBC + "InvoicedQuantity", f"{line.quantity:f}", unitCode=line.unit_code)
        _amount(il, "LineExtensionAmount", line.net_amount, cur)
        ltt = _sub(il, CAC + "TaxTotal")
        _amount(ltt, "TaxAmount", line.vat_amount, cur)
        _amount(ltt, "RoundingAmount", line.total_amount, cur)
        item = _sub(il, CAC + "Item")
        _sub(item, CBC + "Name", line.name)
        ctc = _sub(item, CAC + "ClassifiedTaxCategory")
        _sub(ctc, CBC + "ID", line.tax_category.value)
        _sub(ctc, CBC + "Percent", f"{line.vat_rate:.2f}")
        ts = _sub(ctc, CAC + "TaxScheme")
        _sub(ts, CBC + "ID", "VAT")
        price = _sub(il, CAC + "Price")
        _amount(price, "PriceAmount", line.unit_price, cur)

    return root


def invoice_xml_string(invoice: Invoice, qr: Optional[str] = None, pretty: bool = True) -> str:
    root = build_invoice_xml(invoice, qr=qr)
    return etree.tostring(
        root, xml_declaration=True, encoding="UTF-8", pretty_print=pretty
    ).decode("utf-8")


def invoice_hash(xml) -> str:
    """Compute the ZATCA invoice hash (Base64 of SHA-256).

    Follows the ZATCA rule: remove ``ext:UBLExtensions``, ``cac:Signature``
    and the ``QR`` additional document reference, canonicalise, then hash.
    Accepts an lxml element, XML bytes or XML text. Use the result as the
    next invoice's ``previous_hash`` and in QR tag 6.
    """
    if isinstance(xml, str):
        xml = xml.encode("utf-8")
    if isinstance(xml, bytes):
        parser = etree.XMLParser(remove_blank_text=False, resolve_entities=False, no_network=True)
        root = etree.fromstring(xml, parser)
    else:
        root = etree.fromstring(etree.tostring(xml))  # work on a copy

    for el in root.findall(EXT + "UBLExtensions"):
        root.remove(el)
    for el in root.findall(CAC + "Signature"):
        root.remove(el)
    for ref in root.findall(CAC + "AdditionalDocumentReference"):
        id_el = ref.find(CBC + "ID")
        if id_el is not None and id_el.text == "QR":
            root.remove(ref)

    canonical = etree.tostring(root, method="c14n", exclusive=False, with_comments=False)
    return base64.b64encode(hashlib.sha256(canonical).digest()).decode("ascii")
