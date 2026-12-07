from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence


@dataclass(frozen=True)
class KpiDef:
    name: str
    kind: str                 # sum | average | count | ratio | margin | variance | variance_pct | growth | distinct
    column: Optional[str] = None
    numerator: Optional[str] = None
    denominator: Optional[str] = None
    actual: Optional[str] = None
    budget: Optional[str] = None
    description: str = ""


CATALOG: Dict[str, KpiDef] = {
    "total revenue": KpiDef("Total Revenue", "sum", column="revenue", description="Sum of revenue across rows in the current filter context."),
    "total cost": KpiDef("Total Cost", "sum", column="cost", description="Sum of cost across rows in the current filter context."),
    "total units": KpiDef("Total Units", "sum", column="units", description="Sum of units sold."),
    "average units": KpiDef("Average Units", "average", column="units", description="Mean units per row; blank values are ignored."),
    "row count": KpiDef("Row Count", "count", description="Number of rows in the current filter context."),
    "gross margin": KpiDef("Gross Margin", "margin", numerator="revenue", denominator="cost", description="(Revenue - Cost) / Revenue, blank when revenue is zero."),
    "net margin": KpiDef("Net Margin", "margin", numerator="revenue", denominator="cost", description="Same formula as Gross Margin; use for net-after-overhead once overhead is in the table."),
    "total actual": KpiDef("Total Actual", "sum", column="actual", description="Sum of actual results."),
    "total budget": KpiDef("Total Budget", "sum", column="budget", description="Sum of budgeted amounts."),
    "variance": KpiDef("Variance", "variance", actual="actual", budget="budget", description="Total actual minus total budget."),
    "variance %": KpiDef("Variance %", "variance_pct", actual="actual", budget="budget", description="(Actual - Budget) / Budget, blank when budget is zero."),
    "distinct regions": KpiDef("Distinct Regions", "distinct", column="region", description="Count of distinct region values."),
}

_ALIASES = {
    "total gross revenue": "total revenue", "gross revenue": "total revenue", "revenue": "total revenue",
    "cost": "total cost", "units": "total units", "avg units": "average units", "count": "row count",
    "margin %": "gross margin", "margin": "gross margin", "var": "variance", "variance pct": "variance %",
    "actual": "total actual", "budget": "total budget", "regions": "distinct regions",
}


def _norm(text: str) -> str:
    return re.sub(r"[\s_]+", " ", text.strip().lower())


def _find_column(logical: Optional[str], columns: Sequence[str]) -> Optional[str]:
    if not logical:
        return None
    target = _norm(logical)
    for col in columns:
        if _norm(col) == target:
            return col
    for col in columns:
        if target in _norm(col):
            return col
    return None


@dataclass
class ResolvedKpi:
    requested: str
    definition: KpiDef
    columns: Dict[str, str]


@dataclass
class KpiResolution:
    resolved: List[ResolvedKpi]
    unmatched: List[str]


def _needed(d: KpiDef) -> List[str]:
    return [x for x in (d.column, d.numerator, d.denominator, d.actual, d.budget) if x]


def resolve_kpis(requested: Sequence[str], columns: Sequence[str]) -> KpiResolution:
    resolved: List[ResolvedKpi] = []
    unmatched: List[str] = []
    for raw in requested:
        key = _ALIASES.get(_norm(raw), _norm(raw))
        d = CATALOG.get(key)
        if d is None:
            unmatched.append(raw)
            continue
        mapping: Dict[str, str] = {}
        ok = True
        for logical in _needed(d):
            actual = _find_column(logical, columns)
            if actual is None:
                ok = False
                break
            mapping[logical] = actual
        if ok:
            resolved.append(ResolvedKpi(raw, d, mapping))
        else:
            unmatched.append(f"{raw} (needs columns: {_needed(d)})")
    return KpiResolution(resolved, unmatched)