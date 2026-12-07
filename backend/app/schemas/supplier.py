from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.customer import PartyBase


class SupplierCreate(PartyBase):
    lead_time_days: int = Field(default=7, ge=0, le=365)


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    notes: str | None = None
    lead_time_days: int | None = Field(default=None, ge=0, le=365)


class SupplierOut(PartyBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_time_days: int
    is_active: bool
    created_at: datetime | None = None
