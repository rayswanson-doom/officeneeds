from __future__ import annotations

import pytest

from app.excel_engine.formula_builder import FormulaError, resolve_prebuilt
from app.excel_engine.formula_library import row_formulas
from app.spec_schema import FormulaRule

COLS = ["Date", "Region", "Budget", "Actual"]


def test_variance_rows():
    f = row_formulas("variance", {"actual": "D", "budget": "C"}, 2, 3)
    assert f == ["=D2-C2", "=D3-C3"]


def test_variance_pct_is_blank_safe():
    f = row_formulas("variance_pct", {"actual": "D", "budget": "C"}, 2, 2)
    assert f == ['=IF(C2=0,"",(D2-C2)/C2)']


def test_growth_first_row_blank_then_relative():
    f = row_formulas("growth", {"value": "D"}, 2, 4)
    assert f[0] == ""
    assert f[1] == '=IF(D2=0,"",(D3-D2)/D2)'
    assert f[2] == '=IF(D3=0,"",(D4-D3)/D3)'


def test_margin_row_formula_uses_revenue_and_cost():
    f = row_formulas("margin", {"revenue": "E", "cost": "F"}, 2, 2)
    assert f == ['=IF(E2=0,"",(E2-F2)/E2)']


def test_prebuilt_total_resolves_to_summary_range():
    rf = resolve_prebuilt("Total", "total", {"column": "Actual"}, COLS, 6, "Financial_Model")
    assert rf.mode == "aggregate"
    assert rf.formulas == ["=SUM('Financial_Model'!$D$2:$D$7)"]


def test_prebuilt_variance_binds_by_name():
    rf = resolve_prebuilt("Variance", "variance", {"actual": "Actual", "budget": "Budget"}, COLS, 2, "S")
    assert rf.mode == "row"
    assert rf.formulas == ["=D2-C2", "=D3-C3"]


def test_prebuilt_rejects_missing_binding():
    with pytest.raises(FormulaError, match="actual"):
        resolve_prebuilt("Variance", "variance", {"budget": "Budget"}, COLS, 2, "S")


def test_prebuilt_rejects_unknown_column():
    with pytest.raises(FormulaError):
        resolve_prebuilt("Total", "total", {"column": "Nope"}, COLS, 2, "S")