from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.permissions import PRODUCT_WRITE
from app.db.session import get_db
from app.models.product import Product
from app.models.user import User
from app.schemas.product import ProductCreate, ProductOut, ProductUpdate
from app.services.stock_service import get_on_hand, on_hand_map

router = APIRouter(prefix="/products", tags=["products"])


def _out(product: Product, on_hand: int) -> ProductOut:
    out = ProductOut.model_validate(product)
    out.on_hand = on_hand
    return out


def _get_or_404(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "Product not found")
    return product


@router.get("", response_model=list[ProductOut])
def list_products(
    q: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Product).where(Product.is_active.is_(True))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(Product.name.ilike(like), Product.sku.ilike(like), Product.category.ilike(like))
        )
    products = db.scalars(stmt.order_by(Product.name).offset(skip).limit(limit)).all()
    balances = on_hand_map(db)
    return [_out(p, balances.get(p.id, 0)) for p in products]


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    data: ProductCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*PRODUCT_WRITE)),
):
    if db.scalar(select(Product).where(Product.sku == data.sku)):
        raise HTTPException(409, "A product with this SKU already exists")
    product = Product(**data.model_dump(), created_by=user.id)
    db.add(product)
    db.commit()
    db.refresh(product)
    return _out(product, 0)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    product = _get_or_404(db, product_id)
    return _out(product, get_on_hand(db, product.id))


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    data: ProductUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*PRODUCT_WRITE)),
):
    product = _get_or_404(db, product_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return _out(product, get_on_hand(db, product.id))


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_product(
    product_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*PRODUCT_WRITE)),
):
    _get_or_404(db, product_id).is_active = False
    db.commit()
