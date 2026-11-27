"""
RetailPlan AI — FastAPI Application Entrypoint.
Provides session-isolated REST APIs for Demand Forecasting, Event Planning,
Inventory Planning, MILP Procurement Optimization, Working Capital & Drawing Power,
Scenario Studio, Explainable Recommendations, and Excel/PDF Exports.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional
import pandas as pd
from fastapi import FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import io

from app.data_generator import create_blank_template, export_workbook
from app.data_validation import parse_excel_upload, validate_tables
from app.event_planner import evaluate_event_plan
from app.exporter import export_management_pdf, export_planning_excel
from app.financial_planner import compute_financial_plan
from app.forecasting import generate_forecasts
from app.inventory_planner import compute_inventory_plan
from app.models import (
    BrandingConfig,
    DrawingPowerConfig,
    EventConfig,
    ForecastConfig,
    ForecastOverrideItem,
    InventoryPolicyConfig,
    OptimizationConfig,
    ScenarioCreateRequest,
)
from app.optimizer import optimize_procurement
from app.recommendations import generate_recommendations
from app.session_store import PlanningSession, store

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

app = FastAPI(title="RetailPlan AI", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _get_session(request: Request, x_session_id: Optional[str] = None) -> PlanningSession:
    sid = x_session_id or request.headers.get("X-Session-ID") or request.cookies.get("rp_session_id")
    return store.get_or_create(sid)


def _run_full_pipeline(sess: PlanningSession) -> None:
    if "Historical Sales" not in sess.tables or "SKU Master" not in sess.tables:
        return
    sess.forecast_result = generate_forecasts(
        sess.tables,
        sess.forecast_config,
        overrides=sess.forecast_overrides,
        excluded_indices=sess.excluded_sales_indices,
    )
    sess.event_result = evaluate_event_plan(
        sess.tables,
        sess.forecast_result,
        sess.event_config,
    )
    sess.inventory_result = compute_inventory_plan(
        sess.tables,
        sess.forecast_result,
        sess.inventory_policy,
        event_result=sess.event_result,
        lead_time_buffer_days=sess.optimization_config.lead_time_buffer_days,
    )
    sess.optimization_result = optimize_procurement(
        sess.tables,
        sess.forecast_result,
        sess.inventory_result,
        sess.optimization_config,
    )
    sess.financial_result = compute_financial_plan(
        sess.forecast_result,
        sess.inventory_result,
        sess.optimization_result,
        sess.inventory_policy,
        sess.drawing_power_config,
    )
    sess.recommendations = generate_recommendations(
        sess.forecast_result,
        sess.event_result,
        sess.inventory_result,
        sess.optimization_result,
        sess.financial_result,
    )


def _extract_kpis(sess: PlanningSession) -> Dict[str, Any]:
    fc = (sess.forecast_result or {}).get("summary", {})
    ev = (sess.event_result or {}).get("summary", {})
    inv = (sess.inventory_result or {}).get("summary", {})
    opt = (sess.optimization_result or {}).get("summary", {})
    fin = (sess.financial_result or {}).get("summary", {})
    return {
        "revenue_excl_gst": fin.get("forecasted_revenue_excl_gst", 0),
        "gross_profit": fin.get("gross_profit", 0),
        "gross_margin_pct": fin.get("gross_margin_pct", 0),
        "purchase_expenditure": opt.get("total_po_value", 0),
        "working_capital_req": fin.get("working_capital_peak", 0),
        "closing_inventory": fin.get("closing_inventory_value", 0),
        "expected_stockout_skus": inv.get("skus_stockout_risk", 0),
        "expected_lost_sales": fin.get("estimated_lost_sales", 0),
        "service_level_pct": opt.get("achieved_service_level_pct", 0),
        "excess_inventory": inv.get("excess_inventory_value", 0),
        "discount_budget_util_pct": ev.get("discount_budget_utilization_pct", 0),
        "forecast_units": fc.get("total_forecast_units", 0),
    }


@app.get("/", response_class=HTMLResponse)
def serve_spa() -> HTMLResponse:
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        return HTMLResponse("<h1>RetailPlan AI Backend Running</h1><p>Static UI not found.</p>")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    return {"status": "ok", "product": "RetailPlan AI", "version": "1.0.0"}


@app.post("/api/demo/launch")
def launch_demo(request: Request, response: Response, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    response.set_cookie("rp_session_id", sess.session_id, httponly=True, samesite="lax")
    sess.tables = store.get_demo_tables()
    sess.is_demo = True
    sess.data_source_label = "Synthetic Demo Dataset — Aaravya Botanics (100 SKUs, 24 Months)"
    sess.forecast_config = ForecastConfig()
    sess.event_config = EventConfig()
    sess.inventory_policy = InventoryPolicyConfig()
    sess.optimization_config = OptimizationConfig()
    sess.drawing_power_config = DrawingPowerConfig()
    sess.forecast_overrides = {}
    sess.validation_report = validate_tables(sess.tables)
    _run_full_pipeline(sess)

    # Save Base Case scenario automatically
    sess.scenarios = {
        "Base Case (Diwali Festive Plan)": {
            "name": "Base Case (Diwali Festive Plan)",
            "description": "Baseline statistical forecast + Diwali 2.5x uplift + Balanced MILP procurement",
            "kpis": _extract_kpis(sess),
            "forecast_config": sess.forecast_config.model_dump(),
            "event_config": sess.event_config.model_dump(),
            "inventory_policy": sess.inventory_policy.model_dump(),
            "optimization_config": sess.optimization_config.model_dump(),
        }
    }
    return {
        "session_id": sess.session_id,
        "is_demo": True,
        "data_source_label": sess.data_source_label,
        "validation_summary": {
            "quality_score": sess.validation_report["quality_score"],
            "is_valid": sess.validation_report["is_valid"],
        },
        "kpis": _extract_kpis(sess),
    }


@app.delete("/api/session")
def delete_session_data(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sid = x_session_id or request.cookies.get("rp_session_id")
    if sid:
        store.delete(sid)
    return {"deleted": True, "message": "All session data has been permanently cleared from memory."}


@app.get("/api/session/state")
def get_session_state(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    return {
        "session_id": sess.session_id,
        "has_data": "Historical Sales" in sess.tables,
        "is_demo": sess.is_demo,
        "data_source_label": sess.data_source_label,
        "branding": sess.branding.model_dump(),
        "configs": {
            "forecast": sess.forecast_config.model_dump(),
            "event": sess.event_config.model_dump(),
            "inventory": sess.inventory_policy.model_dump(),
            "optimization": sess.optimization_config.model_dump(),
            "drawing_power": sess.drawing_power_config.model_dump(),
        },
    }


@app.post("/api/settings/branding")
def update_branding(
    cfg: BrandingConfig,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    sess.branding = cfg
    return {"branding": sess.branding.model_dump()}


@app.get("/api/data/sample")
def download_sample_excel() -> FileResponse:
    path = os.path.join(DATA_DIR, "RetailPlan_AI_Sample_D2C_Data.xlsx")
    if not os.path.exists(path):
        from app.data_generator import generate_demo_dataset
        export_workbook(generate_demo_dataset(), path)
    return FileResponse(path, filename="RetailPlan_AI_Sample_D2C_Data.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/data/template")
def download_blank_template() -> FileResponse:
    path = os.path.join(DATA_DIR, "RetailPlan_AI_Blank_Template.xlsx")
    if not os.path.exists(path):
        create_blank_template(path)
    return FileResponse(path, filename="RetailPlan_AI_Blank_Template.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.post("/api/data/upload")
async def upload_excel(
    request: Request,
    file: UploadFile = File(...),
    target_sheet: Optional[str] = Form(default=None),
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    content = await file.read()
    try:
        parsed = parse_excel_upload(content, target_sheet=target_sheet)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse Excel file: {exc}")

    if not parsed:
        raise HTTPException(status_code=400, detail="No recognized RetailPlan AI worksheets found in uploaded workbook.")

    for k, df in parsed.items():
        sess.tables[k] = df
    sess.is_demo = False
    sess.data_source_label = f"Uploaded: {file.filename}"
    sess.validation_report = validate_tables(sess.tables)

    if sess.validation_report["is_valid"]:
        _run_full_pipeline(sess)
        sess.scenarios["Base Case"] = {
            "name": "Base Case",
            "description": "Uploaded data baseline",
            "kpis": _extract_kpis(sess),
            "forecast_config": sess.forecast_config.model_dump(),
            "event_config": sess.event_config.model_dump(),
            "inventory_policy": sess.inventory_policy.model_dump(),
            "optimization_config": sess.optimization_config.model_dump(),
        }

    return {
        "session_id": sess.session_id,
        "sheets_loaded": list(parsed.keys()),
        "validation_report": sess.validation_report,
        "pipeline_executed": sess.validation_report["is_valid"],
    }


@app.get("/api/data/validation")
def get_validation_report(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.tables:
        return {"has_data": False, "validation_report": None}
    if not sess.validation_report:
        sess.validation_report = validate_tables(sess.tables)
    return {"has_data": True, "validation_report": sess.validation_report}


@app.get("/api/overview")
def get_executive_overview(
    request: Request,
    category: Optional[str] = Query(default=None),
    channel: Optional[str] = Query(default=None),
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.forecast_result:
        return {"has_data": False}

    sales_df = sess.tables["Historical Sales"]
    if category and category != "All":
        sales_df = sales_df[sales_df["Category"] == category]
    if channel and channel != "All":
        sales_df = sales_df[sales_df["Sales channel"] == channel]

    hist_rev = float(sales_df["Net sales value excluding GST"].sum()) if "Net sales value excluding GST" in sales_df.columns else 0.0

    # Channel breakdown
    ch_df = sess.tables["Historical Sales"]
    if category and category != "All":
        ch_df = ch_df[ch_df["Category"] == category]
    channel_breakdown = (
        ch_df.groupby("Sales channel")
        .agg(
            revenue=("Net sales value excluding GST", "sum") if "Net sales value excluding GST" in ch_df.columns else ("Net units sold", "sum"),
            units=("Net units sold", "sum"),
        )
        .reset_index()
        .to_dict("records")
    )

    fc_skus = sess.forecast_result["sku_forecasts"]
    if category and category != "All":
        fc_skus = [r for r in fc_skus if r["category"] == category]

    return {
        "has_data": True,
        "is_demo": sess.is_demo,
        "data_source_label": sess.data_source_label,
        "kpis": {
            **_extract_kpis(sess),
            "historical_revenue_excl_gst": round(hist_rev, 2),
            "current_inventory_value": sess.inventory_result["summary"]["opening_inventory_value"],
            "aged_inventory_value": sess.inventory_result["summary"]["aged_inventory_value"],
            "inventory_turnover": sess.financial_result["summary"]["inventory_turnover"],
            "dio_days": sess.financial_result["summary"]["dio_days"],
            "skus_excess": sess.inventory_result["summary"]["skus_excess"],
        },
        "historical_series": sess.forecast_result["historical_series"][-90:],
        "forecast_series": sess.forecast_result["forecast_series"],
        "category_summary": sess.forecast_result["category_summary"],
        "channel_breakdown": channel_breakdown,
        "inventory_projection": sess.inventory_result["weekly_projection"],
        "weekly_cashflow": sess.financial_result["weekly_cashflow"],
        "po_calendar": (sess.optimization_result or {}).get("recommendations", [])[:15],
        "categories": sorted(list({r["category"] for r in sess.forecast_result["sku_forecasts"]})),
        "channels": sorted(list(sess.tables["Historical Sales"]["Sales channel"].unique().tolist())),
    }


@app.get("/api/forecast")
def get_forecast(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.forecast_result:
        return {"has_data": False}
    return {"has_data": True, "config": sess.forecast_config.model_dump(), "result": sess.forecast_result}


@app.post("/api/forecast/run")
def run_forecast(
    cfg: ForecastConfig,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.tables:
        raise HTTPException(status_code=400, detail="Load demo data or upload Excel first.")
    sess.forecast_config = cfg
    _run_full_pipeline(sess)
    return {"config": cfg.model_dump(), "result": sess.forecast_result, "kpis": _extract_kpis(sess)}


@app.post("/api/forecast/override")
def override_forecast(
    item: ForecastOverrideItem,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.tables:
        raise HTTPException(status_code=400, detail="No dataset loaded.")
    sess.forecast_overrides[item.sku_id] = item.model_dump()
    _run_full_pipeline(sess)
    return {"overrides": sess.forecast_overrides, "result": sess.forecast_result}


@app.get("/api/event")
def get_event(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.event_result:
        return {"has_data": False}
    return {"has_data": True, "config": sess.event_config.model_dump(), "result": sess.event_result}


@app.post("/api/event/run")
def run_event(
    cfg: EventConfig,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.forecast_result:
        raise HTTPException(status_code=400, detail="Run forecast first.")
    sess.event_config = cfg
    _run_full_pipeline(sess)
    return {"config": cfg.model_dump(), "result": sess.event_result, "kpis": _extract_kpis(sess)}


@app.get("/api/inventory")
def get_inventory(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.inventory_result:
        return {"has_data": False}
    return {"has_data": True, "config": sess.inventory_policy.model_dump(), "result": sess.inventory_result}


@app.post("/api/inventory/run")
def run_inventory(
    cfg: InventoryPolicyConfig,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.forecast_result:
        raise HTTPException(status_code=400, detail="Run forecast first.")
    sess.inventory_policy = cfg
    _run_full_pipeline(sess)
    return {"config": cfg.model_dump(), "result": sess.inventory_result, "kpis": _extract_kpis(sess)}


@app.get("/api/optimize")
def get_optimization(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.optimization_result:
        return {"has_data": False}
    return {"has_data": True, "config": sess.optimization_config.model_dump(), "result": sess.optimization_result}


@app.post("/api/optimize/run")
def run_optimization(
    cfg: OptimizationConfig,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.inventory_result:
        raise HTTPException(status_code=400, detail="Run inventory plan first.")
    sess.optimization_config = cfg
    sess.optimization_result = optimize_procurement(sess.tables, sess.forecast_result, sess.inventory_result, cfg)
    sess.financial_result = compute_financial_plan(sess.forecast_result, sess.inventory_result, sess.optimization_result, sess.inventory_policy, sess.drawing_power_config)
    sess.recommendations = generate_recommendations(sess.forecast_result, sess.event_result, sess.inventory_result, sess.optimization_result, sess.financial_result)
    return {"config": cfg.model_dump(), "result": sess.optimization_result, "financial": sess.financial_result, "kpis": _extract_kpis(sess)}


@app.get("/api/financial")
def get_financial(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.financial_result:
        return {"has_data": False}
    return {"has_data": True, "config": sess.drawing_power_config.model_dump(), "result": sess.financial_result}


@app.post("/api/financial/run")
def run_financial(
    cfg: DrawingPowerConfig,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.optimization_result:
        raise HTTPException(status_code=400, detail="No optimization result available.")
    sess.drawing_power_config = cfg
    sess.financial_result = compute_financial_plan(sess.forecast_result, sess.inventory_result, sess.optimization_result, sess.inventory_policy, cfg)
    sess.recommendations = generate_recommendations(sess.forecast_result, sess.event_result, sess.inventory_result, sess.optimization_result, sess.financial_result)
    return {"config": cfg.model_dump(), "result": sess.financial_result}


@app.get("/api/recommendations")
def get_recommendations(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    return {"recommendations": sess.recommendations}


@app.get("/api/scenarios")
def list_scenarios(request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    return {"scenarios": list(sess.scenarios.values()), "active_kpis": _extract_kpis(sess)}


@app.post("/api/scenarios/run-and-save")
def run_and_save_scenario(
    req: ScenarioCreateRequest,
    request: Request,
    x_session_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    if not sess.tables:
        raise HTTPException(status_code=400, detail="Load dataset first.")
    sess.forecast_config = req.forecast_config
    if req.event_config:
        sess.event_config = req.event_config
    sess.inventory_policy = req.inventory_policy
    sess.optimization_config = req.optimization_config
    sess.drawing_power_config = req.drawing_power_config
    _run_full_pipeline(sess)

    kpis = _extract_kpis(sess)
    scen = {
        "name": req.name,
        "description": req.description,
        "kpis": kpis,
        "forecast_config": sess.forecast_config.model_dump(),
        "event_config": sess.event_config.model_dump(),
        "inventory_policy": sess.inventory_policy.model_dump(),
        "optimization_config": sess.optimization_config.model_dump(),
    }
    sess.scenarios[req.name] = scen
    return {"scenario": scen, "scenarios": list(sess.scenarios.values()), "optimization_status": sess.optimization_result.get("status")}


@app.delete("/api/scenarios/{name}")
def delete_scenario(name: str, request: Request, x_session_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    sess = _get_session(request, x_session_id)
    sess.scenarios.pop(name, None)
    return {"scenarios": list(sess.scenarios.values())}


@app.get("/api/export/excel")
def download_excel_report(
    request: Request,
    scenario_name: str = Query(default="Active Plan"),
    x_session_id: Optional[str] = Header(default=None),
) -> StreamingResponse:
    sess = _get_session(request, x_session_id)
    if not sess.forecast_result:
        raise HTTPException(status_code=400, detail="No active plan to export.")
    data = export_planning_excel(
        {
            "brand_name": sess.branding.client_brand,
            "forecast_result": sess.forecast_result,
            "event_result": sess.event_result,
            "inventory_result": sess.inventory_result,
            "optimization_result": sess.optimization_result,
            "financial_result": sess.financial_result,
            "scenarios": sess.scenarios,
        },
        scenario_name=scenario_name,
    )
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="RetailPlan_AI_Integrated_Plan.xlsx"'},
    )


@app.get("/api/export/pdf")
def download_pdf_report(
    request: Request,
    scenario_name: str = Query(default="Active Plan"),
    x_session_id: Optional[str] = Header(default=None),
) -> StreamingResponse:
    sess = _get_session(request, x_session_id)
    if not sess.forecast_result:
        raise HTTPException(status_code=400, detail="No active plan to export.")
    data = export_management_pdf(
        {
            "product_name": sess.branding.product_name,
            "brand_name": sess.branding.client_brand,
            "forecast_result": sess.forecast_result,
            "event_result": sess.event_result,
            "inventory_result": sess.inventory_result,
            "optimization_result": sess.optimization_result,
            "financial_result": sess.financial_result,
            "recommendations": sess.recommendations,
        },
        scenario_name=scenario_name,
    )
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="RetailPlan_AI_Management_Summary.pdf"'},
    )
