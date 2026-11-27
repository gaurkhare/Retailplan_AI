import React, { useEffect, useState, useCallback } from "react";
import { createRoot } from "react-dom/client";
import htm from "htm";
import { apiFetch, formatINR, getSessionId } from "./api.js";
import {
  ExecutiveOverviewView,
  DataManagementView,
  DemandForecastingView,
  EventPlanningView,
  InventoryPlanningView,
  PurchaseOptimizationView,
  FinancialPlanningView,
  ScenarioStudioView,
  ReportsRecommendationsView,
  SettingsView,
} from "./modules.js";

const html = htm.bind(React.createElement);

const NAV_ITEMS = [
  { id: "overview", label: "Executive Overview", icon: "📊" },
  { id: "data", label: "Data Management", icon: "📁" },
  { id: "forecast", label: "Demand Forecasting", icon: "📈" },
  { id: "events", label: "Event Planning", icon: "✨" },
  { id: "inventory", label: "Inventory Planning", icon: "📦" },
  { id: "optimize", label: "Purchase Optimization", icon: "🛒" },
  { id: "financial", label: "Financial Planning", icon: "🏦" },
  { id: "scenarios", label: "Scenario Studio", icon: "🧪" },
  { id: "reports", label: "Reports & Recommendations", icon: "📑" },
  { id: "settings", label: "Settings", icon: "⚙️" },
];

const DEMO_STEPS = [
  { step: 1, tab: "overview", title: "1. Historical Sales & Inventory Health", desc: "Review Aaravya Botanics' 24-month historical revenue, category mix, and current inventory exposure across 100 SKUs and 4 channels." },
  { step: 2, tab: "forecast", title: "2. Generate Baseline Demand Forecast", desc: "Inspect out-of-sample WAPE, Holt-Winters / ML / Croston model selection, and new-SKU comparable analogues." },
  { step: 3, tab: "events", title: "3. Configure Diwali Festive Uplift", desc: "Set Diwali Mega Festive Sale dates (Nov 12–22) with 2.5x daily run-rate uplift and inspect incremental unit demand." },
  { step: 4, tab: "events", title: "4. Introduce Promotional Discounts", desc: "Adjust promotional discount % (25%) and verify discount budget utilization and gross margin guardrails." },
  { step: 5, tab: "inventory", title: "5. Identify Projected Stockouts & Gaps", desc: "See which high-growth SKUs hit stockout dates before Diwali and review ABC-XYZ safety stock & aged inventory." },
  { step: 6, tab: "optimize", title: "6. Generate Initial MILP Purchase Plan", desc: "Run the SciPy HiGHS MILP optimizer in 'Balanced' mode to generate vendor-wise POs respecting MOQ, lot size, and lead times." },
  { step: 7, tab: "scenarios", title: "7. Introduce Working Capital Constraint", desc: "Simulate a CFO cash cap (e.g., ₹25 Lakh max procurement budget) and observe how the plan adapts." },
  { step: 8, tab: "optimize", title: "8. Re-Optimize Procurement", desc: "Re-optimize under the working capital constraint or shift to 'Working Capital-Focused' strategy." },
  { step: 9, tab: "scenarios", title: "9. Compare Original vs Optimized Scenarios", desc: "Compare Base Case vs Working Capital Cap side-by-side on Revenue, Margin, Service Level, and Closing Stock." },
  { step: 10, tab: "financial", title: "10. Review CFO & Drawing Power Impact", desc: "Check how aged inventory (>120d) reduces bank OD/CC Drawing Power and how liquidation restores borrowing headroom." },
  { step: 11, tab: "reports", title: "11. Export Purchase Plan & Board PDF", desc: "Download the 10-sheet Excel planning workbook and executive PDF management summary." },
];

function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [sessionState, setSessionState] = useState(null);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState(null);
  const [demoGuideOpen, setDemoGuideOpen] = useState(false);
  const [demoStepIdx, setDemoStepIdx] = useState(0);
  const [refreshTick, setRefreshTick] = useState(0);

  const notify = useCallback((msg, type = "info") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 4500);
  }, []);

  const loadSessionState = useCallback(async () => {
    try {
      const st = await apiFetch("/api/session/state");
      setSessionState(st);
    } catch (e) {
      notify(e.message, "error");
    }
  }, [notify]);

  useEffect(() => {
    loadSessionState();
  }, [loadSessionState, refreshTick]);

  const handleLaunchDemo = async () => {
    setLoading(true);
    try {
      await apiFetch("/api/demo/launch", { method: "POST" });
      await loadSessionState();
      setRefreshTick((t) => t + 1);
      setActiveTab("overview");
      setDemoGuideOpen(true);
      setDemoStepIdx(0);
      notify("Demo dataset loaded: Aaravya Botanics (100 SKUs, 24 months) — Full pipeline computed.", "success");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleClearSession = async () => {
    setLoading(true);
    try {
      await apiFetch("/api/session", { method: "DELETE" });
      localStorage.removeItem("retailplan_session_id");
      await loadSessionState();
      setRefreshTick((t) => t + 1);
      setDemoGuideOpen(false);
      notify("Session data permanently cleared.", "info");
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  const branding = sessionState?.branding || {
    product_name: "RetailPlan AI",
    client_brand: "Aaravya Botanics",
    primary_color: "#4F46E5",
  };
  const hasData = Boolean(sessionState?.has_data);
  const curStep = DEMO_STEPS[demoStepIdx];

  return html`
    <div class="min-h-screen flex bg-slate-50 text-slate-900">
      <!-- Sidebar -->
      <aside class="w-64 bg-slate-900 text-slate-100 flex flex-col shrink-0 border-r border-slate-800">
        <div class="p-5 border-b border-slate-800">
          <div class="flex items-center gap-2.5">
            <div class="w-9 h-9 rounded-lg flex items-center justify-center font-bold text-white shadow" style=${{ backgroundColor: branding.primary_color }}>
              RP
            </div>
            <div>
              <div class="font-bold text-base tracking-tight text-white">${branding.product_name}</div>
              <div class="text-[11px] text-slate-400 truncate max-w-[160px]">${hasData ? branding.client_brand : "D2C Planning Suite"}</div>
            </div>
          </div>
        </div>

        <nav class="flex-1 p-3 space-y-1 overflow-y-auto">
          ${NAV_ITEMS.map((item) => {
            const active = activeTab === item.id;
            return html`
              <button
                key=${item.id}
                onClick=${() => setActiveTab(item.id)}
                class=${`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <span class="text-base">${item.icon}</span>
                <span class="truncate">${item.label}</span>
              </button>
            `;
          })}
        </nav>

        <div class="p-4 border-t border-slate-800 space-y-2">
          <button
            onClick=${handleLaunchDemo}
            disabled=${loading}
            class="w-full py-2 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold shadow transition disabled:opacity-50"
          >
            ${loading ? "Computing Plan..." : "🚀 Launch Demo with Sample Data"}
          </button>
          ${hasData && html`
            <button
              onClick=${() => setDemoGuideOpen((v) => !v)}
              class="w-full py-1.5 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition"
            >
              ${demoGuideOpen ? "Hide Guided Demo" : "🎯 Open Guided Demo (11 Steps)"}
            </button>
          `}
        </div>
      </aside>

      <!-- Main Area -->
      <div class="flex-1 flex flex-col min-w-0">
        <!-- Top Header -->
        <header class="bg-white border-b border-slate-200 px-6 py-3 flex flex-wrap items-center justify-between gap-3 sticky top-0 z-20">
          <div class="flex items-center gap-3">
            <h1 class="text-lg font-bold text-slate-900">
              ${NAV_ITEMS.find((n) => n.id === activeTab)?.label}
            </h1>
            ${hasData ? html`
              <span class=${`px-2.5 py-0.5 rounded-full text-xs font-medium ${
                sessionState.is_demo
                  ? "bg-amber-100 text-amber-800 border border-amber-200"
                  : "bg-emerald-100 text-emerald-800 border border-emerald-200"
              }`}>
                ${sessionState.is_demo ? "Synthetic Demo Data" : "Uploaded Client Data"}
              </span>
              <span class="hidden md:inline text-xs text-slate-500">
                Horizon: <b>${sessionState.configs?.forecast?.horizon_days || 90}d</b> · Strategy: <b class="capitalize">${sessionState.configs?.optimization?.strategy || "balanced"}</b>
              </span>
            ` : html`
              <span class="px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-600">
                No Dataset Loaded
              </span>
            `}
          </div>

          <div class="flex items-center gap-2">
            ${hasData && html`
              <a href="/api/export/excel?scenario_name=Active_Plan" class="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700">
                ⬇ Excel Plan
              </a>
              <a href="/api/export/pdf?scenario_name=Active_Plan" class="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700">
                ⬇ PDF Summary
              </a>
              <button onClick=${handleClearSession} class="px-3 py-1.5 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-xs font-semibold text-rose-700">
                Clear Session
              </button>
            `}
          </div>
        </header>

        <!-- Guided Customer Demo Bar -->
        ${demoGuideOpen && curStep && html`
          <div class="bg-indigo-950 text-white px-6 py-3 flex flex-wrap items-center justify-between gap-4 border-b border-indigo-800">
            <div class="flex-1 min-w-[260px]">
              <div class="flex items-center gap-2 text-xs font-semibold text-indigo-300 uppercase tracking-wider">
                <span>Guided Customer Walkthrough · Step ${curStep.step} of ${DEMO_STEPS.length}</span>
              </div>
              <div class="font-semibold text-sm mt-0.5">${curStep.title}</div>
              <div class="text-xs text-indigo-200 mt-0.5">${curStep.desc}</div>
            </div>
            <div class="flex items-center gap-2">
              <button
                disabled=${demoStepIdx === 0}
                onClick=${() => {
                  const nxt = demoStepIdx - 1;
                  setDemoStepIdx(nxt);
                  setActiveTab(DEMO_STEPS[nxt].tab);
                }}
                class="px-3 py-1.5 rounded bg-indigo-800 hover:bg-indigo-700 text-xs font-medium disabled:opacity-40"
              >
                ← Prev
              </button>
              <button
                onClick=${() => setActiveTab(curStep.tab)}
                class="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold"
              >
                Go to Screen
              </button>
              <button
                disabled=${demoStepIdx === DEMO_STEPS.length - 1}
                onClick=${() => {
                  const nxt = demoStepIdx + 1;
                  setDemoStepIdx(nxt);
                  setActiveTab(DEMO_STEPS[nxt].tab);
                }}
                class="px-3 py-1.5 rounded bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold disabled:opacity-40"
              >
                Next →
              </button>
              <button onClick=${() => setDemoGuideOpen(false)} class="ml-2 text-indigo-300 hover:text-white text-sm">✕</button>
            </div>
          </div>
        `}

        <!-- Toast -->
        ${toast && html`
          <div class=${`fixed bottom-5 right-5 z-50 px-4 py-3 rounded-xl shadow-lg text-sm font-medium border ${
            toast.type === "error"
              ? "bg-rose-600 text-white border-rose-700"
              : toast.type === "success"
              ? "bg-emerald-600 text-white border-emerald-700"
              : "bg-slate-900 text-white border-slate-800"
          }`}>
            ${toast.msg}
          </div>
        `}

        <!-- Content -->
        <main class="flex-1 p-6 overflow-y-auto">
          ${!hasData && activeTab !== "data" && activeTab !== "settings" ? html`
            <div class="max-w-3xl mx-auto mt-10 bg-white rounded-2xl border border-slate-200 shadow-sm p-8 text-center">
              <div class="w-14 h-14 mx-auto rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center text-2xl font-bold mb-4">
                RP
              </div>
              <h2 class="text-2xl font-bold text-slate-900">Welcome to ${branding.product_name}</h2>
              <p class="text-slate-600 mt-2 text-sm max-w-xl mx-auto">
                Move from reactive Excel spreadsheets to scientific demand forecasting, dynamic safety stock, MILP procurement optimization, and Indian banking Drawing Power simulation.
              </p>
              <div class="mt-6 flex flex-wrap justify-center gap-3">
                <button
                  onClick=${handleLaunchDemo}
                  disabled=${loading}
                  class="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm shadow transition"
                >
                  ${loading ? "Loading 100-SKU Demo..." : "🚀 Launch Demo with Sample Data"}
                </button>
                <button
                  onClick=${() => setActiveTab("data")}
                  class="px-5 py-2.5 rounded-xl bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 font-semibold text-sm transition"
                >
                  📁 Upload Your Own Excel Workbook
                </button>
              </div>
              <div class="mt-6 grid grid-cols-2 md:grid-cols-4 gap-3 text-left text-xs text-slate-500 border-t border-slate-100 pt-5">
                <div><b class="text-slate-800 block">100 SKUs · 24 Mo</b>Beauty & Personal Care synthetic dataset</div>
                <div><b class="text-slate-800 block">7 Forecast Models</b>Holt-Winters, SARIMA, Croston, ML GBM</div>
                <div><b class="text-slate-800 block">HiGHS MILP Solver</b>MOQ, lot size, lead time & budget caps</div>
                <div><b class="text-slate-800 block">CFO & Bank DP</b>INR Lakhs/Crores & OD headroom</div>
              </div>
            </div>
          ` : html`
            ${activeTab === "overview" && html`<${ExecutiveOverviewView} refreshTick=${refreshTick} notify=${notify} setActiveTab=${setActiveTab} />`}
            ${activeTab === "data" && html`<${DataManagementView} refreshTick=${refreshTick} onDataLoaded=${() => { setRefreshTick((t) => t + 1); loadSessionState(); }} notify=${notify} />`}
            ${activeTab === "forecast" && html`<${DemandForecastingView} refreshTick=${refreshTick} onUpdated=${() => setRefreshTick((t) => t + 1)} notify=${notify} />`}
            ${activeTab === "events" && html`<${EventPlanningView} refreshTick=${refreshTick} onUpdated=${() => setRefreshTick((t) => t + 1)} notify=${notify} />`}
            ${activeTab === "inventory" && html`<${InventoryPlanningView} refreshTick=${refreshTick} onUpdated=${() => setRefreshTick((t) => t + 1)} notify=${notify} />`}
            ${activeTab === "optimize" && html`<${PurchaseOptimizationView} refreshTick=${refreshTick} onUpdated=${() => setRefreshTick((t) => t + 1)} notify=${notify} />`}
            ${activeTab === "financial" && html`<${FinancialPlanningView} refreshTick=${refreshTick} onUpdated=${() => setRefreshTick((t) => t + 1)} notify=${notify} />`}
            ${activeTab === "scenarios" && html`<${ScenarioStudioView} refreshTick=${refreshTick} onUpdated=${() => setRefreshTick((t) => t + 1)} notify=${notify} />`}
            ${activeTab === "reports" && html`<${ReportsRecommendationsView} refreshTick=${refreshTick} notify=${notify} />`}
            ${activeTab === "settings" && html`<${SettingsView} sessionState=${sessionState} onUpdated=${loadSessionState} notify=${notify} />`}
          `}
        </main>
      </div>
    </div>
  `;
}

createRoot(document.getElementById("root")).render(html`<${App} />`);
