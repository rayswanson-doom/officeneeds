from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

from app.dashboard_engine.kpi_catalog import ResolvedKpi


@dataclass
class DaxMeasure:
    name: str
    dax: str
    explanation: str
    category: str   # base | ratio | variance | time_intelligence


def _t(table: str) -> str:
    return f"'{table}'"


def _c(table: str, col: str) -> str:
    return f"{_t(table)}[{col}]"


def _mname(name: str) -> str:
    return name.replace(" ", "").replace("%", "Pct")


def build_measures(resolved: List[ResolvedKpi], table: str, date_column: Optional[str] = None) -> List[DaxMeasure]:
    out: List[DaxMeasure] = []
    for k in resolved:
        d = k.definition
        name = _mname(d.name)
        if d.kind == "sum":
            col = _c(table, k.columns[d.column])
            out.append(DaxMeasure(name, f"{name} =\nSUM({col})",
                                  f"Adds every value of {k.columns[d.column]} in the current filter context. Blank values count as 0.", "base"))
        elif d.kind == "average":
            col = _c(table, k.columns[d.column])
            out.append(DaxMeasure(name, f"{name} =\nAVERAGE({col})",
                                  f"Averages {k.columns[d.column]} over the rows in context. Blank values are ignored, so they do not drag the average down.", "base"))
        elif d.kind == "count":
            out.append(DaxMeasure(name, f"{name} =\nCOUNTROWS({_t(table)})",
                                  "Counts every row in the current filter context.", "base"))
        elif d.kind == "distinct":
            col = _c(table, k.columns[d.column])
            out.append(DaxMeasure(name, f"{name} =\nDISTINCTCOUNT({col})",
                                  f"Counts distinct non-blank values of {k.columns[d.column]} in context.", "base"))
        elif d.kind == "margin":
            num = _c(table, k.columns[d.numerator])
            den = _c(table, k.columns[d.denominator])
            out.append(DaxMeasure(name,
                f"{name} =\nDIVIDE(\n    SUM({num}) - SUM({den}),\n    SUM({num})\n)",
                f"(Sum of {k.columns[d.numerator]} minus sum of {k.columns[d.denominator]}) divided by sum of {k.columns[d.numerator]}. "
                "DIVIDE returns blank instead of #DIV/0! when revenue is zero.", "ratio"))
        elif d.kind == "variance":
            a = _c(table, k.columns[d.actual])
            b = _c(table, k.columns[d.budget])
            out.append(DaxMeasure(name, f"{name} =\nSUM({a}) - SUM({b})",
                                  "Total actual minus total budget for the current filter context.", "variance"))
        elif d.kind == "variance_pct":
            a = _c(table, k.columns[d.actual])
            b = _c(table, k.columns[d.budget])
            out.append(DaxMeasure(name,
                f"{name} =\nDIVIDE(\n    SUM({a}) - SUM({b}),\n    SUM({b})\n)",
                "Variance divided by budget. DIVIDE returns blank when budget is zero.", "variance"))

    if date_column:
        out.extend(_time_intelligence(resolved, table, date_column))
    return out


def _time_intelligence(resolved: List[ResolvedKpi], table: str, date_column: str) -> List[DaxMeasure]:
    """Prior-period comparison for the first sum KPI, using the calendar table."""
    sums = [k for k in resolved if k.definition.kind == "sum"]
    if not sums:
        return []
    k = sums[0]
    base = _mname(k.definition.name)
    col = _c(table, k.columns[k.definition.column])
    cal = "'Calendar'[Date]"
    return [
        DaxMeasure(f"{base}_PriorMonth",
                   f"{base}_PriorMonth =\nCALCULATE(\n    SUM({col}),\n    DATEADD({cal}, -1, MONTH)\n)",
                   "Same measure shifted back one month. Requires a marked Calendar date table with a continuous Date column.",
                   "time_intelligence"),
        DaxMeasure(f"{base}_MoM_Growth",
                   f"{base}_MoM_Growth =\nVAR Current = SUM({col})\nVAR Prior = CALCULATE(SUM({col}), DATEADD({cal}, -1, MONTH))\nRETURN\nDIVIDE(Current - Prior, Prior)",
                   "Month-over-month growth: (current - prior) / prior. Blank when the prior month is zero or absent.",
                   "time_intelligence"),
        DaxMeasure(f"{base}_YTD",
                   f"{base}_YTD =\nCALCULATE(\n    SUM({col}),\n    DATESYTD({cal})\n)",
                   "Running total from 1 January to the last date in context.",
                   "time_intelligence"),
    ]


def sumx_example(table: str, price_col: str, qty_col: str) -> DaxMeasure:
    """Row-level product summed by row, e.g. revenue = price x quantity. Used when a row formula is needed in DAX."""
    p = _c(table, price_col)
    q = _c(table, qty_col)
    return DaxMeasure("Extended_Value",
                      f"Extended_Value =\nSUMX(\n    {_t(table)},\n    {p} * {q}\n)",
                      "Multiplies price by quantity for each row, then sums the results. Use SUMX when the total is not a simple column sum.",
                      "base")


def validate_dax_block(measures: List[DaxMeasure]) -> List[str]:
    """Structural checks: balanced parentheses and brackets, and a non-empty explanation."""
    problems: List[str] = []
    for m in measures:
        if m.dax.count("(") != m.dax.count(")"):
            problems.append(f"{m.name}: unbalanced parentheses.")
        if m.dax.count("[") != m.dax.count("]"):
            problems.append(f"{m.name}: unbalanced brackets.")
        if not m.explanation.strip():
            problems.append(f"{m.name}: missing explanation.")
    return problems


def to_dicts(measures: List[DaxMeasure]) -> List[Dict]:
    return [asdict(m) for m in measures]