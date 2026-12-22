from __future__ import annotations

import pandas as pd
import pytest

from app.excel_engine.formula_builder import FormulaError, resolve_prebuilt
from app.pipeline import pipeline_spec_from_dict, prepare_table, resolve_rule, run_section1
from app.spec_schema import FormulaRule
from app.templates_loader import TEMPLATE_NAMES, load_template

COLS = ["Date", "Region", "Budget", "Actual"]


def _spec(target_extra=None, formulas=None, source_path="x.xlsx"):
    target = {"sheet_name": "S", "columns": ["Date", "Region", "Units", "Revenue", "Cost"],
              "renames": {"Revenue": "Gross_Revenue"}}
    target.update(target_extra or {})
    return pipeline_spec_from_dict({
        "source": {"source_type": "excel", "path": source_path},
        "target_table": target,
        "formulas": formulas or [],
    })


# ---- prepare_table: the shared shaping path ----

def test_prepare_table_applies_dedup_renames_and_types():
    raw = pd.DataFrame({
        "Date": ["2026-01-05", "2026-01-05"], "Region": ["N", "N"],
        "Units": ["1,200", "1,200"], "Revenue": ["$10.5", "$10.5"], "Cost": ["1", "1"],
    })
    spec = _spec(target_extra={
        "types": {"Date": "date", "Units": "integer", "Gross_Revenue": "decimal", "Cost": "decimal"},
        "deduplicate_by": ["Date", "Region", "Revenue"],
    })
    out = prepare_table(spec, raw=raw)
    assert len(out) == 1
    assert list(out.columns) == ["Date", "Region", "Units", "Gross_Revenue", "Cost"]
    assert out["Units"].iloc[0] == 1200
    assert out["Gross_Revenue"].iloc[0] == pytest.approx(10.5)


def test_unknown_spec_key_is_rejected():
    with pytest.raises(ValueError, match="Unknown key"):
        pipeline_spec_from_dict({
            "source": {"source_type": "excel", "path": "x.xlsx"},
            "target_table": {"sheet_name": "S", "validation": {}},   # typo of 'validations'
        })


# ---- binding errors name the rule and the available columns ----

def test_missing_binding_message_names_rule_and_available_columns():
    with pytest.raises(FormulaError) as exc:
        resolve_prebuilt("Var", "variance", {"actual": "Actul", "budget": "Budget"}, COLS, 3, "S")
    msg = str(exc.value)
    assert "'variance'" in msg
    assert "Actul" in msg
    assert "Available columns" in msg
    assert "Actual" in msg


def test_pre_rename_name_in_binding_is_rejected_with_post_rename_hint():
    with pytest.raises(FormulaError) as exc:
        resolve_rule(FormulaRule("Margin", "margin", bindings={"revenue": "Revenue", "cost": "Cost"}),
                     ["Date", "Gross_Revenue", "Cost"], 3, "S")
    assert "Gross_Revenue" in str(exc.value)
    assert "after renames" in str(exc.value)


def test_aggregate_with_zero_rows_is_rejected():
    with pytest.raises(FormulaError, match="at least one data row"):
        resolve_prebuilt("Total", "total", {"column": "Actual"}, COLS, 0, "S")


def test_unknown_validation_column_is_rejected(tmp_path):
    src = tmp_path / "s.xlsx"
    pd.DataFrame({"Date": ["2026-01-05"], "Region": ["N"]}).to_excel(src, index=False)
    spec = _spec(target_extra={"columns": ["Date", "Region"], "renames": {},
                               "validations": {"Nope": ["a"]}}, source_path=str(src))
    with pytest.raises(ValueError, match="Nope"):
        run_section1(spec, tmp_path / "out.xlsx")


def test_workbook_row_count_matches_shared_prepare_path(tmp_path):
    src = tmp_path / "s.xlsx"
    pd.DataFrame({"Date": ["2026-01-05", "2026-01-05", "2026-02-01"], "Region": ["N", "N", "S"],
                  "Units": [1, 1, 2], "Revenue": [5.0, 5.0, 7.0], "Cost": [1.0, 1.0, 2.0]}).to_excel(src, index=False)
    spec = _spec(target_extra={"deduplicate_by": ["Date", "Region", "Revenue"]}, source_path=str(src))
    expected = len(prepare_table(spec))
    rep = run_section1(spec, tmp_path / "out.xlsx")
    assert rep.rows == expected == 2


# ---- bundled templates must bind to real columns ----

@pytest.mark.parametrize("name", TEMPLATE_NAMES)
def test_bundled_template_bindings_resolve(name):
    tpl = load_template(name)
    tt = tpl["target_table"]
    cols = [tt["renames"].get(c, c) for c in tt["columns"]]
    for key in ("types", "validations"):
        stray = [c for c in tt.get(key, {}) if c not in cols]
        assert not stray, f"{name}: {key} references unknown columns {stray}"
    for rule in tpl["formulas"]:
        resolve_rule(FormulaRule(**rule), cols, 3, tt["sheet_name"])