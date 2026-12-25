from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models.invoice import Invoice
from app.models.workflow import User
from app.routes.auth_routes import current_user
from app.schemas.invoice import InvoiceCreate, InvoiceResponse

router = APIRouter(prefix="/invoices", tags=["Invoice Management"], dependencies=[Depends(current_user)])


@router.post("/", response_model=InvoiceResponse, status_code=201)
def create_invoice(invoice_data: InvoiceCreate, db: Session = Depends(get_db)):
    new_invoice = Invoice(**invoice_data.model_dump())
    db.add(new_invoice)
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
    db: Session = Depends(get_db),
):
    query = db.query(Invoice).order_by(Invoice.id.desc())
    if status:
        query = query.filter(Invoice.status == status)
    return query.all()


@router.get("/stats")
def invoice_stats(db: Session = Depends(get_db)):
    rows = db.query(Invoice.status).all()
    counts: dict[str, int] = {}
    for (status,) in rows:
        counts[status] = counts.get(status, 0) + 1
    return {"total": sum(counts.values()), "by_status": counts}


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice
