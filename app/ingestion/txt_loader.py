from __future__ import annotations

import csv
import io
from pathlib import Path

import pandas as pd

_SNIFF_CHOICES = ",\t|;"


def _normalize(delimiter: str) -> str:
    d = (delimiter or "auto").strip().strip("'\"")
    if d.lower() in {"", "auto"}:
        return "auto"
    if d in {"\\t", "\t"} or d.lower() == "tab":
        return "\t"
    if len(d) != 1:
        raise ValueError(f"TXT delimiter must be a single character, got '{delimiter}'.")
    return d


def load_txt(path: str | Path, delimiter: str = "auto") -> pd.DataFrame:
    """Load a delimited text file. Accepts ',', '\\t' (typed as backslash-t), '|', ';', or 'auto'."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"TXT file not found: {p}")

    text = p.read_text(encoding="utf-8-sig")
    delim = _normalize(delimiter)
    if delim == "auto":
        try:
            delim = csv.Sniffer().sniff(text[:4096], delimiters=_SNIFF_CHOICES).delimiter
        except csv.Error as exc:
            raise ValueError(
                "Could not detect the TXT delimiter. Set it explicitly (',', '\\t', '|' or ';')."
            ) from exc
    return pd.read_csv(io.StringIO(text), sep=delim)