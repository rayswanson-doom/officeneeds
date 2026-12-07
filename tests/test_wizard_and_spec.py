import json
from pathlib import Path
import pytest

from app.spec_schema import validate_spec
from app.wizard import run_wizard


def test_wizard_builds_and_writes_valid_spec(tmp_path: Path):
    answers = iter([
        "excel",
        "sample_data/sales.xlsx",
        "Q1_Sales",
        "Sales_Sheet",
        "Date, Region, Revenue, Cost",
        "Revenue=Gross_Revenue, Cost=Direct_Cost",
        "Date",
        "zero_or_empty",
        "y",
        "Net_Profit",
        "custom",
        "=C2-D2",
        "n",
        "y",
        "Sales Performance Review",
        "executive_dark",
        "Gross Revenue, Net Profit, Margin %",
        "Monthly Trend, Region Breakdown",
        "y",
        "Q1 Executive Deck",
        "modern_executive",
        "Overview, KPIs, Regional Insights, Next Steps",
        "y",
    ])

    out_file = tmp_path / "pipeline_spec.json"
    spec = run_wizard(
        ask=lambda _: next(answers),
        say=lambda _: None,
        output_json_path=out_file,
    )

    assert out_file.exists()
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert validate_spec(loaded) == []
    assert spec.source.source_type == "excel"
    assert spec.target_table.renames == {"Revenue": "Gross_Revenue", "Cost": "Direct_Cost"}
    assert len(spec.formulas) == 1
    assert spec.formulas[0].target_column == "Net_Profit"
    assert spec.dashboard.require_full_dax_and_logic_doc is True


def test_validate_spec_catches_invalid_source_and_missing_path():
    bad = {
        "source": {"source_type": "invalid_db", "path": ""},
        "target_table": {"sheet_name": ""},
        "dashboard": {"enabled": True, "require_full_dax_and_logic_doc": False},
    }
    errors = validate_spec(bad)
    assert len(errors) == 4