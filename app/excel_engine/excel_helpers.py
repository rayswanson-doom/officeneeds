from __future__ import annotations

from typing import Iterable, Optional, Sequence

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter, quote_sheetname

THIN = Side(style="thin", color="D0D7E1")


def cell_ref(col: int, row: int, absolute: bool = False) -> str:
    letter = get_column_letter(col)
    return f"${letter}${row}" if absolute else f"{letter}{row}"


def range_ref(sheet: str, col: int, first_row: int, last_row: int) -> str:
    """Absolute reference to one column's data range, sheet-qualified when needed."""
    letter = get_column_letter(col)
    body = f"${letter}${first_row}:${letter}${last_row}"
    return f"{quote_sheetname(sheet)}!{body}" if sheet else body


def set_formula(ws, row: int, col: int, formula: str, number_format: Optional[str] = None) -> None:
    """Write a formula. The text must start with '='. Openpyxl stores it as a formula."""
    if not formula.startswith("="):
        raise ValueError(f"Formula must start with '=': {formula!r}")
    cell = ws.cell(row=row, column=col, value=formula)
    if number_format:
        cell.number_format = number_format


def sum_range(sheet: str, col: int, first_row: int, last_row: int) -> str:
    return f"=SUM({range_ref(sheet, col, first_row, last_row)})"


def average_range(sheet: str, col: int, first_row: int, last_row: int) -> str:
    return f"=AVERAGE({range_ref(sheet, col, first_row, last_row)})"


def count_range(sheet: str, col: int, first_row: int, last_row: int) -> str:
    return f"=COUNT({range_ref(sheet, col, first_row, last_row)})"


def if_formula(condition: str, when_true: str, when_false: str) -> str:
    return f"=IF({condition},{when_true},{when_false})"


def vlookup_formula(lookup: str, table_range: str, col_index: int, exact: bool = True) -> str:
    flag = "FALSE" if exact else "TRUE"
    return f"=VLOOKUP({lookup},{table_range},{col_index},{flag})"


def style_header(cell, font_name: str, size: int, bold: bool, font_color: str, fill: str) -> None:
    cell.font = Font(name=font_name, size=size, bold=bold, color=font_color)
    cell.fill = PatternFill("solid", start_color=fill, end_color=fill)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border = Border(bottom=THIN)


def style_body(cell, font_name: str, size: int, number_format: Optional[str], zebra_fill: Optional[str]) -> None:
    cell.font = Font(name=font_name, size=size)
    cell.border = Border(bottom=THIN)
    if number_format:
        cell.number_format = number_format
    if zebra_fill:
        cell.fill = PatternFill("solid", start_color=zebra_fill, end_color=zebra_fill)


def auto_fit_columns(ws, min_width: int = 8, max_width: int = 45, sample_rows: int = 200) -> None:
    """Set each column width from the longest value in the first `sample_rows` rows."""
    for col_idx in range(1, ws.max_column + 1):
        longest = min_width
        for row_idx in range(1, min(ws.max_row, sample_rows) + 1):
            value = ws.cell(row=row_idx, column=col_idx).value
            if value is None:
                continue
            text = str(value)
            if text.startswith("="):
                text = "0" * 10  # formulas display as numbers, so budget for a number's width
            longest = max(longest, len(text))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(longest + 2, max_width)


def add_data_validation_list(ws, col: int, first_row: int, last_row: int, options: Sequence[str]) -> None:
    from openpyxl.worksheet.datavalidation import DataValidation

    if not options:
        return
    joined = ",".join(o.replace(",", " ") for o in options)
    if len(joined) > 250:
        raise ValueError("Data validation list is too long for an inline list; use a range instead.")
    dv = DataValidation(type="list", formula1=f'"{joined}"', allow_blank=True)
    dv.error = "Choose a value from the list."
    dv.errorTitle = "Invalid entry"
    ws.add_data_validation(dv)
    letter = get_column_letter(col)
    dv.add(f"{letter}{first_row}:{letter}{last_row}")