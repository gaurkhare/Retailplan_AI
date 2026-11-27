"""
Seasonal and Promotional Event Planning Engine.
Models event uplift, discount budget, price elasticity (without double-counting),
incremental revenue/gross profit, and required event inventory.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List
import numpy as np
import pandas as pd

from app.models import EventConfig


def evaluate_event_plan(
    tables: Dict[str, pd.DataFrame],
    forecast_result: Dict[str, Any],
    event: EventConfig,
) -> Dict[str, Any]:
    sales_df = tables["Historical Sales"]
    inv_df = tables["Inventory"]
    sku_df = tables["SKU Master"]

    s_dt = date.fromisoformat(event.start_date)
    e_dt = date.fromisoformat(event.end_date)
    pre_s = s_dt - timedelta(days=event.pre_event_days)
    post_e = e_dt + timedelta(days=event.post_event_days)

    future_dates = [date.fromisoformat(d) for d in forecast_result["future_dates"]]
    sku_daily = forecast_result["sku_daily_matrix"]
    sku_meta = {r["sku_id"]: r for r in forecast_result["sku_forecasts"]}
    sku_cost_map = dict(zip(sku_df["SKU ID"].astype(str), sku_df["Standard cost"].astype(float)))
    sku_mrp_map = dict(zip(sku_df["SKU ID"].astype(str), sku_df["MRP"].astype(float)))
    sku_gst_map = dict(zip(sku_df["SKU ID"].astype(str), sku_df["GST rate"].astype(float)))

    # Available stock per SKU
    avail_map = inv_df.groupby("SKU ID")["Available inventory"].sum().to_dict()
    transit_map = inv_df.groupby("SKU ID")["Inventory in transit"].sum().to_dict() if "Inventory in transit" in inv_df.columns else {}

    # Estimate historical price elasticity if promo data exists
    elasticity_est = -1.65
    elasticity_note = "Configurable assumption (insufficient variance for SKU-level regression)"
    if "Promotional event indicator" in sales_df.columns and len(sales_df) > 100:
        promo_avg = sales_df[sales_df["Promotional event indicator"] == 1]["Net units sold"].mean()
        non_promo_avg = sales_df[sales_df["Promotional event indicator"] == 0]["Net units sold"].mean()
        if pd.notna(promo_avg) and pd.notna(non_promo_avg) and non_promo_avg > 0:
            obs_lift = float(promo_avg / non_promo_avg)
            elasticity_est = round(-min(3.5, max(0.8, (obs_lift - 1.0) / 0.22)), 2)
            elasticity_note = f"Estimated from historical promo vs non-promo lift ({obs_lift:.2f}x observed)"

    # Avoid double-counting between manual uplift & elasticity
    if event.use_elasticity:
        eff_uplift = max(1.0, 1.0 + abs(elasticity_est) * (event.discount_pct / 100.0))
        uplift_source = "Price elasticity model"
    else:
        eff_uplift = event.daily_uplift_mult
        uplift_source = "Configured daily run-rate uplift"

    # Pre/post halo multipliers (mild ramp)
    pre_mult = 1.0 + (eff_uplift - 1.0) * 0.20
    post_mult = 1.0 + (eff_uplift - 1.0) * 0.15

    # Channel share adjustment if event is channel-specific
    ch_share = 1.0
    if event.sales_channel != "All" and "Sales channel" in sales_df.columns:
        tot_u = max(1.0, float(sales_df["Net units sold"].sum()))
        ch_u = float(sales_df[sales_df["Sales channel"] == event.sales_channel]["Net units sold"].sum())
        if ch_u > 0:
            ch_share = ch_u / tot_u

    sku_rows: List[Dict[str, Any]] = []
    tot_base_units = 0.0
    tot_event_units = 0.0
    tot_base_rev = 0.0
    tot_event_rev = 0.0
    tot_base_gp = 0.0
    tot_event_gp = 0.0
    tot_disc_spend = 0.0
    tot_req_proc = 0.0
    stockout_skus = 0

    for sid, meta in sku_meta.items():
        cat = meta["category"]
        applies = (
            event.applicable_scope == "All"
            or event.applicable_scope.lower() == cat.lower()
            or event.applicable_scope.upper() == sid.upper()
        )
        daily_arr = sku_daily.get(sid, [])
        mrp = sku_mrp_map.get(sid, 599.0)
        cost = sku_cost_map.get(sid, 180.0)
        gst = sku_gst_map.get(sid, 18.0)

        base_u = 0.0
        ev_u = 0.0
        for idx, d in enumerate(future_dates):
            if idx >= len(daily_arr):
                break
            d_base = float(daily_arr[idx])
            if pre_s <= d <= post_e:
                base_u += d_base
                if not applies:
                    ev_u += d_base
                elif s_dt <= d <= e_dt:
                    # Apply uplift only to participating channel share
                    ev_u += d_base * ((1.0 - ch_share) + ch_share * eff_uplift)
                elif d < s_dt:
                    ev_u += d_base * ((1.0 - ch_share) + ch_share * pre_mult)
                else:
                    ev_u += d_base * ((1.0 - ch_share) + ch_share * post_mult)

        inc_u = max(0.0, ev_u - base_u)
        disc_frac = (event.discount_pct / 100.0) if applies else 0.10
        promo_price_incl = mrp * (1.0 - disc_frac)
        promo_price_excl = promo_price_incl / (1.0 + gst / 100.0)
        base_price_excl = (mrp * 0.88) / (1.0 + gst / 100.0)

        base_rev = base_u * base_price_excl
        ev_rev = ev_u * promo_price_excl
        base_gp = base_u * (base_price_excl - cost)
        ev_gp = ev_u * (promo_price_excl - cost)
        disc_spend = ev_u * (mrp - promo_price_incl) * ch_share if applies else 0.0

        on_hand = float(avail_map.get(sid, 0.0)) + float(transit_map.get(sid, 0.0))
        req_addl = max(0.0, ev_u - on_hand)
        closing_after = max(0.0, on_hand - ev_u)
        if req_addl > 0:
            stockout_skus += 1

        tot_base_units += base_u
        tot_event_units += ev_u
        tot_base_rev += base_rev
        tot_event_rev += ev_rev
        tot_base_gp += base_gp
        tot_event_gp += ev_gp
        tot_disc_spend += disc_spend
        tot_req_proc += req_addl * cost

        sku_rows.append({
            "sku_id": sid,
            "sku_name": meta["sku_name"],
            "category": cat,
            "applies": applies,
            "baseline_units": round(base_u, 1),
            "event_units": round(ev_u, 1),
            "incremental_units": round(inc_u, 1),
            "baseline_revenue": round(base_rev, 2),
            "event_revenue": round(ev_rev, 2),
            "incremental_revenue": round(ev_rev - base_rev, 2),
            "event_gross_profit": round(ev_gp, 2),
            "event_margin_pct": round((ev_gp / ev_rev * 100.0) if ev_rev > 0 else 0.0, 2),
            "available_plus_transit": round(on_hand, 1),
            "required_additional_units": round(req_addl, 1),
            "required_procurement_value": round(req_addl * cost, 2),
            "projected_closing_units": round(closing_after, 1),
        })

    margin_pct = (tot_event_gp / tot_event_rev * 100.0) if tot_event_rev > 0 else 0.0
    disc_util_pct = (tot_disc_spend / event.discount_budget * 100.0) if event.discount_budget > 0 else 0.0
    stockout_sku_pct = (stockout_skus / max(1, len(sku_rows))) * 100.0

    # Daily event curve for chart
    daily_curve = []
    for idx, d in enumerate(future_dates):
        if pre_s <= d <= post_e:
            b_day = sum(float(arr[idx]) for arr in sku_daily.values() if idx < len(arr))
            if s_dt <= d <= e_dt:
                e_day = b_day * ((1.0 - ch_share) + ch_share * eff_uplift)
            elif d < s_dt:
                e_day = b_day * ((1.0 - ch_share) + ch_share * pre_mult)
            else:
                e_day = b_day * ((1.0 - ch_share) + ch_share * post_mult)
            daily_curve.append({
                "date": d.isoformat(),
                "baseline_units": round(b_day, 1),
                "event_units": round(e_day, 1),
                "incremental_units": round(e_day - b_day, 1),
            })

    return {
        "event_name": event.event_name,
        "window": f"{pre_s.isoformat()} to {post_e.isoformat()}",
        "core_dates": f"{event.start_date} to {event.end_date}",
        "effective_uplift_mult": round(eff_uplift, 2),
        "uplift_source": uplift_source,
        "elasticity_estimate": elasticity_est,
        "elasticity_note": elasticity_note,
        "summary": {
            "baseline_units": round(tot_base_units, 1),
            "event_units": round(tot_event_units, 1),
            "incremental_units": round(tot_event_units - tot_base_units, 1),
            "baseline_revenue": round(tot_base_rev, 2),
            "event_revenue": round(tot_event_rev, 2),
            "incremental_revenue": round(tot_event_rev - tot_base_rev, 2),
            "incremental_gross_profit": round(tot_event_gp - tot_base_gp, 2),
            "event_gross_margin_pct": round(margin_pct, 2),
            "discount_spend": round(tot_disc_spend, 2),
            "discount_budget_utilization_pct": round(disc_util_pct, 1),
            "required_procurement_investment": round(tot_req_proc, 2),
            "skus_at_stockout_risk": stockout_skus,
            "stockout_risk_pct": round(stockout_sku_pct, 1),
            "margin_guardrail_breached": margin_pct < event.min_gross_margin_pct,
            "stockout_guardrail_breached": stockout_sku_pct > event.max_stockout_pct,
        },
        "daily_curve": daily_curve,
        "sku_breakdown": sorted(sku_rows, key=lambda x: x["required_additional_units"], reverse=True),
    }
