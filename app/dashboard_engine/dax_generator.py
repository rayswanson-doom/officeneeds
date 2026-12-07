from __future__ import annotations

from dataclasses import dataclass
from typing import List

from app.dashboard_engine.kpi_catalog import ResolvedKpi


@dataclass
class DaxMeasure:
    name: str
    dax: str
    explanation: str


def _table_ref(table: str) -> str:
    return f"'{table}'"


def _col(table: str, column: str) -> str:
    return f"{_table_ref(table)}[{column}]"


def build_measures(resolved: List[ResolvedKpi], table: str) -> List[DaxMeasure]:
    measures: List[DaxMeasure] = []
    for k in resolved:
        d = k.definition
        if d.kind == "sum":
            col = _col(table, k.columns[d.column])
            dax = f"{d.name.replace(' ', '')} = SUM({col})"
            expl = f"Adds every value in {k.columns[d.column]}."
        elif d.kind == "average":
            col = _col(table, k.columns[d.column])
            dax = f"{d.name.replace(' ', '')} = AVERAGE({col})"
            expl = f"Averages {k.columns[d.column]} over the rows in the current filter context."
        elif d.kind == "count":
            dax = f"{d.name.replace(' ', '')} = COUNTROWS({_table_ref(table)})"
            expl = "Counts rows in the current filter context."
        elif d.kind == "margin":
            num = _col(table, k.columns[d.numerator])
            den = _col(table, k.columns[d.denominator])
            dax = (
                f"{d.name.replace(' ', '')} =\n"
                f"DIVIDE(SUM({num}) - SUM({den}), SUM({num}))"
            )
            expl = (
                f"(Sum of {k.columns[d.numerator]} minus sum of {k.columns[d.denominator]}) "
                f"divided by sum of {k.columns[d.numerator]}. DIVIDE returns blank instead of an error when the denominator is zero."
            )
        else:
            continue
        measures.append(DaxMeasure(d.name, dax, expl))
    return measures


def relationship_notes(table: str, primary_key: str = "") -> List[str]:
    notes = [
        f"Single fact table: '{table}'. No relationships are required for the measures above.",
        "If a lookup table is added later, create a one-to-many relationship from the lookup key (one side) to the fact column (many side).",
    ]
    if primary_key:
        notes.append(f"Key column suggested for lookups: {primary_key}.")
    return notes


def render_dax_markdown(measures: List[DaxMeasure], notes: List[str], table: str) -> str:
    lines = [f"# DAX Measures for '{table}'", ""]
    if not measures:
        lines += ["No KPI measures were generated.", ""]
    for m in measures:
        lines += [f"## {m.name}", "", "```dax", m.dax, "```", "", m.explanation, ""]
    lines += ["## Relationships and Connections", ""]
    lines += [f"- {n}" for n in notes]
    lines += [""]
    return "\n".join(lines)