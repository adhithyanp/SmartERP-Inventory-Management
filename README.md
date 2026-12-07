# SmartERP -- Inventory Management, Analytics & Forecasting System

SmartERP is a web-based inventory and operations management application
built with a **React + Vite + Tailwind CSS frontend**, **FastAPI
backend**, and **PostgreSQL database**.

This README describes the foundation features and the Version 2
analytics and forecasting updates included in this project.

## 1. Features

### Core ERP and inventory features

-   JWT-based login with role-based access control.
-   Six user roles, with permissions enforced by the backend.
-   Customer, supplier, and product management.
-   Search, create, and soft-delete support for core records.
-   Warehouse management.
-   Append-only inventory movement ledger for receipts, deliveries, and
    adjustments.
-   On-hand stock calculated from inventory movements.
-   Prevention of deliveries that would result in negative stock.
-   Low-stock detection and suggested replenishment quantity.
-   Dashboard KPIs calculated from database records.

### Version 2: analytics, forecasting, and assistant

-   Dashboard charts for stock by product, inventory status, products
    below minimum stock, and inventory movement trends.
-   Dashboard filters.
-   Demand forecasting using baseline forecasting methods.
-   Forecast method comparison using error metrics such as MAE and WAPE.
-   Stockout-risk analysis and projected stock information.
-   Reorder quantity advice based on the available inventory and
    forecast information.
-   A **rule-based inventory assistant** that answers supported
    inventory questions using application data and rules.

> **Important:** The inventory assistant in this version is rule-based.
> It is not a generative-AI chatbot or an external large-language-model
> integration.

## 2. Technology stack

  Layer                Technology
  -------------------- ---------------------------
  Frontend             React, Vite, Tailwind CSS
  Backend              Python, FastAPI
  Database             PostgreSQL
  ORM and migrations   SQLAlchemy, Alembic
  Authentication       JWT
  Testing              pytest
  Database setup       Docker Compose

## 3. Requirements

Install the following before running the application:

-   Python 3.11 or later
-   Node.js 20 or 22 LTS
-   npm
-   Docker Desktop with Docker Compose, or PostgreSQL 16
-   Git (optional, but recommended)

Check the installations:

``` powershell
python --version
node --version
npm --version
docker --version
```

## 4. Project structure

The main project structure is:

``` text
smart-erp/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   ├── alembic/
│   ├── alembic.ini
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/
│   ├── src/
│   └── package.json
├── scripts/
│   ├── seed_demo_data.py
│   └── seed_synthetic_history.py
├── docker-compose.yml
└── README.md
```

Some folders or files may differ slightly depending on the exact project
version.

## 5. Database setup

Open PowerShell in the **project root** (the folder containing
`docker-compose.yml`) and run:

``` powershell
docker compose up -d
```

This starts the PostgreSQL service configured in `docker-compose.yml`.

Check that the container is running:

``` powershell
docker compose ps
```

If you are using an existing Docker container rather than the Compose
service, start that container through Docker Desktop or with its
existing container name.

## 6. Backend setup

Open a PowerShell terminal in the project root:

``` powershell
cd backend
```

Create and activate a virtual environment:

``` powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can allow scripts for the current
terminal session:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Install backend dependencies:

``` powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create your local environment file:

``` powershell
Copy-Item .env.example .env
```

Open `backend/.env` and configure the database connection string and a
strong, private `SECRET_KEY` appropriate for your local setup.

**Security:** Never upload or commit `backend/.env`. Do not use a
development secret key in a deployed application. Only the placeholder
`.env.example` should be included in a source-code ZIP.

### Database migrations

From the `backend` directory, with the virtual environment active, run:

``` powershell
alembic upgrade head
```

This applies the migrations already included in the project.

**Do not run `alembic revision --autogenerate` as a normal installation
step.** Create a new migration only when you intentionally change the
database schema and have reviewed the generated migration.

### Seed demo data

From the `backend` directory:

``` powershell
python ..\scripts\seed_demo_data.py
```

This creates the demo records used to explore the application. If the
demo data has already been created, do not run the seed script
repeatedly unless you have checked how it handles existing records.

### Start the backend

Still in the `backend` directory:

``` powershell
python -m uvicorn app.main:app --reload
```

The backend API is available at:

-   API documentation: http://localhost:8000/docs
-   Health check: http://localhost:8000/api/health

The health endpoint should report that the API is running and the
database is connected.

## 7. Generate synthetic inventory history for Version 2

Forecasting needs historical inventory movement data. The project
includes a script that generates approximately 20 weeks of labelled
synthetic history.

Run this only when using a **demo/test database** and after reviewing
the script's safety conditions:

``` powershell
python ..\scripts\seed_synthetic_history.py
```

The generated records use references beginning with `SYNTH-`. According
to the implementation notes, the script removes earlier demo `SEED`
receipts before generating synthetic history and refuses to run if it
finds other inventory movements.

**Important:** Do not run this script against a database containing real
or important inventory transactions. Back up the database first. The
forecast requires at least eight complete weeks of history; without
enough history, the application may show an insufficient-history
message.

## 8. Frontend setup

Open a **second PowerShell terminal** in the project root:

``` powershell
cd frontend
npm install
npm run dev
```

Open the frontend in your browser:

http://localhost:5173

Keep the backend terminal and frontend terminal running while using the
application. The frontend development server is configured to send API
requests to the backend on port 8000.

## 9. Demo login

The demo seed script creates demo accounts for the available roles. The
credentials documented for the demo environment are:

  Account         Email                     Password
  --------------- ------------------------- ---------------
  Administrator   `admin@smarterp.demo`     `Admin@12345`
  Manager         `manager@smarterp.demo`   `Admin@12345`
  Sales           `sales@smarterp.demo`     `Admin@12345`

Use demo credentials only in a local demonstration environment. Change
or disable them before any real deployment.

## 10. Version 2 application areas

### Dashboard

The dashboard provides inventory summaries and visualisations,
including:

-   Stock by product.
-   Inventory status distribution.
-   Products below their minimum stock level.
-   Inventory movement trends.
-   Available dashboard filters.

### Forecast and stockout risk

Authorised roles can view product risk information and open
product-level details. The details include demand history, forecast
results, projected stock, forecasting-method comparison, reorder
calculations, and assumptions.

Forecast quality depends on the quantity and quality of historical
movement data. Forecast outputs are estimates, not guaranteed future
demand.

### Inventory assistant

The assistant responds to supported inventory questions using the
application's rule-based logic. Example questions include:

-   "Which products need attention this week?"
-   "Why is the laptop marked high risk?"
-   "Summarise next month's expected demand."

The Forecast and Assistant pages and their APIs are restricted by role.
Users without permission should not be able to access these functions
through the frontend or API.

## 11. API endpoints

Open http://localhost:8000/docs to view the complete API documentation.

The Version 2 endpoints documented for this project include:

``` text
GET  /api/analytics/stock-summary
GET  /api/analytics/movement-trends
GET  /api/forecast/risk
GET  /api/forecast/products/{id}
POST /api/ai/ask
```

## 12. Running tests

From the `backend` directory, with the virtual environment active:

``` powershell
python -m pytest
```

The test suite covers the implemented authentication, inventory,
forecasting, risk, permissions, and assistant functionality. Tests may
use an isolated test database; review the test configuration before
running them against any non-test environment.

## 13. Known limitations and assumptions

-   The user model uses one role field rather than a separate
    many-to-many user-role structure.
-   Inventory is tracked by warehouse; sub-location/bin tracking is not
    included.
-   Inventory reservations are not implemented.
-   Quotations and sales orders are not implemented.
-   RFQ and purchase-order workflows are not implemented.
-   Invoices and payment workflows are not implemented.
-   Supplier ranking/intelligence and anomaly detection are not
    implemented.
-   Draft RFQ generation is not implemented.
-   Warranty management is not implemented.
-   Forecasts depend on available historical delivery/movement data and
    should be interpreted as decision-support estimates.
-   The assistant is rule-based and is not a generative-AI integration.

The forecasting implementation also has assumptions documented in the
project plan, including how incoming receipts and supplier lead time are
treated. Review the forecast service and UI assumptions before using the
output for operational decisions.

## 14. Source-code ZIP and security checklist

Before sharing the project with an AI tool, submitting it, or publishing
it to a repository, include source code and configuration examples but
exclude local environment and generated files.

Do **not** include:

-   `backend/.env`
-   `backend/venv/` or `backend/.venv/`
-   `frontend/node_modules/`
-   `__pycache__/`
-   `*.pyc`
-   `.pytest_cache/`
-   `frontend/dist/`
-   Local database files, backups, credentials, or private keys

Include:

-   Backend source code and tests.
-   Frontend source code and `package.json`.
-   `requirements.txt`.
-   Alembic migration files and configuration.
-   `docker-compose.yml`.
-   `scripts/` used by the project.
-   `.env.example` with placeholders only.
-   This README.

Before sharing, inspect the ZIP contents and verify that no secret
values or personal data are included.

## 15. Future development

Potential future enhancements include:

1.  Sales quotations and sales-order management.
2.  RFQ and purchase-order workflows.
3.  Goods receipt linked to purchase orders.
4.  Invoicing and payment tracking.
5.  Supplier intelligence and supplier-linked lead times.
6.  More advanced demand forecasting and model evaluation.
7.  Anomaly detection.
8.  Generative-AI integration, if required and implemented.
9.  Warranty management and additional ERP modules.

These are proposed future enhancements; they should not be considered
implemented features unless the corresponding code and tests have been
added.

------------------------------------------------------------------------

**Project:** SmartERP\
**Architecture:** React frontend, FastAPI backend, PostgreSQL database\
**Release scope documented here:** Core inventory foundation and Version
2 analytics, forecasting, stockout risk, and rule-based assistant
