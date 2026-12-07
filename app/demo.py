from __future__ import annotations

DEMO_DASHBOARD_SPEC = {
    "source": {
        "source_type": "excel",
        "path": "sample_data/budget.xlsx",
        "query_or_sheet_or_delimiter": "Budget",
    },
    "target_table": {
        "sheet_name": "Budget_Table",
        "columns": ["Date", "Region", "Budget", "Actual"],
        "renames": {},
        "types": {"Date": "date", "Region": "text", "Budget": "decimal", "Actual": "decimal"},
        "deduplicate_by": [],
        "fill_missing_strategy": "zero_or_empty",
        "validations": {},
        "protect_sheet": False,
    },
    "formulas": [],
    "dashboard": {
        "enabled": True,
        "title": "Budget vs Actual Dashboard",
        "theme": "executive_dark",
        "kpis": ["Total Budget", "Total Actual", "Variance", "Variance %", "Distinct Regions"],
        "charts": ["Monthly Trend", "Region Breakdown"],
        "require_full_dax_and_logic_doc": True,
    },
}

DEMO_DASHBOARD_OPTIONS = {
    "date_column": "Date",
    "variance_group": "Region",
    "variance_actual": "Actual",
    "variance_budget": "Budget",
}