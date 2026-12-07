from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.pipeline import pipeline_spec_from_dict, run_section1
from tools.make_sample_data import generate


def _base(tpl_formulas):
    return {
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
        "formulas": tpl_formulas,
        "dashboard": {"enabled": True, "require_full_dax_and_logic_doc": True},
    }


@pytest.fixture
def samples(tmp_path) -> Path:
    from tools.make_sample_data import SAMPLE
    import shutil
    shutil.copy(SAMPLE / "sales.csv", tmp_path / "sales.csv")
    shutil.copy(SAMPLE / "budget.csv", tmp_path / "budget.csv")
    generate(tmp_path)
    return tmp_path


@pytest.mark.parametrize("source_type, name, extra", [
    ("excel", "sales.xlsx", "Sales"),
    ("sql", "sales.sqlite", ""),
    ("txt", "sales.txt", "auto"),
    ("txt", "sales_fixed.txt", "fixed:0-12,12-"),
])
def test_all_sources_produce_formula_workbook(samples, source_type, name, extra):
    spec_dict = _base([
        {"target_column": "Net_Profit", "formula_type": "custom", "expression": "={Gross_Revenue}-{Cost}"},
        {"target_column": "Margin", "formula_type": "margin",
         "bindings": {"revenue": "Gross_Revenue", "cost": "Cost"}},
        {"target_column": "Total_Gross", "formula_type": "total", "bindings": {"column": "Gross_Revenue"}},
    ])
    spec_dict["source"].update({"source_type": source_type, "path": str(samples / name),
                                "query_or_sheet_or_delimiter": extra})
    if source_type == "txt" and name == "sales_fixed.txt":
        pytest.skip("fixed-width sample has no typed headers aligned to the sales schema; covered in test_txt_modes")
    spec = pipeline_spec_from_dict(spec_dict)
    report = run_section1(spec, samples / "out" / "result.xlsx")

    wb = load_workbook(report.output_path)
    ws = wb["Processed_Data"]
    headers = [c.value for c in ws[1]]
    assert "Net_Profit" in headers and "Margin" in headers
    assert ws.cell(row=2, column=headers.index("Net_Profit") + 1).value == "=E2-F2"
    assert "Summary" in wb.sheetnames
    assert "Audit" in wb.sheetnames


def test_validation_and_audit_present(samples):
    spec_dict = _base([{"target_column": "Total_Gross", "formula_type": "total",
                        "bindings": {"column": "Gross_Revenue"}}])
    spec_dict["source"].update({"path": str(samples / "sales.xlsx"), "query_or_sheet_or_delimiter": "Sales"})
    report = run_section1(pipeline_spec_from_dict(spec_dict), samples / "out" / "v.xlsx")
    wb = load_workbook(report.output_path)
    assert wb["Processed_Data"].data_validations.dataValidation
    audit_text = " ".join(str(c.value) for row in wb["Audit"].iter_rows() for c in row if c.value)
    assert "Formula & Schema Audit" in audit_text


def test_protection_locks_formula_column(samples):
    spec_dict = _base([{"target_column": "Net_Profit", "formula_type": "custom",
                        "expression": "={Gross_Revenue}-{Cost}"}])
    spec_dict["target_table"]["protect_sheet"] = True
    spec_dict["source"].update({"path": str(samples / "sales.xlsx"), "query_or_sheet_or_delimiter": "Sales"})
    report = run_section1(pipeline_spec_from_dict(spec_dict), samples / "out" / "p.xlsx")
    ws = load_workbook(report.output_path)["Processed_Data"]
    assert ws.protection.sheet is True