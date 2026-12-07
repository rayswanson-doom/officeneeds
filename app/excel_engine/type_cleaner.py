from __future__ import annotations

from typing import Dict, Iterable, Optional

import pandas as pd

SUPPORTED_TYPES = {"text", "integer", "decimal", "date", "boolean"}


def _to_numeric(series: pd.Series, decimal: bool) -> pd.Series:
    cleaned = series.astype(str).str.replace(r"[,\s$£€]", "", regex=True).str.strip()
    cleaned = cleaned.replace({"": None, "nan": None, "None": None})
    out = pd.to_numeric(cleaned, errors="coerce")
    if not decimal:
        out = out.round(0).astype("Int64")
    return out


def _to_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.normalize()


def _to_bool(series: pd.Series) -> pd.Series:
    truthy = {"true", "yes", "y", "1", "t"}
    falsy = {"false", "no", "n", "0", "f"}
    lowered = series.astype(str).str.strip().str.lower()
    return lowered.map(lambda v: True if v in truthy else False if v in falsy else None).astype("boolean")


def clean_types(df: pd.DataFrame, types: Dict[str, str]) -> pd.DataFrame:
    """Apply declared types. Values that cannot be converted become blank, and the
    count is returned by `coercion_report`."""
    out = df.copy()
    for col, kind in types.items():
        if col not in out.columns:
            raise KeyError(f"Type declared for missing column '{col}'.")
        kind = kind.lower()
        if kind not in SUPPORTED_TYPES:
            raise ValueError(f"Unknown type '{kind}' for '{col}'. Expected one of {sorted(SUPPORTED_TYPES)}.")
        if kind == "text":
            out[col] = out[col].astype("string").str.strip()
        elif kind == "integer":
            out[col] = _to_numeric(out[col], decimal=False)
        elif kind == "decimal":
            out[col] = _to_numeric(out[col], decimal=True)
        elif kind == "date":
            out[col] = _to_date(out[col])
        elif kind == "boolean":
            out[col] = _to_bool(out[col])
    return out


def coercion_report(before: pd.DataFrame, after: pd.DataFrame, types: Dict[str, str]) -> Dict[str, int]:
    """For each typed column, count values that were non-blank before and blank after."""
    report = {}
    for col in types:
        if col not in before.columns or col not in after.columns:
            continue
        lost = before[col].notna() & before[col].astype(str).str.strip().ne("") & after[col].isna()
        report[col] = int(lost.sum())
    return report