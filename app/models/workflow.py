from sqlalchemy import Column, Integer, String, Numeric, DateTime
from sqlalchemy.sql import func
from app.database.connection import Base


class User(Base):
    __tablename__ = "users"
    username = Column(String(50), primary_key=True)
    name = Column(String(100), nullable=False)
    password_hash = Column(String(200), nullable=False)
    role = Column(String(30), default="reviewer", nullable=False)


class AuthToken(Base):
    __tablename__ = "auth_tokens"
    token_hash = Column(String(64), primary_key=True)  # hex sha256 of the token
    username = Column(String(50), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)


class Vendor(Base):
    __tablename__ = "vendors"
    gstin = Column(String(15), primary_key=True)
    name = Column(String(100), nullable=False)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    po_number = Column(String(50), primary_key=True)
    vendor_gstin = Column(String(15), nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)


class InvoicePO(Base):
    __tablename__ = "invoice_po"
    invoice_id = Column(Integer, primary_key=True)
    po_number = Column(String(50), nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, index=True, nullable=False)
    action = Column(String(30), nullable=False)
    actor = Column(String(100), nullable=False)
    note = Column(String(500), default="")
    created_at = Column(DateTime, server_default=func.now())
