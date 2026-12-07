from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import List

import pandas as pd

_READ_ONLY_RE = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)
_SQLITE_SUFFIXES = {".db", ".sqlite", ".sqlite3"}


def list_tables(conn: sqlite3.Connection) -> List[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def load_sql(path: str | Path, query: str = "") -> pd.DataFrame:
    """Run one read-only SELECT against a local SQLite file.

    A blank query is allowed only when the database has exactly one table,
    which is then dumped in full.
    """
    db = Path(path)
    if not db.exists():
        raise FileNotFoundError(f"SQLite file not found: {db}")
    if db.suffix.lower() not in _SQLITE_SUFFIXES:
        raise ValueError(f"Expected a .db/.sqlite/.sqlite3 file, got '{db.suffix}'.")

    conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        sql = (query or "").strip().rstrip(";").strip()
        if not sql:
            tables = list_tables(conn)
            if len(tables) != 1:
                raise ValueError(
                    f"Query is blank and the database has {len(tables)} tables {tables}. "
                    "Provide a SELECT query."
                )
            sql = f'SELECT * FROM "{tables[0]}"'
        elif not _READ_ONLY_RE.match(sql) or ";" in sql:
            raise ValueError("Only a single read-only SELECT (or WITH ... SELECT) query is allowed.")
        return pd.read_sql_query(sql, conn)
    finally:
        conn.close()