from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CaseCreate(BaseModel):
    supplier_id: int | None = Field(default=None, gt=0)
    purchase_order_id: int | None = Field(default=None, gt=0)
    goods_receipt_id: int | None = Field(default=None, gt=0)
    supplier_invoice_id: int | None = Field(default=None, gt=0)
    supplier_name: str = Field(min_length=1, max_length=200)
    po_number: str = Field(min_length=1, max_length=100)
    po_quantity: int = Field(ge=1)
    grn_quantity: int = Field(ge=0)
    invoice_quantity: int = Field(ge=0)
    unit_price: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    currency: str = Field(default="USD", min_length=3, max_length=8)

    @field_validator("supplier_name", "po_number")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper()


class SupplierResponse(BaseModel):
    message: str = Field(min_length=1, max_length=5000)

    @field_validator("message")
    @classmethod
    def trim_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank")
        return value


class ApprovalDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str | None = Field(default=None, max_length=2000)


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int | None
    purchase_order_id: int | None
    goods_receipt_id: int | None
    supplier_invoice_id: int | None
    supplier_name: str
    po_number: str
    po_quantity: int
    grn_quantity: int
    invoice_quantity: int
    unit_price: Decimal
    currency: str
    status: str
    discrepancy_summary: str | None
    resolution_summary: str | None
    created_at: datetime
    updated_at: datetime
