"""
Deterministic Explainable AI Recommendation Engine.
Every recommendation is directly grounded in computed forecast, inventory,
optimization, and financial results.
"""
from __future__ import annotations

from typing import Any, Dict, List


def generate_recommendations(
    forecast_result: Dict[str, Any],
    event_result: Dict[str, Any],
    inventory_result: Dict[str, Any],
    optimization_result: Dict[str, Any],
    financial_result: Dict[str, Any],
) -> List[Dict[str, Any]]:
    recs: List[Dict[str, Any]] = []

    inv_plans = inventory_result.get("sku_plans", [])
    opt_recs = optimization_result.get("recommendations", [])
    dp = financial_result.get("drawing_power", {})
    fin_sum = financial_result.get("summary", {})
    ev_sum = event_result.get("summary", {}) if event_result else {}

    # 1. Critical stockout & early PO release
    crit_pos = [r for r in opt_recs if r["priority"] == "Critical"]
    if crit_pos:
        top = crit_pos[0]
        recs.append({
            "id": "REC-01",
            "category": "Stockout Prevention",
            "priority": "Critical",
            "title": f"Release PO early for {len(crit_pos)} stockout-risk SKUs (led by {top['sku_id']})",
            "what": f"Release purchase order for {top['recommended_qty']:,} units of {top['sku_name']} from {top['vendor_name']} by {top['po_release_date']}.",
            "why": f"Projected to stock out before lead-time arrival ({top['lead_time_days']} days); {len(crit_pos)} SKUs face imminent stockout across the planning horizon.",
            "financial_impact": f"Protects ~₹{fin_sum.get('estimated_lost_contribution', 0):,.0f} in potential lost contribution across constrained SKUs; PO value ₹{top['total_po_value']:,.0f}.",
            "assumptions": f"Assumes {top['vendor_name']} meets {top['lead_time_days']}-day lead time and {top['fill_rate']*100:.0f}% fill rate.",
            "risks": "Delay in PO approval beyond release date will cause lost sales during peak demand.",
            "action": f"Approve and release PO for {top['sku_id']} immediately in Purchase Optimization.",
        })

    # 2. Aged inventory liquidation before banking DP exclusion
    aged_skus = [r for r in inv_plans if r["flags"]["aged_inventory"]]
    if aged_skus and dp.get("aged_inventory_headroom_loss", 0) > 0:
        top_aged = sorted(aged_skus, key=lambda x: x["opening_inventory"] * x["unit_cost"], reverse=True)[0]
        aged_val = dp.get("aged_inventory_excluded", 0)
        dp_loss = dp.get("aged_inventory_headroom_loss", 0)
        recs.append({
            "id": "REC-02",
            "category": "Working Capital & Banking",
            "priority": "High",
            "title": f"Liquidate ₹{aged_val:,.0f} aged inventory to unlock ₹{dp_loss:,.0f} OD/CC headroom",
            "what": f"Run targeted 20–30% clearance bundle on {len(aged_skus)} aged SKUs (>120 days old), starting with {top_aged['sku_id']} ({top_aged['opening_inventory']:.0f} units, {top_aged['age_days']}d old).",
            "why": f"Aged stock of ₹{aged_val:,.0f} is excluded from eligible inventory in the illustrative Drawing Power calculation, reducing borrowing headroom by ₹{dp_loss:,.0f}.",
            "financial_impact": f"Releases ~₹{aged_val*0.75:,.0f} in cash and restores up to ₹{dp_loss:,.0f} in bank drawing power.",
            "assumptions": "Assumes lender excludes stock older than 120 days with a 25% inventory margin.",
            "risks": "Deep discounting may compress gross margin on slow-moving lines if not bundled.",
            "action": "Shift discount budget from fast-moving SKUs to aged SKUs in Event Planning.",
        })

    # 3. Excess inventory & procurement reduction
    excess_skus = [r for r in inv_plans if r["flags"]["excess_inventory"]]
    if excess_skus:
        excess_val = inventory_result["summary"]["excess_inventory_value"]
        recs.append({
            "id": "REC-03",
            "category": "Inventory Optimization",
            "priority": "High",
            "title": f"Freeze reorders on {len(excess_skus)} overstocked SKUs (₹{excess_val:,.0f} excess)",
            "what": f"Halt new procurement for {len(excess_skus)} SKUs currently carrying >90 days of supply (e.g., {excess_skus[0]['sku_id']} at {excess_skus[0]['current_dos']:.0f} days).",
            "why": f"Current stock exceeds maximum coverage target, tying up ₹{excess_val:,.0f} in excess working capital and incurring {fin_sum.get('holding_cost', 0):,.0f} in holding costs.",
            "financial_impact": f"Avoids unnecessary procurement and saves ~₹{excess_val*0.22/4:,.0f} per quarter in carrying cost.",
            "assumptions": "Assumes demand remains within the base forecast confidence band.",
            "risks": "Sudden unannounced viral campaign could accelerate sell-through faster than projected.",
            "action": "Keep recommended PO quantity at 0 for excess SKUs (enforced by MILP optimizer).",
        })

    # 4. Event discount reallocation
    if ev_sum:
        disc_util = ev_sum.get("discount_budget_utilization_pct", 0)
        ev_margin = ev_sum.get("event_gross_margin_pct", 0)
        recs.append({
            "id": "REC-04",
            "category": "Promotional Efficiency",
            "priority": "Medium",
            "title": f"Optimize {event_result.get('event_name', 'Event')} discount allocation ({disc_util:.1f}% budget used)",
            "what": f"Reduce discounts on constrained high-velocity SKUs ({ev_sum.get('skus_at_stockout_risk', 0)} SKUs at stockout risk) and redirect promo spend to high-stock items.",
            "why": f"Discounting SKUs that already sell out without promotion erodes gross margin (currently {ev_margin:.1f}%) without generating incremental volume.",
            "financial_impact": f"Event generates ₹{ev_sum.get('incremental_revenue', 0):,.0f} incremental revenue and ₹{ev_sum.get('incremental_gross_profit', 0):,.0f} incremental gross profit.",
            "assumptions": f"Based on {event_result.get('uplift_source', 'configured uplift')} ({event_result.get('effective_uplift_mult', 1)}x).",
            "risks": "Competitor discounting on marketplaces may require selective price matching.",
            "action": "Adjust SKU/category discount % in Event Planning and re-run Scenario Studio.",
        })

    # 5. Vendor concentration / lead-time diversification
    v_sum = optimization_result.get("vendor_summary", [])
    if v_sum:
        top_v = v_sum[0]
        tot_po = max(1.0, optimization_result["summary"].get("total_po_value", 1.0))
        share = top_v["total_po_value"] / tot_po * 100.0
        recs.append({
            "id": "REC-05",
            "category": "Supply Chain Resilience",
            "priority": "Medium",
            "title": f"Monitor vendor concentration: {top_v['vendor_name']} holds {share:.1f}% of PO value",
            "what": f"{top_v['vendor_name']} is allocated ₹{top_v['total_po_value']:,.0f} across {top_v['sku_count']} SKUs (lead time {top_v['avg_lead_time']}d, fill rate {top_v['fill_rate']*100:.0f}%).",
            "why": "High single-vendor share creates supply disruption exposure if lead times slip or capacity tightens.",
            "financial_impact": "Dual-sourcing top A-class SKUs caps potential revenue-at-risk during festive peaks.",
            "assumptions": "Alternate vendors in Vendor Master have active SKU mappings.",
            "risks": "Secondary vendors carry 3–9% higher unit procurement cost.",
            "action": "Simulate +5d lead-time shock in Scenario Studio to test backup vendor allocation.",
        })

    return recs
