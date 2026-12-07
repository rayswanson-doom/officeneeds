from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence


@dataclass(frozen=True)
class KpiDef:
    name: str                 # display name
    kind: str                 # "sum" | "average" | "count" | "ratio" | "margin"
    column: Optional[str] = None
    numerator: Optional[str] = None
    denominator: Optional[str] = None
    description: str = ""


# Column names are logical names. The resolver maps them to actual shaped columns
# (for example "Revenue" matches "Gross_Revenue" after a rename).
CATALOG: Dict[str, KpiDef] = {
    "total revenue": KpiDef("Total Revenue", "sum", column="revenue",
                            description="Sum of revenue across all rows."),
    "total cost": KpiDef("Total Cost", "sum", column="cost",
                         description="Sum of cost across all rows."),
    "total units": KpiDef("Total Units", "sum", column="units",
                          description="Sum of units sold."),
    "average units": KpiDef("Average Units", "average", column="units",
                            description="Mean units per row."),
    "row count": KpiDef("Row Count", "count", description="Number of rows in the table."),
    "gross margin": KpiDef("Gross Margin", "margin", numerator="revenue", denominator="cost",
                           description="(Revenue - Cost) / Revenue."),
    "net margin": KpiDef("Net Margin", "margin", numerator="revenue", denominator="cost",
                         description="(Revenue - Cost) / Revenue."),
}

_ALIASES = {
    "total gross revenue": "total revenue",
    "gross revenue": "total revenue",
    "revenue": "total revenue",
    "total cost": "total cost",
    "cost": "total cost",
    "units": "total units",
    "avg units": "average units",
    "count": "row count",
    "margin %": "gross margin",
    "margin": "gross margin",
}


def _norm(text: str) -> str:
    return re.sub(r"[\s_]+", " ", text.strip().lower())


def _find_column(logical: Optional[str], columns: Sequence[str]) -> Optional[str]:
    """Match a logical name (e.g. 'revenue') to a real column, ignoring case, spaces and underscores."""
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
    columns: Dict[str, str]   # logical -> actual column name


@dataclass
class KpiResolution:
    resolved: List[ResolvedKpi]
    unmatched: List[str]


def resolve_kpis(requested: Sequence[str], columns: Sequence[str]) -> KpiResolution:
    resolved: List[ResolvedKpi] = []
    unmatched: List[str] = []
    for raw in requested:
        key = _norm(raw)
        key = _ALIASES.get(key, key)
        definition = CATALOG.get(key)
        if definition is None:
            unmatched.append(raw)
            continue
        mapping: Dict[str, str] = {}
        needed = [definition.column, definition.numerator, definition.denominator]
        ok = True
        for logical in filter(None, needed):
            actual = _find_column(logical, columns)
            if actual is None:
                ok = False
                break
            mapping[logical] = actual
        if ok:
            resolved.append(ResolvedKpi(raw, definition, mapping))
        else:
            unmatched.append(f"{raw} (needs column matching {needed})")
    return KpiResolution(resolved, unmatched)