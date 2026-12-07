from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

import pandas as pd


@dataclass
class FilterSpec:
    date_column: Optional[str] = None
    date_start: Optional[str] = None      # ISO date, inclusive
    date_end: Optional[str] = None        # ISO date, inclusive
    categories: Dict[str, List[str]] = field(default_factory=dict)   # column -> allowed values


@dataclass
class FilterResult:
    frame: pd.DataFrame
    applied: List[str]                    # human-readable description of each applied filter
    rows_before: int
    rows_after: int


def apply_filters(df: pd.DataFrame, spec: FilterSpec) -> FilterResult:
    """Apply date range and category filters. Returns the filtered frame and a log of what ran."""
    out = df
    applied: List[str] = []
    before = len(df)

    if spec.date_column:
        if spec.date_column not in out.columns:
            raise KeyError(f"Date filter column '{spec.date_column}' not found.")
        dates = pd.to_datetime(out[spec.date_column], errors="coerce")
        mask = pd.Series(True, index=out.index)
        if spec.date_start:
            start = pd.Timestamp(spec.date_start)
            mask &= dates >= start
            applied.append(f"{spec.date_column} >= {start.date()}")
        if spec.date_end:
            end = pd.Timestamp(spec.date_end)
            mask &= dates <= end
            applied.append(f"{spec.date_column} <= {end.date()}")
        out = out[mask]

    for col, allowed in spec.categories.items():
        if col not in out.columns:
            raise KeyError(f"Category filter column '{col}' not found.")
        if allowed:
            out = out[out[col].isin(allowed)]
            applied.append(f"{col} in {sorted(allowed)}")

    return FilterResult(out.copy(), applied, before, len(out))


def available_values(df: pd.DataFrame, columns: Sequence[str]) -> Dict[str, List[str]]:
    """Distinct values per filter column, for building the filter UI."""
    return {c: sorted(str(v) for v in df[c].dropna().unique()) for c in columns if c in df.columns}