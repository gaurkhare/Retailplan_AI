# RetailPlan AI — Testing Results, Hosting Costs, Limitations & Commercial Roadmap

## 1. Automated Testing & Validation Results
Executed via `pytest -v tests/test_platform.py` (6/6 test suites passing):
- `test_health_and_downloads`: Verified API health, Blank Excel Template download, and 100-SKU Sample Workbook download.
- `test_demo_launch_and_end_to_end_pipeline`: Verified 100-SKU demo launch, overview KPIs, forecast override & freeze, event planning, scenario save/compare, 10-sheet Excel export, and PDF export (`%PDF` verified).
- `test_session_isolation_and_deletion`: Verified Session A data is invisible to Session B and `DELETE /api/session` purges all data.
- `test_inventory_numerical_reconciliation`: Verified `Opening + Inbound + Saleable Returns - Served Consumption == Projected Closing` within `<= 1.0` unit across all 100 SKUs.
- `test_infeasible_budget_diagnostics`: Verified MILP returns `status: infeasible` with plain-English diagnostics and suggested relaxations when budget is ₹100.
- `test_edge_cases_zero_sales_and_negative_inventory`: Verified negative inventory flooring and zero-sales handling without crashes.

## 2. Estimated Hosting & Operating Costs (Monthly)
- **Prototype / Demo Tier (Render Free / Railway Hobby / Fly.io)**: **$0 – $5 / month** (INR 0 – ₹450/mo) for 512MB–1GB RAM container, sufficient for consulting demos.
- **SME Production Tier (Render Standard / AWS ECS Fargate 2 vCPU, 4GB RAM + Managed PostgreSQL)**: **$35 – $65 / month** (₹3,000 – ₹5,500/mo), supporting 20–50 concurrent planners with persistent scenarios.

## 3. Known Limitations (Prototype Scope)
1. **In-Memory Session Storage**: Sessions expire after 4 hours or server restart (use PostgreSQL/Redis for multi-month persistence).
2. **Single-Location Aggregation in MILP**: Inventory across multiple FCs is aggregated to SKU level during MILP optimization rather than multi-echelon FC-to-FC transfer optimization.
3. **Illustrative Drawing Power**: Banking DP calculations use standard SME norms and are not lender-specific certified statements.
4. **Statistical Horizon**: Prophet is omitted in favor of Holt-Winters, SARIMA, Croston SBA, and Gradient Boosting for faster zero-C++-dependency cloud builds.

## 4. Roadmap to Commercial SaaS Product
- **Phase 1 (Weeks 1–4)**: PostgreSQL + Redis persistence, user authentication (Clerk/Auth0), and scheduled nightly data syncs.
- **Phase 2 (Weeks 5–8)**: Direct connectors for Shopify, Unicommerce, Vinculum, Amazon Seller Central, and Tally/Zoho Books.
- **Phase 3 (Weeks 9–12)**: Multi-echelon FC allocation (Blinkit/Zepto dark-store replenishment), automated WhatsApp/Slack PO approval workflows, and optional LLM conversational copilot over calculated outputs.
