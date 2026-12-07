from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1 import (
    ai,
    analytics,
    auth,
    customers,
    forecast,
    inventory,
    notifications,
    orders,
    procurement,
    products,
    suppliers,
    users,
)
from app.db.session import get_db

api_router = APIRouter()


@api_router.get("/health", tags=["health"])
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(customers.router)
api_router.include_router(suppliers.router)
api_router.include_router(products.router)
api_router.include_router(inventory.router)
api_router.include_router(orders.router)
api_router.include_router(procurement.router)
api_router.include_router(notifications.router)
api_router.include_router(analytics.router)
api_router.include_router(forecast.router)
api_router.include_router(ai.router)
