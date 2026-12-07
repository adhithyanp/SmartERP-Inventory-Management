from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class POItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0, description="Quantity to order from big company")
    unit_cost: Decimal | None = None  # if not provided, taken from Product.cost_price


class POItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_sku: str | None = None
    product_name: str | None = None
    quantity: int
    unit_cost: Decimal
    subtotal: Decimal


class POCreate(BaseModel):
    supplier_id: int
    warehouse_id: int
    items: list[POItemCreate] = Field(..., min_length=1)
    expected_delivery_date: date | None = None
    notes: str | None = None


class POReceiveRequest(BaseModel):
    warehouse_id: int | None = None


class POOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    po_number: str
    supplier_id: int
    supplier_name: str | None = None
    warehouse_id: int
    warehouse_name: str | None = None

    status: str
    total_amount: Decimal
    expected_delivery_date: date | None = None
    received_at: datetime | None = None
    notes: str | None = None
    created_at: datetime | None = None

    items: list[POItemOut] = []
