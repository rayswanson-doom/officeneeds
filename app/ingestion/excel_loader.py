from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_excel(path: str | Path, sheet: str = "") -> pd.DataFrame:
    """Load a worksheet (.xlsx/.xlsm/.xls) or a .csv file.

    `sheet` may be a sheet name or a 0-based index. Blank means the first sheet.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Excel/CSV file not found: {p}")

    suffix = p.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(p, encoding="utf-8-sig")
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        raw = (sheet or "").strip()
        sheet_arg = int(raw) if raw.isdigit() else (raw or 0)
        return pd.read_excel(p, sheet_name=sheet_arg)
    raise ValueError(f"Unsupported Excel/CSV extension '{suffix}'.")