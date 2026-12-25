"""Rule-based extraction: 'Label: value', 'Label value' or value on the next line."""
import re
from datetime import datetime

SEP = r"(?:[ \t]*[:\-][ \t]*\n?[ \t]*|[ \t]*\n[ \t]*|[ \t]+)"
MONEY = r"(?:INR|Rs\.?|₹|\$)?[ \t]*([\d,]+(?:\.\d+)?)(?:[ \t]*/-)?[ \t]*$"
CODE = r"([A-Z0-9/\-]*\d[A-Z0-9/\-]*)[ \t]*$"
TEXT = r"(.+)$"

# Multiple label aliases per field, tried in order; first match wins.
FIELDS = {
    "invoice_number": [
        (r"Invoice[ \t]*(?:No\.?|Number|ID)", CODE),
        (r"Bill[ \t]*(?:No\.?|Number)", CODE),
    ],
    "vendor_name": [
        (r"(?:Vendor|Supplier)(?:[ \t]*Name)?", TEXT),
        (r"From(?=[ \t]*:)", TEXT),
        (r"Billed[ \t]*By", TEXT),
    ],
    "gstin": [
        (r"GSTIN(?:[ \t]*/[ \t]*UIN)?", TEXT),
        (r"GST[ \t]*(?:No\.?|Number|ID)", TEXT),
    ],
    "invoice_date": [
        (r"(?:Invoice|Bill)[ \t]*Date", TEXT),
        (r"Dated", TEXT),
        (r"Date", TEXT),
    ],
    "taxable_amount": [
        (r"Taxable[ \t]*(?:Amount|Value)", MONEY),
        (r"Sub[ \t]*Total", MONEY),
        (r"Net[ \t]*(?:Amount|Value)", MONEY),
    ],
    "tax_amount": [
        (r"(?:Tax|GST)[ \t]*(?:Amount|Value)", MONEY),
        (r"Total[ \t]*GST", MONEY),
        (r"(?:Tax|GST)", MONEY),
    ],
    "total_amount": [
        (r"Grand[ \t]*Total", MONEY),
        (r"(?:Total|Invoice)[ \t]*(?:Amount|Value|Due)", MONEY),
        (r"Total", MONEY),
        (r"Amount[ \t]*Payable", MONEY),
    ],
    "po_number": [
        (r"(?:P\.?O\.?|Purchase[ \t]*Order)[ \t]*(?:No\.?|Number)", CODE),
        (r"PO[ \t]*(?:No\.?|Number)", CODE),
    ],
}
DATE_FORMATS = (
    "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d",
    "%d %b %Y", "%d %B %Y", "%B %d, %Y", "%b %d, %Y", "%d-%b-%Y",
)


def _clean_date(raw: str) -> str | None:
    raw = re.sub(r"\s+", " ", raw.strip())
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def extract_fields(text: str) -> dict:
    fields = {}
    for key, patterns in FIELDS.items():
        fields[key] = None
        for label, value in patterns:
            match = re.search(rf"^[ \t]*{label}{SEP}{value}", text, re.I | re.M)
            if match:
                fields[key] = match.group(1).strip()
                break
    for key in ("taxable_amount", "tax_amount", "total_amount"):
        if fields[key]:
            fields[key] = fields[key].replace(",", "")
    if fields["invoice_date"]:
        fields["invoice_date"] = _clean_date(fields["invoice_date"])
    return fields
