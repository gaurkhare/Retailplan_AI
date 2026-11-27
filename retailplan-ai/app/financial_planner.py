"""
CFO Working Capital, Cash Flow & Indian Banking Drawing Power Simulator.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List
import pandas as pd

from app.models import DrawingPowerConfig, InventoryPolicyConfig


def _parse_net_days(terms: str) -> int:
    t = str(terms).lower()
    if "15" in t:
        return 15
    if "45" in t:
        return 45
    if "60" in t:
        return 60
    if "advance" in t:
        return 0
    return 30


def compute_financial_plan(
    forecast_result: Dict[str, Any],
    inventory_result: Dict[str, Any],
    optimization_result: Dict[str, Any],
    inv_policy: InventoryPolicyConfig,
    dp_config: DrawingPowerConfig,
) -> Dict[str, Any]:
    fc_sum = forecast_result["summary"]
    inv_sum = inventory_result["summary"]
    opt_sum = optimization_result.get("summary", {})
    horizon = forecast_result["horizon_days"]

    rev_excl_gst = float(fc_sum["total_revenue_excl_gst"])
    gross_profit = float(fc_sum["total_gross_profit"])
    gross_margin_pct = (gross_profit / rev_excl_gst * 100.0) if rev_excl_gst > 0 else 0.0

    # Contribution margin (deducting ~14% variable marketplace/fulfillment/payment gateway fees)
    variable_channel_cost = rev_excl_gst * 0.14
    contribution_margin = gross_profit - variable_channel_cost
    contribution_margin_pct = (contribution_margin / rev_excl_gst * 100.0) if rev_excl_gst > 0 else 0.0

    opening_inv_val = float(inv_sum["opening_inventory_value"])
    proc_spend = float(opt_sum.get("total_po_value", 0.0))
    # Post-optimization closing inventory value
    cogs_horizon = rev_excl_gst - gross_profit
    closing_inv_val = max(0.0, opening_inv_val + proc_spend - cogs_horizon)
    avg_inv_val = 0.5 * (opening_inv_val + closing_inv_val)
    holding_cost = avg_inv_val * inv_policy.holding_cost_annual_pct * (horizon / 365.0)

    annualized_cogs = cogs_horizon * (365.0 / max(1, horizon))
    inv_turnover = annualized_cogs / max(1.0, avg_inv_val)
    dio = 365.0 / max(0.1, inv_turnover)

    # Lost sales from remaining unmet demand
    unmet_units = float(opt_sum.get("unmet_demand_units", inv_sum.get("total_unmet_demand_units", 0.0)))
    avg_sell = rev_excl_gst / max(1.0, float(fc_sum["total_forecast_units"]))
    avg_gp_unit = gross_profit / max(1.0, float(fc_sum["total_forecast_units"]))
    lost_sales_val = unmet_units * avg_sell
    lost_contribution_val = unmet_units * avg_gp_unit

    # Vendor payment schedule by week
    recs = optimization_result.get("recommendations", [])
    as_of_dt = date.fromisoformat(forecast_result["as_of_date"])
    payment_events: List[Dict[str, Any]] = []
    total_creditors = 0.0
    for r in recs:
        net_days = _parse_net_days(r.get("payment_terms", "Net 30"))
        inb_dt = date.fromisoformat(r["expected_inbound_date"])
        pay_dt = inb_dt + timedelta(days=net_days)
        total_creditors += r["total_po_value"]
        payment_events.append({
            "date": pay_dt.isoformat(),
            "vendor_name": r["vendor_name"],
            "sku_id": r["sku_id"],
            "amount": r["total_po_value"],
            "terms": r.get("payment_terms", "Net 30"),
        })

    # Weekly working capital & cash flow projection
    n_weeks = max(4, horizon // 7)
    weekly_wc = []
    cum_cash_out = 0.0
    cum_cash_in = 0.0
    weekly_rev_in = (rev_excl_gst * (1.0 - 0.14)) / n_weeks

    for w in range(n_weeks):
        w_start = as_of_dt + timedelta(days=w * 7)
        w_end = w_start + timedelta(days=6)
        w_pay = sum(p["amount"] for p in payment_events if w_start.isoformat() <= p["date"] <= w_end.isoformat())
        cum_cash_out += w_pay
        cum_cash_in += weekly_rev_in
        wc_req = avg_inv_val + (weekly_rev_in * (dp_config.channel_settlement_days / 7.0)) - max(0.0, total_creditors - cum_cash_out)
        weekly_wc.append({
            "week": f"W{w+1} ({w_start.strftime('%d %b')})",
            "cash_inflow": round(weekly_rev_in, 2),
            "vendor_outflow": round(w_pay, 2),
            "net_cash_flow": round(weekly_rev_in - w_pay, 2),
            "working_capital_req": round(max(0.0, wc_req), 2),
        })

    # Indian Banking Drawing Power (DP) Simulation
    aged_inv_val = float(inv_sum["aged_inventory_value"])
    eligible_inv = max(0.0, opening_inv_val - aged_inv_val)
    dp_inv = eligible_inv * (1.0 - dp_config.inventory_margin_pct / 100.0)
    dp_rec = dp_config.eligible_receivables * (1.0 - dp_config.receivables_margin_pct / 100.0)
    cred_deduction = total_creditors * 0.35 * (dp_config.creditor_deduction_pct / 100.0)  # Active 30d payable slice
    gross_dp = max(0.0, dp_inv + dp_rec - cred_deduction)
    effective_dp = min(dp_config.sanctioned_od_limit, gross_dp)
    headroom = effective_dp - dp_config.current_utilization
    aged_dp_impact = aged_inv_val * (1.0 - dp_config.inventory_margin_pct / 100.0)

    return {
        "summary": {
            "forecasted_revenue_excl_gst": round(rev_excl_gst, 2),
            "gross_profit": round(gross_profit, 2),
            "gross_margin_pct": round(gross_margin_pct, 2),
            "contribution_margin": round(contribution_margin, 2),
            "contribution_margin_pct": round(contribution_margin_pct, 2),
            "procurement_expenditure": round(proc_spend, 2),
            "opening_inventory_value": round(opening_inv_val, 2),
            "closing_inventory_value": round(closing_inv_val, 2),
            "average_inventory_value": round(avg_inv_val, 2),
            "holding_cost": round(holding_cost, 2),
            "inventory_turnover": round(inv_turnover, 2),
            "dio_days": round(dio, 1),
            "excess_inventory_exposure": round(float(inv_sum["excess_inventory_value"]), 2),
            "aged_inventory_exposure": round(aged_inv_val, 2),
            "estimated_lost_sales": round(lost_sales_val, 2),
            "estimated_lost_contribution": round(lost_contribution_val, 2),
            "working_capital_peak": round(max((w["working_capital_req"] for w in weekly_wc), default=avg_inv_val), 2),
        },
        "drawing_power": {
            "disclaimer": "Illustrative planning estimate only — not an official bank-certified Drawing Power statement. Actual DP norms vary by lender.",
            "total_inventory_value": round(opening_inv_val, 2),
            "aged_inventory_excluded": round(aged_inv_val, 2),
            "eligible_inventory": round(eligible_inv, 2),
            "dp_from_inventory": round(dp_inv, 2),
            "dp_from_receivables": round(dp_rec, 2),
            "creditor_deduction": round(cred_deduction, 2),
            "gross_drawing_power": round(gross_dp, 2),
            "sanctioned_od_limit": round(dp_config.sanctioned_od_limit, 2),
            "effective_drawing_power": round(effective_dp, 2),
            "current_utilization": round(dp_config.current_utilization, 2),
            "borrowing_headroom": round(headroom, 2),
            "aged_inventory_headroom_loss": round(aged_dp_impact, 2),
        },
        "weekly_cashflow": weekly_wc,
        "vendor_payment_schedule": sorted(payment_events, key=lambda x: x["date"])[:50],
    }
