"""
Comprehensive Functional, Numerical, Edge-Case & Session Isolation Test Suite
for RetailPlan AI.
"""
from __future__ import annotations

import os
import sys
import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app
from app.data_generator import generate_demo_dataset
from app.data_validation import validate_tables
from app.forecasting import generate_forecasts
from app.inventory_planner import compute_inventory_plan
from app.optimizer import optimize_procurement
from app.models import ForecastConfig, InventoryPolicyConfig, OptimizationConfig

client = TestClient(app)


def test_health_and_downloads():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    r_tpl = client.get("/api/data/template")
    assert r_tpl.status_code == 200
    assert len(r_tpl.content) > 5000

    r_smp = client.get("/api/data/sample")
    assert r_smp.status_code == 200
    assert len(r_smp.content) > 100000


def test_demo_launch_and_end_to_end_pipeline():
    sid = "test-session-demo-1"
    r = client.post("/api/demo/launch", headers={"X-Session-ID": sid})
    assert r.status_code == 200
    body = r.json()
    assert body["is_demo"] is True
    assert body["validation_summary"]["is_valid"] is True
    assert body["kpis"]["revenue_excl_gst"] > 0
    assert body["kpis"]["purchase_expenditure"] > 0

    # Overview
    ov = client.get("/api/overview", headers={"X-Session-ID": sid})
    assert ov.status_code == 200
    assert ov.json()["has_data"] is True

    # Forecast override & freeze
    ov_res = client.post(
        "/api/forecast/override",
        headers={"X-Session-ID": sid},
        json={"sku_id": "AB-SKI-001", "multiplier": 1.25, "frozen": True},
    )
    assert ov_res.status_code == 200

    # Event planning
    ev_res = client.post(
        "/api/event/run",
        headers={"X-Session-ID": sid},
        json={"event_name": "Diwali Test", "daily_uplift_mult": 2.8, "discount_pct": 22.0},
    )
    assert ev_res.status_code == 200
    assert ev_res.json()["result"]["summary"]["incremental_units"] > 0

    # Scenario run & save
    sc_res = client.post(
        "/api/scenarios/run-and-save",
        headers={"X-Session-ID": sid},
        json={
            "name": "WC Cap 25L",
            "optimization_config": {"strategy": "working_capital", "max_procurement_budget": 2500000, "min_service_level": 0.80},
        },
    )
    assert sc_res.status_code == 200
    assert len(sc_res.json()["scenarios"]) >= 2

    # Exports
    ex_xl = client.get("/api/export/excel?scenario_name=Test", headers={"X-Session-ID": sid})
    assert ex_xl.status_code == 200
    assert len(ex_xl.content) > 5000

    ex_pdf = client.get("/api/export/pdf?scenario_name=Test", headers={"X-Session-ID": sid})
    assert ex_pdf.status_code == 200
    assert ex_pdf.content[:4] == b"%PDF"


def test_session_isolation_and_deletion():
    s1 = "user-a-isolated"
    s2 = "user-b-isolated"
    client.post("/api/demo/launch", headers={"X-Session-ID": s1})
    r1 = client.get("/api/session/state", headers={"X-Session-ID": s1})
    r2 = client.get("/api/session/state", headers={"X-Session-ID": s2})
    assert r1.json()["has_data"] is True
    assert r2.json()["has_data"] is False

    client.delete("/api/session", headers={"X-Session-ID": s1})
    r1_after = client.get("/api/session/state", headers={"X-Session-ID": s1})
    assert r1_after.json()["has_data"] is False


def test_inventory_numerical_reconciliation():
    tables = generate_demo_dataset(months=6, seed=7)
    fc = generate_forecasts(tables, ForecastConfig(horizon_days=60))
    inv = compute_inventory_plan(tables, fc, InventoryPolicyConfig())
    for p in inv["sku_plans"]:
        lhs = p["opening_inventory"] + p["scheduled_inbound"] + p["saleable_returns"] - p["served_consumption"]
        rhs = p["projected_closing"]
        assert abs(lhs - rhs) <= 1.0, f"Reconciliation failed for {p['sku_id']}: {lhs} != {rhs}"


def test_infeasible_budget_diagnostics():
    tables = generate_demo_dataset(months=6, seed=9)
    fc = generate_forecasts(tables, ForecastConfig(horizon_days=60))
    inv = compute_inventory_plan(tables, fc, InventoryPolicyConfig())
    opt = optimize_procurement(
        tables,
        fc,
        inv,
        OptimizationConfig(max_procurement_budget=100.0, min_service_level=0.98),
    )
    assert opt["status"] == "infeasible"
    assert len(opt["diagnostics"]) >= 1
    assert len(opt["suggested_relaxations"]) >= 1


def test_edge_cases_zero_sales_and_negative_inventory():
    tables = generate_demo_dataset(months=4, seed=11)
    # Inject negative inventory and zero sales for a SKU
    tables["Inventory"].loc[0, "Available inventory"] = -25
    target_sku = tables["SKU Master"].loc[0, "SKU ID"]
    tables["Historical Sales"].loc[tables["Historical Sales"]["SKU ID"] == target_sku, "Net units sold"] = 0

    val = validate_tables(tables)
    assert val["reconciliation_stats"]["negative_inventory_rows"] >= 1

    fc = generate_forecasts(tables, ForecastConfig(horizon_days=30))
    inv = compute_inventory_plan(tables, fc, InventoryPolicyConfig())
    row = next(r for r in inv["sku_plans"] if r["sku_id"] == target_sku)
    assert row["opening_inventory"] >= 0
