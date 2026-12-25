"""Adds fictional vendors and POs, and creates sample invoice PDFs."""
from pathlib import Path

import pymupdf

from app.database.connection import Base, SessionLocal, engine
from app.models import invoice, workflow  # noqa: F401

Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    db.merge(workflow.Vendor(gstin="27ABCDE1234F1Z5", name="ABC Technologies"))
    db.merge(workflow.PurchaseOrder(po_number="PO-501", vendor_gstin="27ABCDE1234F1Z5", total_amount=11800))
    db.commit()

Path("sample_data").mkdir(exist_ok=True)
for filename, number, total, tax in [
    ("clean_invoice.pdf", "DEMO-001", "11800.00", "1800.00"),
    ("exception_invoice.pdf", "DEMO-002", "14160.00", "2160.00"),
]:
    taxable = float(total) - float(tax)
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "\n".join([
        f"Invoice Number: {number}", "Vendor: ABC Technologies", "GSTIN: 27ABCDE1234F1Z5",
        "Invoice Date: 2026-12-20", "PO Number: PO-501", f"Taxable Amount: {taxable:.2f}",
        f"Tax Amount: {tax}", f"Total Amount: {total}",
    ]))
    pdf.save(f"sample_data/{filename}")
print("Seed data and sample PDFs ready")
