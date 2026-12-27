from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models.invoice import Invoice
from app.models.workflow import AuditLog, User
from app.routes.auth_routes import current_user
from app.schemas.invoice import InvoiceCreate, InvoiceResponse
from app.services.checks import run_checks

router = APIRouter(prefix="/invoices", tags=["Invoice Management"], dependencies=[Depends(current_user)])


@router.post("/", response_model=InvoiceResponse, status_code=201)
def create_invoice(
    invoice_data: InvoiceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Direct-creation route: the same checks run here as on /workflow/process,
    so an invoice can never be filed as approved without passing them."""
    new_invoice = Invoice(**invoice_data.model_dump(), created_by=user.username, status="uploaded")
    db.add(new_invoice)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Invoice number already exists")
    checks = run_checks(db, new_invoice)
    new_invoice.status = "pending_review" if all(c["passed"] for c in checks) else "exception"
    failed = ", ".join(c["check"] for c in checks if not c["passed"])
    db.add(AuditLog(
        invoice_id=new_invoice.id, action=new_invoice.status, actor="system",
        note=f"Failed: {failed}" if failed else "All checks passed",
    ))
    try:
        db.commit()
        db.refresh(new_invoice)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Invoice number already exists")
    return new_invoice


@router.get("/", response_model=list[InvoiceResponse])
def get_all_invoices(
    status: str | None = Query(default=None, description="Filter by status"),
    mine: bool = Query(default=False, description="Only invoices uploaded by the current user"),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    query = db.query(Invoice).order_by(Invoice.id.desc())
    if mine:
        query = query.filter(Invoice.created_by == user.username)
    if status:
        query = query.filter(Invoice.status == status)
    return query.all()


@router.get("/stats")
def invoice_stats(
    mine: bool = Query(default=False, description="Count only invoices uploaded by the current user"),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    query = db.query(Invoice.status)
    if mine:
        query = query.filter(Invoice.created_by == user.username)
    counts: dict[str, int] = {}
    for (status,) in query.all():
        counts[status] = counts.get(status, 0) + 1
    return {"total": sum(counts.values()), "by_status": counts}


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice
