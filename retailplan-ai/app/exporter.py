"""
Excel Multi-Sheet Export & PDF Management Summary Report Generator.
"""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any, Dict, Optional
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def export_planning_excel(
    session_data: Dict[str, Any],
    scenario_name: str = "Active Plan",
) -> bytes:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    hdr_fill = PatternFill("solid", fgColor="1E293B")
    hdr_font = Font(bold=True, color="FFFFFF", size=10)

    def _add_df_sheet(title: str, df: pd.DataFrame) -> None:
        ws = wb.create_sheet(title[:31])
        if df is None or len(df) == 0:
            ws.append(["No data available for this section."])
            return
        ws.append(list(df.columns))
        for ci in range(1, len(df.columns) + 1):
            c = ws.cell(row=1, column=ci)
            c.fill = hdr_fill
            c.font = hdr_font
        for row in df.itertuples(index=False, name=None):
            ws.append([str(v) if isinstance(v, (dict, list)) else v for v in row])
        for ci, col_name in enumerate(df.columns, start=1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = max(15, min(38, len(str(col_name)) + 5))

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M IST")
    fc = session_data.get("forecast_result") or {}
    ev = session_data.get("event_result") or {}
    inv = session_data.get("inventory_result") or {}
    opt = session_data.get("optimization_result") or {}
    fin = session_data.get("financial_result") or {}
    scenarios = session_data.get("scenarios") or {}

    # 1. Assumptions Summary
    assump_rows = [
        {"Parameter": "Generated At", "Value": now_str},
        {"Parameter": "Scenario Name", "Value": scenario_name},
        {"Parameter": "Brand / Organization", "Value": session_data.get("brand_name", "Aaravya Botanics")},
        {"Parameter": "Forecast Horizon (Days)", "Value": fc.get("horizon_days", 90)},
        {"Parameter": "Forecast Granularity", "Value": fc.get("granularity", "weekly")},
        {"Parameter": "Inventory Policy", "Value": inv.get("policy_type", "cycle_service_level")},
        {"Parameter": "Optimization Strategy", "Value": opt.get("strategy", "balanced")},
        {"Parameter": "Event Planned", "Value": ev.get("event_name", "None")},
    ]
    _add_df_sheet("Assumptions_Used", pd.DataFrame(assump_rows))

    # 2. SKU Demand Forecast
    if fc.get("sku_forecasts"):
        _add_df_sheet("SKU_Demand_Forecast", pd.DataFrame(fc["sku_forecasts"]))

    # 3. Category Sales Plan
    if fc.get("category_summary"):
        _add_df_sheet("Category_Sales_Plan", pd.DataFrame(fc["category_summary"]))

    # 4. Event Sales Plan
    if ev.get("sku_breakdown"):
        _add_df_sheet("Event_Sales_Plan", pd.DataFrame(ev["sku_breakdown"]))

    # 5. Inventory Projection & Safety Stock
    if inv.get("sku_plans"):
        inv_df = pd.DataFrame(inv["sku_plans"]).drop(columns=["flags"], errors="ignore")
        _add_df_sheet("Inventory_Projection", inv_df)
        ss_cols = [c for c in ["sku_id", "sku_name", "category", "abc_xyz", "safety_stock", "reorder_point", "target_stock", "current_dos", "shortfall_units"] if c in inv_df.columns]
        _add_df_sheet("Safety_Stock_Plan", inv_df[ss_cols])

    # 6. SKU Purchase Plan
    if opt.get("recommendations"):
        _add_df_sheet("SKU_Purchase_Plan", pd.DataFrame(opt["recommendations"]))

    # 7. Vendor PO Schedule
    if opt.get("vendor_summary"):
        _add_df_sheet("Vendor_PO_Schedule", pd.DataFrame(opt["vendor_summary"]))

    # 8. Working Capital Projection
    if fin.get("weekly_cashflow"):
        _add_df_sheet("Working_Capital_Proj", pd.DataFrame(fin["weekly_cashflow"]))

    # 9. Scenario Comparison
    if scenarios:
        sc_rows = []
        for sname, sdata in scenarios.items():
            sc_rows.append({"Scenario": sname, **sdata.get("kpis", {})})
        _add_df_sheet("Scenario_Comparison", pd.DataFrame(sc_rows))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_management_pdf(
    session_data: Dict[str, Any],
    scenario_name: str = "Active Plan",
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#1E293B"), spaceAfter=6)
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor("#312E81"), spaceBefore=12, spaceAfter=6)
    body_style = styles["BodyText"]

    fc_sum = (session_data.get("forecast_result") or {}).get("summary", {})
    inv_sum = (session_data.get("inventory_result") or {}).get("summary", {})
    opt_sum = (session_data.get("optimization_result") or {}).get("summary", {})
    fin_sum = (session_data.get("financial_result") or {}).get("summary", {})
    dp = (session_data.get("financial_result") or {}).get("drawing_power", {})
    recs = session_data.get("recommendations") or []

    story = []
    story.append(Paragraph(f"{session_data.get('product_name', 'RetailPlan AI')} — Management Planning Summary", title_style))
    story.append(Paragraph(
        f"<b>Brand:</b> {session_data.get('brand_name', 'Aaravya Botanics')} &nbsp;|&nbsp; "
        f"<b>Scenario:</b> {scenario_name} &nbsp;|&nbsp; "
        f"<b>Generated:</b> {datetime.now().strftime('%d %b %Y, %H:%M IST')}",
        body_style,
    ))
    story.append(Spacer(1, 12))

    # Executive KPI Table
    story.append(Paragraph("1. Executive Financial & Operational Summary", h2_style))
    kpi_data = [
        ["Metric", "Value", "Metric", "Value"],
        ["Forecasted Revenue (Excl. GST)", f"INR {fc_sum.get('total_revenue_excl_gst', 0):,.0f}", "Forecasted Units", f"{fc_sum.get('total_forecast_units', 0):,.0f}"],
        ["Gross Profit (Margin %)", f"INR {fc_sum.get('total_gross_profit', 0):,.0f} ({fin_sum.get('gross_margin_pct', 0):.1f}%)", "Weighted Forecast WAPE", f"{fc_sum.get('weighted_wape', 0):.2f}%"],
        ["Opening Inventory Value", f"INR {inv_sum.get('opening_inventory_value', 0):,.0f}", "Projected Closing Inventory", f"INR {fin_sum.get('closing_inventory_value', 0):,.0f}"],
        ["Recommended PO Value", f"INR {opt_sum.get('total_po_value', 0):,.0f}", "Achieved Service Level", f"{opt_sum.get('achieved_service_level_pct', 0):.1f}%"],
        ["Working Capital Peak", f"INR {fin_sum.get('working_capital_peak', 0):,.0f}", "Indicative Borrowing Headroom", f"INR {dp.get('borrowing_headroom', 0):,.0f}"],
    ]
    tbl = Table(kpi_data, colWidths=[145, 115, 145, 115])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(tbl)

    # Key Insights & Recommendations
    story.append(Paragraph("2. Key Business Insights & Priority Actions", h2_style))
    for r in recs[:5]:
        story.append(Paragraph(f"<b>[{r['priority']}] {r['title']}</b>", body_style))
        story.append(Paragraph(f"<i>Action:</i> {r['what']} — <i>Impact:</i> {r['financial_impact']}", body_style))
        story.append(Spacer(1, 5))

    # Risks & Banking Note
    story.append(Paragraph("3. Major Risks & Working Capital Notes", h2_style))
    story.append(Paragraph(
        f"• <b>Stockout Risk:</b> {inv_sum.get('skus_stockout_risk', 0)} SKUs face stockout risk without timely PO release.<br/>"
        f"• <b>Excess & Aged Exposure:</b> INR {inv_sum.get('excess_inventory_value', 0):,.0f} excess inventory and INR {inv_sum.get('aged_inventory_value', 0):,.0f} aged inventory (>120 days).<br/>"
        f"• <b>Banking Disclaimer:</b> {dp.get('disclaimer', 'Illustrative planning estimate only.')}",
        body_style,
    ))

    doc.build(story)
    return buf.getvalue()
