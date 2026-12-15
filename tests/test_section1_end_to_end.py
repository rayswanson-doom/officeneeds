from __future__ import annotations

import copy
import shutil
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.pipeline import pipeline_spec_from_dict, run_section1
from tools.make_sample_data import SAMPLE, generate

BASE_SPEC = {
    "source": {"source_type": "excel", "path": "", "query_or_sheet_or_delimiter": "Sales"},
    "target_table": {
        "sheet_name": "Processed_Data",
        "columns": ["Date", "Region", "Product", "Units", "Revenue", "Cost"],
        "renames": {"Revenue": "Gross_Revenue"},
        "types": {"Units": "integer", "Revenue": "decimal", "Cost": "decimal"},
        "deduplicate_by": ["Date", "Region", "Revenue"],
        "fill_missing_strategy": "zero_or_empty",
        "validations": {"Region": ["North", "South", "East", "West"]},
        "protect_sheet": False,
    },
    "formulas": [
        {"target_column": "Net_Profit", "formula_type": "custom",
         "expression": "={Gross_Revenue}-{Cost}"},
        {"target_column": "Margin", "formula_type": "margin",
         "bindings": {"revenue": "Gross_Revenue", "cost": "Cost"}},
        {"target_column": "Total_Gross", "formula_type": "total",
         "bindings": {"column": "Gross_Revenue"}},
    ],
    "dashboard": {"enabled": True, "require_full_dax_and_logic_doc": True},
}

# After renames the shaped columns are:
# A Date, B Region, C Product, D Units, E Gross_Revenue, F Cost, G Net_Profit, H Margin
# sales.csv has 12 rows; one exact duplicate (2026-02-16, North, 720) is removed -> 11 rows.
EXPECTED_ROWS = 11
LAST_ROW = 1 + EXPECTED_ROWS  # header is row 1, data rows 2..12


@pytest.fixture
def samples(tmp_path) -> Path:
    shutil.copy(SAMPLE / "sales.csv", tmp_path / "sales.csv")
    shutil.copy(SAMPLE / "budget.csv", tmp_path / "budget.csv")
    generate(tmp_path)
    return tmp_path


def _spec(samples: Path, name: str, source_type: str, extra: str, **overrides):
    spec = copy.deepcopy(BASE_SPEC)
    spec["source"].update(
        source_type=source_type,
        path=str(samples / name),
        query_or_sheet_or_delimiter=extra,
    )
    for key, value in overrides.items():
        spec[key] = value
    return pipeline_spec_from_dict(spec)


@pytest.mark.parametrize(
    "source_type, filename, extra",
    [
        ("excel", "sales.xlsx", "Sales"),
        ("sql", "sales.sqlite", ""),
        ("txt", "sales.txt", "auto"),
    ],
)
def test_each_source_type_produces_formula_workbook(samples, source_type, filename, extra):
    spec = _spec(samples, filename, source_type, extra)
    report = run_section1(spec, samples / "out" / f"{source_type}.xlsx")

    assert report.output_path.exists()
    assert report.rows == EXPECTED_ROWS
    assert report.row_formula_targets == ["Net_Profit", "Margin"]
    assert report.aggregate_targets == ["Total_Gross"]

    wb = load_workbook(report.output_path)
    ws = wb["Processed_Data"]
    headers = [c.value for c in ws[1]]
    assert headers == ["Date", "Region", "Product", "Units", "Gross_Revenue", "Cost",
                       "Net_Profit", "Margin"]
    assert ws["G2"].value == "=E2-F2"
    assert ws["H2"].value == '=IF(E2=0,"",(E2-F2)/E2)'
    assert "Summary" in wb.sheetnames
    assert "Audit" in wb.sheetnames


def test_summary_sheet_uses_post_rename_column_range(samples):
    spec = _spec(samples, "sales.xlsx", "excel", "Sales")
    report = run_section1(spec, samples / "out" / "summary.xlsx")
    summary = load_workbook(report.output_path)["Summary"]
    formula = summary["B2"].value
    assert formula.startswith("=SUM(")
    assert f"$E$2:$E${LAST_ROW}" in formula


def test_blank_units_are_filled_with_zero(samples):
    spec = _spec(samples, "sales.xlsx", "excel", "Sales")
    report = run_section1(spec, samples / "out" / "fill.xlsx")
    ws = load_workbook(report.output_path)["Processed_Data"]
    units = [ws.cell(row=r, column=4).value for r in range(2, LAST_ROW + 1)]
    assert all(v is not None for v in units)
    assert 0 in units


def test_validation_and_audit_present(samples):
    spec = _spec(samples, "sales.xlsx", "excel", "Sales")
    report = run_section1(spec, samples / "out" / "validation.xlsx")
    wb = load_workbook(report.output_path)
    assert wb["Processed_Data"].data_validations.dataValidation
    audit_text = " ".join(
        str(c.value) for row in wb["Audit"].iter_rows() for c in row if c.value is not None
    )
    assert "Formula & Schema Audit" in audit_text
    assert "Net_Profit" in audit_text


def test_protection_enabled_when_requested(samples):
    spec_dict = copy.deepcopy(BASE_SPEC)
    spec_dict["source"].update(path=str(samples / "sales.xlsx"), query_or_sheet_or_delimiter="Sales")
    spec_dict["target_table"]["protect_sheet"] = True
    report = run_section1(pipeline_spec_from_dict(spec_dict), samples / "out" / "protected.xlsx")
    ws = load_workbook(report.output_path)["Processed_Data"]
    assert ws.protection.sheet is True


def test_missing_source_file_raises(samples):
    spec = _spec(samples, "does_not_exist.xlsx", "excel", "Sales")
    with pytest.raises(FileNotFoundError):
        run_section1(spec, samples / "out" / "missing.xlsx")