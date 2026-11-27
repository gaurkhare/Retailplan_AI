"""
Dynamic Inventory Planning Engine.
Computes ABC-XYZ classification, Cycle Service Level vs Unit Fill Rate safety stock,
reorder points, inventory aging, expiry risk, stockout dates, and daily/weekly projections.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from scipy.stats import norm

from app.models import InventoryPolicyConfig


def _unit_normal_loss(z: float) -> float:
    """Standard normal loss function L(z) = phi(z) - z*(1 - Phi(z))."""
    return float(norm.pdf(z) - z * (1.0 - norm.cdf(z)))


def _solve_z_for_fill_rate(target_fr: float, cycle_qty: float, sigma_lt: float) -> float:
    """Solve for safety factor z such that expected unit fill rate >= target_fr."""
    if sigma_lt <= 1e-6 or cycle_qty <= 1e-6:
        return 1.645
    target_loss = max(1e-6, (1.0 - target_fr) * cycle_qty / sigma_lt)
    # Binary search on z in [-1.0, 3.5]
    lo, hi = -1.0, 3.5
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if _unit_normal_loss(mid) > target_loss:
            lo = mid
        else:
            hi = mid
    return float(0.5 * (lo + hi))


def compute_vendor_performance(po_df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
    if po_df is None or len(po_df) == 0:
        return {}
    completed = po_df[po_df["Purchase order status"].astype(str).str.lower() == "completed"].copy()
    if len(completed) == 0:
        return {}
    completed["rel_dt"] = pd.to_datetime(completed["Purchase order release date"], errors="coerce")
    completed["comm_dt"] = pd.to_datetime(completed["Committed delivery date"], errors="coerce")
    completed["act_dt"] = pd.to_datetime(completed["Actual inbound date"], errors="coerce")
    completed["actual_lt"] = (completed["act_dt"] - completed["rel_dt"]).dt.days
    completed["on_time"] = (completed["act_dt"] <= completed["comm_dt"]).astype(float)
    completed["fill_rate"] = np.where(
        completed["Ordered quantity"] > 0,
        completed["Received quantity"].fillna(0) / completed["Ordered quantity"],
        1.0,
    )

    perf: Dict[str, Dict[str, float]] = {}
    for vid, grp in completed.groupby("Vendor ID"):
        lt_vals = grp["actual_lt"].dropna()
        perf[str(vid)] = {
            "avg_lead_time": round(float(lt_vals.mean()) if len(lt_vals) else 14.0, 1),
            "lt_std": round(float(lt_vals.std()) if len(lt_vals) > 1 else 2.0, 1),
            "fill_rate": round(float(grp["fill_rate"].mean()), 3),
            "on_time_pct": round(float(grp["on_time"].mean() * 100.0), 1),
            "po_count": int(len(grp)),
        }
    return perf


def compute_inventory_plan(
    tables: Dict[str, pd.DataFrame],
    forecast_result: Dict[str, Any],
    policy: InventoryPolicyConfig,
    event_result: Optional[Dict[str, Any]] = None,
    lead_time_buffer_days: int = 0,
) -> Dict[str, Any]:
    inv_df = tables["Inventory"].copy()
    sku_df = tables["SKU Master"].copy()
    vendor_df = tables["Vendor Master"].copy()
    po_df = tables.get("Purchase Order History", pd.DataFrame())

    as_of_str = forecast_result["as_of_date"]
    as_of_dt = date.fromisoformat(as_of_str)
    future_dates = [date.fromisoformat(d) for d in forecast_result["future_dates"]]
    horizon = len(future_dates)

    vendor_perf = compute_vendor_performance(po_df)

    # Preferred vendor per SKU for lead-time calculation
    pref_vendors = vendor_df.sort_values("Preferred vendor indicator", ascending=False).drop_duplicates("SKU mapping")
    sku_vendor_map = {str(r["SKU mapping"]): r for _, r in pref_vendors.iterrows()}

    # Event incremental demand per SKU (spread across event window if present)
    event_inc_map = {}
    if event_result and "sku_breakdown" in event_result:
        event_inc_map = {r["sku_id"]: float(r["incremental_units"]) for r in event_result["sku_breakdown"]}

    # Aggregate inventory by SKU
    inv_df["Available inventory"] = inv_df["Available inventory"].fillna(0).clip(lower=0)
    if "Reserved inventory" not in inv_df.columns:
        inv_df["Reserved inventory"] = 0
    if "Damaged or non-saleable inventory" not in inv_df.columns:
        inv_df["Damaged or non-saleable inventory"] = 0
    if "Inventory in transit" not in inv_df.columns:
        inv_df["Inventory in transit"] = 0

    sku_meta = {r["sku_id"]: r for r in forecast_result["sku_forecasts"]}
    sku_master_map = {str(r["SKU ID"]): r for _, r in sku_df.iterrows()}
    sku_daily = forecast_result["sku_daily_matrix"]

    # ABC classification by forecasted revenue
    rev_sorted = sorted(forecast_result["sku_forecasts"], key=lambda x: x["revenue_excl_gst"], reverse=True)
    total_rev = max(1.0, sum(x["revenue_excl_gst"] for x in rev_sorted))
    cum_rev = 0.0
    abc_map: Dict[str, str] = {}
    for x in rev_sorted:
        cum_rev += x["revenue_excl_gst"]
        pct = cum_rev / total_rev
        abc_map[x["sku_id"]] = "A" if pct <= 0.70 else ("B" if pct <= 0.90 else "C")

    sku_plans: List[Dict[str, Any]] = []
    daily_opening_tot = np.zeros(horizon)
    daily_inbound_tot = np.zeros(horizon)
    daily_demand_tot = np.zeros(horizon)
    daily_closing_tot = np.zeros(horizon)

    for sid, meta in sku_meta.items():
        sm = sku_master_map.get(sid, {})
        cost = float(sm.get("Standard cost", 180.0))
        min_display = float(sm.get("Minimum display stock", 15))
        lifecycle = str(sm.get("Lifecycle stage", "Core"))

        sub_inv = inv_df[inv_df["SKU ID"].astype(str) == sid]
        opening_avail = float(sub_inv["Available inventory"].sum()) if len(sub_inv) else 0.0
        reserved = float(sub_inv["Reserved inventory"].sum()) if len(sub_inv) else 0.0
        damaged = float(sub_inv["Damaged or non-saleable inventory"].sum()) if len(sub_inv) else 0.0
        net_opening = max(0.0, opening_avail - reserved)

        # Scheduled inbound schedule by date offset
        inbound_by_day = np.zeros(horizon)
        total_scheduled_inbound = 0.0
        for _, ir in sub_inv.iterrows():
            qty_tr = float(ir.get("Inventory in transit", 0) or 0)
            if qty_tr > 0:
                total_scheduled_inbound += qty_tr
                eta_str = str(ir.get("Expected inbound date", "") or "")
                try:
                    eta_dt = pd.to_datetime(eta_str).date()
                    offset = (eta_dt - as_of_dt).days - 1
                    offset = max(0, min(horizon - 1, offset))
                except Exception:
                    offset = min(horizon - 1, 7)
                inbound_by_day[offset] += qty_tr

        # Aging & expiry
        age_days = 30
        if "Inventory receipt date" in sub_inv.columns and len(sub_inv):
            rec_dts = pd.to_datetime(sub_inv["Inventory receipt date"], errors="coerce").dropna()
            if len(rec_dts):
                age_days = max(0, int((as_of_dt - rec_dts.min().date()).days))

        days_to_expiry = 365
        if "Expiry date" in sub_inv.columns and len(sub_inv):
            exp_dts = pd.to_datetime(sub_inv["Expiry date"], errors="coerce").dropna()
            if len(exp_dts):
                days_to_expiry = int((exp_dts.min().date() - as_of_dt).days)

        # Daily demand + event incremental spread
        base_daily_arr = np.array(sku_daily.get(sid, [meta["avg_daily_units"]] * horizon), dtype=float)
        inc_event = event_inc_map.get(sid, 0.0)
        if inc_event > 0 and horizon >= 14:
            # Spread event incremental demand over days 12..25 (or proportional window)
            ev_arr = np.zeros(horizon)
            w_start = min(horizon - 1, 10)
            w_end = min(horizon, 25)
            ev_arr[w_start:w_end] = inc_event / max(1, w_end - w_start)
            demand_arr = base_daily_arr + ev_arr
        else:
            demand_arr = base_daily_arr

        avg_d = max(0.01, float(np.mean(demand_arr)))
        std_d = float(np.std(demand_arr)) if np.std(demand_arr) > 0 else avg_d * 0.25
        cv = std_d / avg_d
        xyz = "X" if cv < 0.35 else ("Y" if cv < 0.70 else "Z")

        # Vendor lead time & variability
        v_row = sku_vendor_map.get(sid)
        vid = str(v_row["Vendor ID"]) if v_row is not None else "VND-01"
        std_lt = float(v_row["Standard lead time"]) if v_row is not None else 14.0
        vp = vendor_perf.get(vid, {"avg_lead_time": std_lt, "lt_std": 2.0, "fill_rate": 0.94})
        eff_lt = max(1.0, vp["avg_lead_time"] + lead_time_buffer_days)
        lt_std = vp["lt_std"]

        # Combined demand + lead-time std dev
        sigma_lt = float(np.sqrt(eff_lt * (std_d ** 2) + (avg_d ** 2) * (lt_std ** 2)))

        # Policy differentiation by ABC-XYZ & policy_type
        if policy.policy_type == "unit_fill_rate":
            z = _solve_z_for_fill_rate(policy.target_fill_rate, avg_d * 14.0, sigma_lt)
            safety_stock = max(min_display, z * sigma_lt)
        elif policy.policy_type == "days_of_coverage":
            safety_stock = max(min_display, avg_d * max(5.0, policy.target_coverage_days * 0.35))
        else:
            # Cycle Service Level (differentiated slightly by ABC)
            csl = policy.target_service_level
            if abc_map[sid] == "A":
                csl = min(0.995, csl + 0.02)
            elif abc_map[sid] == "C":
                csl = max(0.80, csl - 0.04)
            z = float(norm.ppf(csl))
            safety_stock = max(min_display, z * sigma_lt)

        reorder_point = avg_d * eff_lt + safety_stock
        target_stock = avg_d * (eff_lt + policy.target_coverage_days) + safety_stock

        # Simulate daily inventory flow (strictly reconciled)
        cur_inv = net_opening
        stockout_date = None
        unmet_units = 0.0
        served_units = 0.0
        saleable_returns_tot = 0.0

        for h in range(horizon):
            daily_opening_tot[h] += cur_inv
            inb = inbound_by_day[h]
            daily_inbound_tot[h] += inb
            d_h = demand_arr[h]
            daily_demand_tot[h] += d_h

            # Saleable returns ~4% * 65%
            sal_ret = d_h * 0.025
            saleable_returns_tot += sal_ret

            avail_h = cur_inv + inb + sal_ret
            if avail_h >= d_h:
                served_units += d_h
                cur_inv = avail_h - d_h
            else:
                served_units += avail_h
                unmet_units += (d_h - avail_h)
                if stockout_date is None:
                    stockout_date = future_dates[h].isoformat()
                cur_inv = 0.0
            daily_closing_tot[h] += cur_inv

        total_demand = float(np.sum(demand_arr))
        projected_closing = cur_inv
        current_dos = net_opening / avg_d
        closing_dos = projected_closing / avg_d
        shortfall = max(0.0, target_stock - (net_opening + total_scheduled_inbound))
        excess_units = max(0.0, projected_closing - avg_d * policy.max_coverage_days)

        # Status flags
        is_stockout = stockout_date is not None
        needs_immediate_po = (net_opening + total_scheduled_inbound) <= reorder_point
        is_excess = current_dos > policy.max_coverage_days
        is_aged = age_days >= policy.aging_threshold_days
        is_slow_moving = avg_d < 3.0 and current_dos > 90
        expiry_risk = days_to_expiry < max(90, current_dos)

        inv_turnover = (total_demand * (365.0 / horizon)) / max(1.0, (net_opening + projected_closing) / 2.0)

        sku_plans.append({
            "sku_id": sid,
            "sku_name": meta["sku_name"],
            "category": meta["category"],
            "abc_xyz": f"{abc_map[sid]}-{xyz}",
            "lifecycle": lifecycle,
            "unit_cost": cost,
            "opening_inventory": round(net_opening, 1),
            "damaged_inventory": round(damaged, 1),
            "scheduled_inbound": round(total_scheduled_inbound, 1),
            "expected_demand": round(total_demand, 1),
            "saleable_returns": round(saleable_returns_tot, 1),
            "served_consumption": round(served_units, 1),
            "projected_closing": round(projected_closing, 1),
            "unmet_demand": round(unmet_units, 1),
            "safety_stock": round(safety_stock, 1),
            "reorder_point": round(reorder_point, 1),
            "target_stock": round(target_stock, 1),
            "shortfall_units": round(shortfall, 1),
            "excess_units": round(excess_units, 1),
            "current_dos": round(current_dos, 1),
            "closing_dos": round(closing_dos, 1),
            "stockout_date": stockout_date,
            "age_days": age_days,
            "days_to_expiry": days_to_expiry,
            "inventory_turnover": round(inv_turnover, 2),
            "flags": {
                "stockout_risk": is_stockout,
                "immediate_replenishment": needs_immediate_po,
                "excess_inventory": is_excess,
                "aged_inventory": is_aged,
                "slow_moving": is_slow_moving,
                "expiry_risk": expiry_risk,
            },
        })

    # Weekly projection series for chart
    proj_df = pd.DataFrame({
        "date": [d.isoformat() for d in future_dates],
        "opening": daily_opening_tot,
        "inbound": daily_inbound_tot,
        "demand": daily_demand_tot,
        "closing": daily_closing_tot,
    })
    proj_df["dt"] = pd.to_datetime(proj_df["date"])
    weekly_proj = proj_df.set_index("dt").resample("W-MON").agg({
        "opening": "first",
        "inbound": "sum",
        "demand": "sum",
        "closing": "last",
    }).reset_index()

    opening_val = sum(r["opening_inventory"] * r["unit_cost"] for r in sku_plans)
    closing_val = sum(r["projected_closing"] * r["unit_cost"] for r in sku_plans)
    aged_val = sum(r["opening_inventory"] * r["unit_cost"] for r in sku_plans if r["flags"]["aged_inventory"])
    excess_val = sum(r["excess_units"] * r["unit_cost"] for r in sku_plans)
    tot_demand_all = sum(r["expected_demand"] for r in sku_plans)
    tot_unmet_all = sum(r["unmet_demand"] for r in sku_plans)
    unit_fill_rate = ((tot_demand_all - tot_unmet_all) / max(1.0, tot_demand_all)) * 100.0

    return {
        "as_of_date": as_of_str,
        "policy_type": policy.policy_type,
        "summary": {
            "opening_inventory_value": round(opening_val, 2),
            "projected_closing_value": round(closing_val, 2),
            "aged_inventory_value": round(aged_val, 2),
            "excess_inventory_value": round(excess_val, 2),
            "total_shortfall_units": round(sum(r["shortfall_units"] for r in sku_plans), 1),
            "total_unmet_demand_units": round(tot_unmet_all, 1),
            "projected_unit_fill_rate_pct": round(unit_fill_rate, 2),
            "avg_days_of_inventory": round(float(np.mean([r["current_dos"] for r in sku_plans])), 1),
            "skus_stockout_risk": sum(1 for r in sku_plans if r["flags"]["stockout_risk"]),
            "skus_immediate_po": sum(1 for r in sku_plans if r["flags"]["immediate_replenishment"]),
            "skus_excess": sum(1 for r in sku_plans if r["flags"]["excess_inventory"]),
            "skus_aged": sum(1 for r in sku_plans if r["flags"]["aged_inventory"]),
            "skus_expiry_risk": sum(1 for r in sku_plans if r["flags"]["expiry_risk"]),
        },
        "sku_plans": sorted(sku_plans, key=lambda x: x["unmet_demand"], reverse=True),
        "weekly_projection": [
            {
                "date": r["dt"].date().isoformat(),
                "opening": round(float(r["opening"]), 1),
                "inbound": round(float(r["inbound"]), 1),
                "demand": round(float(r["demand"]), 1),
                "closing": round(float(r["closing"]), 1),
            }
            for _, r in weekly_proj.iterrows()
        ],
    }
