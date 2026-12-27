from sqlalchemy import Column, Integer, String, Date, Numeric, DateTime
from sqlalchemy.sql import func
from app.database.connection import Base
class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True, index=True)
    invoice_number = Column(String(50), unique=True, nullable=False, index=True)
    vendor_name = Column(String(100), nullable=False)
    gstin = Column(String(15), nullable=True)
    invoice_date = Column(Date, nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)
    tax_amount = Column(Numeric(12, 2), nullable=False)
    status = Column(String(30), default="uploaded", nullable=False)
    created_by = Column(String(50), nullable=True, index=True)  # username of the uploader
    created_at = Column(DateTime(timezone=True), server_default=func.now())
