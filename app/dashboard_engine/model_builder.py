from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import pandas as pd

from app.dashboard_engine.kpi_catalog import KpiResolution, ResolvedKpi


@dataclass
class KpiValue:
    name: str
    value: Optional[float]
    formatted: str
    description: str


@dataclass
class ChartSeries:
    title: str
    kind: str                       # "bar" | "line"
    labels: List[str]
    values: List[float]


@dataclass
class DashboardModel:
    kpis: List[KpiValue] = field(default_factory=list)
    charts: List[ChartSeries] = field(default_factory=list)
    unmatched_kpis: List[str] = field(default_factory=list)
    unmatched_charts: List[str] = field(default_factory=list)


def _format(value: Optional[float], kind: str) -> str:
    if value is None:
        return "n/a"
    if kind in {"margin", "variance_pct"}:
        return f"{value * 100:,.1f}%"
    if kind == "count":
        return f"{int(value):,}"
    return f"{value:,.2f}"


def _compute(df: pd.DataFrame, k: ResolvedKpi) -> Optional[float]:
    d = k.definition
    if d.kind == "count":
        return float(len(df))
    if d.kind == "distinct":
        return float(df[k.columns[d.column]].dropna().nunique())
    if d.kind == "sum":
        return float(df[k.columns[d.column]].sum())
    if d.kind == "average":
        s = df[k.columns[d.column]].dropna()
        return float(s.mean()) if len(s) else None
    if d.kind == "margin":
        num = float(df[k.columns[d.numerator]].sum())
        den = float(df[k.columns[d.denominator]].sum())
        return None if num == 0 else (num - den) / num
    if d.kind == "variance":
        return float(df[k.columns[d.actual]].sum() - df[k.columns[d.budget]].sum())
    if d.kind == "variance_pct":
        a = float(df[k.columns[d.actual]].sum())
        b = float(df[k.columns[d.budget]].sum())
        return None if b == 0 else (a - b) / b
    raise ValueError(f"Unknown KPI kind '{d.kind}'.")


def build_kpis(df: pd.DataFrame, resolution: KpiResolution) -> List[KpiValue]:
    out: List[KpiValue] = []
    for k in resolution.resolved:
        value = _compute(df, k)
        out.append(KpiValue(
            name=k.definition.name,
            value=value,
            formatted=_format(value, k.definition.kind),
            description=k.definition.description,
        ))
    return out


def _find_one(columns: Sequence[str], hint: str) -> Optional[str]:
    h = hint.lower().replace(" ", "_")
    for c in columns:
        if c.lower() == h:
            return c
    for c in columns:
        if h in c.lower():
            return c
    return None


def build_chart(df: pd.DataFrame, title: str) -> Optional[ChartSeries]:
    """Recognized titles:
    'Monthly Trend'                  -> sum of the first numeric column by calendar month
    'Category Bar' / '... Breakdown' -> sum of the first numeric column by the first text column
    Anything else returns None and is reported as unmatched.
    """
    lower = title.lower()
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if not numeric:
        return None
    value_col = numeric[0]

    if "trend" in lower:
        date_col = _find_one(df.columns, "date")
        if date_col is None:
            return None
        dates = pd.to_datetime(df[date_col], errors="coerce")
        grouped = (
            df.assign(_period=dates.dt.to_period("M").astype(str))
            .groupby("_period")[value_col]
            .sum()
        )
        return ChartSeries(title, "line", list(grouped.index), [float(v) for v in grouped.values])

    if "breakdown" in lower or "bar" in lower or "category" in lower:
        text_cols = [
            c for c in df.columns
            if not pd.api.types.is_numeric_dtype(df[c])
            and not pd.api.types.is_datetime64_any_dtype(df[c])
        ]
        if not text_cols:
            return None
        grouped = df.groupby(text_cols[0])[value_col].sum().sort_values(ascending=False)
        return ChartSeries(title, "bar", [str(i) for i in grouped.index],
                           [float(v) for v in grouped.values])

    return None


def build_dashboard(df: pd.DataFrame, resolution: KpiResolution, chart_titles: Sequence[str]) -> DashboardModel:
    model = DashboardModel(
        kpis=build_kpis(df, resolution),
        unmatched_kpis=list(resolution.unmatched),
    )
    for title in chart_titles:
        series = build_chart(df, title)
        if series is None:
            model.unmatched_charts.append(title)
        else:
            model.charts.append(series)
    return model