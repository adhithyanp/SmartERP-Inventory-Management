from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0, description="Quantity must be greater than zero")


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_sku: str | None = None
    product_name: str | None = None
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class OrderCreate(BaseModel):
    customer_id: int
    items: list[OrderItemCreate] = Field(..., min_length=1)
    payment_method: str = Field(default="UPI / Net Banking")
    delivery_charge: Decimal = Field(default=Decimal("150.00"), ge=0)
    tax_rate: Decimal = Field(default=Decimal("18.00"), ge=0)  # GST 18%
    shipping_address: str | None = None
    notes: str | None = None


class OrderConfirmPayment(BaseModel):
    payment_status: str = Field(default="PAID")
    notes: str | None = None


class OrderShipRequest(BaseModel):
    warehouse_id: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    customer_id: int
    customer_name: str | None = None
    customer_email: str | None = None
    customer_phone: str | None = None

    status: str
    payment_status: str
    payment_method: str

    subtotal: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    cgst_amount: Decimal = Decimal("0.00")
    sgst_amount: Decimal = Decimal("0.00")
    delivery_charge: Decimal
    grand_total: Decimal

    shipping_address: str | None = None
    notes: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    items: list[OrderItemOut] = []
