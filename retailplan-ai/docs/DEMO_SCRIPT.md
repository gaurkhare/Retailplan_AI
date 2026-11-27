# RetailPlan AI — 10–15 Minute Customer Demonstration Script

**Audience**: D2C Founders, CEOs, CFOs, Category Managers, Supply Chain Heads  
**Storyline**: Preparing an Indian D2C Beauty brand (*Aaravya Botanics*, 100 SKUs, ₹18+ Cr annual run-rate) for the **Diwali Mega Festive Sale** while managing tight working capital.

1. **Minute 0–2 | Launch & Executive Overview**:
   - Click **🚀 Launch Demo with Sample Data** (opens the 11-step Guided Demo bar).
   - Point out the 24-month historical revenue, 90-day forecast, gross margin, and the red flags: *Stockout Risk SKUs* alongside *Aged Inventory (>120d)*.
2. **Minute 2–4 | Scientific Demand Forecasting**:
   - Navigate to **Demand Forecasting**. Show out-of-sample WAPE (~15–18%), automatic model selection (Holt-Winters, ML GBM, Croston for intermittent SKUs, and Comparable Analogue for New Launches).
   - Adjust a SKU multiplier inline and click **Freeze** to demonstrate planner control.
3. **Minute 4–6 | Diwali Festive Event Planning**:
   - Open **Event Planning** and select the **🪔 Diwali Sale** preset (Nov 12–22, 2.5x uplift, 25% discount).
   - Show incremental revenue, margin guardrail, and the exact SKUs that will stock out without top-up procurement.
4. **Minute 6–8 | Inventory & MILP Purchase Optimization**:
   - Open **Inventory Planning** to show ABC-XYZ safety stocks and exact stockout dates.
   - Open **Purchase Optimization** and run the HiGHS MILP solver in **Balanced** mode. Show vendor-wise POs respecting MOQ, lot sizes, and lead times.
5. **Minute 8–11 | Working Capital Constraint & Scenario Comparison (The "CFO Moment")**:
   - Open **Scenario Studio**, click **WC Cap (₹25L)**, and click **Simulate & Save Scenario**.
   - Compare **Base Case** vs **Working Capital Cap (₹25L)** side-by-side: show exact ₹ and % trade-offs in PO spend, service level, and closing inventory.
6. **Minute 11–13 | Indian Banking Drawing Power**:
   - Open **Financial Planning** and highlight how aged inventory (>120d) is excluded from eligible stock, directly reducing OD/CC borrowing headroom—and how **Recommendations** advises liquidating aged stock to unlock bank credit.
7. **Minute 13–15 | Export & Close**:
   - Open **Reports & Recommendations** and download the **10-Sheet Excel Plan** and **Management Summary PDF** to show board-ready deliverables.
