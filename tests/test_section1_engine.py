from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from app.excel_engine.formula_builder import (
    FormulaError,
    resolve_formula,
    shift_rows,
    tokenize,
)
from app.excel_engine.schema_shaper import ShapeError, build_schema_rows, shape_table
from app.excel_engine.workbook_exporter import export_workbook
from app.ingestion import load_source
from app.ingestion.excel_loader import load_excel
from app.ingestion.sql_loader import load_sql
from app.ingestion.txt_loader import load_txt
from app.pipeline import pipeline_spec_from_dict, run_section1
from app.spec_schema import FormulaRule, SourceConfig, TargetTableConfig
from tools.make_sample_data import SAMPLE, generate


@pytest.fixture
def sales_df() -> pd.DataFrame:
    return pd.read_csv(SAMPLE / "sales.csv", encoding="utf-8-sig")


# --- ingestion -----------------------------------------------------------

def test_sql_select_allowed_and_writes_rejected(tmp_path):
    db = tmp_path / "t.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE t (a INTEGER)")
        conn.executemany("INSERT INTO t VALUES (?)", [(1,), (2,), (3,)])
    assert len(load_sql(db, "SELECT a FROM t WHERE a > 1")) == 2
    with pytest.raises(ValueError):
        load_sql(db, "DELETE FROM t")
    with pytest.raises(ValueError):
        load_sql(db, "SELECT 1; DROP TABLE t")


def test_sql_blank_query_dumps_single_table_only(tmp_path):
    db = tmp_path / "one.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE only (x INTEGER)")
        conn.execute("INSERT INTO only VALUES (7)")
    assert load_sql(db, "")["x"].tolist() == [7]

    db2 = tmp_path / "two.sqlite"
    with sqlite3.connect(db2) as conn:
        conn.execute("CREATE TABLE a (x INTEGER)")
        conn.execute("CREATE TABLE b (x INTEGER)")
    with pytest.raises(ValueError, match="2 tables"):
        load_sql(db2, "")


def test_excel_loads_csv_and_xlsx(tmp_path, sales_df):
    csv_path = tmp_path / "s.csv"
    xlsx_path = tmp_path / "s.xlsx"
    sales_df.to_csv(csv_path, index=False)
    sales_df.to_excel(xlsx_path, sheet_name="Sales", index=False)
    assert load_excel(csv_path).shape == sales_df.shape
    assert load_excel(xlsx_path, "Sales").shape == sales_df.shape
    assert load_excel(xlsx_path, "0").shape == sales_df.shape


def test_txt_auto_and_explicit_delimiter(tmp_path, sales_df):
    path = tmp_path / "s.txt"
    sales_df.to_csv(path, sep="\t", index=False)
    assert load_txt(path, "auto").shape == sales_df.shape
    assert load_txt(path, "delimited", "\t").shape == sales_df.shape


# --- shaping -------------------------------------------------------------

def test_shape_selects_dedups_fills_and_renames(sales_df):
    cfg = TargetTableConfig(
        columns=["Date", "Region", "Units", "Revenue", "Cost"],
        renames={"Revenue": "Gross_Revenue"},
        deduplicate_by=["Date", "Region", "Revenue"],
        fill_missing_strategy="zero_or_empty",
    )
    out = shape_table(sales_df, cfg)
    assert len(out) == 11
    assert "Gross_Revenue" in out.columns and "Revenue" not in out.columns
    assert out["Units"].isna().sum() == 0
    assert "Product" not in out.columns


def test_shape_rejects_missing_column(sales_df):
    with pytest.raises(ShapeError, match="Nope"):
        shape_table(sales_df, TargetTableConfig(columns=["Nope"]))


def test_shape_rejects_unknown_fill_strategy(sales_df):
    with pytest.raises(ShapeError):
        shape_table(sales_df, TargetTableConfig(fill_missing_strategy="guess"))


# --- formulas ------------------------------------------------------------

def test_shift_rows_respects_absolute_and_function_names():
    assert shift_rows("=C2-D2", 3) == "=C5-D5"
    assert shift_rows("=$A$2+B2", 1) == "=$A$2+B3"
    assert shift_rows("=LOG10(B2)", 1) == "=LOG10(B3)"
    assert shift_rows("=Lookup!B2", 2) == "=Lookup!B4"


def test_tokenize_resolves_names_to_row_two():
    assert tokenize("={Revenue}-{Cost}", {"Revenue": "C", "Cost": "D"}) == "=C2-D2"
    with pytest.raises(FormulaError):
        tokenize("={Nope}", {"Revenue": "C"})


COLS = ["Date", "Region", "Revenue", "Cost"]


def test_row_formula_fills_every_row():
    rf = resolve_formula(FormulaRule("Net", "custom", "={Revenue}-{Cost}"), COLS, 11, "Processed_Data")
    assert rf.mode == "row"
    assert len(rf.formulas) == 11
    assert rf.formulas[0] == "=C2-D2"
    assert rf.formulas[10] == "=C12-D12"


def test_if_and_vlookup_row_formulas():
    rf_if = resolve_formula(FormulaRule("Tier", "if", '=IF({Revenue}>1000,"High","Low")'), COLS, 3, "S")
    assert rf_if.formulas[0] == '=IF(C2>1000,"High","Low")'
    assert rf_if.formulas[2] == '=IF(C4>1000,"High","Low")'

    rf_v = resolve_formula(
        FormulaRule("Price", "vlookup", "=VLOOKUP({Region},Lookup!$A$2:$B$10,2,FALSE)"), COLS, 3, "S"
    )
    assert rf_v.formulas[1] == "=VLOOKUP(B3,Lookup!$A$2:$B$10,2,FALSE)"


def test_aggregate_formulas_target_summary_range():
    rf = resolve_formula(FormulaRule("Total", "sum", "{Revenue}"), COLS, 11, "Processed_Data")
    assert rf.mode == "aggregate"
    assert rf.formulas == ["=SUM('Processed_Data'!C2:C12)"]
    avg = resolve_formula(FormulaRule("Avg", "average", "Cost"), COLS, 11, "Processed_Data")
    assert avg.formulas == ["=AVERAGE('Processed_Data'!D2:D12)"]


@pytest.mark.parametrize(
    "rule, match",
    [
        (FormulaRule("X", "custom", "C2-D2"), "must start with"),
        (FormulaRule("X", "bogus", "=1"), "Unknown formula type"),
        (FormulaRule("Revenue", "custom", "=1"), "clashes"),
        (FormulaRule("X", "vlookup", "=C2"), "no VLOOKUP"),
        (FormulaRule("X", "if", "=C2"), "no IF"),
        (FormulaRule("X", "sum", "Missing"), "source column"),
        (FormulaRule("", "custom", "=1"), "target name"),
    ],
)
def test_invalid_formula_rules_rejected(rule, match):
    with pytest.raises(FormulaError, match=match):
        resolve_formula(rule, COLS, 5, "S")


# --- export --------------------------------------------------------------

def test_export_round_trip_has_formulas_summary_and_audit(tmp_path, sales_df):
    cfg = TargetTableConfig(columns=["Date", "Region", "Product", "Units", "Revenue", "Cost"], renames={})
    shaped = shape_table(sales_df, cfg)
    cols = list(shaped.columns)
    formulas = [
        resolve_formula(FormulaRule("Net", "custom", "={Revenue}-{Cost}"), cols, len(shaped), "Processed_Data"),
        resolve_formula(FormulaRule("Total", "sum", "{Revenue}"), cols, len(shaped), "Processed_Data"),
    ]
    out = export_workbook(shaped, formulas, tmp_path / "o.xlsx", "Processed_Data",
                          build_schema_rows(shaped, {}))
    wb = load_workbook(out)
    ws = wb["Processed_Data"]
    headers = [c.value for c in ws[1]]
    assert headers[-1] == "Net"
    net_col = headers.index("Net") + 1
    rev_letter = chr(ord("A") + cols.index("Revenue"))
    cost_letter = chr(ord("A") + cols.index("Cost"))
    assert ws.cell(row=2, column=net_col).value == f"={rev_letter}2-{cost_letter}2"
    assert ws.freeze_panes == "A2"
    assert wb["Summary"]["B2"].value.startswith("=SUM('Processed_Data'!")
    audit = wb["Audit"]
    assert any(c.value == "Source Expression" for row in audit.iter_rows() for c in row)


def test_export_rejects_reserved_sheet_name(tmp_path, sales_df):
    with pytest.raises(ValueError, match="reserved"):
        export_workbook(sales_df, [], tmp_path / "x.xlsx", "Audit", [])


# --- end-to-end across all three source types ----------------------------

def _spec(source_type: str, path: Path, extra: str) -> dict:
    return {
        "source": {"source_type": source_type, "path": str(path), "query_or_sheet_or_delimiter": extra},
        "target_table": {
            "sheet_name": "Processed_Data",
            "columns": ["Date", "Region", "Product", "Units", "Revenue", "Cost"],
            "renames": {"Revenue": "Gross_Revenue"},
            "deduplicate_by": ["Date", "Region", "Revenue"],
            "fill_missing_strategy": "zero_or_empty",
        },
        "formulas": [
            {"target_column": "Net_Profit", "formula_type": "custom", "expression": "={Gross_Revenue}-{Cost}"},
            {"target_column": "Total_Gross", "formula_type": "sum", "expression": "{Gross_Revenue}"},
        ],
        "dashboard": {"enabled": True, "require_full_dax_and_logic_doc": True},
    }


@pytest.mark.parametrize(
    "source_type, filename, extra",
    [("excel", "sales.xlsx", "Sales"), ("sql", "sales.sqlite", ""), ("txt", "sales.txt", "auto")],
)
def test_end_to_end_pipeline(tmp_path, source_type, filename, extra):
    shutil.copy(SAMPLE / "sales.csv", tmp_path / "sales.csv")
    shutil.copy(SAMPLE / "budget.csv", tmp_path / "budget.csv")
    generate(tmp_path)
    spec = pipeline_spec_from_dict(_spec(source_type, tmp_path / filename, extra))

    report = run_section1(spec, tmp_path / "out" / "result.xlsx")

    assert report.output_path.exists()
    assert report.rows == 11
    assert report.row_formula_targets == ["Net_Profit"]
    assert report.aggregate_targets == ["Total_Gross"]

    ws = load_workbook(report.output_path)["Processed_Data"]
    headers = [c.value for c in ws[1]]
    assert "Gross_Revenue" in headers and "Net_Profit" in headers
    net_col = headers.index("Net_Profit") + 1
    assert ws.cell(row=2, column=net_col).value == "=E2-F2"
    units_col = headers.index("Units") + 1
    assert all(ws.cell(row=r, column=units_col).value is not None for r in range(2, 13))


def test_generated_sample_files_exist(tmp_path):
    shutil.copy(SAMPLE / "sales.csv", tmp_path / "sales.csv")
    shutil.copy(SAMPLE / "budget.csv", tmp_path / "budget.csv")
    written = generate(tmp_path)
    assert all(p.exists() for p in written)
    assert {p.suffix for p in written} == {".txt", ".xlsx", ".sqlite"}