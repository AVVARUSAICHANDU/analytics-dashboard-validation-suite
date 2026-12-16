# Analytics Dashboard & Automated Validation Suite

Reporting and analytics web application querying **100K+ PostgreSQL records** via validated backend SQL queries, backed by a **35-case automated PyTest regression suite** and an optimized **React + TypeScript** dashboard (`useMemo` + `AbortController` async hook auditing).

## Architecture
- **Backend (`backend/`)**: Python 3.11+, FastAPI, Pydantic v2, PostgreSQL (`psycopg2`) with automatic SQLite fallback for zero-setup local demos.
- **SQL Validation Layer (`backend/app/sql_validator.py`)**: Whitelists allowed columns, aggregation functions, and filter parameters before query execution—blocking invalid column references, bad aggregations (e.g., `SUM` on text columns), and SQL injection patterns.
- **Automated Regression Suite (`backend/tests/test_validation_and_analytics.py`)**: 35 PyTest cases covering query accuracy, JSON schema validity, invalid column/aggregation rejection, and edge cases.
- **Frontend (`frontend/`)**: React 18 + TypeScript + Vite dashboard using `useMemo`, `useCallback`, `React.memo`, and an audited `useAnalyticsData` hook (`AbortController` to cancel stale in-flight requests on rapid filter changes).

## Quick Start (Local Demo — No Postgres Required)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Seed 100,000 realistic analytics records into local SQLite (or Postgres if DATABASE_URL is set)
python -m app.seed --rows 100000

# 2. Run the 35-case PyTest regression suite
pytest -v

# 3. Start the FastAPI server
uvicorn app.main:app --reload --port 8000
```

In a second terminal, start the React + TypeScript dashboard:
```bash
cd frontend
npm install
npm run dev
```

## Full PostgreSQL + Docker Compose Setup
```bash
docker compose up --build
# Then seed 100,000+ rows into PostgreSQL:
docker compose exec backend python -m app.seed --rows 105000
```

## Key Endpoints
- `GET /api/health` — Service & DB health check with record count
- `GET /api/analytics/summary` — Validated KPI aggregates (revenue, units, cost, margin)
- `GET /api/analytics/timeseries` — Monthly revenue & unit trends
- `GET /api/analytics/breakdown` — Grouped breakdown by validated dimension (`region`, `category`, `channel`, `status`) and aggregation (`SUM`, `AVG`, `COUNT`, `MIN`, `MAX`)
- `GET /api/analytics/records` — Paginated filtered records
- `POST /api/analytics/validate-query` — Dry-run SQL query parameter validator
