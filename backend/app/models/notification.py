from datetime import datetime
from sqlalchemy import Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Notification(Base):
    """System notification queue.

    Categories:
      - CUSTOMER_ORDER: New order placed by customer, supplier notified to check payment
      - PAYMENT_CONFIRMED: Supplier verified payment, warehouse notified to fulfill
      - STOCK_SHIPPED: Inventory shipped to customer
      - PROCUREMENT_ORDER: New order placed to Big Company
      - PROCUREMENT_RECEIVED: Stock received from Big Company
      - STOCK_ALERT: Low stock or critical threshold alert
    """

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(50), default="CUSTOMER_ORDER")
    link: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    target_role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
