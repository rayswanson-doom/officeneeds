from __future__ import annotations

import pandas as pd

from app.ingestion.excel_loader import load_excel
from app.ingestion.sql_loader import load_sql
from app.ingestion.txt_loader import load_txt
from app.spec_schema import SourceConfig

_TXT_MODES = {"auto", "delimited", "fixed", "regex"}
_BARE_DELIMITERS = {",", "|", ";", "\t", "\\t"}


def _txt_mode_and_arg(raw: str) -> tuple[str, str]:
    """Accepted forms: 'auto', 'delimited:<d>', 'fixed:<spans>', 'regex:<pattern>',
    or a bare delimiter (',', '|', ';', '\\t')."""
    text = (raw or "auto").strip()
    if text in _BARE_DELIMITERS:
        return "delimited", text
    mode, sep, arg = text.partition(":")
    if sep and mode.lower() in _TXT_MODES:
        return mode.lower(), arg
    if text.lower() == "auto":
        return "auto", ""
    raise ValueError(
        f"Unrecognized TXT setting {raw!r}. Use 'auto', a delimiter (',', '|', ';', '\\t'), "
        "'delimited:<d>', 'fixed:<spans>', or 'regex:<pattern>'."
    )


def load_source(source: SourceConfig) -> pd.DataFrame:
    kind = source.source_type.strip().lower()
    arg = source.query_or_sheet_or_delimiter or ""
    if kind == "sql":
        return load_sql(source.path, arg)
    if kind == "excel":
        return load_excel(source.path, arg)
    if kind == "txt":
        mode, value = _txt_mode_and_arg(arg)
        return load_txt(source.path, mode, value)
    raise ValueError(f"Unsupported source_type '{source.source_type}'.")