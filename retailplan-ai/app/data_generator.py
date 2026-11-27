"""
Synthetic Indian D2C Dataset Generator & Blank Excel Template Builder
Brand: Aaravya Botanics (Indian D2C Beauty & Personal Care)
100 SKUs | 5 Categories | 4 Channels | 10 Vendors | 24 Months Daily Sales
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from typing import Dict, Tuple
import numpy as np
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

CATEGORIES = {
    "Skincare": {
        "subs": ["Vitamin C Serums", "Barrier Creams", "Cleansers", "Night Oils"],
        "mrp_range": (499, 1499),
        "cost_ratio": (0.24, 0.32),
        "gst": 18.0,
        "shelf_life": 730,
        "return_rate": 0.045,
        "seasonality": [0.92, 0.90, 0.95, 1.00, 1.02, 0.98, 0.96, 1.00, 1.08, 1.32, 1.40, 1.15],
    },
    "Haircare": {
        "subs": ["Onion & Bhringraj Oils", "Sulfate-Free Shampoos", "Hair Masks", "Scalp Serums"],
        "mrp_range": (349, 999),
        "cost_ratio": (0.26, 0.35),
        "gst": 18.0,
        "shelf_life": 730,
        "return_rate": 0.035,
        "seasonality": [0.95, 0.94, 0.98, 1.02, 1.00, 1.04, 1.10, 1.08, 1.05, 1.25, 1.30, 1.08],
    },
    "Body & Bath": {
        "subs": ["Body Washes", "Shea Body Lotions", "Exfoliating Scrubs", "Hand Creams"],
        "mrp_range": (299, 849),
        "cost_ratio": (0.28, 0.36),
        "gst": 18.0,
        "shelf_life": 730,
        "return_rate": 0.030,
        "seasonality": [1.10, 1.02, 0.95, 0.92, 0.90, 0.88, 0.90, 0.94, 1.02, 1.28, 1.38, 1.22],
    },
    "Sun Care": {
        "subs": ["SPF 50 Gel Sunscreens", "Matte Fluid Sunscreens", "After-Sun Gels", "Sun Sticks"],
        "mrp_range": (399, 899),
        "cost_ratio": (0.25, 0.33),
        "gst": 18.0,
        "shelf_life": 540,
        "return_rate": 0.040,
        "seasonality": [0.75, 0.88, 1.22, 1.45, 1.50, 1.35, 1.05, 0.95, 0.92, 1.05, 1.02, 0.82],
    },
    "Lip & Cheek": {
        "subs": ["Peptide Lip Balms", "Velvet Lip Tints", "Cheek Blushes", "Kajal & Liners"],
        "mrp_range": (249, 799),
        "cost_ratio": (0.22, 0.30),
        "gst": 18.0,
        "shelf_life": 540,
        "return_rate": 0.065,
        "seasonality": [0.94, 1.05, 0.98, 0.96, 0.95, 0.94, 0.96, 1.02, 1.10, 1.38, 1.48, 1.25],
    },
}

CHANNELS = [
    {"name": "Brand D2C Website", "share": 0.34, "return_mult": 1.15, "cancel_rate": 0.04, "disc_avg": 0.12},
    {"name": "Amazon India", "share": 0.30, "return_mult": 1.00, "cancel_rate": 0.05, "disc_avg": 0.16},
    {"name": "Nykaa", "share": 0.22, "return_mult": 0.85, "cancel_rate": 0.03, "disc_avg": 0.14},
    {"name": "Blinkit Quick Commerce", "share": 0.14, "return_mult": 0.45, "cancel_rate": 0.02, "disc_avg": 0.08},
]

VENDORS = [
    ("VND-01", "Sahyadri Formulations Pvt Ltd", 12, 100, 50, 15000, "Net 45", 0.94),
    ("VND-02", "Dakshin BioActives LLP", 15, 150, 50, 12000, "Net 30", 0.91),
    ("VND-03", "Vindhya Herbals & Extracts", 10, 80, 40, 10000, "Net 45", 0.96),
    ("VND-04", "Gujarat Dermacare Mfg", 18, 200, 100, 18000, "Net 60", 0.87),
    ("VND-05", "Noida Cosmeceuticals Ltd", 9, 100, 25, 14000, "Net 30", 0.95),
    ("VND-06", "Baddi CleanBeauty Labs", 14, 150, 50, 16000, "Net 45", 0.92),
    ("VND-07", "Konkan Naturals Co.", 21, 250, 50, 9000, "Net 60", 0.82),
    ("VND-08", "Jaipur Botanicals Pvt Ltd", 11, 100, 50, 11000, "Net 30", 0.93),
    ("VND-09", "Bengaluru Actives Studio", 7, 50, 25, 8000, "Net 15", 0.97),
    ("VND-10", "Surat PurePack & Fillers", 16, 200, 100, 20000, "Net 45", 0.89),
]

ADJECTIVES = ["Radiant", "Barrier", "Hydra", "Glow", "Pure", "Botanical", "Active", "Velvet", "Daily", "Intense"]
ACTIVES = ["Vitamin C", "Niacinamide", "Ceramide", "Hyaluronic", "Kumkumadi", "Rosehip", "Bhringraj", "Salicylic", "Peptide", "Squalane"]


def generate_demo_dataset(
    end_date: date = date(2026, 10, 31),
    months: int = 24,
    seed: int = 42,
    brand_name: str = "Aaravya Botanics",
) -> Dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    start_date = end_date - timedelta(days=months * 30 + 10)
    dates = pd.date_range(start_date, end_date, freq="D")

    # 1. SKU Master (100 SKUs)
    sku_rows = []
    cat_list = list(CATEGORIES.keys())
    for i in range(1, 101):
        cat = cat_list[(i - 1) % len(cat_list)]
        cmeta = CATEGORIES[cat]
        sub = cmeta["subs"][(i // len(cat_list)) % len(cmeta["subs"])]
        sku_id = f"AB-{cat[:3].upper()}-{i:03d}"
        adj = ADJECTIVES[(i * 3) % len(ADJECTIVES)]
        act = ACTIVES[(i * 7) % len(ACTIVES)]
        size = int(rng.choice([30, 50, 100, 150, 200]))
        unit_lbl = "ml" if cat != "Lip & Cheek" else "g"
        if cat == "Lip & Cheek":
            size = int(rng.choice([4, 8, 12, 15]))
        sku_desc = f"{brand_name} {adj} {act} {sub.rstrip('s')} ({size}{unit_lbl})"
        mrp = float(int(rng.integers(cmeta["mrp_range"][0], cmeta["mrp_range"][1] + 1) // 10 * 10 + 9))
        cost_ratio = float(rng.uniform(*cmeta["cost_ratio"]))
        std_cost = round(mrp * cost_ratio, 2)

        # Archetype assignment
        if i <= 15:
            archetype = "high_growth"
            lifecycle = "Growth"
            launch_dt = end_date - timedelta(days=int(rng.integers(360, 720)))
        elif i <= 25:
            archetype = "intermittent"
            lifecycle = "Mature"
            launch_dt = end_date - timedelta(days=int(rng.integers(500, 900)))
        elif i <= 33:
            archetype = "slow_moving"
            lifecycle = "Declining"
            launch_dt = end_date - timedelta(days=int(rng.integers(600, 1000)))
        elif i <= 36:
            archetype = "new_launch"
            lifecycle = "New Launch"
            launch_dt = end_date - timedelta(days=int(rng.integers(10, 35)))
        else:
            archetype = "core"
            lifecycle = "Core"
            launch_dt = end_date - timedelta(days=int(rng.integers(450, 950)))

        comp_sku = f"AB-{cat[:3].upper()}-{(i % 5) + 1:03d}" if archetype == "new_launch" else ""
        sku_rows.append({
            "SKU ID": sku_id,
            "SKU description": sku_desc,
            "Category": cat,
            "Subcategory": sub,
            "MRP": mrp,
            "Standard cost": std_cost,
            "GST rate": cmeta["gst"],
            "Launch date": launch_dt.isoformat(),
            "Lifecycle stage": lifecycle,
            "Shelf life": cmeta["shelf_life"],
            "Minimum display stock": int(rng.choice([15, 25, 40, 60])),
            "Pack size": int(rng.choice([6, 12, 24])),
            "Active/inactive status": "Active",
            "Comparable SKU for new product forecasting": comp_sku,
            "_archetype": archetype,
        })

    sku_master = pd.DataFrame(sku_rows)

    # 2. Vendor Master & Constraints (multiple vendors per SKU)
    vendor_rows = []
    for idx, row in sku_master.iterrows():
        v_primary_idx = idx % len(VENDORS)
        v_backup_idx = (idx + 3) % len(VENDORS)
        for is_pref, v_idx in [(True, v_primary_idx), (False, v_backup_idx)]:
            vid, vname, lt, moq, lot, cap, terms, rel = VENDORS[v_idx]
            cost_mult = 1.0 if is_pref else float(rng.uniform(1.03, 1.09))
            lt_adj = lt if is_pref else max(5, lt - int(rng.integers(1, 5)))
            vendor_rows.append({
                "Vendor ID": vid,
                "Vendor name": vname,
                "SKU mapping": row["SKU ID"],
                "Standard lead time": lt_adj,
                "Minimum order quantity": moq,
                "Order lot size": lot,
                "Maximum purchase capacity": cap,
                "Capacity period": "Monthly",
                "Procurement cost": round(row["Standard cost"] * cost_mult, 2),
                "Payment terms": terms,
                "Vendor reliability": round(rel if is_pref else max(0.80, rel - 0.03), 2),
                "Preferred vendor indicator": "Yes" if is_pref else "No",
            })
    vendor_master = pd.DataFrame(vendor_rows)

    # 3. Promotional and Event Calendar (historical + upcoming festive)
    events_data = [
        ("Nykaa Pink Friday 2024", date(2024, 11, 22), date(2024, 11, 29), "Nykaa", "All", 0.25, 2.2, 450000, ""),
        ("Republic Day Glow Sale 2025", date(2025, 1, 24), date(2025, 1, 28), "Brand D2C Website", "Skincare", 0.18, 1.65, 220000, ""),
        ("Summer Sun Care Push 2025", date(2025, 4, 10), date(2025, 4, 24), "Amazon India", "Sun Care", 0.15, 1.80, 310000, ""),
        ("End of Season Sale 2025", date(2025, 6, 20), date(2025, 6, 30), "All", "All", 0.22, 1.85, 380000, ""),
        ("Amazon Great Indian Festival 2025", date(2025, 10, 12), date(2025, 10, 22), "Amazon India", "All", 0.28, 2.60, 850000, ""),
        ("Diwali Festive Extravaganza 2025", date(2025, 10, 24), date(2025, 11, 2), "All", "All", 0.25, 2.40, 920000, ""),
        ("Nykaa Pink Friday 2025", date(2025, 11, 21), date(2025, 11, 28), "Nykaa", "All", 0.25, 2.25, 500000, "Nykaa Pink Friday 2024"),
        ("Summer Sun Care Push 2026", date(2026, 4, 12), date(2026, 4, 26), "All", "Sun Care", 0.16, 1.85, 350000, "Summer Sun Care Push 2025"),
        ("End of Season Sale 2026", date(2026, 6, 19), date(2026, 6, 29), "All", "All", 0.22, 1.90, 410000, "End of Season Sale 2025"),
        ("Amazon Great Indian Festival 2026", date(2026, 10, 10), date(2026, 10, 20), "Amazon India", "All", 0.28, 2.65, 950000, "Amazon Great Indian Festival 2025"),
        # Upcoming planned events (Nov-Dec 2026)
        ("Diwali Mega Festive Sale 2026", date(2026, 11, 12), date(2026, 11, 22), "All", "All", 0.25, 2.50, 1100000, "Diwali Festive Extravaganza 2025"),
        ("Year-End Beauty Clearance 2026", date(2026, 12, 22), date(2026, 12, 31), "Brand D2C Website", "Body & Bath", 0.30, 2.10, 320000, "End of Season Sale 2026"),
    ]
    events_df = pd.DataFrame([
        {
            "Event name": e[0],
            "Event start date": e[1].isoformat(),
            "Event end date": e[2].isoformat(),
            "Sales channel": e[3],
            "Applicable category or SKU": e[4],
            "Planned discount": e[5],
            "Expected demand uplift": e[6],
            "Marketing spend": e[7],
            "Historical comparable event": e[8],
        }
        for e in events_data
    ])

    # Precompute daily event uplift lookup
    event_map: Dict[Tuple[date, str, str], Tuple[float, float]] = {}
    for e in events_data:
        ename, s_dt, e_dt, ch, cat_app, disc, uplift, _, _ = e
        if s_dt <= end_date:
            cur = s_dt
            while cur <= min(e_dt, end_date):
                event_map[(cur, ch, cat_app)] = (uplift, disc)
                cur += timedelta(days=1)

    # 4. Historical Sales (daily SKU x Channel)
    # Vectorized / fast generation per SKU-channel
    sales_chunks = []
    n_days = len(dates)
    day_idx = np.arange(n_days)
    dow_mults = np.array([0.90, 0.92, 0.95, 0.98, 1.08, 1.22, 1.18])  # Mon-Sun
    date_dows = dates.dayofweek.values
    date_months = dates.month.values
    date_objs = dates.date

    for _, sku in sku_master.iterrows():
        arch = sku["_archetype"]
        cat = sku["Category"]
        cmeta = CATEGORIES[cat]
        mrp = sku["MRP"]
        cost = sku["Standard cost"]
        gst = sku["GST rate"]
        launch_dt = date.fromisoformat(sku["Launch date"])

        # Base daily total demand across all channels
        if arch == "high_growth":
            base_daily = float(rng.uniform(14, 28))
            trend_slope = float(rng.uniform(0.0012, 0.0022))  # ~45-80% annual growth
        elif arch == "intermittent":
            base_daily = float(rng.uniform(2.5, 5.5))
            trend_slope = 0.0
        elif arch == "slow_moving":
            base_daily = float(rng.uniform(1.5, 4.0))
            trend_slope = -0.0005
        elif arch == "new_launch":
            base_daily = float(rng.uniform(8, 16))
            trend_slope = 0.003
        else:
            base_daily = float(rng.uniform(6, 18))
            trend_slope = float(rng.uniform(0.0002, 0.0006))

        season_arr = np.array([cmeta["seasonality"][m - 1] for m in date_months])
        dow_arr = dow_mults[date_dows]
        trend_arr = np.maximum(0.4, 1.0 + trend_slope * day_idx)

        # Active mask (after launch date)
        active_mask = np.array([d >= launch_dt for d in date_objs])
        if not active_mask.any():
            continue

        for ch_meta in CHANNELS:
            ch_name = ch_meta["name"]
            # Not every SKU on Blinkit
            if ch_name == "Blinkit Quick Commerce" and arch in ("intermittent", "slow_moving"):
                continue

            lam = base_daily * ch_meta["share"] * season_arr * dow_arr * trend_arr
            # Promo & stockout arrays
            promo_ind = np.zeros(n_days, dtype=int)
            disc_pct = np.full(n_days, ch_meta["disc_avg"] * rng.uniform(0.7, 1.2))
            for di, d_obj in enumerate(date_objs):
                if not active_mask[di]:
                    continue
                up1 = event_map.get((d_obj, ch_name, cat))
                up2 = event_map.get((d_obj, "All", cat))
                up3 = event_map.get((d_obj, ch_name, "All"))
                up4 = event_map.get((d_obj, "All", "All"))
                hit = up1 or up2 or up3 or up4
                if hit:
                    lam[di] *= hit[0]
                    disc_pct[di] = hit[1]
                    promo_ind[di] = 1

            # Stockout periods (realistic 5-8 day stockout windows for ~20% of SKUs)
            in_stock = np.ones(n_days, dtype=int)
            if rng.random() < 0.25 and arch != "slow_moving":
                so_start = int(rng.integers(60, max(61, n_days - 20)))
                so_len = int(rng.integers(4, 10))
                in_stock[so_start : min(n_days, so_start + so_len)] = 0

            if arch == "intermittent":
                # Zero-inflated demand (only ~30% of days have orders)
                occ = rng.random(n_days) < 0.30
                gross_units = np.where(occ & active_mask & (in_stock == 1), rng.poisson(np.maximum(0.5, lam * 2.5)), 0)
            else:
                gross_units = np.where(active_mask & (in_stock == 1), rng.poisson(np.maximum(0.1, lam)), 0)

            # Filter to active days
            idx_keep = np.where(active_mask)[0]
            # For intermittent, keep zero-sales days too if in_stock==1? Keeping ~45% of days keeps file compact while preserving zero-sales signal
            if len(idx_keep) == 0:
                continue

            g_u = gross_units[idx_keep]
            c_u = np.minimum(g_u, rng.binomial(g_u, ch_meta["cancel_rate"]))
            rem = g_u - c_u
            ret_rate = min(0.25, cmeta["return_rate"] * ch_meta["return_mult"])
            r_u = np.minimum(rem, rng.binomial(rem, ret_rate))
            n_u = np.maximum(0, g_u - c_u - r_u)

            d_pct = np.round(disc_pct[idx_keep], 4)
            sell_price = np.round(mrp * (1.0 - d_pct), 2)
            gross_val = np.round(g_u * mrp, 2)
            disc_amt = np.round(g_u * (mrp - sell_price), 2)
            net_incl = np.round(n_u * sell_price, 2)
            net_excl = np.round(net_incl / (1.0 + gst / 100.0), 2)

            df_ch = pd.DataFrame({
                "Date": [date_objs[k].isoformat() for k in idx_keep],
                "SKU ID": sku["SKU ID"],
                "SKU name": sku["SKU description"],
                "Category": cat,
                "Subcategory": sku["Subcategory"],
                "Brand": brand_name,
                "Sales channel": ch_name,
                "Gross units sold": g_u,
                "Returned units": r_u,
                "Cancelled units": c_u,
                "Net units sold": n_u,
                "MRP": mrp,
                "Selling price": sell_price,
                "Gross sales value": gross_val,
                "Discount amount": disc_amt,
                "GST rate": gst,
                "Net sales value excluding GST": net_excl,
                "Net sales value including GST": net_incl,
                "Product cost": cost,
                "Promotional event indicator": promo_ind[idx_keep],
                "In-stock or availability indicator": in_stock[idx_keep],
            })
            sales_chunks.append(df_ch)

    historical_sales = pd.concat(sales_chunks, ignore_index=True)

    # 5. Inventory Snapshot (as of end_date) — with multiple inbound shipments for some SKUs
    inv_rows = []
    # Compute recent 30-day average daily demand per SKU to make inventory realistic
    recent_cutoff = (end_date - timedelta(days=30)).isoformat()
    recent_sales = historical_sales[historical_sales["Date"] >= recent_cutoff].groupby("SKU ID")["Net units sold"].sum() / 30.0

    for idx, sku in sku_master.iterrows():
        sid = sku["SKU ID"]
        arch = sku["_archetype"]
        avg_d = float(recent_sales.get(sid, 4.0))
        avg_d = max(1.0, avg_d)

        if arch == "high_growth":
            # Tight inventory (8-16 days) -> will stock out during Diwali!
            avail = int(avg_d * rng.uniform(7, 15))
            in_transit = int(avg_d * rng.uniform(5, 10)) if idx % 2 == 0 else 0
        elif arch == "slow_moving":
            # Excess & aging inventory (140-220 days)
            avail = int(avg_d * rng.uniform(140, 220))
            in_transit = 0
        elif arch == "new_launch":
            avail = int(rng.integers(120, 280))
            in_transit = int(rng.integers(100, 250))
        else:
            avail = int(avg_d * rng.uniform(18, 42))
            in_transit = int(avg_d * rng.uniform(10, 20)) if idx % 3 == 0 else 0

        reserved = int(avail * rng.uniform(0.03, 0.08))
        damaged = int(avail * rng.uniform(0.005, 0.025))
        receipt_age_days = int(rng.integers(130, 210)) if arch == "slow_moving" else int(rng.integers(10, 65))
        receipt_dt = (end_date - timedelta(days=receipt_age_days)).isoformat()
        expiry_dt = (end_date + timedelta(days=int(sku["Shelf life"]) - receipt_age_days)).isoformat()
        inbound_dt = (end_date + timedelta(days=int(rng.integers(4, 14)))).isoformat() if in_transit > 0 else ""

        inv_rows.append({
            "SKU ID": sid,
            "Inventory location": "BLR-FC-01 (Bengaluru Central)",
            "Inventory snapshot date": end_date.isoformat(),
            "Available inventory": avail,
            "Reserved inventory": reserved,
            "Damaged or non-saleable inventory": damaged,
            "Inventory in transit": in_transit,
            "Expected inbound date": inbound_dt,
            "Unit inventory cost": sku["Standard cost"],
            "Inventory receipt date": receipt_dt,
            "Batch ID": f"BATCH-{sid[-3:]}-A",
            "Expiry date": expiry_dt,
        })

        # Add a second inbound shipment row for 15 SKUs to test multiple inbound shipments
        if idx % 7 == 0 and in_transit > 0:
            inv_rows.append({
                "SKU ID": sid,
                "Inventory location": "MUM-FC-02 (Bhiwandi West)",
                "Inventory snapshot date": end_date.isoformat(),
                "Available inventory": int(avail * 0.25),
                "Reserved inventory": 0,
                "Damaged or non-saleable inventory": 0,
                "Inventory in transit": int(in_transit * 0.6),
                "Expected inbound date": (end_date + timedelta(days=int(rng.integers(15, 24)))).isoformat(),
                "Unit inventory cost": sku["Standard cost"],
                "Inventory receipt date": receipt_dt,
                "Batch ID": f"BATCH-{sid[-3:]}-B",
                "Expiry date": expiry_dt,
            })

    inventory_df = pd.DataFrame(inv_rows)

    # 6. Purchase Order History (historical completed + open committed POs)
    po_rows = []
    po_counter = 1001
    for idx, sku in sku_master.iterrows():
        sid = sku["SKU ID"]
        v_rows = vendor_master[vendor_master["SKU mapping"] == sid]
        v_pref = v_rows.iloc[0]
        # 4 historical POs per SKU
        for p in range(4):
            rel_dt = end_date - timedelta(days=int(rng.integers(45 + p * 90, 85 + p * 90)))
            std_lt = int(v_pref["Standard lead time"])
            committed_dt = rel_dt + timedelta(days=std_lt)
            delay = int(rng.choice([0, 0, 1, 2, 4, -1], p=[0.40, 0.15, 0.15, 0.12, 0.10, 0.08]))
            actual_dt = committed_dt + timedelta(days=delay)
            ord_qty = int(max(v_pref["Minimum order quantity"], int(rng.integers(2, 8)) * v_pref["Order lot size"]))
            fill_pct = float(rng.choice([1.0, 1.0, 0.95, 0.90, 0.85], p=[0.55, 0.15, 0.12, 0.10, 0.08]))
            rec_qty = int(round(ord_qty * fill_pct))
            rej_qty = int(rng.integers(0, max(1, int(rec_qty * 0.02)))) if rng.random() < 0.2 else 0
            po_rows.append({
                "Purchase order ID": f"PO-{po_counter}",
                "SKU ID": sid,
                "Vendor ID": v_pref["Vendor ID"],
                "Vendor name": v_pref["Vendor name"],
                "Purchase order release date": rel_dt.isoformat(),
                "Ordered quantity": ord_qty,
                "Committed delivery date": committed_dt.isoformat(),
                "Actual inbound date": actual_dt.isoformat(),
                "Received quantity": rec_qty,
                "Rejected quantity": rej_qty,
                "Unit procurement cost": v_pref["Procurement cost"],
                "Payment terms": v_pref["Payment terms"],
                "Purchase order status": "Completed",
            })
            po_counter += 1

    # Add open committed POs matching in-transit inventory
    for _, inv in inventory_df[inventory_df["Inventory in transit"] > 0].iterrows():
        sid = inv["SKU ID"]
        v_pref = vendor_master[vendor_master["SKU mapping"] == sid].iloc[0]
        rel_dt = end_date - timedelta(days=int(rng.integers(3, 10)))
        po_rows.append({
            "Purchase order ID": f"PO-{po_counter}",
            "SKU ID": sid,
            "Vendor ID": v_pref["Vendor ID"],
            "Vendor name": v_pref["Vendor name"],
            "Purchase order release date": rel_dt.isoformat(),
            "Ordered quantity": int(inv["Inventory in transit"]),
            "Committed delivery date": inv["Expected inbound date"],
            "Actual inbound date": "",
            "Received quantity": 0,
            "Rejected quantity": 0,
            "Unit procurement cost": v_pref["Procurement cost"],
            "Payment terms": v_pref["Payment terms"],
            "Purchase order status": "Committed",
        })
        po_counter += 1

    po_history = pd.DataFrame(po_rows)
    sku_master_clean = sku_master.drop(columns=["_archetype"])

    return {
        "Historical Sales": historical_sales,
        "Inventory": inventory_df,
        "Purchase Order History": po_history,
        "SKU Master": sku_master_clean,
        "Vendor Master": vendor_master,
        "Promotional Calendar": events_df,
    }


def export_workbook(sheets: Dict[str, pd.DataFrame], out_path: str) -> str:
    """Fast write-only openpyxl export for large multi-sheet workbooks."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    wb = openpyxl.Workbook(write_only=True)
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1E3A5F")
    for sheet_name, df in sheets.items():
        ws = wb.create_sheet(title=sheet_name[:31])
        headers = list(df.columns)
        # Write header row
        ws.append(headers)
        for row in df.itertuples(index=False, name=None):
            ws.append(list(row))
    wb.save(out_path)
    return out_path


def create_blank_template(out_path: str) -> str:
    """Create a formatted blank Excel template with Field Guide and all 6 sheets."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    header_fill = PatternFill("solid", fgColor="0F172A")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    schema = {
        "Historical Sales": [
            ("Date", "Required", "YYYY-MM-DD", "Transaction or daily aggregation date"),
            ("SKU ID", "Required", "Text", "Unique SKU identifier"),
            ("SKU name", "Optional", "Text", "Product display name"),
            ("Category", "Required", "Text", "Top-level product category"),
            ("Subcategory", "Optional", "Text", "Subcategory classification"),
            ("Brand", "Optional", "Text", "Brand name"),
            ("Sales channel", "Required", "Text", "e.g. Brand D2C Website, Amazon, Nykaa, Blinkit"),
            ("Gross units sold", "Required", "Integer >= 0", "Total units ordered before returns/cancellations"),
            ("Returned units", "Optional", "Integer >= 0", "Units returned by customers"),
            ("Cancelled units", "Optional", "Integer >= 0", "Units cancelled prior to dispatch"),
            ("Net units sold", "Required", "Integer >= 0", "Gross - Cancelled - Returned units"),
            ("MRP", "Required", "Number (INR)", "Maximum Retail Price inclusive of GST"),
            ("Selling price", "Required", "Number (INR)", "Actual selling price per unit inclusive of GST"),
            ("Gross sales value", "Optional", "Number (INR)", "Gross units * MRP"),
            ("Discount amount", "Optional", "Number (INR)", "Total discount given"),
            ("GST rate", "Required", "Number (%)", "GST percentage e.g. 18 or 12"),
            ("Net sales value excluding GST", "Optional", "Number (INR)", "Net revenue before GST"),
            ("Net sales value including GST", "Optional", "Number (INR)", "Net revenue including GST"),
            ("Product cost", "Optional", "Number (INR)", "COGS per unit"),
            ("Promotional event indicator", "Optional", "0 or 1", "1 if sold during promotional event"),
            ("In-stock or availability indicator", "Optional", "0 or 1", "1 if SKU was in stock, 0 if stocked out"),
        ],
        "Inventory": [
            ("SKU ID", "Required", "Text", "Matches SKU Master"),
            ("Inventory location", "Optional", "Text", "Warehouse / FC code"),
            ("Inventory snapshot date", "Required", "YYYY-MM-DD", "As-of date of stock count"),
            ("Available inventory", "Required", "Integer >= 0", "Saleable on-hand units"),
            ("Reserved inventory", "Optional", "Integer >= 0", "Allocated to open orders"),
            ("Damaged or non-saleable inventory", "Optional", "Integer >= 0", "Damaged/quarantined units"),
            ("Inventory in transit", "Optional", "Integer >= 0", "Open PO units in transit"),
            ("Expected inbound date", "Optional", "YYYY-MM-DD", "ETA for in-transit stock"),
            ("Unit inventory cost", "Optional", "Number (INR)", "Weighted average unit cost"),
            ("Inventory receipt date", "Optional", "YYYY-MM-DD", "Date stock was received (for aging)"),
            ("Batch ID", "Optional", "Text", "Lot/batch identifier"),
            ("Expiry date", "Optional", "YYYY-MM-DD", "Shelf-life expiry date"),
        ],
        "Purchase Order History": [
            ("Purchase order ID", "Required", "Text", "Unique PO number"),
            ("SKU ID", "Required", "Text", "SKU ordered"),
            ("Vendor ID", "Required", "Text", "Vendor code"),
            ("Vendor name", "Optional", "Text", "Supplier legal/trade name"),
            ("Purchase order release date", "Required", "YYYY-MM-DD", "Date PO was issued"),
            ("Ordered quantity", "Required", "Integer > 0", "Units ordered"),
            ("Committed delivery date", "Optional", "YYYY-MM-DD", "Promised delivery date"),
            ("Actual inbound date", "Optional", "YYYY-MM-DD", "Actual receipt date (blank if open)"),
            ("Received quantity", "Optional", "Integer >= 0", "Units received"),
            ("Rejected quantity", "Optional", "Integer >= 0", "Units rejected at QC"),
            ("Unit procurement cost", "Required", "Number (INR)", "PO unit cost"),
            ("Payment terms", "Optional", "Text", "e.g. Net 30, Net 45"),
            ("Purchase order status", "Required", "Text", "Completed / Committed / Cancelled"),
        ],
        "SKU Master": [
            ("SKU ID", "Required", "Text", "Unique SKU identifier"),
            ("SKU description", "Required", "Text", "Product name & pack size"),
            ("Category", "Required", "Text", "Product category"),
            ("Subcategory", "Optional", "Text", "Product subcategory"),
            ("MRP", "Required", "Number (INR)", "Maximum Retail Price"),
            ("Standard cost", "Required", "Number (INR)", "Standard COGS per unit"),
            ("GST rate", "Required", "Number (%)", "GST rate (%)"),
            ("Launch date", "Optional", "YYYY-MM-DD", "Product launch date"),
            ("Lifecycle stage", "Optional", "Text", "New Launch / Growth / Core / Mature / Declining"),
            ("Shelf life", "Optional", "Integer (Days)", "Total shelf life in days"),
            ("Minimum display stock", "Optional", "Integer >= 0", "Minimum floor/safety presentation stock"),
            ("Pack size", "Optional", "Integer >= 1", "Case/carton pack size"),
            ("Active/inactive status", "Required", "Active/Inactive", "Whether SKU is active"),
            ("Comparable SKU for new product forecasting", "Optional", "Text", "Reference SKU ID for new launches"),
        ],
        "Vendor Master": [
            ("Vendor ID", "Required", "Text", "Unique vendor code"),
            ("Vendor name", "Required", "Text", "Supplier name"),
            ("SKU mapping", "Required", "Text", "SKU ID supplied"),
            ("Standard lead time", "Required", "Integer (Days)", "Standard procurement lead time"),
            ("Minimum order quantity", "Required", "Integer >= 1", "MOQ per PO"),
            ("Order lot size", "Optional", "Integer >= 1", "Order multiple"),
            ("Maximum purchase capacity", "Optional", "Integer >= 1", "Max units per capacity period"),
            ("Capacity period", "Optional", "Text", "Monthly / Weekly"),
            ("Procurement cost", "Required", "Number (INR)", "Unit purchase cost"),
            ("Payment terms", "Optional", "Text", "e.g. Net 30, Net 45"),
            ("Vendor reliability", "Optional", "0 to 1", "Historical fill/reliability score"),
            ("Preferred vendor indicator", "Optional", "Yes/No", "Primary vendor flag"),
        ],
        "Promotional Calendar": [
            ("Event name", "Required", "Text", "Campaign or festive event name"),
            ("Event start date", "Required", "YYYY-MM-DD", "Start date"),
            ("Event end date", "Required", "YYYY-MM-DD", "End date"),
            ("Sales channel", "Required", "Text", "Channel or 'All'"),
            ("Applicable category or SKU", "Required", "Text", "Category, SKU ID, or 'All'"),
            ("Planned discount", "Required", "Decimal (0-1)", "e.g. 0.25 for 25% discount"),
            ("Expected demand uplift", "Required", "Multiplier (>=1)", "e.g. 2.5 for 2.5x baseline"),
            ("Marketing spend", "Optional", "Number (INR)", "Planned ad/promo spend"),
            ("Historical comparable event", "Optional", "Text", "Prior event name for benchmarking"),
        ],
    }

    # Field Guide sheet first
    fg = wb.create_sheet("Field_Guide")
    fg.append(["Worksheet", "Field Name", "Requirement", "Format / Type", "Description"])
    for col_idx in range(1, 6):
        c = fg.cell(row=1, column=col_idx)
        c.fill = header_fill
        c.font = header_font
        c.border = thin_border
    for sname, cols in schema.items():
        for fname, req, fmt, desc in cols:
            fg.append([sname, fname, req, fmt, desc])
    fg.column_dimensions["A"].width = 24
    fg.column_dimensions["B"].width = 36
    fg.column_dimensions["C"].width = 14
    fg.column_dimensions["D"].width = 18
    fg.column_dimensions["E"].width = 52

    for sname, cols in schema.items():
        ws = wb.create_sheet(sname[:31])
        for idx, (fname, _, _, _) in enumerate(cols, start=1):
            cell = ws.cell(row=1, column=idx, value=fname)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
            cell.border = thin_border
            ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = max(18, len(fname) + 4)

    wb.save(out_path)
    return out_path


if __name__ == "__main__":
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base, "data")
    os.makedirs(data_dir, exist_ok=True)
    print("Generating synthetic 100-SKU D2C dataset...")
    sheets = generate_demo_dataset()
    for k, df in sheets.items():
        print(f"  {k}: {len(df):,} rows x {len(df.columns)} cols")
    sample_path = os.path.join(data_dir, "RetailPlan_AI_Sample_D2C_Data.xlsx")
    export_workbook(sheets, sample_path)
    print(f"Saved sample workbook -> {sample_path}")
    blank_path = os.path.join(data_dir, "RetailPlan_AI_Blank_Template.xlsx")
    create_blank_template(blank_path)
    print(f"Saved blank template -> {blank_path}")
