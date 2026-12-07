# app/ingestion/__init__.py
from __future__ import annotations

import pandas as pd

from app.ingestion.excel_loader import load_excel
from app.ingestion.sql_loader import load_sql
from app.ingestion.txt_loader import load_txt
from app.spec_schema import SourceConfig


def load_source(source: SourceConfig) -> pd.DataFrame:
    """Dispatch to the loader for the configured source type."""
    kind = source.source_type.strip().lower()
    arg = source.query_or_sheet_or_delimiter or ""
    if kind == "sql":
        return load_sql(source.path, arg)
    if kind == "excel":
        return load_excel(source.path, arg)
    if kind == "txt":
        mode, _, rest = (arg or "auto").partition(":")
        return load_txt(source.path, mode if rest else "auto", rest if rest else arg)
    raise ValueError(f"Unsupported source_type '{source.source_type}'.")