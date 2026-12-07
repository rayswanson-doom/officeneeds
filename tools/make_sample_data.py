from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import List

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample_data"


def generate(sample_dir: Path = SAMPLE) -> List[Path]:
    sample_dir = Path(sample_dir)
    df = pd.read_csv(sample_dir / "sales.csv", encoding="utf-8-sig")
    written: List[Path] = []

    txt = sample_dir / "sales.txt"
    df.to_csv(txt, sep="\t", index=False)
    written.append(txt)

    fixed = sample_dir / "sales_fixed.txt"
    _write_fixed(df, fixed)
    written.append(fixed)

    xlsx = sample_dir / "sales.xlsx"
    df.to_excel(xlsx, sheet_name="Sales", index=False)
    written.append(xlsx)

    db = sample_dir / "sales.sqlite"
    if db.exists():
        db.unlink()
    with closing(sqlite3.connect(db)) as conn:
        df.to_sql("sales", conn, index=False)
    written.append(db)

    fin = pd.read_csv(sample_dir / "budget.csv", encoding="utf-8-sig")
    fin_xlsx = sample_dir / "budget.xlsx"
    fin.to_excel(fin_xlsx, sheet_name="Budget", index=False)
    written.append(fin_xlsx)

    return written


def _write_fixed(df: pd.DataFrame, path: Path) -> None:
    widths = {c: max(len(str(c)), df[c].astype(str).str.len().max()) + 2 for c in df.columns}
    with path.open("w", encoding="utf-8") as fh:
        fh.write("".join(str(c).ljust(widths[c]) for c in df.columns).rstrip() + "\n")
        for _, row in df.iterrows():
            fh.write("".join(str(row[c]).ljust(widths[c]) for c in df.columns).rstrip() + "\n")


if __name__ == "__main__":
    for p in generate():
        print(f"Generated {p}")