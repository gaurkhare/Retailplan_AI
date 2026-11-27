# RetailPlan AI — Forecasting & Optimization Methodology

## 1. Demand & Sales Forecasting (`app/forecasting.py`)
1. **Stockout Censoring Adjustment**: Days where `In-stock or availability indicator == 0` are imputed using the SKU-channel rolling mean of in-stock days so historical stockouts do not artificially depress future demand.
2. **De-Promotionalization**: Historical promotional days are separated from baseline demand to prevent double-counting when planning future events.
3. **Model Suite**:
   - **Seasonal Naive (7-day)**: Benchmark baseline.
   - **Moving Average + Day-of-Week (DOW)**: 28-day rolling mean scaled by empirical DOW seasonality.
   - **Simple Exponential Smoothing & Holt-Winters**: Additive trend and 7-day seasonality via `statsmodels`.
   - **SARIMA `(1,0,1)(1,0,0,7)`**: Seasonal autoregressive integrated moving average for high-volume series.
   - **Croston SBA (Syntetos-Boylan Approximation)**: Automatically selected when zero-sales days exceed 45% (intermittent demand).
   - **ML Gradient Boosting (`GradientBoostingRegressor`)**: Uses lag-7, lag-14, rolling-14, DOW, month, and trend index.
4. **Rolling-Origin Validation**: Evaluates out-of-sample accuracy on a 28-day holdout using **WAPE**, **MAE**, **RMSE**, **Forecast Bias (%)**, and **Skill vs Seasonal Naive (%)**.
5. **New SKU Forecasting**: SKUs with `<30` days of history use their mapped `Comparable SKU` (or category average) with a 30-day launch ramp-up curve, clearly tagged as **Assumption-Driven**.
6. **Gross vs Net vs Inventory Consumption**: Distinguishes Gross Order Demand, Net Retained Sales, and Inventory Consumption (`Net + Non-Saleable Returns`).

## 2. Inventory Planning (`app/inventory_planner.py`)
- **ABC-XYZ Classification**: ABC by forecasted revenue (70%/20%/10%), XYZ by demand Coefficient of Variation (`CV < 0.35`, `0.35–0.70`, `> 0.70`).
- **Cycle Service Level (CSL) vs Unit Fill Rate**:
  - *CSL*: `Safety Stock = z(CSL) * sigma_LT`, where `sigma_LT = sqrt(LT * sigma_d^2 + d_bar^2 * sigma_LT^2)` incorporates both demand and vendor lead-time variability from PO history.
  - *Unit Fill Rate*: Solves the standard normal loss function `L(z) = (1 - FillRate) * Q / sigma_LT` via binary search.
- **Strict Numerical Reconciliation**: `Opening + Inbound + Saleable Returns - Served Consumption == Projected Closing Inventory`.

## 3. MILP Procurement Optimization (`app/optimizer.py`)
Formulated as a Mixed-Integer Linear Program solved via **SciPy HiGHS**:
- **Decision Variables**: Order quantity `q[i,v]`, binary PO indicator `y[i,v]`, integer lot-size multiplier `k[i,v]`, unmet demand `u[i]`, excess closing `e[i]`.
- **Constraints**: Inventory flow balance, MOQ (`q >= MOQ * y`), lot-size multiples (`q = lot * k`), vendor capacity scaled by horizon, maximum procurement budget, working capital cap, minimum service level, and user-locked PO decisions.
- **Infeasibility Diagnostics**: When hard constraints conflict, the solver reports the exact conflicting constraints and suggests concrete relaxations.

## 4. Indian Banking Drawing Power Simulator (`app/financial_planner.py`)
- `Eligible Inventory = Opening Inventory Value - Aged Inventory (>120d)`
- `Gross DP = Eligible Inventory * (1 - Inv Margin %) + Eligible Receivables * (1 - Rec Margin %) - Creditor Deduction`
- `Effective DP = min(Sanctioned OD/CC Limit, max(0, Gross DP))`
- `Borrowing Headroom = Effective DP - Current Utilization`
- Clearly labeled as an **illustrative planning estimate**, not an official bank-certified statement.
