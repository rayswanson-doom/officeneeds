from __future__ import annotations

from typing import Optional, Sequence

from openpyxl.styles import Protection
from openpyxl.utils import get_column_letter


def lock_header_and_formulas(ws, header_row: int, formula_cols: Sequence[int], last_row: int) -> None:
    """Leave the data-entry area unlocked. Lock the header and formula columns."""
    for col in range(1, ws.max_column + 1):
        for row in range(1, last_row + 1):
            cell = ws.cell(row=row, column=col)
            locked = row == header_row or col in formula_cols
            cell.protection = Protection(locked=locked)


def protect_sheet(ws, password: Optional[str] = None) -> None:
    """Enable sheet protection. Pass a password only if the user asked for one.
    Protection is a guard against accidental edits, not security."""
    ws.protection.sheet = True
    ws.protection.formatColumns = False
    ws.protection.formatRows = False
    ws.protection.autoFilter = False
    ws.protection.sort = False
    if password:
        ws.protection.password = password