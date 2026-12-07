from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app.excel_engine.excel_helpers import (
    auto_fit_columns, set_formula, style_body, style_header,
)
from app.excel_engine.formula_builder import ResolvedFormula
from app.excel_engine.protection import lock_header_and_formulas, protect_sheet
from app.paths import resource_path

RESERVED_SHEETS = {"summary", "audit"}
_BAD_SHEET_CHARS = set("[]:*?/\\")


def load_style(path: Optional[Path] = None) -> Dict:
    style_path = Path(path) if path else resource_path("templates", "excel", "default_style.json")
    return json.loads(style_path.read_text(encoding="utf-8"))


def _check_sheet_name(name: str) -> None:
    if not name or len(name) > 31 or any(ch in _BAD_SHEET_CHARS for ch in name):
        raise ValueError(f"Invalid Excel sheet name '{name}'.")
    if name.lower() in RESERVED_SHEETS:
        raise ValueError(f"Sheet name '{name}' is reserved for the generated output.")


def _py(value):
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if value is pd.NA:
        return None
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            return value
    return value


def export_workbook(
    df: pd.DataFrame,
    formulas: Sequence[ResolvedFormula],
    output_path: Path,
    sheet_name: str,
    schema_rows: List[list],
    style: Optional[Dict] = None,
    validations: Optional[Dict[str, List[str]]] = None,
    protect: bool = False,
    protect_password: Optional[str] = None,
) -> Path:
    """Write the data sheet (with row formulas), a Summary sheet (aggregates), and an Audit sheet."""
    _check_sheet_name(sheet_name)
    style = style or load_style()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    n = len(df)
    row_fs = [f for f in formulas if f.mode == "row"]
    agg_fs = [f for f in formulas if f.mode == "aggregate"]
    for f in row_fs:
        if len(f.formulas) != n:
            raise ValueError(f"Formula '{f.target}' has {len(f.formulas)} rows; expected {n}.")

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name

    base_cols = [str(c) for c in df.columns]
    headers = base_cols + [f.target for f in row_fs]
    n_base = len(base_cols)

    for c, header in enumerate(headers, start=1):
        style_header(ws.cell(row=1, column=c, value=header), style["font_name"], style["font_size"],
                     style["header_bold"], style["header_font_color"], style["header_fill"])

    number_fmt: Dict[int, str] = {}
    for c, col in enumerate(df.columns, start=1):
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            number_fmt[c] = style["date_format"]
        elif pd.api.types.is_numeric_dtype(df[col]):
            number_fmt[c] = style["number_format"]
    for k in range(len(row_fs)):
        number_fmt[n_base + 1 + k] = style["number_format"]

    zebra = style.get("zebra_fill")
    values = df.astype(object).where(df.notna(), None)
    for r, row in enumerate(values.itertuples(index=False), start=2):
        for c, val in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=_py(val))
        for k, f in enumerate(row_fs):
            text = f.formulas[r - 2]
            if text:
                set_formula(ws, r, n_base + 1 + k, text)
            else:
                ws.cell(row=r, column=n_base + 1 + k, value=None)
        for c in range(1, len(headers) + 1):
            style_body(ws.cell(row=r, column=c), style["font_name"], style["font_size"],
                       number_fmt.get(c), zebra if r % 2 == 1 else None)

    auto_fit_columns(ws)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(n, 1) + 1}"

    if validations:
        from app.excel_engine.excel_helpers import add_data_validation_list
        for col_name, options in validations.items():
            if col_name in headers:
                add_data_validation_list(ws, headers.index(col_name) + 1, 2, max(n, 1) + 1, options)

    if agg_fs:
        sm = wb.create_sheet("Summary")
        for c, header in enumerate(["Metric", "Result"], start=1):
            style_header(sm.cell(row=1, column=c, value=header), style["font_name"], style["font_size"],
                         style["header_bold"], style["header_font_color"], style["header_fill"])
        for i, f in enumerate(agg_fs, start=2):
            sm.cell(row=i, column=1, value=f.target)
            set_formula(sm, i, 2, f.formulas[0], style["number_format"])
        auto_fit_columns(sm)

    au = wb.create_sheet("Audit")
    au["A1"] = "Formula & Schema Audit"
    au["A1"].font = Font(bold=True, size=13)
    audit_headers = ["Output Column / Metric", "Type", "Mode", "Source Expression",
                     "Excel Formula (first row)", "Rows Filled", "Location"]
    _write_table(au, 2, audit_headers, style)
    r = 3
    agg_index = 0
    for f in formulas:
        if f.mode == "row":
            location = f"'{sheet_name}' column {headers.index(f.target) + 1}"
        else:
            agg_index += 1
            location = f"Summary!B{agg_index + 1}"
        values_out = [f.target, f.formula_type, f.mode, f.expression,
                      f.formulas[0] if f.formulas else "", len(f.formulas), location]
        _write_text_row(au, r, values_out)
        r += 1

    r += 2
    au.cell(row=r, column=1, value="Schema Audit").font = Font(bold=True, size=13)
    r += 1
    _write_table(au, r, ["Position", "Output Column", "Source Column", "Dtype", "Non-Null", "Nulls"], style)
    r += 1
    for row in schema_rows:
        _write_text_row(au, r, row)
        r += 1
    auto_fit_columns(au)

    if protect:
        lock_header_and_formulas(ws, 1, [n_base + 1 + k for k in range(len(row_fs))], max(n, 1) + 1)
        protect_sheet(ws, protect_password)

    wb.save(out)
    return out


def _write_table(ws, row: int, headers: List[str], style: Dict) -> None:
    for c, header in enumerate(headers, start=1):
        style_header(ws.cell(row=row, column=c, value=header), style["font_name"], style["font_size"],
                     style["header_bold"], style["header_font_color"], style["header_fill"])


def _write_text_row(ws, row: int, values: Sequence) -> None:
    """Audit values are stored as text. Formula text starts with '=' but must not be evaluated."""
    for c, value in enumerate(values, start=1):
        cell = ws.cell(row=row, column=c)
        cell.value = _py(value)
        if isinstance(cell.value, str) and cell.value.startswith("="):
            cell.data_type = "s"