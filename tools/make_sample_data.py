from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import List

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIR = ROOT / "sample_data"


def generate(sample_dir: Path = DEFAULT_DIR) -> List[Path]:
    """Create sales.txt, sales.xlsx and sales.sqlite from sales.csv (the source of truth)."""
    sample_dir = Path(sample_dir)
    df = pd.read_csv(sample_dir / "sales.csv", encoding="utf-8-sig")

    txt = sample_dir / "sales.txt"
    df.to_csv(txt, sep="\t", index=False)

    xlsx = sample_dir / "sales.xlsx"
    df.to_excel(xlsx, sheet_name="Sales", index=False)

    db = sample_dir / "sales.sqlite"
    if db.exists():
        db.unlink()
    with closing(sqlite3.connect(db)) as conn:
        df.to_sql("sales", conn, index=False)

    return [txt, xlsx, db]


if __name__ == "__main__":
    for path in generate():
        print(f"Generated {path}")