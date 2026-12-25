import re
from datetime import date
from decimal import Decimal, InvalidOperation

from app.models.invoice import Invoice
from app.models.workflow import InvoicePO, PurchaseOrder, Vendor

GSTIN_RE = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]")
GSTIN_STATE_CODES = frozenset(
    "01 02 03 04 05 06 07 08 09 10 21 22 23 24 26 27 29 30 31 32 33 34 35 36 37 38 97 99".split()
)


def normalise(number: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", number.upper())


def to_decimal(value) -> Decimal | None:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        return None


def _state_code(gstin: str) -> str:
    return gstin[:2]


def run_checks(db, inv: Invoice) -> list[dict]:
    results = []

    def add(name, passed, message):
        results.append({"check": name, "passed": bool(passed), "message": message})

    gstin = (inv.gstin or "").upper()
    format_ok = bool(GSTIN_RE.fullmatch(gstin))
    state_ok = not format_ok or _state_code(gstin) in GSTIN_STATE_CODES
    add(
        "gstin_format",
        format_ok and state_ok,
        "Format valid" if format_ok and state_ok else
        f"Invalid GSTIN format{'' if not format_ok else ' (unknown state code ' + _state_code(gstin) + ')'}; registration is not verified",
    )

    vendor = db.get(Vendor, gstin) if gstin else None
    same_name = bool(vendor) and vendor.name.casefold() == (inv.vendor_name or "").casefold()
    add("vendor", same_name, "Matches vendor master" if same_name else "Unknown GSTIN or vendor name mismatch")

    if gstin:
        others = db.query(Invoice).filter(Invoice.id != inv.id, Invoice.gstin == inv.gstin).all()
        dupes = [o.invoice_number for o in others if normalise(o.invoice_number) == normalise(inv.invoice_number)]
    else:
        dupes = []
    add("duplicate", not dupes, f"Looks like {dupes}" if dupes else "No similar invoice number for this GSTIN")

    total, tax = to_decimal(inv.total_amount), to_decimal(inv.tax_amount)
    if total is None or tax is None:
        add("amounts", False, f"Unparseable amounts: total={inv.total_amount!r}, tax={inv.tax_amount!r}")
    else:
        add("amounts", 0 <= tax < total, f"Total {total}, tax {tax}")

    add("date", bool(inv.invoice_date) and inv.invoice_date <= date.today(), f"Invoice date {inv.invoice_date}")

    link = db.get(InvoicePO, inv.id)
    po = db.get(PurchaseOrder, link.po_number) if link else None
    po_total = to_decimal(po.total_amount) if po else None
    matched = bool(po) and po.vendor_gstin == gstin and po_total == total
    if po:
        message = f"{po.po_number}: PO total {po_total}, invoice total {total}"
        if po.vendor_gstin != gstin:
            message += f" (PO vendor GSTIN {po.vendor_gstin})"
    else:
        message = "No matching purchase order found"
    add("po_match", matched, message)
    return results
