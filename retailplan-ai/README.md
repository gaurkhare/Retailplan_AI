# RetailPlan AI

**Interactive Demand Forecasting, Dynamic Inventory Planning, MILP Procurement Optimization & Working Capital Intelligence for D2C Brands**

RetailPlan AI is a full-stack planning platform built to help Indian D2C and omnichannel brands move from reactive spreadsheets to scientific demand, inventory, procurement, and working-capital decision-making.

---

## Key Capabilities

- **Guided Excel Integration & Data Validation**: Upload a single 6-sheet Excel workbook or individual worksheets (*Historical Sales, Inventory, Purchase Order History, SKU Master, Vendor Master, Promotional Calendar*) with auto-column mapping, data quality scoring, stockout-vs-zero-sales detection, and unit reconciliation. Includes downloadable blank templates and a 100-SKU sample workbook.
- **Scientific Demand Forecasting Engine**: Evaluates 7 forecasting approaches—Seasonal Naive, Moving Average + Day-of-Week, Simple Exponential Smoothing, Holt-Winters, SARIMA, Croston SBA (intermittent demand), and Gradient Boosted ML—with rolling-origin cross-validation (WAPE, MAE, RMSE, Forecast Bias, Skill vs Naive), stockout censoring adjustment, and comparable-SKU ramp-up curves for new launches.
- **Seasonal & Promotional Event Planner**: Model Diwali, Amazon Great Indian Festival, Flipkart Big Billion Days, Nykaa Pink Friday, EOSS, and custom campaigns with pre/post halo effects, price elasticity (with double-counting protection), discount budget tracking, and margin/stockout guardrails.
- **Dynamic Inventory Planning**: ABC-XYZ segmentation, Cycle Service Level vs. Unit Fill Rate safety stocks, vendor lead-time variability from PO history, inventory aging, expiry risk, and exact projected stockout dates.
- **MILP Procurement Optimization (SciPy HiGHS)**: Multi-vendor Mixed-Integer Linear Programming solver respecting MOQ, lot-size multiples, vendor capacity, lead times, procurement budgets, and service-level targets—with plain-English infeasibility diagnostics and PO locking.
- **CFO Working Capital & Indian Banking Drawing Power Simulator**: Revenue excl. GST, gross & contribution margins, DIO, weekly vendor payment schedules, and an editable illustrative Drawing Power (DP) & OD/CC borrowing headroom calculator.
- **Interactive Scenario Studio & Guided Demo**: Side-by-side scenario comparison (*Base, Optimistic, Pessimistic, Supply Disruption, Working Capital Cap*), 11-step Guided Customer Walkthrough, deterministic explainable recommendations, and 10-sheet Excel / PDF management exports.

---

## Tech Stack

- **Backend**: Python 3.9+, FastAPI, Uvicorn, Pydantic v2
- **Scientific & Optimization**: Pandas, NumPy, SciPy (`milp` / HiGHS), Statsmodels, Scikit-Learn
- **Reporting**: OpenPyXL (Excel), ReportLab (PDF)
- **Frontend**: React 18 + HTM + Tailwind CSS + Chart.js (served directly by FastAPI with zero Node.js build step)

---

## Quickstart (Local)

```bash
git clone https://github.com/<your-username>/retailplan-ai.git
cd retailplan-ai
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app/data_generator.py
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000** in your browser and click **Launch Demo with Sample Data** to explore the preloaded 100-SKU *Aaravya Botanics* dataset.

---

## Running Tests

```bash
pytest -v tests/test_platform.py
```

---

## Cloud Deployment

- **Render (One-Click Blueprint)**: Connect this repository on [Render](https://render.com); [`render.yaml`](./render.yaml) is pre-configured.
- **Docker (Railway / Fly.io / Cloud Run)**:
  ```bash
  docker build -t retailplan-ai .
  docker run -p 8000:8000 retailplan-ai
  ```

---

## Documentation

- [Technical Architecture](./docs/ARCHITECTURE.md)
- [Forecasting & Optimization Methodology](./docs/METHODOLOGY.md)
- [User Guide](./docs/USER_GUIDE.md)
- [10–15 Minute Customer Demo Script](./docs/DEMO_SCRIPT.md)
- [Testing, Hosting Costs, Limitations & Roadmap](./docs/ROADMAP_AND_COSTS.md)
