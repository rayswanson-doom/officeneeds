from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Sequence

from openpyxl.utils import get_column_letter

from app.spec_schema import FormulaRule

ROW_TYPES = {"custom", "if", "vlookup"}
AGG_FUNCS = {"sum": "SUM", "average": "AVERAGE", "count": "COUNT", "count_all": "COUNTA"}
VALID_TYPES = ROW_TYPES | set(AGG_FUNCS)
FIRST_DATA_ROW = 2

_TOKEN_RE = re.compile(r"\{([^{}]+)\}")
# A1 reference, not part of a function name (LOG10( ) and not preceded by a name character.
_REF_RE = re.compile(r"(?<![A-Za-z0-9_$])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\d(])")


class FormulaError(ValueError):
    """Raised when a formula rule cannot be turned into valid Excel formulas."""


@dataclass
class ResolvedFormula:
    target: str
    formula_type: str
    mode: str              # "row" (one formula per data row) or "aggregate" (one summary cell)
    expression: str        # as written by the user
    formulas: List[str]    # per-row formulas, or a single aggregate formula
    sheet_name: str = ""


def column_letters(columns: Sequence[str]) -> Dict[str, str]:
    return {name: get_column_letter(i + 1) for i, name in enumerate(columns)}


def tokenize(expr: str, letters: Dict[str, str]) -> str:
    """Replace {Column Name} with its letter plus the first data row, e.g. {Revenue} -> C2."""
    def repl(match: re.Match) -> str:
        name = match.group(1).strip()
        if name not in letters:
            raise FormulaError(f"Unknown column token {{{name}}}. Known columns: {list(letters)}")
        return f"{letters[name]}{FIRST_DATA_ROW}"
    return _TOKEN_RE.sub(repl, expr)


def shift_rows(formula: str, offset: int) -> str:
    """Shift relative row numbers by offset. Absolute rows ($2) stay fixed."""
    if offset == 0:
        return formula

    def repl(match: re.Match) -> str:
        dollar_col, col, dollar_row, digits = match.groups()
        if dollar_row:
            return match.group(0)
        return f"{dollar_col}{col}{dollar_row}{int(digits) + offset}"
    return _REF_RE.sub(repl, formula)


def _resolve_aggregate(target, ftype, expr, letters, n_rows, sheet_name) -> ResolvedFormula:
    if n_rows == 0:
        raise FormulaError(f"'{target}' cannot aggregate an empty table.")
    src = expr.strip().strip("{}").strip()
    if src not in letters:
        raise FormulaError(
            f"Aggregate '{target}' needs a source column name as its expression; got '{expr}'. "
            f"Known columns: {list(letters)}"
        )
    col = letters[src]
    last = FIRST_DATA_ROW + n_rows - 1
    formula = f"={AGG_FUNCS[ftype]}('{sheet_name}'!{col}{FIRST_DATA_ROW}:{col}{last})"
    return ResolvedFormula(target, ftype, "aggregate", expr, [formula], sheet_name)


def _resolve_row(target, ftype, expr, letters, n_rows, sheet_name) -> ResolvedFormula:
    if not expr.startswith("="):
        raise FormulaError(f"Row formula '{target}' must start with '='; got '{expr}'.")
    upper = expr.upper()
    if ftype == "vlookup" and "VLOOKUP(" not in upper:
        raise FormulaError(f"Formula '{target}' is type vlookup but has no VLOOKUP(.")
    if ftype == "if" and "IF(" not in upper:
        raise FormulaError(f"Formula '{target}' is type if but has no IF(.")

    template = tokenize(expr, letters)
    formulas = [
        shift_rows(template, row - FIRST_DATA_ROW)
        for row in range(FIRST_DATA_ROW, FIRST_DATA_ROW + n_rows)
    ]
    return ResolvedFormula(target, ftype, "row", expr, formulas, sheet_name)


def resolve_formula(rule: FormulaRule, columns: Sequence[str], n_rows: int, sheet_name: str) -> ResolvedFormula:
    """Turn one wizard formula rule into Excel formulas for the shaped table.

    Row types (custom, if, vlookup): the expression is written for row 2 and filled down.
    Aggregate types (sum, average, count, count_all): a single formula on the Summary sheet.
    """
    target = (rule.target_column or "").strip()
    ftype = (rule.formula_type or "custom").strip().lower()
    expr = (rule.expression or "").strip()

    if not target:
        raise FormulaError("Formula target name is required.")
    if target in columns:
        raise FormulaError(f"Formula target '{target}' clashes with an existing column.")
    if ftype not in VALID_TYPES:
        raise FormulaError(f"Unknown formula type '{ftype}'. Expected one of {sorted(VALID_TYPES)}.")

    letters = column_letters(columns)
    if ftype in AGG_FUNCS:
        return _resolve_aggregate(target, ftype, expr, letters, n_rows, sheet_name)
    return _resolve_row(target, ftype, expr, letters, n_rows, sheet_name)

def resolve_prebuilt(target: str, rule_key: str, bindings: dict, columns, n_rows: int, sheet_name: str) -> ResolvedFormula:
    """Resolve a pre-built rule. `bindings` maps rule parameters to post-rename column names."""
    from app.excel_engine.formula_library import AGGREGATE_RULES, ROW_RULES, aggregate_formula, row_formulas

    cols_list = list(columns)
    letters = column_letters(cols_list)

    if n_rows == 0:
        raise FormulaError(f"Pre-built rule '{rule_key}' for '{target}' needs at least one data row.")

    def _bind(param: str) -> str:
        src = (bindings or {}).get(param)
        if src not in letters:
            raise FormulaError(
                f"Rule '{rule_key}' for '{target}': binding '{param}' is {src!r}, which is not a column "
                f"in the shaped table. Available columns: {cols_list}. "
                "Bindings must use names after renames."
            )
        return src

    if rule_key in AGGREGATE_RULES:
        src = _bind("column")
        col_idx = cols_list.index(src) + 1
        last = FIRST_DATA_ROW + n_rows - 1
        formula = aggregate_formula(rule_key, sheet_name, col_idx, FIRST_DATA_ROW, last)
        return ResolvedFormula(target, rule_key, "aggregate", str(bindings), [formula], sheet_name)

    if rule_key in ROW_RULES:
        cols = {p: letters[_bind(p)] for p in ROW_RULES[rule_key].params}
        formulas = row_formulas(rule_key, cols, FIRST_DATA_ROW, FIRST_DATA_ROW + n_rows - 1)
        return ResolvedFormula(target, rule_key, "row", str(bindings), formulas, sheet_name)

    raise FormulaError(f"Unknown pre-built rule '{rule_key}'.")