from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.excel_engine.formula_builder import ResolvedFormula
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
    """Convert pandas/numpy scalars into values openpyxl writes cleanly."""
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            return value
    return value


def _style_header(cell, style: Dict) -> None:
    cell.font = Font(
        name=style["font_name"], size=style["font_size"],
        bold=style["header_bold"], color=style["header_font_color"],
    )
    cell.fill = PatternFill("solid", start_color=style["header_fill"], end_color=style["header_fill"])
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _audit_put(cell, value) -> None:
    """Write audit text. Formula text is stored as literal text, not evaluated."""
    cell.value = value
    if isinstance(value, str) and value.startswith("="):
        cell.data_type = "s"


def export_workbook(
    df: pd.DataFrame,
    formulas: Sequence[ResolvedFormula],
    output_path: Path,
    sheet_name: str,
    schema_rows: List[list],
    style: Optional[Dict] = None,
) -> Path:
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
    n_cols = len(headers)

    for c, header in enumerate(headers, start=1):
        _style_header(ws.cell(row=1, column=c, value=header), style)

    number_fmt: Dict[int, str] = {}
    for c, col in enumerate(df.columns, start=1):
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            number_fmt[c] = style["date_format"]
        elif pd.api.types.is_numeric_dtype(df[col]):
            number_fmt[c] = style["number_format"]
    for k in range(len(row_fs)):
        number_fmt[len(base_cols) + 1 + k] = style["number_format"]

    body_font = Font(name=style["font_name"], size=style["font_size"])
    zebra = PatternFill("solid", start_color=style["zebra_fill"], end_color=style["zebra_fill"])
    values = df.astype(object).where(df.notna(), None)

    for r, row in enumerate(values.itertuples(index=False), start=2):
        for c, val in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=_py(val))
        for k, f in enumerate(row_fs):
            ws.cell(row=r, column=len(base_cols) + 1 + k, value=f.formulas[r - 2])
        for c in range(1, n_cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = body_font
            if c in number_fmt:
                cell.number_format = number_fmt[c]
            if r % 2 == 1:
                cell.fill = zebra

    for c, header in enumerate(headers, start=1):
        widths = [len(str(header))]
        for r in range(2, min(n, 200) + 2):
            widths.append(len(str(ws.cell(row=r, column=c).value or "")))
        ws.column_dimensions[get_column_letter(c)].width = min(max(widths) + 2, 45)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(n_cols)}{max(n, 1) + 1}"

    if agg_fs:
        sm = wb.create_sheet("Summary")
        for c, header in enumerate(["Metric", "Result"], start=1):
            _style_header(sm.cell(row=1, column=c, value=header), style)
        for i, f in enumerate(agg_fs, start=2):
            sm.cell(row=i, column=1, value=f.target)
            sm.cell(row=i, column=2, value=f.formulas[0]).number_format = style["number_format"]
        sm.column_dimensions["A"].width = 28
        sm.column_dimensions["B"].width = 18

    au = wb.create_sheet("Audit")
    au["A1"] = "Formula Audit"
    au["A1"].font = Font(bold=True, size=13)
    audit_headers = ["Output Column / Metric", "Type", "Mode", "Source Expression",
                     "Excel Formula (first row)", "Rows Filled", "Location"]
    for c, header in enumerate(audit_headers, start=1):
        _style_header(au.cell(row=2, column=c), style)
        au.cell(row=2, column=c).value = header

    r = 3
    agg_index = 0
    for f in formulas:
        if f.mode == "row":
            location = f"'{sheet_name}' column {headers.index(f.target) + 1}"
        else:
            agg_index += 1
            location = f"Summary!B{agg_index + 1}"
        for c, value in enumerate(
            [f.target, f.formula_type, f.mode, f.expression, f.formulas[0] if f.formulas else "",
             len(f.formulas), location],
            start=1,
        ):
            _audit_put(au.cell(row=r, column=c), value)
        r += 1

    r += 2
    au.cell(row=r, column=1, value="Schema Audit").font = Font(bold=True, size=13)
    r += 1
    schema_headers = ["Position", "Output Column", "Source Column", "Dtype", "Non-Null", "Nulls"]
    for c, header in enumerate(schema_headers, start=1):
        _style_header(au.cell(row=r, column=c), style)
        au.cell(row=r, column=c).value = header
    r += 1
    for row in schema_rows:
        for c, value in enumerate(row, start=1):
            _audit_put(au.cell(row=r, column=c), value)
        r += 1

    for c, width in enumerate([30, 22, 22, 26, 36, 14, 26], start=1):
        au.column_dimensions[get_column_letter(c)].width = width

    wb.save(out)
    return out