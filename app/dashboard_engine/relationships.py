from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List


@dataclass
class Relationship:
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    cardinality: str        # "*:1" | "1:*" | "1:1"
    cross_filter: str       # "Single" | "Both"
    active: bool
    note: str = ""

    def describe(self) -> str:
        status = "active" if self.active else "inactive"
        return (f"{self.from_table}[{self.from_column}] {self.cardinality} {self.to_table}[{self.to_column}] "
                f"| cross-filter: {self.cross_filter} | {status}")


def single_fact_model(fact_table: str, date_column: str | None) -> List[Relationship]:
    """The current model is one fact table. If a date column exists, the report documents the
    intended date table relationship so a Power BI build matches the Python logic."""
    rels: List[Relationship] = []
    if date_column:
        rels.append(Relationship(
            from_table=fact_table, from_column=date_column,
            to_table="Calendar", to_column="Date",
            cardinality="*:1", cross_filter="Single", active=True,
            note="Create a Calendar table with one row per day; mark it as a date table. Time intelligence depends on it.",
        ))
    return rels


def validate_relationships(rels: List[Relationship]) -> List[str]:
    errors: List[str] = []
    for r in rels:
        if r.cardinality not in {"*:1", "1:*", "1:1"}:
            errors.append(f"Invalid cardinality '{r.cardinality}' on {r.describe()}.")
        if r.cross_filter not in {"Single", "Both"}:
            errors.append(f"Invalid cross-filter '{r.cross_filter}'.")
    active_pairs = {}
    for r in rels:
        if r.active:
            key = (r.from_table, r.from_column, r.to_table, r.to_column)
            active_pairs[key] = active_pairs.get(key, 0) + 1
    for key, n in active_pairs.items():
        if n > 1:
            errors.append(f"More than one active relationship between {key}.")
    return errors


def to_dicts(rels: List[Relationship]) -> List[Dict]:
    return [asdict(r) for r in rels]