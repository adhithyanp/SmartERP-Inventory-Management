from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WarehouseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    location: str | None = Field(default=None, max_length=255)


class WarehouseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str | None = None
    is_active: bool


class MovementCreate(BaseModel):
    product_id: int
    warehouse_id: int
    movement_type: Literal["receipt", "delivery", "adjustment"]
    # receipt/delivery: positive number. adjustment: signed, non-zero.
    quantity: int
    reference: str | None = Field(default=None, max_length=100)
    note: str | None = None


class MovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    warehouse_id: int
    movement_type: str
    quantity: int
    reference: str | None = None
    note: str | None = None
    created_by: int | None = None
    created_at: datetime | None = None


class LowStockItem(BaseModel):
    product_id: int
    sku: str
    name: str
    on_hand: int
    min_stock: int
    target_stock: int
    suggested_quantity: int
