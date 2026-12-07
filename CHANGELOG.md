# Changelog

## 0.1.0 — 2026-12-08

First release.

- Phase 1 QR codes (tags 1–5), checked against ZATCA's published example
- Phase 2 QR TLV encoder (tags 6–9) for when you have your signing output
- UBL 2.1 invoice XML for simplified (B2C) and standard (B2B) invoices, credit and debit notes
- Invoice hash (for PIH chaining and QR tag 6)
- VAT maths with mixed tax categories (S, Z, E, O)
- Saudi VAT number and CRN validators, with Django wrappers
- Django template tags: `{% zatca_qr %}`, `zatca_qr_uri`, `zatca_qr_text`
