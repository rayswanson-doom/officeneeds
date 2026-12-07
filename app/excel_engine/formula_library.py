from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

from app.excel_engine.excel_helpers import (
    average_range, count_range, if_formula, sum_range, vlookup_formula,
)


@dataclass(frozen=True)
class PrebuiltRule:
    key: str
    description: str
    params: tuple          # names the caller must supply, e.g. ("revenue", "cost")


# Row-level rules use {placeholders} filled with real column letters + row numbers.
ROW_RULES: Dict[str, PrebuiltRule] = {
    "variance": PrebuiltRule("variance", "Actual minus budget per row", ("actual", "budget")),
    "variance_pct": PrebuiltRule("variance_pct", "(Actual - budget) / budget, blank-safe", ("actual", "budget")),
    "margin": PrebuiltRule("margin", "(Revenue - cost) / revenue, blank-safe", ("revenue", "cost")),
    "growth": PrebuiltRule("growth", "Current vs previous row growth, blank-safe", ("value",)),
}

AGGREGATE_RULES: Dict[str, PrebuiltRule] = {
    "total": PrebuiltRule("total", "Sum of a column", ("column",)),
    "average": PrebuiltRule("average", "Mean of a column", ("column",)),
    "count": PrebuiltRule("count", "Count of numeric values", ("column",)),
}


def _row_formula(key: str, cols: Dict[str, str], row: int) -> str:
    """Return the Excel formula for one row. `cols` maps logical name -> column letter."""
    if key == "variance":
        return f"={cols['actual']}{row}-{cols['budget']}{row}"
    if key == "variance_pct":
        a, b = f"{cols['actual']}{row}", f"{cols['budget']}{row}"
        return f'=IF({b}=0,"",({a}-{b})/{b})'
    if key == "margin":
        r, c = f"{cols['revenue']}{row}", f"{cols['cost']}{row}"
        return f'=IF({r}=0,"",({r}-{c})/{r})'
    if key == "growth":
        v = cols["value"]
        if row == 2:
            return ""  # no previous row for the first data row
        return f'=IF({v}{row - 1}=0,"",({v}{row}-{v}{row - 1})/{v}{row - 1})'
    raise ValueError(f"Unknown row rule '{key}'.")


def row_formulas(key: str, cols: Dict[str, str], first_row: int, last_row: int) -> List[str]:
    if key not in ROW_RULES:
        raise ValueError(f"Unknown row rule '{key}'. Known: {sorted(ROW_RULES)}")
    return [_row_formula(key, cols, r) for r in range(first_row, last_row + 1)]


def aggregate_formula(key: str, sheet: str, col: int, first_row: int, last_row: int) -> str:
    if key == "total":
        return sum_range(sheet, col, first_row, last_row)
    if key == "average":
        return average_range(sheet, col, first_row, last_row)
    if key == "count":
        return count_range(sheet, col, first_row, last_row)
    raise ValueError(f"Unknown aggregate rule '{key}'. Known: {sorted(AGGREGATE_RULES)}")


def conditional_if(condition: str, when_true: str, when_false: str) -> str:
    return if_formula(condition, when_true, when_false)


def lookup(lookup_value: str, table_range: str, col_index: int, exact: bool = True) -> str:
    return vlookup_formula(lookup_value, table_range, col_index, exact)