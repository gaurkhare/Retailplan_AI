"""
MILP Purchase Planning & Procurement Optimization Engine (SciPy HiGHS).
Converts demand forecast and inventory plan into an optimal multi-vendor PO schedule
under MOQ, lot-size, lead-time, vendor capacity, budget, and service-level constraints.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp

from app.models import OptimizationConfig, OptimizationWeights
from app.inventory_planner import compute_vendor_performance


STRATEGY_PRESETS: Dict[str, OptimizationWeights] = {
    "balanced": OptimizationWeights(margin=0.25, procurement_cost=0.20, holding_cost=0.15, lost_sales=0.25, excess_inventory=0.10, working_capital=0.05),
    "growth": OptimizationWeights(margin=0.35, procurement_cost=0.05, holding_cost=0.05, lost_sales=0.45, excess_inventory=0.05, working_capital=0.05),
    "profitability": OptimizationWeights(margin=0.40, procurement_cost=0.30, holding_cost=0.10, lost_sales=0.10, excess_inventory=0.05, working_capital=0.05),
    "working_capital": OptimizationWeights(margin=0.10, procurement_cost=0.25, holding_cost=0.25, lost_sales=0.10, excess_inventory=0.15, working_capital=0.15),
    "service_level": OptimizationWeights(margin=0.15, procurement_cost=0.05, holding_cost=0.05, lost_sales=0.65, excess_inventory=0.05, working_capital=0.05),
}


def optimize_procurement(
    tables: Dict[str, pd.DataFrame],
    forecast_result: Dict[str, Any],
    inventory_result: Dict[str, Any],
    config: OptimizationConfig,
) -> Dict[str, Any]:
    vendor_df = tables["Vendor Master"].copy()
    po_df = tables.get("Purchase Order History", pd.DataFrame())
    sku_df = tables["SKU Master"].copy()

    as_of_dt = date.fromisoformat(forecast_result["as_of_date"])
    horizon = forecast_result["horizon_days"]

    weights = STRATEGY_PRESETS.get(config.strategy, config.weights) if config.strategy != "custom" else config.weights
    w_sum = max(1e-6, weights.margin + weights.procurement_cost + weights.holding_cost + weights.lost_sales + weights.excess_inventory + weights.working_capital)

    vendor_perf = compute_vendor_performance(po_df)
    inv_map = {r["sku_id"]: r for r in inventory_result["sku_plans"]}
    fc_map = {r["sku_id"]: r for r in forecast_result["sku_forecasts"]}
    sku_price_map = {
        r["sku_id"]: (r["revenue_excl_gst"] / max(1.0, r["final_units"]))
        for r in forecast_result["sku_forecasts"]
    }

    skus = list(inv_map.keys())
    n_skus = len(skus)
    sku_to_idx = {s: i for i, s in enumerate(skus)}

    # Build eligible (sku, vendor) pairs
    pairs: List[Dict[str, Any]] = []
    for _, vr in vendor_df.iterrows():
        sid = str(vr["SKU mapping"])
        if sid not in sku_to_idx:
            continue
        vid = str(vr["Vendor ID"])
        vp = vendor_perf.get(vid, {})
        fill_rate = config.vendor_reliability_override or float(vr.get("Vendor reliability", vp.get("fill_rate", 0.92)) or 0.92)
        fill_rate = min(1.0, max(0.5, fill_rate))
        lt = int(vr.get("Standard lead time", 14) or 14) + config.lead_time_buffer_days
        lt = max(1, lt)
        moq = int(vr.get("Minimum order quantity", 50) or 50)
        lot = int(vr.get("Order lot size", 25) or 25)
        raw_cap = float(vr.get("Maximum purchase capacity", 15000) or 15000)
        cap_period = str(vr.get("Capacity period", "Monthly") or "Monthly").lower()
        period_mult = (horizon / 30.0) if "month" in cap_period else ((horizon / 7.0) if "week" in cap_period else 1.0)
        cap = raw_cap * max(1.0, period_mult) * config.vendor_capacity_scale
        cost = float(vr.get("Procurement cost", inv_map[sid]["unit_cost"]))
        pref = str(vr.get("Preferred vendor indicator", "No")).lower() == "yes"
        pairs.append({
            "sku_idx": sku_to_idx[sid],
            "sku_id": sid,
            "vendor_id": vid,
            "vendor_name": str(vr.get("Vendor name", vid)),
            "lead_time": lt,
            "moq": moq,
            "lot_size": max(1, lot),
            "vendor_cap": cap,
            "cost": cost,
            "fill_rate": fill_rate,
            "preferred": pref,
            "payment_terms": str(vr.get("Payment terms", "Net 30")),
        })

    n_pairs = len(pairs)
    if n_pairs == 0 or n_skus == 0:
        return {"status": "infeasible", "reason": "No eligible SKU-Vendor pairs found.", "recommendations": [], "vendor_summary": []}

    # Variable layout:
    # [0 .. n_pairs-1]: q_p (order qty)
    # [n_pairs .. 2*n_pairs-1]: y_p (binary PO placed)
    # [2*n_pairs .. 3*n_pairs-1]: k_p (integer lot multiplier)
    # [3*n_pairs .. 3*n_pairs + n_skus - 1]: u_i (unmet demand / shortfall vs target)
    # [3*n_pairs + n_skus .. 3*n_pairs + 2*n_skus - 1]: e_i (excess closing units)
    off_q = 0
    off_y = n_pairs
    off_k = 2 * n_pairs
    off_u = 3 * n_pairs
    off_e = 3 * n_pairs + n_skus
    n_vars = 3 * n_pairs + 2 * n_skus

    # Normalization scale: average SKU selling price so all objective terms are in normalized INR-equivalents
    c = np.zeros(n_vars)
    integrality = np.zeros(n_vars, dtype=int)
    lb = np.zeros(n_vars)
    ub = np.full(n_vars, np.inf)

    for p_idx, p in enumerate(pairs):
        sid = p["sku_id"]
        sell_p = sku_price_map.get(sid, p["cost"] * 2.5)
        unit_margin = max(1.0, sell_p - p["cost"])
        # Procurement + working capital + holding penalty per unit ordered, offset by margin & pref bonus
        proc_term = (weights.procurement_cost + weights.working_capital) * p["cost"]
        hold_term = weights.holding_cost * p["cost"] * 0.08
        pref_bonus = -0.02 * p["cost"] if p["preferred"] else 0.0
        c[off_q + p_idx] = (proc_term + hold_term + pref_bonus) / w_sum

        # Binary y_p
        integrality[off_y + p_idx] = 1
        ub[off_y + p_idx] = 1.0
        c[off_y + p_idx] = 150.0 * (weights.procurement_cost / w_sum)  # Small fixed PO admin cost

        # Integer lot k_p
        integrality[off_k + p_idx] = 1 if config.enforce_lot_size else 0
        ub[off_k + p_idx] = 2000.0

    for i, sid in enumerate(skus):
        sell_p = sku_price_map.get(sid, 400.0)
        cost_i = inv_map[sid]["unit_cost"]
        unit_margin = max(10.0, sell_p - cost_i)
        # Penalize unmet demand heavily by lost margin + lost_sales weight
        c[off_u + i] = ((weights.lost_sales * 4.0 + weights.margin * 2.0) * unit_margin) / w_sum
        c[off_e + i] = ((weights.excess_inventory + weights.holding_cost) * cost_i) / w_sum

    # Locked decisions map
    locked_map = {(ld.sku_id, ld.vendor_id): ld.quantity for ld in config.locked_decisions}

    # Build sparse constraint rows
    rows = []
    row_lb = []
    row_ub = []

    # 1. Inventory balance per SKU:
    # sum_p (fill_rate * q_p) + u_i >= required_i
    # where required_i = max(0, expected_demand + safety_stock - opening - scheduled_inbound)
    sku_to_pairs: Dict[int, List[int]] = {i: [] for i in range(n_skus)}
    for p_idx, p in enumerate(pairs):
        sku_to_pairs[p["sku_idx"]].append(p_idx)

    total_demand_all = 0.0
    total_min_req = 0.0
    for i, sid in enumerate(skus):
        inv = inv_map[sid]
        avail = inv["opening_inventory"] + inv["scheduled_inbound"]
        # Target = expected demand + safety stock
        req = max(0.0, inv["expected_demand"] + inv["safety_stock"] - avail)
        total_demand_all += inv["expected_demand"]
        total_min_req += max(0.0, inv["expected_demand"] - avail)

        r = np.zeros(n_vars)
        for p_idx in sku_to_pairs[i]:
            r[off_q + p_idx] = pairs[p_idx]["fill_rate"]
        r[off_u + i] = 1.0
        rows.append(r)
        row_lb.append(req)
        row_ub.append(np.inf)

        # Excess closing constraint:
        # sum_p (fill_rate * q_p) - e_i <= max(0, max_target - avail)
        max_cov_days = config.max_closing_inventory_days or 75
        avg_d = max(0.1, inv["expected_demand"] / horizon)
        max_target = inv["expected_demand"] + avg_d * max_cov_days
        r_ex = np.zeros(n_vars)
        for p_idx in sku_to_pairs[i]:
            r_ex[off_q + p_idx] = pairs[p_idx]["fill_rate"]
        r_ex[off_e + i] = -1.0
        rows.append(r_ex)
        row_lb.append(-np.inf)
        row_ub.append(max(0.0, max_target - avail))

    # 2. MOQ, Big-M & Lot size per pair
    for p_idx, p in enumerate(pairs):
        big_m = min(20000.0, p["vendor_cap"])
        if config.enforce_moq:
            r_moq = np.zeros(n_vars)
            r_moq[off_q + p_idx] = 1.0
            r_moq[off_y + p_idx] = -float(p["moq"])
            rows.append(r_moq)
            row_lb.append(0.0)
            row_ub.append(np.inf)

        r_bigm = np.zeros(n_vars)
        r_bigm[off_q + p_idx] = 1.0
        r_bigm[off_y + p_idx] = -big_m
        rows.append(r_bigm)
        row_lb.append(-np.inf)
        row_ub.append(0.0)

        if config.enforce_lot_size:
            r_lot = np.zeros(n_vars)
            r_lot[off_q + p_idx] = 1.0
            r_lot[off_k + p_idx] = -float(p["lot_size"])
            rows.append(r_lot)
            row_lb.append(0.0)
            row_ub.append(0.0)

        # Locked decision
        if (p["sku_id"], p["vendor_id"]) in locked_map:
            qty_lock = float(locked_map[(p["sku_id"], p["vendor_id"])])
            lb[off_q + p_idx] = qty_lock
            ub[off_q + p_idx] = qty_lock

    # 3. Vendor capacity constraints
    if config.enforce_vendor_capacity:
        v_to_pairs: Dict[str, List[int]] = {}
        for p_idx, p in enumerate(pairs):
            v_to_pairs.setdefault(p["vendor_id"], []).append(p_idx)
        for vid, p_list in v_to_pairs.items():
            v_cap = pairs[p_list[0]]["vendor_cap"]
            r_vc = np.zeros(n_vars)
            for p_idx in p_list:
                r_vc[off_q + p_idx] = 1.0
            rows.append(r_vc)
            row_lb.append(0.0)
            row_ub.append(v_cap)

    # 4. Budget & Working Capital constraints
    if config.max_procurement_budget is not None:
        r_bud = np.zeros(n_vars)
        for p_idx, p in enumerate(pairs):
            r_bud[off_q + p_idx] = p["cost"]
        rows.append(r_bud)
        row_lb.append(0.0)
        row_ub.append(float(config.max_procurement_budget))

    if config.max_working_capital is not None:
        opening_val = inventory_result["summary"]["opening_inventory_value"]
        avail_wc_for_po = max(0.0, float(config.max_working_capital) - opening_val * 0.5)
        r_wc = np.zeros(n_vars)
        for p_idx, p in enumerate(pairs):
            r_wc[off_q + p_idx] = p["cost"]
        rows.append(r_wc)
        row_lb.append(0.0)
        row_ub.append(avail_wc_for_po)

    # 5. Minimum service level constraint: sum(u_i) <= (1 - min_service_level) * total_demand_all
    r_sl = np.zeros(n_vars)
    for i in range(n_skus):
        r_sl[off_u + i] = 1.0
    rows.append(r_sl)
    row_lb.append(0.0)
    row_ub.append((1.0 - config.min_service_level) * max(1.0, total_demand_all))

    A = np.vstack(rows)
    constraints = LinearConstraint(A, row_lb, row_ub)
    bounds = Bounds(lb, ub)

    res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints, options={"time_limit": 12.0})

    if not res.success or res.x is None:
        # Infeasibility diagnosis
        diagnostics = []
        avg_unit_cost = float(np.mean([p["cost"] for p in pairs]))
        min_budget_needed = total_min_req * config.min_service_level * avg_unit_cost
        if config.max_procurement_budget is not None and config.max_procurement_budget < min_budget_needed:
            diagnostics.append(
                f"Procurement budget (₹{config.max_procurement_budget:,.0f}) is below the minimum ~₹{min_budget_needed:,.0f} needed to achieve {config.min_service_level*100:.1f}% service level."
            )
        if config.max_working_capital is not None:
            diagnostics.append(
                f"Working capital cap (₹{config.max_working_capital:,.0f}) conflicts with {config.min_service_level*100:.1f}% service level + MOQ requirements."
            )
        if not diagnostics:
            diagnostics.append("Combined MOQ, vendor capacity, and service-level constraints have no feasible solution.")

        return {
            "status": "infeasible",
            "strategy": config.strategy,
            "solver_message": res.message,
            "diagnostics": diagnostics,
            "suggested_relaxations": [
                f"Increase procurement budget above ₹{min_budget_needed:,.0f} or lower minimum service level from {config.min_service_level*100:.0f}% to 85%.",
                "Disable strict lot-size multiples or allow alternate backup vendors.",
            ],
            "summary": {
                "total_po_value": 0.0,
                "total_units_ordered": 0,
                "po_count": 0,
                "vendors_used": 0,
                "achieved_service_level_pct": 0.0,
            },
            "recommendations": [],
            "vendor_summary": [],
        }

    x = res.x
    recommendations: List[Dict[str, Any]] = []
    vendor_agg: Dict[str, Dict[str, Any]] = {}

    for p_idx, p in enumerate(pairs):
        qty = int(round(x[off_q + p_idx]))
        if qty <= 0:
            continue
        sid = p["sku_id"]
        inv = inv_map[sid]
        fc = fc_map[sid]
        po_val = round(qty * p["cost"], 2)

        # PO release date: aim to arrive before stockout date or within 3 days
        if inv["stockout_date"]:
            so_dt = date.fromisoformat(inv["stockout_date"])
            rel_dt = max(as_of_dt, so_dt - timedelta(days=p["lead_time"]))
        else:
            rel_dt = as_of_dt + timedelta(days=3)
        inb_dt = rel_dt + timedelta(days=p["lead_time"])

        avg_d = max(0.1, inv["expected_demand"] / horizon)
        cov_after = (inv["opening_inventory"] + inv["scheduled_inbound"] + qty * p["fill_rate"]) / avg_d

        if inv["flags"]["stockout_risk"]:
            priority = "Critical"
            reason = f"Projected stockout on {inv['stockout_date']}; releases before {p['lead_time']}d lead time."
        elif inv["flags"]["immediate_replenishment"]:
            priority = "High"
            reason = f"Below reorder point ({inv['reorder_point']:.0f} units); restores {cov_after:.0f}d coverage."
        else:
            priority = "Medium"
            reason = f"Safety stock & horizon replenishment ({p['vendor_name']})."

        is_locked = (sid, p["vendor_id"]) in locked_map
        recommendations.append({
            "sku_id": sid,
            "sku_name": inv["sku_name"],
            "category": inv["category"],
            "vendor_id": p["vendor_id"],
            "vendor_name": p["vendor_name"],
            "recommended_qty": qty,
            "unit_cost": p["cost"],
            "total_po_value": po_val,
            "po_release_date": rel_dt.isoformat(),
            "expected_inbound_date": inb_dt.isoformat(),
            "lead_time_days": p["lead_time"],
            "fill_rate": p["fill_rate"],
            "payment_terms": p["payment_terms"],
            "coverage_after_receipt_days": round(cov_after, 1),
            "priority": priority,
            "reason": reason,
            "locked": is_locked,
        })

        v_entry = vendor_agg.setdefault(p["vendor_id"], {
            "vendor_id": p["vendor_id"],
            "vendor_name": p["vendor_name"],
            "sku_count": 0,
            "total_units": 0,
            "total_po_value": 0.0,
            "avg_lead_time": p["lead_time"],
            "fill_rate": p["fill_rate"],
            "payment_terms": p["payment_terms"],
        })
        v_entry["sku_count"] += 1
        v_entry["total_units"] += qty
        v_entry["total_po_value"] = round(v_entry["total_po_value"] + po_val, 2)

    total_unmet = float(sum(x[off_u + i] for i in range(n_skus)))
    achieved_sl = max(0.0, (1.0 - total_unmet / max(1.0, total_demand_all)) * 100.0)
    tot_po_val = sum(r["total_po_value"] for r in recommendations)
    tot_units = sum(r["recommended_qty"] for r in recommendations)

    prio_order = {"Critical": 0, "High": 1, "Medium": 2}
    recommendations.sort(key=lambda r: (prio_order.get(r["priority"], 3), -r["total_po_value"]))

    return {
        "status": "optimal",
        "strategy": config.strategy,
        "summary": {
            "total_po_value": round(tot_po_val, 2),
            "total_units_ordered": tot_units,
            "po_count": len(recommendations),
            "vendors_used": len(vendor_agg),
            "achieved_service_level_pct": round(achieved_sl, 2),
            "unmet_demand_units": round(total_unmet, 1),
        },
        "recommendations": recommendations,
        "vendor_summary": sorted(vendor_agg.values(), key=lambda v: v["total_po_value"], reverse=True),
    }
