from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import pandas as pd


@dataclass
class VarianceRow:
    group: str
    actual: float
    budget: float
    variance: float
    variance_pct: Optional[float]


def variance_breakdown(df: pd.DataFrame, group_col: str, actual_col: str, budget_col: str) -> List[VarianceRow]:
    """Actual vs budget per group. variance_pct is None when budget is zero (no division)."""
    for c in (group_col, actual_col, budget_col):
        if c not in df.columns:
            raise KeyError(f"Column '{c}' not found for variance breakdown.")
    grouped = df.groupby(group_col, dropna=False)[[actual_col, budget_col]].sum(min_count=1)
    rows: List[VarianceRow] = []
    for group, rec in grouped.iterrows():
        a = float(rec[actual_col]) if pd.notna(rec[actual_col]) else 0.0
        b = float(rec[budget_col]) if pd.notna(rec[budget_col]) else 0.0
        pct = None if b == 0 else (a - b) / b
        rows.append(VarianceRow(str(group), a, b, a - b, pct))
    rows.sort(key=lambda r: r.variance)
    return rows