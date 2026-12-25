from pydantic import BaseModel, Field, ConfigDict
from datetime import date
from decimal import Decimal
class InvoiceCreate(BaseModel):
    invoice_number: str = Field(min_length=1, max_length=50)
    vendor_name: str = Field(min_length=1, max_length=100)
    gstin: str | None = Field(default=None, max_length=15)
    invoice_date: date
    total_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    tax_amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
class InvoiceResponse(InvoiceCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
