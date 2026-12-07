from __future__ import annotations

from typing import List, Optional

import pandas as pd


def preview_table(df: pd.DataFrame, max_rows: int = 8, types: Optional[dict] = None) -> str:
    """Plain-text preview of the shaped table: shape, column types, and the first rows.

    Used by the wizard before export so the user sees the exact structure.
    """
    lines: List[str] = [f"Rows: {len(df)}   Columns: {len(df.columns)}", ""]
    header = f"{'#':>3}  {'Column':<24} {'Type':<12} {'Nulls':>6}"
    lines += [header, "-" * len(header)]
    for i, col in enumerate(df.columns, start=1):
        declared = (types or {}).get(col, str(df[col].dtype))
        lines.append(f"{i:>3}  {str(col):<24} {declared:<12} {int(df[col].isna().sum()):>6}")
    lines += ["", "First rows:"]
    lines.append(df.head(max_rows).to_string(index=False))
    return "\n".join(lines)