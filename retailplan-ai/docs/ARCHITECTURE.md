# RetailPlan AI — Technical Architecture

## 1. System Overview
RetailPlan AI is a full-stack, session-isolated planning platform designed for Indian D2C and omnichannel brands. It replaces manual Excel forecasting and ad-hoc PO placement with an integrated Python scientific engine and a modern React SaaS interface.

## 2. Technology Stack
- **Backend API**: Python 3.9+, FastAPI, Uvicorn, Pydantic v2
- **Data Processing**: Pandas, NumPy, OpenPyXL (Excel ingestion & multi-sheet export)
- **Forecasting Engine**: `statsmodels` (Simple Exponential Smoothing, Holt-Winters, SARIMA), `scikit-learn` (Gradient Boosting), custom Croston SBA (intermittent demand), rolling-origin cross-validation
- **Optimization Solver**: `scipy.optimize.milp` backed by the open-source **HiGHS** Mixed-Integer Linear Programming solver
- **Reporting**: ReportLab (PDF management summary), OpenPyXL (10-sheet formatted Excel export)
- **Frontend SPA**: React 18 + HTM + Tailwind CSS + Chart.js (served directly by FastAPI from `app/static/` with zero Node.js build dependency for maximum deployment portability)

## 3. Session Isolation & Security
- Every browser client generates a UUID stored in `localStorage` and sent via `X-Session-ID` header (plus `rp_session_id` HTTP-only cookie).
- `SessionStore` (`app/session_store.py`) isolates uploaded datasets, overrides, and scenario snapshots per `session_id` with a 4-hour inactivity TTL.
- Users can permanently purge their session data at any time via **Clear Session** (`DELETE /api/session`).
- Zero uploaded data is transmitted to external LLM APIs.
