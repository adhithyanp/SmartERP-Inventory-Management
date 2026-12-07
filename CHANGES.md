# What was added (version 2: charts, forecasting, risk, assistant)

No database migration is needed: no tables or columns changed. No new Python or npm packages are needed.

## New files

| File | What it does |
|------|--------------|
| `backend/app/services/forecast_core.py` | Pure forecasting maths: weekly demand series, 3 baseline methods (naive, moving average, seasonal naive), backtest (MAE/WAPE), stock projection, days until minimum/zero, reorder advice, risk level |
| `backend/app/services/forecast_service.py` | Loads data from the database and builds the forecast / risk results |
| `backend/app/services/analytics_service.py` | Data for the dashboard charts (stock summary, movement trends) |
| `backend/app/services/assistant_service.py` | Rule-based assistant; answers only by calling the services above |
| `backend/app/services/synthetic_data.py` | Generates labelled synthetic history (references start with `SYNTH-`) |
| `backend/app/api/v1/forecast.py` | `GET /api/forecast/risk`, `GET /api/forecast/products/{id}` |
| `backend/app/api/v1/ai.py` | `POST /api/ai/ask`, `GET /api/ai/examples` |
| `backend/app/schemas/ai.py` | Request/response models for the assistant |
| `backend/app/tests/test_forecast_core.py` | 18 unit tests of the maths |
| `backend/app/tests/test_synthetic_data.py` | 4 tests of the demo-data generator |
| `backend/app/tests/test_forecast_api.py` | API tests: chart data, forecast, risk, permissions, assistant |
| `scripts/seed_synthetic_history.py` | Writes ~20 weeks of labelled synthetic receipts/deliveries to the database |
| `frontend/src/components/charts.jsx` | Bar, line (with forecast band) and donut charts in plain SVG |
| `frontend/src/components/chartMath.js` | Axis/tick/path helpers for the charts |
| `frontend/src/pages/Forecast.jsx` | Risk table + per-product forecast, projected stock, method comparison, reorder advice |
| `frontend/src/pages/Assistant.jsx` | Question box with example questions |

## Changed files

| File | What changed |
|------|--------------|
| `backend/app/api/router.py` | Registers the `forecast` and `ai` routers |
| `backend/app/api/v1/analytics.py` | Added `GET /api/analytics/stock-summary` and `GET /api/analytics/movement-trends` (added at the end of the file) |
| `backend/app/core/permissions.py` | Added `FORECAST_READ` and `AI_ASK` (admin, manager, purchase, warehouse) |
| `backend/app/services/stock_service.py` | Added `stock_status()` (healthy / low / out_of_stock) just above `low_stock()` |
| `frontend/src/App.jsx` | Routes `/forecast` and `/assistant` with a role check |
| `frontend/src/layouts/Layout.jsx` | Sidebar links for Forecast & risk and AI assistant (shown only to allowed roles) |
| `frontend/src/pages/Dashboard.jsx` | Four charts + filters (category, range, day/week) above the existing low-stock table |
| `README.md` | Instructions for the new features |

## Rules used (also shown in the app)

- Demand = outbound `delivery` movements per Monday-Sunday week; the unfinished current week is ignored.
- A forecast needs at least 8 complete weeks of history; otherwise "no forecast" is shown.
- Methods are backtested on the most recent held-out weeks; the lowest-MAE method is used.
- Reorder point = demand during supplier lead time + minimum stock. Order-up-to = target + lead-time demand.
- Lead time = longest lead time among active suppliers (there is no product-supplier link yet).
- Incoming purchase receipts are assumed to be 0 (no purchase module yet).
- Risk: critical (out of stock), high (below minimum, or runs out within lead time), medium (falls below minimum within lead time + 14 days), low, unknown (no history).
- The assistant never writes SQL, never creates orders and never changes data.
