from __future__ import annotations

from typing import List, Sequence

import pandas as pd

from app.spec_schema import TargetTableConfig

FILL_STRATEGIES = {"zero_or_empty", "drop_rows", "ffill"}


class ShapeError(ValueError):
    """Raised when the source cannot be shaped to the requested target table."""


def _zero_or_empty(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_numeric_dtype(out[col]):
            out[col] = out[col].fillna(0)
        else:
            out[col] = out[col].fillna("")
    return out


def shape_table(df: pd.DataFrame, cfg: TargetTableConfig) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]

    if cfg.columns:
        missing = [c for c in cfg.columns if c not in out.columns]
        if missing:
            raise ShapeError(f"Requested columns not in source: {missing}. Available: {list(out.columns)}")
        out = out[list(cfg.columns)]

    missing_dedup = [c for c in cfg.deduplicate_by if c not in out.columns]
    if missing_dedup:
        raise ShapeError(f"Deduplicate columns not found: {missing_dedup}")
    if cfg.deduplicate_by:
        out = out.drop_duplicates(subset=list(cfg.deduplicate_by), keep="first")

    strategy = (cfg.fill_missing_strategy or "zero_or_empty").strip().lower()
    if strategy not in FILL_STRATEGIES:
        raise ShapeError(f"Unknown fill strategy '{strategy}'. Expected one of {sorted(FILL_STRATEGIES)}.")
    if strategy == "drop_rows":
        out = out.dropna()
    elif strategy == "ffill":
        out = out.ffill()
    else:
        out = _zero_or_empty(out)

    unknown = [old for old in cfg.renames if old not in out.columns]
    if unknown:
        raise ShapeError(f"Rename source columns not found: {unknown}")
    out = out.rename(columns=cfg.renames)
    if out.columns.duplicated().any():
        raise ShapeError("Renames produce duplicate column names.")

    return out.reset_index(drop=True)


def build_schema_rows(shaped: pd.DataFrame, renames: dict) -> List[list]:
    """Rows for the Audit tab: position, output name, source name, dtype, non-null, nulls."""
    inverse = {new: old for old, new in renames.items()}
    rows = []
    for pos, col in enumerate(shaped.columns, start=1):
        series = shaped[col]
        rows.append([
            pos,
            str(col),
            inverse.get(col, str(col)),
            str(series.dtype),
            int(series.notna().sum()),
            int(series.isna().sum()),
        ])
    return rows