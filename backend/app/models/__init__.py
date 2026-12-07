# Import all ORM models here so Alembic and Base.metadata can discover them.
from app.models.customer import Customer  # noqa: F401
from app.models.inventory import StockMovement  # noqa: F401
from app.models.notification import Notification  # noqa: F401
from app.models.order import Order, OrderItem  # noqa: F401
from app.models.product import Product  # noqa: F401
from app.models.purchase_order import PurchaseOrder, PurchaseOrderItem  # noqa: F401
from app.models.supplier import Supplier  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.warehouse import Warehouse  # noqa: F401
