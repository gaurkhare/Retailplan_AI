import React, { useEffect, useRef, useState } from "react";
import htm from "htm";
import { apiFetch, formatINR, formatNum, formatPct } from "./api.js";

const html = htm.bind(React.createElement);

function ChartCanvas({ id, type, data, options, height = 260 }) {
  const canvasRef = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    if (!canvasRef.current || !window.Chart) return;
    if (chartRef.current) {
      chartRef.current.destroy();
    }
    const ctx = canvasRef.current.getContext("2d");
    chartRef.current = new window.Chart(ctx, {
      type,
      data,
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } },
        },
        ...options,
      },
    });
    return () => {
      if (chartRef.current) chartRef.current.destroy();
    };
  }, [type, JSON.stringify(data), JSON.stringify(options)]);

  return html`
    <div style=${{ height: `${height}px`, position: "relative" }}>
      <canvas ref=${canvasRef} id=${id}></canvas>
    </div>
  `;
}

function KpiCard({ label, value, sub, badge, tone = "slate" }) {
  const toneColors = {
    slate: "text-slate-900",
    indigo: "text-indigo-700",
    emerald: "text-emerald-700",
    amber: "text-amber-700",
    rose: "text-rose-700",
  };
  return html`
    <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm hover:shadow transition">
      <div class="flex items-center justify-between gap-2">
        <span class="text-xs font-medium text-slate-500">${label}</span>
        ${badge && html`<span class="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">${badge}</span>`}
      </div>
      <div class=${`text-xl font-bold mt-1.5 tabular-nums ${toneColors[tone] || toneColors.slate}`}>${value}</div>
      ${sub && html`<div class="text-[11px] text-slate-500 mt-1 truncate">${sub}</div>`}
    </div>
  `;
}

// 1. EXECUTIVE OVERVIEW
export function ExecutiveOverviewView({ refreshTick, notify, setActiveTab }) {
  const [data, setData] = useState(null);
  const [category, setCategory] = useState("All");
  const [channel, setChannel] = useState("All");

  useEffect(() => {
    apiFetch(`/api/overview?category=${encodeURIComponent(category)}&channel=${encodeURIComponent(channel)}`)
      .then(setData)
      .catch((e) => notify(e.message, "error"));
  }, [refreshTick, category, channel, notify]);

  if (!data || !data.has_data) return html`<div class="text-sm text-slate-500">Loading executive overview...</div>`;
  const k = data.kpis;

  const salesChartData = {
    labels: [
      ...data.historical_series.slice(-30).map((d) => d.date.slice(5)),
      ...data.forecast_series.map((d) => d.date.slice(5)),
    ],
    datasets: [
      {
        label: "Historical Units",
        data: [...data.historical_series.slice(-30).map((d) => d.units), ...data.forecast_series.map(() => null)],
        borderColor: "#64748B",
        backgroundColor: "rgba(100,116,139,0.1)",
        tension: 0.25,
        pointRadius: 1.5,
      },
      {
        label: "Forecasted Units",
        data: [...data.historical_series.slice(-30).map(() => null), ...data.forecast_series.map((d) => d.forecast_units)],
        borderColor: "#4F46E5",
        backgroundColor: "rgba(79,70,229,0.12)",
        fill: true,
        tension: 0.25,
        pointRadius: 2,
      },
    ],
  };

  const catChartData = {
    labels: data.category_summary.map((c) => c.category),
    datasets: [
      {
        label: "Forecasted Revenue (₹)",
        data: data.category_summary.map((c) => c.revenue_excl_gst),
        backgroundColor: ["#4F46E5", "#0EA5E9", "#10B981", "#F59E0B", "#EC4899"],
        borderRadius: 6,
      },
    ],
  };

  const invChartData = {
    labels: data.inventory_projection.map((w) => w.date.slice(5)),
    datasets: [
      { label: "Opening Stock", data: data.inventory_projection.map((w) => w.opening), borderColor: "#0EA5E9", tension: 0.25 },
      { label: "Projected Closing", data: data.inventory_projection.map((w) => w.closing), borderColor: "#10B981", tension: 0.25 },
      { label: "Weekly Demand", data: data.inventory_projection.map((w) => w.demand), borderColor: "#F59E0B", borderDash: [4, 4], tension: 0.25 },
    ],
  };

  const wcChartData = {
    labels: data.weekly_cashflow.map((w) => w.week),
    datasets: [
      { label: "Working Capital Req (₹)", data: data.weekly_cashflow.map((w) => w.working_capital_req), borderColor: "#6366F1", backgroundColor: "rgba(99,102,241,0.12)", fill: true, tension: 0.3 },
      { label: "Vendor Outflow (₹)", data: data.weekly_cashflow.map((w) => w.vendor_outflow), type: "bar", backgroundColor: "#F43F5E", borderRadius: 4 },
    ],
  };

  return html`
    <div class="space-y-6">
      <!-- Filter Bar -->
      <div class="bg-white rounded-xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-4">
        <div class="flex flex-wrap items-center gap-3">
          <div>
            <label class="block text-[11px] font-semibold text-slate-500 uppercase">Category Drill-Down</label>
            <select value=${category} onChange=${(e) => setCategory(e.target.value)} class="mt-1 rounded-lg border border-slate-300 text-sm px-3 py-1.5">
              <option value="All">All Categories</option>
              ${data.categories.map((c) => html`<option key=${c} value=${c}>${c}</option>`)}
            </select>
          </div>
          <div>
            <label class="block text-[11px] font-semibold text-slate-500 uppercase">Channel Drill-Down</label>
            <select value=${channel} onChange=${(e) => setChannel(e.target.value)} class="mt-1 rounded-lg border border-slate-300 text-sm px-3 py-1.5">
              <option value="All">All Channels</option>
              ${data.channels.map((c) => html`<option key=${c} value=${c}>${c}</option>`)}
            </select>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <button onClick=${() => setActiveTab("scenarios")} class="px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold">
            🧪 Open Scenario Studio
          </button>
          <button onClick=${() => setActiveTab("optimize")} class="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold">
            🛒 Review PO Plan
          </button>
        </div>
      </div>

      <!-- KPI Grid -->
      <div class="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-4">
        <${KpiCard} label="Historical Sales (24m)" value=${formatINR(k.historical_revenue_excl_gst, true)} sub="Excl. GST" badge="Actual" />
        <${KpiCard} label="Forecasted Revenue" value=${formatINR(k.revenue_excl_gst, true)} sub=${`${formatNum(k.forecast_units)} units`} badge="Forecast" tone="indigo" />
        <${KpiCard} label="Gross Margin" value=${formatPct(k.gross_margin_pct)} sub=${formatINR(k.gross_profit, true)} tone="emerald" />
        <${KpiCard} label="Current Inventory" value=${formatINR(k.current_inventory_value, true)} sub=${`DIO: ${k.dio_days} days`} />
        <${KpiCard} label="Required Procurement" value=${formatINR(k.purchase_expenditure, true)} sub=${`SL: ${formatPct(k.service_level_pct)}`} badge="Optimized" tone="indigo" />
        <${KpiCard} label="Projected Closing Inv" value=${formatINR(k.closing_inventory, true)} sub=${`Turnover: ${k.inventory_turnover}x`} />
        <${KpiCard} label="Working Capital Peak" value=${formatINR(k.working_capital_req, true)} sub="Net cash + inventory" tone="amber" />
        <${KpiCard} label="Stockout Risk SKUs" value=${k.expected_stockout_skus} sub=${`Lost sales: ${formatINR(k.expected_lost_sales, true)}`} tone="rose" />
        <${KpiCard} label="Excess Inventory" value=${formatINR(k.excess_inventory, true)} sub=${`${k.skus_excess} SKUs >90d`} tone="amber" />
        <${KpiCard} label="Aged Inventory (>120d)" value=${formatINR(k.aged_inventory_value, true)} sub="DP exclusion risk" tone="rose" />
        <${KpiCard} label="Days of Inventory" value=${`${k.dio_days} d`} sub="Annualized COGS basis" />
        <${KpiCard} label="Promo Budget Used" value=${formatPct(k.discount_budget_util_pct)} sub="Active festive plan" />
      </div>

      <!-- Charts Row 1 -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 class="font-semibold text-sm text-slate-800 mb-3">Actual vs Forecasted Demand (Units)</h3>
          <${ChartCanvas} id="ovSalesChart" type="line" data=${salesChartData} />
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 class="font-semibold text-sm text-slate-800 mb-3">Forecasted Revenue by Category (₹ Excl. GST)</h3>
          <${ChartCanvas} id="ovCatChart" type="bar" data=${catChartData} />
        </div>
      </div>

      <!-- Charts Row 2 -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 class="font-semibold text-sm text-slate-800 mb-3">Inventory Movement Projection (Units)</h3>
          <${ChartCanvas} id="ovInvChart" type="line" data=${invChartData} />
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 class="font-semibold text-sm text-slate-800 mb-3">Working Capital & Vendor Cash Outflow (₹)</h3>
          <${ChartCanvas} id="ovWcChart" type="line" data=${wcChartData} />
        </div>
      </div>

      <!-- PO Release Calendar Preview -->
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div class="flex items-center justify-between mb-3">
          <h3 class="font-semibold text-sm text-slate-800">Upcoming Purchase Order Release Calendar (Top Priority)</h3>
          <button onClick=${() => setActiveTab("optimize")} class="text-xs font-semibold text-indigo-600 hover:underline">View Full PO Schedule →</button>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-xs text-left">
            <thead class="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th class="px-3 py-2">SKU</th>
                <th class="px-3 py-2">Vendor</th>
                <th class="px-3 py-2">Release Date</th>
                <th class="px-3 py-2">Expected Inbound</th>
                <th class="px-3 py-2 text-right">Qty</th>
                <th class="px-3 py-2 text-right">PO Value</th>
                <th class="px-3 py-2">Priority</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${data.po_calendar.slice(0, 8).map((r) => html`
                <tr key=${`${r.sku_id}-${r.vendor_id}`} class="hover:bg-slate-50">
                  <td class="px-3 py-2 font-medium">${r.sku_id} <span class="text-slate-400 font-normal">${r.sku_name.slice(0, 26)}</span></td>
                  <td class="px-3 py-2">${r.vendor_name}</td>
                  <td class="px-3 py-2 tabular-nums">${r.po_release_date}</td>
                  <td class="px-3 py-2 tabular-nums">${r.expected_inbound_date}</td>
                  <td class="px-3 py-2 text-right tabular-nums font-semibold">${formatNum(r.recommended_qty)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatINR(r.total_po_value)}</td>
                  <td class="px-3 py-2">
                    <span class=${`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      r.priority === "Critical" ? "bg-rose-100 text-rose-700" : r.priority === "High" ? "bg-amber-100 text-amber-700" : "bg-slate-100 text-slate-700"
                    }`}>${r.priority}</span>
                  </td>
                </tr>
              `)}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// 2. DATA MANAGEMENT
export function DataManagementView({ refreshTick, onDataLoaded, notify }) {
  const [valReport, setValReport] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [targetSheet, setTargetSheet] = useState("");

  useEffect(() => {
    apiFetch("/api/data/validation").then((res) => setValReport(res.validation_report)).catch(() => {});
  }, [refreshTick]);

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (targetSheet) fd.append("target_sheet", targetSheet);
      const res = await apiFetch("/api/data/upload", { method: "POST", body: fd });
      setValReport(res.validation_report);
      onDataLoaded();
      notify(`Loaded ${res.sheets_loaded.length} worksheet(s) from ${file.filename || file.name}.`, "success");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setUploading(false);
    }
  };

  return html`
    <div class="space-y-6 max-w-6xl">
      <div class="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 class="text-base font-bold text-slate-900">Guided Excel Data Integration</h2>
            <p class="text-xs text-slate-500 mt-1">
              Upload a single 6-sheet Excel workbook (<code>.xlsx</code>) or individual worksheets. Required vs optional fields are validated automatically.
            </p>
          </div>
          <div class="flex flex-wrap gap-2">
            <a href="/api/data/template" class="px-3.5 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700">
              ⬇ Download Blank Template (.xlsx)
            </a>
            <a href="/api/data/sample" class="px-3.5 py-2 rounded-lg border border-indigo-200 bg-indigo-50 hover:bg-indigo-100 text-xs font-semibold text-indigo-700">
              ⬇ Download 100-SKU Sample Workbook
            </a>
          </div>
        </div>

        <div class="mt-5 grid grid-cols-1 md:grid-cols-3 gap-4 items-end border-t border-slate-100 pt-5">
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1">Upload Mode (Optional Single-Sheet Override)</label>
            <select value=${targetSheet} onChange=${(e) => setTargetSheet(e.target.value)} class="w-full rounded-lg border border-slate-300 text-sm px-3 py-2">
              <option value="">Auto-detect Multi-Sheet Workbook</option>
              <option value="Historical Sales">Single Sheet: Historical Sales</option>
              <option value="Inventory">Single Sheet: Inventory</option>
              <option value="Purchase Order History">Single Sheet: Purchase Order History</option>
              <option value="SKU Master">Single Sheet: SKU Master</option>
              <option value="Vendor Master">Single Sheet: Vendor Master</option>
              <option value="Promotional Calendar">Single Sheet: Promotional Calendar</option>
            </select>
          </div>
          <div class="md:col-span-2">
            <label class="block text-xs font-semibold text-slate-600 mb-1">Select Excel File (.xlsx)</label>
            <input type="file" accept=".xlsx,.xls" onChange=${handleUpload} disabled=${uploading} class="block w-full text-sm text-slate-600 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-indigo-600 file:text-white hover:file:bg-indigo-500" />
          </div>
        </div>
      </div>

      ${valReport && html`
        <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
          <${KpiCard} label="Data Quality Score" value=${`${valReport.quality_score}/100`} tone=${valReport.quality_score >= 85 ? "emerald" : "amber"} />
          <${KpiCard} label="Stockout Observations" value=${formatNum(valReport.reconciliation_stats.stockout_observations)} sub="Censored demand days" />
          <${KpiCard} label="Zero-Sales (In-Stock)" value=${formatNum(valReport.reconciliation_stats.zero_sales_in_stock_observations)} sub="True zero demand" />
          <${KpiCard} label="Unit Mismatches" value=${formatNum(valReport.reconciliation_stats.unit_reconciliation_mismatches)} sub="Gross - Canc - Ret != Net" />
          <${KpiCard} label="Duplicate Rows" value=${formatNum(valReport.reconciliation_stats.duplicate_sales_rows)} sub="Date+SKU+Channel" />
        </div>

        <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 class="font-semibold text-sm text-slate-800 mb-3">Worksheet Coverage & Validation Summary</h3>
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left">
              <thead class="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th class="px-3 py-2">Worksheet</th>
                  <th class="px-3 py-2">Status</th>
                  <th class="px-3 py-2 text-right">Rows</th>
                  <th class="px-3 py-2 text-right">Columns</th>
                  <th class="px-3 py-2">Missing Required</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${Object.entries(valReport.sheet_summaries).map(([sname, s]) => html`
                  <tr key=${sname}>
                    <td class="px-3 py-2 font-semibold">${sname}</td>
                    <td class="px-3 py-2">
                      <span class=${`px-2 py-0.5 rounded-full text-[10px] font-semibold ${s.present ? "bg-emerald-100 text-emerald-700" : "bg-rose-100 text-rose-700"}`}>
                        ${s.present ? "Loaded" : "Missing"}
                      </span>
                    </td>
                    <td class="px-3 py-2 text-right tabular-nums">${formatNum(s.rows)}</td>
                    <td class="px-3 py-2 text-right tabular-nums">${s.cols}</td>
                    <td class="px-3 py-2 text-rose-600">${(s.missing_required || []).join(", ") || "None"}</td>
                  </tr>
                `)}
              </tbody>
            </table>
          </div>
          ${(valReport.warnings?.length > 0 || valReport.errors?.length > 0) && html`
            <div class="mt-4 space-y-2">
              ${valReport.errors.map((er, i) => html`<div key=${`e-${i}`} class="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800"><b>Error (${er.sheet}):</b> ${er.message}</div>`)}
              ${valReport.warnings.map((w, i) => html`<div key=${`w-${i}`} class="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800"><b>Warning (${w.sheet}):</b> ${w.message}</div>`)}
            </div>
          `}
        </div>
      `}
    </div>
  `;
}

// 3. DEMAND FORECASTING
export function DemandForecastingView({ refreshTick, onUpdated, notify }) {
  const [state, setState] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [search, setSearch] = useState("");
  const [catFilter, setCatFilter] = useState("All");
  const [running, setRunning] = useState(false);

  useEffect(() => {
    apiFetch("/api/forecast").then((res) => {
      if (res.has_data) {
        setState(res.result);
        setCfg(res.config);
      }
    });
  }, [refreshTick]);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await apiFetch("/api/forecast/run", { method: "POST", body: JSON.stringify(cfg) });
      setState(res.result);
      onUpdated();
      notify("Demand forecast recalculated across all SKUs.", "success");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setRunning(false);
    }
  };

  const handleOverride = async (sku_id, multiplier, frozen) => {
    try {
      const res = await apiFetch("/api/forecast/override", {
        method: "POST",
        body: JSON.stringify({ sku_id, multiplier: Number(multiplier), frozen }),
      });
      setState(res.result);
      onUpdated();
      notify(`Updated override for ${sku_id}`, "success");
    } catch (e) {
      notify(e.message, "error");
    }
  };

  if (!state || !cfg) return html`<div class="text-sm text-slate-500">Loading forecast engine...</div>`;
  const sum = state.summary;
  const skus = state.sku_forecasts.filter((r) => {
    const matchCat = catFilter === "All" || r.category === catFilter;
    const q = search.toLowerCase();
    const matchQ = !q || r.sku_id.toLowerCase().includes(q) || r.sku_name.toLowerCase().includes(q);
    return matchCat && matchQ;
  });

  const chartData = {
    labels: state.forecast_series.map((d) => d.date),
    datasets: [
      { label: "Final Forecast (Units)", data: state.forecast_series.map((d) => d.forecast_units), borderColor: "#4F46E5", backgroundColor: "rgba(79,70,229,0.1)", fill: true, tension: 0.25 },
      { label: "Statistical Baseline", data: state.forecast_series.map((d) => d.statistical_units), borderColor: "#64748B", borderDash: [4, 4], tension: 0.25 },
      { label: "P90 High Band", data: state.forecast_series.map((d) => d.high_units), borderColor: "#10B981", borderWidth: 1, pointRadius: 0 },
      { label: "P10 Low Band", data: state.forecast_series.map((d) => d.low_units), borderColor: "#F59E0B", borderWidth: 1, pointRadius: 0 },
    ],
  };

  return html`
    <div class="space-y-6">
      <!-- Controls -->
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div class="grid grid-cols-2 md:grid-cols-6 gap-4 items-end">
          <div>
            <label class="block text-xs font-semibold text-slate-600">Horizon (Days)</label>
            <select value=${cfg.horizon_days} onChange=${(e) => setCfg({ ...cfg, horizon_days: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5">
              <option value=${30}>30 Days</option>
              <option value=${60}>60 Days</option>
              <option value=${90}>90 Days (Quarter)</option>
              <option value=${180}>180 Days (Half-Year)</option>
              <option value=${365}>365 Days (Annual)</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Granularity</label>
            <select value=${cfg.granularity} onChange=${(e) => setCfg({ ...cfg, granularity: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5">
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Forecasting Model</label>
            <select value=${cfg.method} onChange=${(e) => setCfg({ ...cfg, method: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5">
              <option value="auto">Auto-Select (Best CV WAPE)</option>
              <option value="holt_winters">Holt-Winters Seasonal</option>
              <option value="sarima">SARIMA</option>
              <option value="ml_gbm">ML Gradient Boosting</option>
              <option value="croston">Croston SBA (Intermittent)</option>
              <option value="exp_smoothing">Exponential Smoothing</option>
              <option value="moving_average">Moving Avg + DOW</option>
              <option value="seasonal_naive">Seasonal Naive</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Growth Override (%)</label>
            <input type="number" value=${cfg.growth_override_pct} onChange=${(e) => setCfg({ ...cfg, growth_override_pct: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Demand Band</label>
            <select value=${cfg.scenario_band} onChange=${(e) => setCfg({ ...cfg, scenario_band: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5">
              <option value="base">Base (P50)</option>
              <option value="low">Low (Conservative)</option>
              <option value="high">High (Upside)</option>
            </select>
          </div>
          <button onClick=${handleRun} disabled=${running} class="py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow">
            ${running ? "Running CV..." : "Re-Run Forecast"}
          </button>
        </div>
      </div>

      <!-- Metrics -->
      <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
        <${KpiCard} label="Net Retained Forecast" value=${formatNum(sum.total_forecast_units)} sub=${`Gross orders: ${formatNum(sum.total_gross_order_units)}`} tone="indigo" />
        <${KpiCard} label="Inventory Consumption" value=${formatNum(sum.total_inventory_consumption_units)} sub="Net + non-saleable returns" />
        <${KpiCard} label="Weighted WAPE (CV)" value=${formatPct(sum.weighted_wape)} sub=${`Skill vs Naive: +${formatPct(sum.avg_skill_vs_naive_pct)}`} tone="emerald" />
        <${KpiCard} label="Revenue (Excl. GST)" value=${formatINR(sum.total_revenue_excl_gst, true)} sub=${`Incl. GST: ${formatINR(sum.total_revenue_incl_gst, true)}`} />
        <${KpiCard} label="Forecast Gross Profit" value=${formatINR(sum.total_gross_profit, true)} sub="Baseline before promo" tone="emerald" />
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 class="font-semibold text-sm text-slate-800 mb-3">Statistical vs Final Forecast with Prediction Intervals</h3>
        <${ChartCanvas} id="fcChart" type="line" data=${chartData} height=${280} />
      </div>

      <!-- SKU Forecast Table -->
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h3 class="font-semibold text-sm text-slate-800">SKU-Level Forecast, Accuracy & Manual Overrides</h3>
          <div class="flex gap-2">
            <input type="text" placeholder="Search SKU..." value=${search} onChange=${(e) => setSearch(e.target.value)} class="rounded-lg border border-slate-300 text-xs px-3 py-1.5" />
            <select value=${catFilter} onChange=${(e) => setCatFilter(e.target.value)} class="rounded-lg border border-slate-300 text-xs px-3 py-1.5">
              <option value="All">All Categories</option>
              ${state.category_summary.map((c) => html`<option key=${c.category} value=${c.category}>${c.category}</option>`)}
            </select>
          </div>
        </div>
        <div class="overflow-x-auto max-h-[420px]">
          <table class="w-full text-xs text-left">
            <thead class="bg-slate-50 text-slate-600 uppercase sticky top-0">
              <tr>
                <th class="px-3 py-2">SKU</th>
                <th class="px-3 py-2">Category</th>
                <th class="px-3 py-2">Model</th>
                <th class="px-3 py-2 text-right">Stat. Units</th>
                <th class="px-3 py-2 text-right">Final Units</th>
                <th class="px-3 py-2 text-right">WAPE</th>
                <th class="px-3 py-2 text-right">Bias</th>
                <th class="px-3 py-2 text-right">Override Mult</th>
                <th class="px-3 py-2 text-center">Freeze</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${skus.slice(0, 60).map((r) => html`
                <tr key=${r.sku_id} class="hover:bg-slate-50">
                  <td class="px-3 py-2">
                    <div class="font-semibold">${r.sku_id}</div>
                    <div class="text-[11px] text-slate-500 truncate max-w-[200px]">${r.sku_name}</div>
                    ${r.assumption_driven && html`<span class="inline-block mt-0.5 px-1.5 py-0.2 bg-amber-100 text-amber-800 rounded text-[10px]">Assumption-Driven (New SKU)</span>`}
                  </td>
                  <td class="px-3 py-2">${r.category}</td>
                  <td class="px-3 py-2"><span class="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[10px] font-medium">${r.method}</span></td>
                  <td class="px-3 py-2 text-right tabular-nums text-slate-500">${formatNum(r.statistical_units)}</td>
                  <td class="px-3 py-2 text-right tabular-nums font-bold ${r.overridden ? "text-indigo-700" : ""}">${formatNum(r.final_units)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatPct(r.wape)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatPct(r.bias_pct)}</td>
                  <td class="px-3 py-2 text-right">
                    <input
                      type="number"
                      step="0.1"
                      min="0.1"
                      max="5"
                      defaultValue=${r.override_multiplier}
                      onBlur=${(e) => {
                        if (Number(e.target.value) !== r.override_multiplier) handleOverride(r.sku_id, e.target.value, r.frozen);
                      }}
                      class="w-16 text-right rounded border border-slate-300 px-1.5 py-0.5 text-xs"
                    />
                  </td>
                  <td class="px-3 py-2 text-center">
                    <input type="checkbox" checked=${r.frozen} onChange=${(e) => handleOverride(r.sku_id, r.override_multiplier, e.target.checked)} />
                  </td>
                </tr>
              `)}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// 4. EVENT PLANNING
export function EventPlanningView({ refreshTick, onUpdated, notify }) {
  const [state, setState] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    apiFetch("/api/event").then((res) => {
      if (res.has_data) {
        setState(res.result);
        setCfg(res.config);
      }
    });
  }, [refreshTick]);

  const applyPreset = (name, start, end, ch, uplift, disc) => {
    setCfg({ ...cfg, event_name: name, start_date: start, end_date: end, sales_channel: ch, daily_uplift_mult: uplift, discount_pct: disc });
  };

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await apiFetch("/api/event/run", { method: "POST", body: JSON.stringify(cfg) });
      setState(res.result);
      onUpdated();
      notify(`Event plan updated for ${cfg.event_name}.`, "success");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setRunning(false);
    }
  };

  if (!state || !cfg) return html`<div class="text-sm text-slate-500">Loading event planner...</div>`;
  const s = state.summary;

  const chartData = {
    labels: state.daily_curve.map((d) => d.date.slice(5)),
    datasets: [
      { label: "Baseline Demand (Units)", data: state.daily_curve.map((d) => d.baseline_units), borderColor: "#64748B", borderDash: [4, 4], tension: 0.25 },
      { label: "Event Demand (Units)", data: state.daily_curve.map((d) => d.event_units), borderColor: "#EC4899", backgroundColor: "rgba(236,72,153,0.12)", fill: true, tension: 0.25 },
    ],
  };

  return html`
    <div class="space-y-6">
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 class="font-bold text-sm text-slate-900">Seasonal & Promotional Event Configuration</h3>
          <div class="flex flex-wrap gap-1.5">
            <button onClick=${() => applyPreset("Diwali Mega Festive Sale 2026", "2026-11-12", "2026-11-22", "All", 2.5, 25)} class="px-2.5 py-1 rounded bg-amber-50 border border-amber-200 text-amber-800 text-xs font-medium">🪔 Diwali Sale</button>
            <button onClick=${() => applyPreset("Amazon Great Indian Festival", "2026-11-10", "2026-11-20", "Amazon India", 2.65, 28)} class="px-2.5 py-1 rounded bg-slate-100 text-slate-700 text-xs font-medium">Amazon GIF</button>
            <button onClick=${() => applyPreset("Nykaa Pink Friday", "2026-11-21", "2026-11-28", "Nykaa", 2.25, 25)} class="px-2.5 py-1 rounded bg-pink-50 text-pink-700 text-xs font-medium">Nykaa Pink Friday</button>
            <button onClick=${() => applyPreset("End of Season Clearance", "2026-12-20", "2026-12-30", "All", 1.9, 30)} class="px-2.5 py-1 rounded bg-slate-100 text-slate-700 text-xs font-medium">EOSS Clearance</button>
          </div>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-6 gap-3 items-end">
          <div class="md:col-span-2">
            <label class="block text-xs font-semibold text-slate-600">Event Name</label>
            <input type="text" value=${cfg.event_name} onChange=${(e) => setCfg({ ...cfg, event_name: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Start Date</label>
            <input type="date" value=${cfg.start_date} onChange=${(e) => setCfg({ ...cfg, start_date: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">End Date</label>
            <input type="date" value=${cfg.end_date} onChange=${(e) => setCfg({ ...cfg, end_date: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Uplift Multiplier (x)</label>
            <input type="number" step="0.1" min="1" max="8" value=${cfg.daily_uplift_mult} onChange=${(e) => setCfg({ ...cfg, daily_uplift_mult: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Discount (%)</label>
            <input type="number" step="1" min="0" max="70" value=${cfg.discount_pct} onChange=${(e) => setCfg({ ...cfg, discount_pct: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
          <div class="flex items-center gap-4 text-xs text-slate-600">
            <label class="flex items-center gap-1.5">
              <input type="checkbox" checked=${cfg.use_elasticity} onChange=${(e) => setCfg({ ...cfg, use_elasticity: e.target.checked })} />
              Use Price Elasticity (${state.elasticity_estimate}) instead of manual uplift (prevents double-counting)
            </label>
            <span class="text-slate-400">· ${state.elasticity_note}</span>
          </div>
          <button onClick=${handleRun} disabled=${running} class="py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow">
            ${running ? "Simulating..." : "Apply Event Plan"}
          </button>
        </div>
      </div>

      <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
        <${KpiCard} label="Incremental Units" value=${`+${formatNum(s.incremental_units)}`} sub=${`Total event: ${formatNum(s.event_units)}`} tone="indigo" />
        <${KpiCard} label="Incremental Revenue" value=${formatINR(s.incremental_revenue, true)} sub=${`Total: ${formatINR(s.event_revenue, true)}`} tone="emerald" />
        <${KpiCard} label="Incremental Gross Profit" value=${formatINR(s.incremental_gross_profit, true)} sub=${`Event Margin: ${formatPct(s.event_gross_margin_pct)}`} tone=${s.margin_guardrail_breached ? "rose" : "emerald"} />
        <${KpiCard} label="Required Additional Stock" value=${formatINR(s.required_procurement_investment, true)} sub=${`${s.skus_at_stockout_risk} SKUs need top-up`} tone="amber" />
        <${KpiCard} label="Discount Budget Used" value=${formatPct(s.discount_budget_utilization_pct)} sub=${formatINR(s.discount_spend, true)} />
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 class="font-semibold text-sm text-slate-800 mb-3">Event Window Demand Surge (${state.window})</h3>
        <${ChartCanvas} id="evChart" type="line" data=${chartData} height=${250} />
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 class="font-semibold text-sm text-slate-800 mb-3">SKUs Requiring Event Inventory Top-Up</h3>
        <div class="overflow-x-auto max-h-[360px]">
          <table class="w-full text-xs text-left">
            <thead class="bg-slate-50 text-slate-600 uppercase sticky top-0">
              <tr>
                <th class="px-3 py-2">SKU</th>
                <th class="px-3 py-2 text-right">Base Units</th>
                <th class="px-3 py-2 text-right">Event Units</th>
                <th class="px-3 py-2 text-right">On-Hand + Transit</th>
                <th class="px-3 py-2 text-right">Required Add'l</th>
                <th class="px-3 py-2 text-right">Procurement Inv.</th>
                <th class="px-3 py-2 text-right">Event Margin</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${state.sku_breakdown.slice(0, 40).map((r) => html`
                <tr key=${r.sku_id} class="hover:bg-slate-50">
                  <td class="px-3 py-2 font-medium">${r.sku_id} <span class="text-slate-400">${r.sku_name.slice(0, 26)}</span></td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(r.baseline_units)}</td>
                  <td class="px-3 py-2 text-right tabular-nums font-semibold">${formatNum(r.event_units)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(r.available_plus_transit)}</td>
                  <td class="px-3 py-2 text-right tabular-nums font-bold text-rose-600">${formatNum(r.required_additional_units)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatINR(r.required_procurement_value)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatPct(r.event_margin_pct)}</td>
                </tr>
              `)}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// 5. INVENTORY PLANNING
export function InventoryPlanningView({ refreshTick, onUpdated, notify }) {
  const [state, setState] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [filterFlag, setFilterFlag] = useState("all");
  const [running, setRunning] = useState(false);

  useEffect(() => {
    apiFetch("/api/inventory").then((res) => {
      if (res.has_data) {
        setState(res.result);
        setCfg(res.config);
      }
    });
  }, [refreshTick]);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await apiFetch("/api/inventory/run", { method: "POST", body: JSON.stringify(cfg) });
      setState(res.result);
      onUpdated();
      notify("Inventory policy & safety stocks recalculated.", "success");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setRunning(false);
    }
  };

  if (!state || !cfg) return html`<div class="text-sm text-slate-500">Loading inventory engine...</div>`;
  const sum = state.summary;
  const rows = state.sku_plans.filter((r) => {
    if (filterFlag === "stockout") return r.flags.stockout_risk;
    if (filterFlag === "immediate") return r.flags.immediate_replenishment;
    if (filterFlag === "excess") return r.flags.excess_inventory;
    if (filterFlag === "aged") return r.flags.aged_inventory;
    if (filterFlag === "expiry") return r.flags.expiry_risk;
    return true;
  });

  return html`
    <div class="space-y-6">
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div class="grid grid-cols-2 md:grid-cols-5 gap-4 items-end">
          <div>
            <label class="block text-xs font-semibold text-slate-600">Inventory Policy</label>
            <select value=${cfg.policy_type} onChange=${(e) => setCfg({ ...cfg, policy_type: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5">
              <option value="cycle_service_level">Cycle Service Level (CSL)</option>
              <option value="unit_fill_rate">Target Unit Fill Rate</option>
              <option value="days_of_coverage">Days of Coverage</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Target CSL / Fill Rate</label>
            <input type="number" step="0.01" min="0.7" max="0.999" value=${cfg.policy_type === "unit_fill_rate" ? cfg.target_fill_rate : cfg.target_service_level} onChange=${(e) => {
              const v = Number(e.target.value);
              setCfg(cfg.policy_type === "unit_fill_rate" ? { ...cfg, target_fill_rate: v } : { ...cfg, target_service_level: v });
            }} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Target Coverage (Days)</label>
            <input type="number" value=${cfg.target_coverage_days} onChange=${(e) => setCfg({ ...cfg, target_coverage_days: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Aging Threshold (Days)</label>
            <input type="number" value=${cfg.aging_threshold_days} onChange=${(e) => setCfg({ ...cfg, aging_threshold_days: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <button onClick=${handleRun} disabled=${running} class="py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow">
            ${running ? "Calculating..." : "Update Inventory Policy"}
          </button>
        </div>
        <p class="text-[11px] text-slate-500 mt-2">
          <b>CSL vs Fill Rate:</b> Cycle Service Level measures the probability of zero stockout during a replenishment cycle; Unit Fill Rate measures the fraction of total unit demand fulfilled from stock.
        </p>
      </div>

      <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
        <${KpiCard} label="Stockout Risk SKUs" value=${sum.skus_stockout_risk} sub="Without new POs" tone="rose" />
        <${KpiCard} label="Immediate PO Needed" value=${sum.skus_immediate_po} sub="Below Reorder Point" tone="amber" />
        <${KpiCard} label="Excess Inventory SKUs" value=${sum.skus_excess} sub=${formatINR(sum.excess_inventory_value, true)} tone="amber" />
        <${KpiCard} label="Aged Stock (>120d)" value=${sum.skus_aged} sub=${formatINR(sum.aged_inventory_value, true)} tone="rose" />
        <${KpiCard} label="Projected Fill Rate" value=${formatPct(sum.projected_unit_fill_rate_pct)} sub=${`Avg DOS: ${sum.avg_days_of_inventory}d`} tone="indigo" />
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h3 class="font-semibold text-sm text-slate-800">SKU Inventory Projection, ABC-XYZ & Stockout Dates</h3>
          <div class="flex flex-wrap gap-1.5">
            ${[
              ["all", "All SKUs"],
              ["stockout", "Stockout Risk"],
              ["immediate", "Immediate PO"],
              ["excess", "Excess Stock"],
              ["aged", "Aged (>120d)"],
              ["expiry", "Expiry Risk"],
            ].map(([id, lbl]) => html`
              <button key=${id} onClick=${() => setFilterFlag(id)} class=${`px-3 py-1 rounded-lg text-xs font-medium ${filterFlag === id ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"}`}>${lbl}</button>
            `)}
          </div>
        </div>
        <div class="overflow-x-auto max-h-[420px]">
          <table class="w-full text-xs text-left">
            <thead class="bg-slate-50 text-slate-600 uppercase sticky top-0">
              <tr>
                <th class="px-3 py-2">SKU</th>
                <th class="px-3 py-2">ABC-XYZ</th>
                <th class="px-3 py-2 text-right">Opening</th>
                <th class="px-3 py-2 text-right">Inbound</th>
                <th class="px-3 py-2 text-right">Demand</th>
                <th class="px-3 py-2 text-right">Safety Stock</th>
                <th class="px-3 py-2 text-right">ROP</th>
                <th class="px-3 py-2 text-right">Closing</th>
                <th class="px-3 py-2 text-right">DOS</th>
                <th class="px-3 py-2">Stockout Date</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${rows.slice(0, 60).map((r) => html`
                <tr key=${r.sku_id} class="hover:bg-slate-50">
                  <td class="px-3 py-2 font-medium">${r.sku_id} <span class="text-slate-400">${r.sku_name.slice(0, 24)}</span></td>
                  <td class="px-3 py-2"><span class="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold text-[10px]">${r.abc_xyz}</span></td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(r.opening_inventory)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(r.scheduled_inbound)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(r.expected_demand)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(r.safety_stock)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(r.reorder_point)}</td>
                  <td class="px-3 py-2 text-right tabular-nums font-semibold">${formatNum(r.projected_closing)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${r.current_dos}d</td>
                  <td class="px-3 py-2">
                    ${r.stockout_date ? html`<span class="px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 font-semibold text-[10px]">${r.stockout_date}</span>` : html`<span class="text-emerald-600 text-[11px]">OK</span>`}
                  </td>
                </tr>
              `)}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// 6. PURCHASE OPTIMIZATION (MILP)
export function PurchaseOptimizationView({ refreshTick, onUpdated, notify }) {
  const [state, setState] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    apiFetch("/api/optimize").then((res) => {
      if (res.has_data) {
        setState(res.result);
        setCfg(res.config);
      }
    });
  }, [refreshTick]);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await apiFetch("/api/optimize/run", { method: "POST", body: JSON.stringify(cfg) });
      setState(res.result);
      onUpdated();
      notify(res.result.status === "optimal" ? "MILP Procurement Plan optimized." : "Optimization infeasible — check constraint diagnostics.", res.result.status === "optimal" ? "success" : "error");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setRunning(false);
    }
  };

  const toggleLock = (rec) => {
    const exists = (cfg.locked_decisions || []).some((l) => l.sku_id === rec.sku_id && l.vendor_id === rec.vendor_id);
    const next = exists
      ? cfg.locked_decisions.filter((l) => !(l.sku_id === rec.sku_id && l.vendor_id === rec.vendor_id))
      : [...(cfg.locked_decisions || []), { sku_id: rec.sku_id, vendor_id: rec.vendor_id, quantity: rec.recommended_qty }];
    setCfg({ ...cfg, locked_decisions: next });
  };

  if (!state || !cfg) return html`<div class="text-sm text-slate-500">Loading MILP optimizer...</div>`;
  const s = state.summary || {};

  return html`
    <div class="space-y-6">
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
        <div class="grid grid-cols-2 md:grid-cols-6 gap-4 items-end">
          <div>
            <label class="block text-xs font-semibold text-slate-600">Optimization Strategy</label>
            <select value=${cfg.strategy} onChange=${(e) => setCfg({ ...cfg, strategy: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5">
              <option value="balanced">Balanced Plan</option>
              <option value="growth">Growth-Focused</option>
              <option value="profitability">Profitability-Focused</option>
              <option value="working_capital">Working Capital-Focused</option>
              <option value="service_level">Service-Level-Focused</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Max PO Budget (₹, optional)</label>
            <input type="number" placeholder="Unlimited" value=${cfg.max_procurement_budget ?? ""} onChange=${(e) => setCfg({ ...cfg, max_procurement_budget: e.target.value ? Number(e.target.value) : null })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Min Service Level (%)</label>
            <input type="number" step="1" min="50" max="99" value=${Math.round(cfg.min_service_level * 100)} onChange=${(e) => setCfg({ ...cfg, min_service_level: Number(e.target.value) / 100 })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Lead-Time Buffer (Days)</label>
            <input type="number" value=${cfg.lead_time_buffer_days} onChange=${(e) => setCfg({ ...cfg, lead_time_buffer_days: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Vendor Capacity Scale</label>
            <input type="number" step="0.1" min="0.3" max="2.5" value=${cfg.vendor_capacity_scale} onChange=${(e) => setCfg({ ...cfg, vendor_capacity_scale: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <button onClick=${handleRun} disabled=${running} class="py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow">
            ${running ? "Solving MILP..." : "Optimize Procurement"}
          </button>
        </div>
        <div class="flex flex-wrap gap-4 text-xs text-slate-600 pt-2 border-t border-slate-100">
          <label class="flex items-center gap-1.5"><input type="checkbox" checked=${cfg.enforce_moq} onChange=${(e) => setCfg({ ...cfg, enforce_moq: e.target.checked })} /> Enforce MOQ</label>
          <label class="flex items-center gap-1.5"><input type="checkbox" checked=${cfg.enforce_lot_size} onChange=${(e) => setCfg({ ...cfg, enforce_lot_size: e.target.checked })} /> Enforce Lot-Size Multiples</label>
          <label class="flex items-center gap-1.5"><input type="checkbox" checked=${cfg.enforce_vendor_capacity} onChange=${(e) => setCfg({ ...cfg, enforce_vendor_capacity: e.target.checked })} /> Enforce Vendor Capacity</label>
          <span class="text-slate-400">Locked POs: ${(cfg.locked_decisions || []).length}</span>
        </div>
      </div>

      ${state.status === "infeasible" && html`
        <div class="bg-rose-50 border border-rose-200 rounded-xl p-5 text-rose-900">
          <div class="font-bold text-sm">Optimization Infeasible — Conflicting Hard Constraints</div>
          <ul class="list-disc ml-5 mt-2 text-xs space-y-1">
            ${(state.diagnostics || []).map((d, i) => html`<li key=${i}>${d}</li>`)}
          </ul>
          <div class="mt-3 text-xs font-semibold">Suggested Relaxations:</div>
          <ul class="list-disc ml-5 mt-1 text-xs space-y-1">
            ${(state.suggested_relaxations || []).map((r, i) => html`<li key=${i}>${r}</li>`)}
          </ul>
        </div>
      `}

      <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
        <${KpiCard} label="Total PO Value" value=${formatINR(s.total_po_value, true)} sub=${`${s.po_count || 0} PO lines`} tone="indigo" />
        <${KpiCard} label="Total Units Ordered" value=${formatNum(s.total_units_ordered)} sub="Respects MOQ & lot size" />
        <${KpiCard} label="Achieved Service Level" value=${formatPct(s.achieved_service_level_pct)} sub=${`Unmet: ${formatNum(s.unmet_demand_units)} units`} tone="emerald" />
        <${KpiCard} label="Active Vendors" value=${s.vendors_used || 0} sub="Multi-vendor allocation" />
        <${KpiCard} label="Solver Status" value=${state.status === "optimal" ? "Optimal" : "Infeasible"} sub="SciPy HiGHS MILP" tone=${state.status === "optimal" ? "emerald" : "rose"} />
      </div>

      <!-- Vendor Consolidated Summary -->
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 class="font-semibold text-sm text-slate-800 mb-3">Consolidated Vendor-Wise Purchase Plan</h3>
        <div class="overflow-x-auto">
          <table class="w-full text-xs text-left">
            <thead class="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th class="px-3 py-2">Vendor</th>
                <th class="px-3 py-2 text-right">SKUs</th>
                <th class="px-3 py-2 text-right">Total Units</th>
                <th class="px-3 py-2 text-right">Total PO Value</th>
                <th class="px-3 py-2 text-right">Lead Time</th>
                <th class="px-3 py-2 text-right">Fill Rate</th>
                <th class="px-3 py-2">Payment Terms</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${(state.vendor_summary || []).map((v) => html`
                <tr key=${v.vendor_id} class="hover:bg-slate-50">
                  <td class="px-3 py-2 font-semibold">${v.vendor_name} <span class="text-slate-400 font-normal">(${v.vendor_id})</span></td>
                  <td class="px-3 py-2 text-right tabular-nums">${v.sku_count}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatNum(v.total_units)}</td>
                  <td class="px-3 py-2 text-right tabular-nums font-bold">${formatINR(v.total_po_value)}</td>
                  <td class="px-3 py-2 text-right tabular-nums">${v.avg_lead_time}d</td>
                  <td class="px-3 py-2 text-right tabular-nums">${formatPct(v.fill_rate * 100)}</td>
                  <td class="px-3 py-2">${v.payment_terms}</td>
                </tr>
              `)}
            </tbody>
          </table>
        </div>
      </div>

      <!-- SKU Recommendations -->
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 class="font-semibold text-sm text-slate-800 mb-3">SKU-Level Purchase Order Recommendations (Lock & Re-Optimize)</h3>
        <div class="overflow-x-auto max-h-[420px]">
          <table class="w-full text-xs text-left">
            <thead class="bg-slate-50 text-slate-600 uppercase sticky top-0">
              <tr>
                <th class="px-3 py-2">Lock</th>
                <th class="px-3 py-2">SKU</th>
                <th class="px-3 py-2">Vendor</th>
                <th class="px-3 py-2 text-right">Qty</th>
                <th class="px-3 py-2 text-right">Unit Cost</th>
                <th class="px-3 py-2 text-right">PO Value</th>
                <th class="px-3 py-2">Release Date</th>
                <th class="px-3 py-2">Inbound Date</th>
                <th class="px-3 py-2 text-right">Cov. After</th>
                <th class="px-3 py-2">Reason</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${(state.recommendations || []).map((r) => {
                const isLocked = (cfg.locked_decisions || []).some((l) => l.sku_id === r.sku_id && l.vendor_id === r.vendor_id);
                return html`
                  <tr key=${`${r.sku_id}-${r.vendor_id}`} class="hover:bg-slate-50">
                    <td class="px-3 py-2"><input type="checkbox" checked=${isLocked} onChange=${() => toggleLock(r)} /></td>
                    <td class="px-3 py-2 font-medium">${r.sku_id}</td>
                    <td class="px-3 py-2">${r.vendor_name}</td>
                    <td class="px-3 py-2 text-right tabular-nums font-bold">${formatNum(r.recommended_qty)}</td>
                    <td class="px-3 py-2 text-right tabular-nums">${formatINR(r.unit_cost)}</td>
                    <td class="px-3 py-2 text-right tabular-nums font-semibold">${formatINR(r.total_po_value)}</td>
                    <td class="px-3 py-2 tabular-nums">${r.po_release_date}</td>
                    <td class="px-3 py-2 tabular-nums">${r.expected_inbound_date}</td>
                    <td class="px-3 py-2 text-right tabular-nums">${r.coverage_after_receipt_days}d</td>
                    <td class="px-3 py-2 text-slate-600 max-w-[240px] truncate" title=${r.reason}>${r.reason}</td>
                  </tr>
                `;
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// 7. FINANCIAL PLANNING & INDIAN BANKING DRAWING POWER
export function FinancialPlanningView({ refreshTick, onUpdated, notify }) {
  const [state, setState] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    apiFetch("/api/financial").then((res) => {
      if (res.has_data) {
        setState(res.result);
        setCfg(res.config);
      }
    });
  }, [refreshTick]);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await apiFetch("/api/financial/run", { method: "POST", body: JSON.stringify(cfg) });
      setState(res.result);
      onUpdated();
      notify("Drawing Power & working capital simulation updated.", "success");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setRunning(false);
    }
  };

  if (!state || !cfg) return html`<div class="text-sm text-slate-500">Loading financial planner...</div>`;
  const s = state.summary;
  const dp = state.drawing_power;

  const cfChartData = {
    labels: state.weekly_cashflow.map((w) => w.week),
    datasets: [
      { label: "Cash Inflow (₹)", data: state.weekly_cashflow.map((w) => w.cash_inflow), backgroundColor: "#10B981", borderRadius: 4 },
      { label: "Vendor Outflow (₹)", data: state.weekly_cashflow.map((w) => w.vendor_outflow), backgroundColor: "#F43F5E", borderRadius: 4 },
    ],
  };

  return html`
    <div class="space-y-6">
      <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
        <${KpiCard} label="Revenue (Excl. GST)" value=${formatINR(s.forecasted_revenue_excl_gst, true)} sub=${`Contrib. Margin: ${formatPct(s.contribution_margin_pct)}`} tone="indigo" />
        <${KpiCard} label="Gross Profit" value=${formatINR(s.gross_profit, true)} sub=${`Margin: ${formatPct(s.gross_margin_pct)}`} tone="emerald" />
        <${KpiCard} label="Procurement Spend" value=${formatINR(s.procurement_expenditure, true)} sub=${`Holding Cost: ${formatINR(s.holding_cost, true)}`} />
        <${KpiCard} label="Working Capital Peak" value=${formatINR(s.working_capital_peak, true)} sub=${`Turnover: ${s.inventory_turnover}x · DIO ${s.dio_days}d`} tone="amber" />
        <${KpiCard} label="Lost Sales (Stockouts)" value=${formatINR(s.estimated_lost_sales, true)} sub=${`Lost Contrib: ${formatINR(s.estimated_lost_contribution, true)}`} tone="rose" />
      </div>

      <!-- Indian Banking Drawing Power Simulator -->
      <div class="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 class="font-bold text-base text-slate-900">Indian Banking Drawing Power (DP) & OD/CC Headroom Simulator</h3>
            <p class="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded px-2.5 py-1 mt-1 inline-block">
              ⚠️ ${dp.disclaimer}
            </p>
          </div>
          <button onClick=${handleRun} disabled=${running} class="py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow">
            ${running ? "Recalculating..." : "Recalculate Drawing Power"}
          </button>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-600">Bank Inventory Margin (%)</label>
            <input type="number" value=${cfg.inventory_margin_pct} onChange=${(e) => setCfg({ ...cfg, inventory_margin_pct: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Eligible Receivables (₹)</label>
            <input type="number" value=${cfg.eligible_receivables} onChange=${(e) => setCfg({ ...cfg, eligible_receivables: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Sanctioned OD/CC Limit (₹)</label>
            <input type="number" value=${cfg.sanctioned_od_limit} onChange=${(e) => setCfg({ ...cfg, sanctioned_od_limit: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Current Borrowing Util. (₹)</label>
            <input type="number" value=${cfg.current_utilization} onChange=${(e) => setCfg({ ...cfg, current_utilization: Number(e.target.value) })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-5 gap-4 pt-2">
          <${KpiCard} label="Eligible Inventory" value=${formatINR(dp.eligible_inventory, true)} sub=${`Excluded Aged: ${formatINR(dp.aged_inventory_excluded, true)}`} />
          <${KpiCard} label="Gross Drawing Power" value=${formatINR(dp.gross_drawing_power, true)} sub=${`Creditor ded: ${formatINR(dp.creditor_deduction, true)}`} />
          <${KpiCard} label="Effective DP Limit" value=${formatINR(dp.effective_drawing_power, true)} sub=${`Sanctioned: ${formatINR(dp.sanctioned_od_limit, true)}`} tone="indigo" />
          <${KpiCard} label="Borrowing Headroom" value=${formatINR(dp.borrowing_headroom, true)} sub=${`Utilized: ${formatINR(dp.current_utilization, true)}`} tone=${dp.borrowing_headroom >= 0 ? "emerald" : "rose"} />
          <${KpiCard} label="DP Lost to Aged Stock" value=${formatINR(dp.aged_inventory_headroom_loss, true)} sub="Recoverable via clearance" tone="rose" />
        </div>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 class="font-semibold text-sm text-slate-800 mb-3">Weekly Cash Inflow vs Vendor Payment Outflow (₹)</h3>
        <${ChartCanvas} id="finCfChart" type="bar" data=${cfChartData} height=${260} />
      </div>
    </div>
  `;
}

// 8. SCENARIO STUDIO
export function ScenarioStudioView({ refreshTick, onUpdated, notify }) {
  const [scenarios, setScenarios] = useState([]);
  const [name, setName] = useState("Working Capital Cap (₹25L)");
  const [growthPct, setGrowthPct] = useState(0);
  const [uplift, setUplift] = useState(2.5);
  const [discPct, setDiscPct] = useState(25);
  const [budgetCap, setBudgetCap] = useState(2500000);
  const [ltBuffer, setLtBuffer] = useState(0);
  const [minSl, setMinSl] = useState(90);
  const [strategy, setStrategy] = useState("working_capital");
  const [running, setRunning] = useState(false);

  const loadScenarios = () => {
    apiFetch("/api/scenarios").then((res) => setScenarios(res.scenarios || [])).catch(() => {});
  };

  useEffect(() => {
    loadScenarios();
  }, [refreshTick]);

  const applyPreset = (preset) => {
    if (preset === "optimistic") {
      setName("Optimistic Festive Surge"); setGrowthPct(15); setUplift(3.0); setDiscPct(20); setBudgetCap(""); setLtBuffer(0); setMinSl(95); setStrategy("growth");
    } else if (preset === "pessimistic") {
      setName("Pessimistic Demand"); setGrowthPct(-12); setUplift(1.7); setDiscPct(28); setBudgetCap(""); setLtBuffer(2); setMinSl(88); setStrategy("working_capital");
    } else if (preset === "disruption") {
      setName("Supply Disruption (+7d LT)"); setGrowthPct(0); setUplift(2.5); setDiscPct(25); setBudgetCap(""); setLtBuffer(7); setMinSl(90); setStrategy("service_level");
    } else if (preset === "wc_cap") {
      setName("Working Capital Cap (₹25L)"); setGrowthPct(0); setUplift(2.5); setDiscPct(25); setBudgetCap(2500000); setLtBuffer(0); setMinSl(85); setStrategy("working_capital");
    }
  };

  const handleRunAndSave = async () => {
    setRunning(true);
    try {
      const payload = {
        name,
        description: `Growth ${growthPct}%, Uplift ${uplift}x, Disc ${discPct}%, Budget ${budgetCap || "Unlimited"}, LT +${ltBuffer}d`,
        forecast_config: { growth_override_pct: Number(growthPct) },
        event_config: { daily_uplift_mult: Number(uplift), discount_pct: Number(discPct) },
        optimization_config: {
          strategy,
          max_procurement_budget: budgetCap ? Number(budgetCap) : null,
          lead_time_buffer_days: Number(ltBuffer),
          min_service_level: Number(minSl) / 100,
        },
      };
      const res = await apiFetch("/api/scenarios/run-and-save", { method: "POST", body: JSON.stringify(payload) });
      setScenarios(res.scenarios || []);
      onUpdated();
      notify(`Scenario "${name}" solved (${res.optimization_status}) & saved for comparison.`, res.optimization_status === "optimal" ? "success" : "error");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setRunning(false);
    }
  };

  const base = scenarios[0]?.kpis || null;

  return html`
    <div class="space-y-6">
      <div class="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 class="font-bold text-base text-slate-900">Interactive Scenario Studio</h3>
            <p class="text-xs text-slate-500">Adjust demand, event, supply, and CFO budget constraints, then re-optimize and compare side-by-side.</p>
          </div>
          <div class="flex flex-wrap gap-1.5">
            <button onClick=${() => applyPreset("optimistic")} class="px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-medium">Optimistic</button>
            <button onClick=${() => applyPreset("pessimistic")} class="px-2.5 py-1 rounded bg-slate-100 text-slate-700 text-xs font-medium">Pessimistic</button>
            <button onClick=${() => applyPreset("disruption")} class="px-2.5 py-1 rounded bg-rose-50 text-rose-700 border border-rose-200 text-xs font-medium">Supply Shock (+7d)</button>
            <button onClick=${() => applyPreset("wc_cap")} class="px-2.5 py-1 rounded bg-amber-50 text-amber-800 border border-amber-200 text-xs font-medium">WC Cap (₹25L)</button>
          </div>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-600">Scenario Name</label>
            <input type="text" value=${name} onChange=${(e) => setName(e.target.value)} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Sales Growth Override: <b>${growthPct}%</b></label>
            <input type="range" min="-30" max="50" value=${growthPct} onChange=${(e) => setGrowthPct(Number(e.target.value))} class="mt-2 w-full" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Event Uplift: <b>${uplift}x</b></label>
            <input type="range" min="1" max="4" step="0.1" value=${uplift} onChange=${(e) => setUplift(Number(e.target.value))} class="mt-2 w-full" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Promo Discount: <b>${discPct}%</b></label>
            <input type="range" min="0" max="50" value=${discPct} onChange=${(e) => setDiscPct(Number(e.target.value))} class="mt-2 w-full" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Max PO Budget (₹)</label>
            <input type="number" placeholder="Unlimited" value=${budgetCap} onChange=${(e) => setBudgetCap(e.target.value)} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Lead-Time Shock: <b>+${ltBuffer}d</b></label>
            <input type="range" min="0" max="15" value=${ltBuffer} onChange=${(e) => setLtBuffer(Number(e.target.value))} class="mt-2 w-full" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Min Service Level: <b>${minSl}%</b></label>
            <input type="range" min="70" max="98" value=${minSl} onChange=${(e) => setMinSl(Number(e.target.value))} class="mt-2 w-full" />
          </div>
          <div class="flex items-end">
            <button onClick=${handleRunAndSave} disabled=${running} class="w-full py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow">
              ${running ? "Re-Optimizing..." : "Simulate & Save Scenario"}
            </button>
          </div>
        </div>
      </div>

      <!-- Comparison Table -->
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 class="font-semibold text-sm text-slate-800 mb-3">Side-by-Side Scenario Comparison (vs Baseline)</h3>
        <div class="overflow-x-auto">
          <table class="w-full text-xs text-left">
            <thead class="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th class="px-3 py-2">Metric</th>
                ${scenarios.map((sc) => html`<th key=${sc.name} class="px-3 py-2 text-right">${sc.name}</th>`)}
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${[
                ["Revenue (Excl. GST)", "revenue_excl_gst", "inr"],
                ["Gross Profit", "gross_profit", "inr"],
                ["Gross Margin %", "gross_margin_pct", "pct"],
                ["Purchase Expenditure", "purchase_expenditure", "inr"],
                ["Working Capital Req", "working_capital_req", "inr"],
                ["Closing Inventory", "closing_inventory", "inr"],
                ["Stockout Risk SKUs", "expected_stockout_skus", "num"],
                ["Expected Lost Sales", "expected_lost_sales", "inr"],
                ["Achieved Service Level", "service_level_pct", "pct"],
                ["Excess Inventory", "excess_inventory", "inr"],
              ].map(([label, key, fmt]) => html`
                <tr key=${key} class="hover:bg-slate-50">
                  <td class="px-3 py-2 font-semibold text-slate-700">${label}</td>
                  ${scenarios.map((sc, idx) => {
                    const v = sc.kpis?.[key] ?? 0;
                    const bv = base?.[key] ?? 0;
                    const diff = v - bv;
                    const diffPct = bv !== 0 ? (diff / Math.abs(bv)) * 100 : 0;
                    const formatted = fmt === "inr" ? formatINR(v, true) : fmt === "pct" ? formatPct(v) : formatNum(v);
                    return html`
                      <td key=${sc.name} class="px-3 py-2 text-right tabular-nums">
                        <div class="font-semibold">${formatted}</div>
                        ${idx > 0 && Math.abs(diff) > 0.01 && html`
                          <div class=${`text-[10px] ${diff >= 0 ? "text-emerald-600" : "text-rose-600"}`}>
                            ${diff >= 0 ? "+" : ""}${fmt === "inr" ? formatINR(diff, true) : diff.toFixed(1)} (${diffPct >= 0 ? "+" : ""}${diffPct.toFixed(1)}%)
                          </div>
                        `}
                      </td>
                    `;
                  })}
                </tr>
              `)}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// 9. REPORTS & EXPLAINABLE RECOMMENDATIONS
export function ReportsRecommendationsView({ refreshTick, notify }) {
  const [recs, setRecs] = useState([]);

  useEffect(() => {
    apiFetch("/api/recommendations").then((res) => setRecs(res.recommendations || [])).catch(() => {});
  }, [refreshTick]);

  return html`
    <div class="space-y-6 max-w-6xl">
      <div class="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 class="text-base font-bold text-slate-900">Export Planning Workbooks & Management Reports</h2>
          <p class="text-xs text-slate-500 mt-1">All exports include scenario name, generation timestamp, and active planning assumptions.</p>
        </div>
        <div class="flex flex-wrap gap-3">
          <a href="/api/export/excel?scenario_name=Active_Plan" class="px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold shadow">
            ⬇ Download Multi-Sheet Excel Plan (.xlsx)
          </a>
          <a href="/api/export/pdf?scenario_name=Active_Plan" class="px-4 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow">
            ⬇ Download Management Summary (.pdf)
          </a>
        </div>
      </div>

      <div class="space-y-4">
        <h3 class="font-bold text-sm text-slate-800">Explainable AI Business Recommendations (Grounded in Calculated Outputs)</h3>
        ${recs.map((r) => html`
          <div key=${r.id} class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-2">
                <span class=${`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                  r.priority === "Critical" ? "bg-rose-100 text-rose-700" : r.priority === "High" ? "bg-amber-100 text-amber-800" : "bg-indigo-100 text-indigo-700"
                }`}>${r.priority}</span>
                <span class="text-xs font-semibold text-slate-500">${r.category}</span>
              </div>
              <span class="text-[11px] text-slate-400">${r.id}</span>
            </div>
            <div class="font-bold text-sm text-slate-900">${r.title}</div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs text-slate-700 pt-1">
              <div><b>What:</b> ${r.what}</div>
              <div><b>Why:</b> ${r.why}</div>
              <div><b>Financial Impact:</b> <span class="text-emerald-700 font-semibold">${r.financial_impact}</span></div>
              <div><b>Action:</b> <span class="text-indigo-700 font-semibold">${r.action}</span></div>
              <div class="text-slate-500"><b>Assumptions:</b> ${r.assumptions}</div>
              <div class="text-slate-500"><b>Risks:</b> ${r.risks}</div>
            </div>
          </div>
        `)}
      </div>
    </div>
  `;
}

// 10. SETTINGS & BRANDING
export function SettingsView({ sessionState, onUpdated, notify }) {
  const [brand, setBrand] = useState(sessionState?.branding || { product_name: "RetailPlan AI", client_brand: "Aaravya Botanics", primary_color: "#4F46E5" });

  const handleSave = async () => {
    try {
      await apiFetch("/api/settings/branding", { method: "POST", body: JSON.stringify(brand) });
      onUpdated();
      notify("Branding settings updated.", "success");
    } catch (e) {
      notify(e.message, "error");
    }
  };

  return html`
    <div class="space-y-6 max-w-3xl">
      <div class="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <h2 class="text-base font-bold text-slate-900">White-Label Branding & Workspace Settings</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-600">Platform Name</label>
            <input type="text" value=${brand.product_name} onChange=${(e) => setBrand({ ...brand, product_name: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-3 py-2" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Client Brand Name</label>
            <input type="text" value=${brand.client_brand} onChange=${(e) => setBrand({ ...brand, client_brand: e.target.value })} class="mt-1 w-full rounded-lg border border-slate-300 text-sm px-3 py-2" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600">Accent Color</label>
            <input type="color" value=${brand.primary_color} onChange=${(e) => setBrand({ ...brand, primary_color: e.target.value })} class="mt-1 h-10 w-20 rounded border border-slate-300" />
          </div>
        </div>
        <button onClick=${handleSave} class="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold">Save Branding</button>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-2 text-xs text-slate-600">
        <h3 class="font-bold text-sm text-slate-900">Data Privacy, Session Isolation & Model Transparency</h3>
        <p>• <b>Session Isolation:</b> Every browser session receives a unique isolated workspace ID. Uploaded Excel data is never shared across sessions and expires automatically.</p>
        <p>• <b>No External AI Leakage:</b> All forecasting, inventory, MILP optimization, and explainable recommendations execute locally in Python without sending your data to third-party LLMs.</p>
        <p>• <b>Model Assumptions:</b> Forecasts use rolling-origin validation across 7 statistical/ML methods; MILP optimization uses SciPy HiGHS; Drawing Power outputs are illustrative planning estimates only.</p>
      </div>
    </div>
  `;
}
