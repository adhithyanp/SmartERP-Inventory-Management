"""Role definitions and which roles may WRITE each resource.

Reading is allowed for any authenticated user in this first release.
Permissions are enforced on the backend (see api/deps.py: require_roles).
"""

ADMIN = "admin"
SALES = "sales"
PURCHASE = "purchase"
WAREHOUSE = "warehouse"
ACCOUNTANT = "accountant"
MANAGER = "manager"

ALL_ROLES = [ADMIN, SALES, PURCHASE, WAREHOUSE, ACCOUNTANT, MANAGER]

CUSTOMER_WRITE = (ADMIN, SALES, MANAGER)
SUPPLIER_WRITE = (ADMIN, PURCHASE, MANAGER)
PRODUCT_WRITE = (ADMIN, PURCHASE, WAREHOUSE, MANAGER)
INVENTORY_WRITE = (ADMIN, WAREHOUSE, MANAGER)
USER_ADMIN = (ADMIN,)

# Forecasts, stockout risk, reorder advice and the AI assistant are purchasing/stock
# decision support. Sales and accountants do not get them in this release.
FORECAST_READ = (ADMIN, MANAGER, PURCHASE, WAREHOUSE)
AI_ASK = (ADMIN, MANAGER, PURCHASE, WAREHOUSE)
