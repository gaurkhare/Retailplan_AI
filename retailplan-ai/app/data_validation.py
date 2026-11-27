"""
Data Ingestion, Auto-Column Mapping, and Validation Engine.
Handles multi-sheet Excel workbooks or individual sheet uploads.
"""
from __future__ import annotations

import io
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd


CANONICAL_SHEETS: Dict[str, Dict[str, List[str]]] = {
    "Historical Sales": {
        "required": ["Date", "SKU ID", "Category", "Sales channel", "Gross units sold", "Net units sold", "MRP", "Selling price", "GST rate"],
        "optional": [
            "SKU name", "Subcategory", "Brand", "Returned units", "Cancelled units",
            "Gross sales value", "Discount amount", "Net sales value excluding GST",
            "Net sales value including GST", "Product cost",
            "Promotional event indicator", "In-stock or availability indicator",
        ],
    },
    "Inventory": {
        "required": ["SKU ID", "Inventory snapshot date", "Available inventory"],
        "optional": [
            "Inventory location", "Reserved inventory", "Damaged or non-saleable inventory",
            "Inventory in transit", "Expected inbound date", "Unit inventory cost",
            "Inventory receipt date", "Batch ID", "Expiry date",
        ],
    },
    "Purchase Order History": {
        "required": ["Purchase order ID", "SKU ID", "Vendor ID", "Purchase order release date", "Ordered quantity", "Unit procurement cost", "Purchase order status"],
        "optional": [
            "Vendor name", "Committed delivery date", "Actual inbound date",
            "Received quantity", "Rejected quantity", "Payment terms",
        ],
    },
    "SKU Master": {
        "required": ["SKU ID", "SKU description", "Category", "MRP", "Standard cost", "GST rate", "Active/inactive status"],
        "optional": [
            "Subcategory", "Launch date", "Lifecycle stage", "Shelf life",
            "Minimum display stock", "Pack size", "Comparable SKU for new product forecasting",
        ],
    },
    "Vendor Master": {
        "required": ["Vendor ID", "Vendor name", "SKU mapping", "Standard lead time", "Minimum order quantity", "Procurement cost"],
        "optional": [
            "Order lot size", "Maximum purchase capacity", "Capacity period",
            "Payment terms", "Vendor reliability", "Preferred vendor indicator",
        ],
    },
    "Promotional Calendar": {
        "required": ["Event name", "Event start date", "Event end date", "Sales channel", "Applicable category or SKU", "Planned discount", "Expected demand uplift"],
        "optional": ["Marketing spend", "Historical comparable event"],
    },
}

SHEET_ALIASES = {
    "historical sales": "Historical Sales",
    "sales": "Historical Sales",
    "sheet 1": "Historical Sales",
    "inventory": "Inventory",
    "stock": "Inventory",
    "sheet 2": "Inventory",
    "purchase order history": "Purchase Order History",
    "po history": "Purchase Order History",
    "purchase orders": "Purchase Order History",
    "sheet 3": "Purchase Order History",
    "sku master": "SKU Master",
    "products": "SKU Master",
    "sheet 4": "SKU Master",
    "vendor master": "Vendor Master",
    "vendor master and constraints": "Vendor Master",
    "vendors": "Vendor Master",
    "sheet 5": "Vendor Master",
    "promotional calendar": "Promotional Calendar",
    "promotional and event calendar": "Promotional Calendar",
    "events": "Promotional Calendar",
    "sheet 6": "Promotional Calendar",
}


def _norm(s: str) -> str:
    return "".join(ch.lower() for ch in str(s) if ch.isalnum())


def auto_map_columns(df: pd.DataFrame, canonical_sheet: str) -> Tuple[pd.DataFrame, Dict[str, str]]:
    spec = CANONICAL_SHEETS[canonical_sheet]
    all_target_cols = spec["required"] + spec["optional"]
    norm_to_target = {_norm(c): c for c in all_target_cols}

    # Common synonyms
    synonyms = {
        "skucode": "SKU ID",
        "itemcode": "SKU ID",
        "productid": "SKU ID",
        "skuname": "SKU name",
        "channel": "Sales channel",
        "qty": "Net units sold",
        "units": "Net units sold",
        "unitssold": "Net units sold",
        "cost": "Standard cost",
        "cogs": "Product cost",
        "leadtime": "Standard lead time",
        "moq": "Minimum order quantity",
        "lotsize": "Order lot size",
        "availability": "In-stock or availability indicator",
        "instock": "In-stock or availability indicator",
        "promo": "Promotional event indicator",
    }

    mapping: Dict[str, str] = {}
    rename_dict: Dict[str, str] = {}
    for col in df.columns:
        nc = _norm(col)
        if nc in norm_to_target:
            target = norm_to_target[nc]
            mapping[col] = target
            rename_dict[col] = target
        elif nc in synonyms and synonyms[nc] in all_target_cols:
            target = synonyms[nc]
            mapping[col] = target
            rename_dict[col] = target
        else:
            mapping[col] = col

    mapped_df = df.rename(columns=rename_dict)
    return mapped_df, mapping


def parse_excel_upload(file_bytes: bytes, target_sheet: Optional[str] = None) -> Dict[str, pd.DataFrame]:
    excel = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
    parsed: Dict[str, pd.DataFrame] = {}
    for sheet_name in excel.sheet_names:
        if sheet_name.lower() in ("field_guide", "field guide", "readme", "instructions"):
            continue
        if target_sheet and len(excel.sheet_names) == 1:
            canon = target_sheet
        else:
            canon = SHEET_ALIASES.get(sheet_name.strip().lower())
            if not canon:
                # Try partial match
                low = sheet_name.strip().lower()
                for alias, c_name in SHEET_ALIASES.items():
                    if alias in low or c_name.lower() in low:
                        canon = c_name
                        break
        if canon and canon in CANONICAL_SHEETS:
            df = excel.parse(sheet_name)
            df, _ = auto_map_columns(df, canon)
            parsed[canon] = df
    return parsed


def validate_tables(tables: Dict[str, pd.DataFrame], manual_mappings: Optional[Dict[str, Dict[str, str]]] = None) -> Dict[str, Any]:
    warnings: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    sheet_summaries: Dict[str, Any] = {}
    column_mappings: Dict[str, Dict[str, str]] = {}

    for sname, spec in CANONICAL_SHEETS.items():
        if sname not in tables or tables[sname] is None or len(tables[sname]) == 0:
            errors.append({"sheet": sname, "type": "missing_sheet", "message": f"Worksheet '{sname}' is missing or empty."})
            sheet_summaries[sname] = {"present": False, "rows": 0, "cols": 0, "missing_required": spec["required"]}
            continue

        df = tables[sname].copy()
        if manual_mappings and sname in manual_mappings:
            df = df.rename(columns=manual_mappings[sname])
            tables[sname] = df

        df, cmap = auto_map_columns(df, sname)
        tables[sname] = df
        column_mappings[sname] = cmap

        missing_req = [c for c in spec["required"] if c not in df.columns]
        missing_opt = [c for c in spec["optional"] if c not in df.columns]
        if missing_req:
            errors.append({
                "sheet": sname,
                "type": "missing_required_columns",
                "message": f"Missing required columns in {sname}: {', '.join(missing_req)}",
            })
        if missing_opt:
            warnings.append({
                "sheet": sname,
                "type": "missing_optional_columns",
                "message": f"Optional columns absent in {sname} (defaults applied): {', '.join(missing_opt[:5])}{'...' if len(missing_opt) > 5 else ''}",
            })

        null_counts = {c: int(df[c].isna().sum()) for c in spec["required"] if c in df.columns and df[c].isna().sum() > 0}
        if null_counts:
            warnings.append({
                "sheet": sname,
                "type": "missing_values",
                "message": f"Missing values in required fields of {sname}: {null_counts}",
            })

        sheet_summaries[sname] = {
            "present": True,
            "rows": int(len(df)),
            "cols": int(len(df.columns)),
            "columns": list(df.columns),
            "missing_required": missing_req,
            "missing_optional": missing_opt,
            "null_counts": null_counts,
        }

    # Deep domain validations
    sales_df = tables.get("Historical Sales")
    sku_df = tables.get("SKU Master")
    inv_df = tables.get("Inventory")
    po_df = tables.get("Purchase Order History")
    vendor_df = tables.get("Vendor Master")

    reconciliation_stats = {
        "duplicate_sales_rows": 0,
        "invalid_dates": 0,
        "unmapped_skus": [],
        "abnormal_sales_outliers": 0,
        "unit_reconciliation_mismatches": 0,
        "stockout_observations": 0,
        "zero_sales_in_stock_observations": 0,
        "negative_inventory_rows": 0,
    }

    if sales_df is not None and len(sales_df) > 0:
        # Date validation
        if "Date" in sales_df.columns:
            parsed_dates = pd.to_datetime(sales_df["Date"], errors="coerce")
            inv_dt = int(parsed_dates.isna().sum())
            reconciliation_stats["invalid_dates"] = inv_dt
            if inv_dt > 0:
                warnings.append({"sheet": "Historical Sales", "type": "invalid_dates", "message": f"{inv_dt} rows have invalid Date values."})

        # Duplicate check (Date + SKU ID + Sales channel)
        if all(c in sales_df.columns for c in ["Date", "SKU ID", "Sales channel"]):
            dups = int(sales_df.duplicated(subset=["Date", "SKU ID", "Sales channel"]).sum())
            reconciliation_stats["duplicate_sales_rows"] = dups
            if dups > 0:
                warnings.append({"sheet": "Historical Sales", "type": "duplicates", "message": f"{dups} duplicate (Date, SKU ID, Sales channel) records detected."})

        # Gross - Cancelled - Returned == Net reconciliation
        if all(c in sales_df.columns for c in ["Gross units sold", "Net units sold"]):
            canc = sales_df["Cancelled units"].fillna(0) if "Cancelled units" in sales_df.columns else 0
            ret = sales_df["Returned units"].fillna(0) if "Returned units" in sales_df.columns else 0
            expected_net = sales_df["Gross units sold"].fillna(0) - canc - ret
            mismatches = int((expected_net - sales_df["Net units sold"].fillna(0)).abs().gt(0.01).sum())
            reconciliation_stats["unit_reconciliation_mismatches"] = mismatches
            if mismatches > 0:
                warnings.append({"sheet": "Historical Sales", "type": "reconciliation", "message": f"{mismatches} rows where Gross - Cancelled - Returned != Net units sold."})

        # Stockout vs zero sales distinction
        if "In-stock or availability indicator" in sales_df.columns and "Net units sold" in sales_df.columns:
            so_count = int((sales_df["In-stock or availability indicator"] == 0).sum())
            zero_in_stock = int(((sales_df["In-stock or availability indicator"] == 1) & (sales_df["Net units sold"] == 0)).sum())
            reconciliation_stats["stockout_observations"] = so_count
            reconciliation_stats["zero_sales_in_stock_observations"] = zero_in_stock

        # Abnormal sales outliers (> 5x SKU mean + 20)
        if all(c in sales_df.columns for c in ["SKU ID", "Net units sold"]):
            sku_means = sales_df.groupby("SKU ID")["Net units sold"].transform("mean")
            sku_stds = sales_df.groupby("SKU ID")["Net units sold"].transform("std").fillna(0)
            outliers = int((sales_df["Net units sold"] > (sku_means + 5 * np.maximum(sku_stds, 3))).sum())
            reconciliation_stats["abnormal_sales_outliers"] = outliers

    if sku_df is not None and sales_df is not None and "SKU ID" in sku_df.columns and "SKU ID" in sales_df.columns:
        master_skus = set(sku_df["SKU ID"].astype(str).unique())
        sales_skus = set(sales_df["SKU ID"].astype(str).unique())
        unmapped = sorted(list(sales_skus - master_skus))
        reconciliation_stats["unmapped_skus"] = unmapped[:20]
        if unmapped:
            warnings.append({"sheet": "Historical Sales", "type": "unmapped_skus", "message": f"{len(unmapped)} SKUs in Historical Sales are missing from SKU Master."})

    if inv_df is not None and "Available inventory" in inv_df.columns:
        neg_inv = int((inv_df["Available inventory"] < 0).sum())
        reconciliation_stats["negative_inventory_rows"] = neg_inv
        if neg_inv > 0:
            warnings.append({"sheet": "Inventory", "type": "negative_inventory", "message": f"{neg_inv} inventory rows have negative Available inventory; floored at 0 during planning."})

    # Quality score (0-100)
    penalty = min(40, len(errors) * 15 + len(warnings) * 3)
    quality_score = max(0, 100 - penalty)

    return {
        "is_valid": len(errors) == 0,
        "quality_score": quality_score,
        "errors": errors,
        "warnings": warnings,
        "sheet_summaries": sheet_summaries,
        "column_mappings": column_mappings,
        "reconciliation_stats": reconciliation_stats,
    }
