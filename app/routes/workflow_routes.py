from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.invoice import Invoice
from app.models.workflow import AuditLog, InvoicePO, User
from app.routes.auth_routes import current_user
from app.routes.document_routes import upload_invoice
from app.schemas.invoice import InvoiceCreate
from app.services.ai import explain
from app.services.checks import run_checks
from app.services.extraction import extract_fields

router = APIRouter(prefix="/workflow", tags=["AP Workflow"], dependencies=[Depends(current_user)])


class Review(BaseModel):
    action: Literal["approved", "rejected", "correction_requested"]
    reviewer: str = Field(min_length=1, max_length=100)
    note: str = Field(default="", max_length=500)


def find(db: Session, invoice_id: int) -> Invoice:
    invoice = db.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    return invoice


@router.post("/process", status_code=201)
async def process(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Upload, extract, save and check an invoice in one call."""
    document = await upload_invoice(file)
    fields = extract_fields(document["extracted_text"])
    try:
        data = InvoiceCreate(**{k: fields[k] for k in InvoiceCreate.model_fields})
    except ValidationError as error:
        bad = [str(e["loc"][0]) for e in error.errors()]
        raise HTTPException(422, {"message": "Missing or invalid fields", "fields": bad, "extracted": fields})
    invoice = Invoice(**data.model_dump(), created_by=user.username)
    db.add(invoice)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Invoice number already exists")
    if fields["po_number"]:
        db.merge(InvoicePO(invoice_id=invoice.id, po_number=fields["po_number"]))
        db.flush()
    checks = run_checks(db, invoice)
    # Taxable + tax = total can only be checked while the PDF fields are available
    if fields["taxable_amount"]:
        try:
            ok = abs(float(fields["taxable_amount"]) + float(data.tax_amount) - float(data.total_amount)) < 0.01
        except ValueError:
            ok = False
        if not ok:
            checks.append({"check": "arithmetic", "passed": False, "message": "Taxable + tax does not equal total"})
    if not all(c["passed"] for c in checks):
        invoice.status = "exception"
    else:
        invoice.status = "pending_review"
    failed = ", ".join(c["check"] for c in checks if not c["passed"])
    db.add(AuditLog(invoice_id=invoice.id, action=invoice.status, actor="system", note=f"Failed: {failed}" if failed else "All checks passed"))
    db.commit()
    return {"invoice_id": invoice.id, "status": invoice.status, "fields": fields, "checks": checks}


@router.get("/{invoice_id}/checks")
def checks(invoice_id: int, db: Session = Depends(get_db)):
    return run_checks(db, find(db, invoice_id))


@router.get("/{invoice_id}/explain")
def explanation(invoice_id: int, db: Session = Depends(get_db)):
    invoice = find(db, invoice_id)
    results = run_checks(db, invoice)
    first = db.query(AuditLog).filter_by(invoice_id=invoice_id, actor="system").first()
    if first and "arithmetic" in first.note:
        results.append({"check": "arithmetic", "passed": False, "message": "Taxable + tax did not equal total"})
    return explain(results)


REVIEWER_ROLES = {"reviewer", "admin"}


def require_reviewer(user) -> None:
    if user.role not in REVIEWER_ROLES:
        raise HTTPException(403, f"Role '{user.role}' cannot review invoices")


@router.post("/{invoice_id}/review")
def review(
    invoice_id: int,
    body: Review,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_reviewer(user)
    invoice = find(db, invoice_id)
    if invoice.status in ("approved", "rejected"):
        raise HTTPException(409, f"Invoice is already {invoice.status}")
    # The reviewer identity always comes from the signed-in session, so nobody
    # can approve under someone else's name by typing it in.
    reviewer = user.name or user.username
    if body.reviewer.strip().casefold() != reviewer.strip().casefold():
        raise HTTPException(
            403,
            f"Reviewer name does not match the signed-in user ({reviewer}); sign in as the reviewer to approve",
        )
    needs_note = body.action != "approved" or invoice.status != "pending_review"
    if needs_note and not body.note.strip():
        raise HTTPException(422, "A note is required for this action")
    invoice.status = body.action
    db.add(AuditLog(invoice_id=invoice.id, action=body.action, actor=reviewer, note=body.note))
    db.commit()
    return {"invoice_id": invoice.id, "status": invoice.status}


@router.get("/{invoice_id}/history")
def history(invoice_id: int, db: Session = Depends(get_db)):
    find(db, invoice_id)
    rows = db.query(AuditLog).filter_by(invoice_id=invoice_id).order_by(AuditLog.id).all()
    return [{"action": r.action, "actor": r.actor, "note": r.note, "at": r.created_at} for r in rows]
