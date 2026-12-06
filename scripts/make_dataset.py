"""Write the synthetic, labelled invoice set used by the evals.

Every document is invented. Several are deliberately awkward (OCR noise,
missing labels, totals that don't add up, a misleading 'Total' line) so the
evals show both reviewer load and escaped errors.
"""

import json
from pathlib import Path

DOCS = [
    ("clean-01", """Acme Office Supply
From: Acme Office Supply
Invoice No: A-10021
Date: 2026-10-14
Subtotal: $1,200.00
Tax: $96.00
Total Due: $1,296.00
""", {"invoice_number": "A-10021", "invoice_date": "2026-10-14", "vendor": "Acme Office Supply", "total": "1296.00"}),

    ("pii-02", """From: Northwind Staffing
Invoice Number: NW-5532
Date: 11/02/2026
Contractor SSN: 123-45-6789
Billing contact: ap@northwind.example, (919) 555-0142
Total: $8,450.00
""", {"invoice_number": "NW-5532", "invoice_date": "2026-11-02", "vendor": "Northwind Staffing", "total": "8450.00"}),

    ("format-03", """Vendor: Blue Ridge Logistics
Invoice # BRL-0917
Date: March 3, 2026
Grand Total: USD 3,310.50
""", {"invoice_number": "BRL-0917", "invoice_date": "2026-03-03", "vendor": "Blue Ridge Logistics", "total": "3310.50"}),

    ("no-total-label-04", """From: Triangle Print Co
Invoice No: TP-2201
Date: 2026-09-30
Business cards ........ $240.00
Brochures ............. $610.00
Balance ............... $850.00
""", {"invoice_number": "TP-2201", "invoice_date": "2026-09-30", "vendor": "Triangle Print Co", "total": "850.00"}),

    ("mismatch-05", """From: Cardinal IT Services
Invoice No: CIT-778
Date: 2026-08-19
Subtotal: $2,000.00
Tax: $140.00
Total Due: $2,410.00
""", {"invoice_number": "CIT-778", "invoice_date": "2026-08-19", "vendor": "Cardinal IT Services", "total": "2410.00"}),

    ("future-date-06", """From: Pinecrest Facilities
Invoice No: PF-1440
Date: 2027-02-01
Total Due: $990.00
""", {"invoice_number": "PF-1440", "invoice_date": "2027-02-01", "vendor": "Pinecrest Facilities", "total": "990.00"}),

    ("unlabelled-vendor-07", """Harbor Freight Partners LLC
Invoice No: HFP-3010
Date: 2026-07-07
Total Due: $4,125.00
""", {"invoice_number": "HFP-3010", "invoice_date": "2026-07-07", "vendor": "Harbor Freight Partners LLC", "total": "4125.00"}),

    ("misleading-total-08", """From: Lakeside Catering
Invoice No: LC-0412
Date: 2026-10-01
Deposit received Total: $50.00
Event catering, 120 guests
Please remit $1,250.00 by Nov 1
""", {"invoice_number": "LC-0412", "invoice_date": "2026-10-01", "vendor": "Lakeside Catering", "total": "1250.00"}),

    ("card-and-po-09", """From: Summit Software
Invoice No: SS-6001
Date: 2026-11-20
PO: 1234567812345678
Paid with card 4111 1111 1111 1111
Total: $499.00
""", {"invoice_number": "SS-6001", "invoice_date": "2026-11-20", "vendor": "Summit Software", "total": "499.00"}),

    ("inv-fallback-10", """From: Oakwood Janitorial
Ref INV0042 for October service
Date: 2026-10-31
Total Due: $1,800.00
""", {"invoice_number": "INV0042", "invoice_date": "2026-10-31", "vendor": "Oakwood Janitorial", "total": "1800.00"}),

    ("ocr-noise-11", """From: Crescent Labs
lnvoice No: 7781
Date: 2026-06-12
Total Due: $2,075.25
""", {"invoice_number": "7781", "invoice_date": "2026-06-12", "vendor": "Crescent Labs", "total": "2075.25"}),

    ("clean-12", """From: Riverbend Electric
Invoice No: RE-3307
Date: 2026-11-05
Subtotal: $3,000.00
Sales Tax: $210.00
Total Due: $3,210.00
""", {"invoice_number": "RE-3307", "invoice_date": "2026-11-05", "vendor": "Riverbend Electric", "total": "3210.00"}),
]


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "data" / "invoices.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for doc_id, text, labels in DOCS:
            fh.write(json.dumps({"id": doc_id, "text": text, "labels": labels}) + "\n")
    print(f"wrote {len(DOCS)} documents to {out}")


if __name__ == "__main__":
    main()
