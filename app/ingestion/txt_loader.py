from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import pandas as pd

_SNIFF_CHOICES = ",\t|;"


def _normalize_delim(delimiter: str) -> str:
    d = (delimiter or "auto").strip().strip("'\"")
    if d.lower() in {"", "auto"}:
        return "auto"
    if d in {"\\t", "\t"} or d.lower() == "tab":
        return "\t"
    if len(d) != 1:
        raise ValueError(f"Delimiter must be one character, got '{delimiter}'.")
    return d


def _parse_widths(spec: str) -> List[Tuple[int, int]]:
    """Accepts '0-10,10-20,20-' (start-end, end blank = to line end)."""
    spans = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" not in part:
            raise ValueError(f"Fixed-width span '{part}' must look like start-end.")
        start_s, end_s = part.split("-", 1)
        start = int(start_s)
        end = int(end_s) if end_s.strip() else -1
        spans.append((start, end))
    if not spans:
        raise ValueError("Fixed-width spec is empty.")
    return spans


def _load_fixed(lines: Sequence[str], spec: str) -> pd.DataFrame:
    spans = _parse_widths(spec)
    header = [lines[0][s:e if e != -1 else None].strip() for s, e in spans]
    rows = []
    for line in lines[1:]:
        if not line.strip():
            continue
        rows.append([line[s:e if e != -1 else None].strip() for s, e in spans])
    return pd.DataFrame(rows, columns=header)


def _load_regex(lines: Sequence[str], pattern: str) -> pd.DataFrame:
    """The first line is the header. The regex must use named groups; those become columns."""
    rx = re.compile(pattern)
    names = list(rx.groupindex)
    if not names:
        raise ValueError("Regex must define named groups, e.g. (?P<Date>\\S+)\\s+(?P<Amount>\\d+)")
    rows = []
    for line in lines[1:]:
        m = rx.match(line)
        if m:
            rows.append([m.group(n) for n in names])
    return pd.DataFrame(rows, columns=names)


def load_txt(path: str | Path, mode: str = "auto", arg: str = "") -> pd.DataFrame:
    """Load a text table.

    mode: 'auto' (sniff delimiter), 'delimited' (arg = delimiter), 'fixed' (arg = 'start-end,...'),
          'regex' (arg = pattern with named groups; first line is a header and is skipped).
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"TXT file not found: {p}")
    text = p.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines:
        raise ValueError("TXT file is empty.")

    mode = (mode or "auto").lower()
    if mode == "fixed":
        return _load_fixed(lines, arg)
    if mode == "regex":
        return _load_regex(lines, arg)
    if mode in {"auto", "delimited"}:
        delim = _normalize_delim(arg if mode == "delimited" else "auto")
        if delim == "auto":
            try:
                delim = csv.Sniffer().sniff(text[:4096], delimiters=_SNIFF_CHOICES).delimiter
            except csv.Error as exc:
                raise ValueError("Could not detect the delimiter. Set it explicitly or use fixed/regex mode.") from exc
        return pd.read_csv(io.StringIO(text), sep=delim)
    raise ValueError(f"Unknown TXT mode '{mode}'. Use auto, delimited, fixed, or regex.")