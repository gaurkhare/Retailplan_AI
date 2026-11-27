from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class BrandingConfig(BaseModel):
    product_name: str = "RetailPlan AI"
    client_brand: str = "Aaravya Botanics"
    tagline: str = "Scientific Demand, Inventory & Procurement Intelligence"
    primary_color: str = "#4F46E5"
    currency_symbol: str = "₹"


class ForecastConfig(BaseModel):
    horizon_days: int = Field(default=90, ge=7, le=365)
    granularity: str = Field(default="weekly")  # daily | weekly | monthly
    method: str = Field(default="auto")  # auto | seasonal_naive | moving_average | exp_smoothing | holt_winters | sarima | croston | ml_gbm
    growth_override_pct: float = Field(default=0.0, ge=-50.0, le=200.0)
    adjust_stockouts: bool = True
    saleable_return_rate: float = Field(default=0.65, ge=0.0, le=1.0)
    scenario_band: str = Field(default="base")  # low | base | high
    new_sku_launch_qty: int = Field(default=300, ge=0)
    cannibalization_pct: float = Field(default=5.0, ge=0.0, le=50.0)


class EventConfig(BaseModel):
    event_id: str = "EVT-CUSTOM"
    event_name: str = "Diwali Mega Festive Sale 2026"
    start_date: str = "2026-11-12"
    end_date: str = "2026-11-22"
    pre_event_days: int = Field(default=3, ge=0, le=14)
    post_event_days: int = Field(default=3, ge=0, le=14)
    sales_channel: str = "All"
    applicable_scope: str = "All"  # All | Category | SKU ID
    daily_uplift_mult: float = Field(default=2.5, ge=1.0, le=10.0)
    discount_pct: float = Field(default=25.0, ge=0.0, le=80.0)
    discount_budget: float = Field(default=3500000.0, ge=0.0)
    marketing_budget: float = Field(default=1100000.0, ge=0.0)
    sales_target_revenue: float = Field(default=18000000.0, ge=0.0)
    max_stockout_pct: float = Field(default=5.0, ge=0.0, le=50.0)
    min_gross_margin_pct: float = Field(default=42.0, ge=0.0, le=90.0)
    target_inbound_date: str = "2026-11-08"
    use_elasticity: bool = False  # Prevents double counting with manual uplift


class InventoryPolicyConfig(BaseModel):
    policy_type: str = "cycle_service_level"  # cycle_service_level | unit_fill_rate | days_of_coverage
    target_service_level: float = Field(default=0.95, ge=0.50, le=0.999)
    target_fill_rate: float = Field(default=0.98, ge=0.50, le=0.999)
    target_coverage_days: int = Field(default=30, ge=7, le=180)
    max_coverage_days: int = Field(default=90, ge=15, le=365)
    aging_threshold_days: int = Field(default=120, ge=30, le=365)
    holding_cost_annual_pct: float = Field(default=0.22, ge=0.05, le=0.60)
    return_rate_override: Optional[float] = Field(default=None, ge=0.0, le=0.5)


class OptimizationWeights(BaseModel):
    margin: float = 0.25
    procurement_cost: float = 0.20
    holding_cost: float = 0.15
    lost_sales: float = 0.25
    excess_inventory: float = 0.10
    working_capital: float = 0.05


class LockedDecision(BaseModel):
    sku_id: str
    vendor_id: str
    quantity: int


class OptimizationConfig(BaseModel):
    strategy: str = "balanced"  # balanced | growth | profitability | working_capital | service_level | custom
    weights: OptimizationWeights = Field(default_factory=OptimizationWeights)
    max_procurement_budget: Optional[float] = None
    max_working_capital: Optional[float] = None
    min_service_level: float = Field(default=0.90, ge=0.50, le=0.999)
    max_closing_inventory_days: Optional[int] = Field(default=75, ge=15, le=365)
    lead_time_buffer_days: int = Field(default=0, ge=-5, le=30)
    vendor_capacity_scale: float = Field(default=1.0, ge=0.2, le=3.0)
    vendor_reliability_override: Optional[float] = Field(default=None, ge=0.5, le=1.0)
    enforce_moq: bool = True
    enforce_lot_size: bool = True
    enforce_vendor_capacity: bool = True
    locked_decisions: List[LockedDecision] = Field(default_factory=list)


class DrawingPowerConfig(BaseModel):
    inventory_margin_pct: float = Field(default=25.0, ge=0.0, le=80.0)
    aging_exclusion_days: int = Field(default=120, ge=30, le=365)
    eligible_receivables: float = Field(default=1850000.0, ge=0.0)
    receivables_margin_pct: float = Field(default=25.0, ge=0.0, le=80.0)
    creditor_deduction_pct: float = Field(default=100.0, ge=0.0, le=100.0)
    sanctioned_od_limit: float = Field(default=15000000.0, ge=0.0)
    current_utilization: float = Field(default=8200000.0, ge=0.0)
    channel_settlement_days: int = Field(default=7, ge=0, le=60)


class ScenarioCreateRequest(BaseModel):
    name: str
    description: str = ""
    forecast_config: ForecastConfig = Field(default_factory=ForecastConfig)
    event_config: Optional[EventConfig] = None
    inventory_policy: InventoryPolicyConfig = Field(default_factory=InventoryPolicyConfig)
    optimization_config: OptimizationConfig = Field(default_factory=OptimizationConfig)
    drawing_power_config: DrawingPowerConfig = Field(default_factory=DrawingPowerConfig)


class ForecastOverrideItem(BaseModel):
    sku_id: str
    multiplier: float = Field(default=1.0, ge=0.0, le=10.0)
    fixed_total_units: Optional[float] = None
    frozen: bool = False
    note: str = ""
