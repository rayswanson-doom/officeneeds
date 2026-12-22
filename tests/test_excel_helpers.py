from __future__ import annotations

import pytest
from openpyxl import Workbook

from app.excel_engine.excel_helpers import (
    auto_fit_columns, average_range, count_range, if_formula, range_ref,
    set_formula, sum_range, vlookup_formula,
)


def test_sum_average_count_ranges_are_absolute():
    assert sum_range("Processed_Data", 3, 2, 12) == "=SUM('Processed_Data'!$C$2:$C$12)"
    assert average_range("", 4, 2, 9) == "=AVERAGE($D$2:$D$9)"
    assert count_range("Data", 1, 2, 5) == "=COUNT('Data'!$A$2:$A$5)"


def test_range_ref_quotes_sheet_names_with_spaces():
    assert range_ref("My Sheet", 1, 2, 3) == "'My Sheet'!$A$2:$A$3"


def test_if_and_vlookup_builders():
    assert if_formula("A2>0", '"Yes"', '"No"') == '=IF(A2>0,"Yes","No")'
    assert vlookup_formula("B2", "Lookup!$A$2:$B$9", 2) == "=VLOOKUP(B2,Lookup!$A$2:$B$9,2,FALSE)"
    assert vlookup_formula("B2", "$A$2:$B$9", 2, exact=False).endswith(",TRUE)")


def test_set_formula_rejects_text_without_equals():
    ws = Workbook().active
    with pytest.raises(ValueError):
        set_formula(ws, 1, 1, "SUM(A1:A2)")
    set_formula(ws, 1, 1, "=SUM(A2:A3)", "#,##0.00")
    assert ws["A1"].value == "=SUM(A2:A3)"
    assert ws["A1"].number_format == "#,##0.00"


def test_auto_fit_respects_bounds():
    ws = Workbook().active
    ws["A1"] = "x" * 200
    ws["B1"] = 1
    auto_fit_columns(ws, min_width=8, max_width=45)
    assert ws.column_dimensions["A"].width == 45
    assert 8 <= ws.column_dimensions["B"].width <= 45