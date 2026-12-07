from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List


@dataclass
class LogicEntry:
    category: str     # cleaning | null_handling | division | date_alignment | threshold | grain | filter | aggregation
    rule: str         # what is applied
    where: str        # the column, measure, or stage it affects
    rationale: str    # why


class LogicRegister:
    def __init__(self) -> None:
        self._entries: List[LogicEntry] = []

    def add(self, category: str, rule: str, where: str, rationale: str) -> None:
        self._entries.append(LogicEntry(category, rule, where, rationale))

    def entries(self) -> List[LogicEntry]:
        return list(self._entries)

    def to_dicts(self) -> List[Dict[str, str]]:
        return [asdict(e) for e in self._entries]


def default_logic(register: LogicRegister, *, date_column: str | None, grain: str,
                  zero_division: str = "blank", fill_strategy: str = "zero_or_empty",
                  filters: List[str] | None = None) -> LogicRegister:
    """Records the standard rules that every dashboard run applies. Call once per build."""
    register.add("grain", f"Aggregation grain: one row per source record; measures aggregate over the filter context.",
                 "All measures", "Makes totals reproducible and matches the DAX SUM/COUNTROWS behavior.")
    register.add("division", "Divide with DIVIDE(numerator, denominator) in DAX; in Python, return blank when denominator is 0.",
                 "Ratios, margins, variance %", f"Avoids #DIV/0!. Current policy: {zero_division}.")
    register.add("null_handling", f"Missing numeric values handled by strategy '{fill_strategy}' during shaping.",
                 "Numeric columns", "Keeps sums and averages on a defined basis.")
    register.add("null_handling", "AVERAGE ignores blanks; SUM treats blanks as 0; COUNTROWS counts every row.",
                 "Average, Sum, Row Count", "Matches Excel and DAX behavior so the Python and DAX numbers agree.")
    if date_column:
        register.add("date_alignment", f"Dates in '{date_column}' parsed as calendar dates and normalized to midnight; monthly trend uses calendar month.",
                     date_column, "Prevents time-of-day from splitting one day into several periods.")
    register.add("aggregation", "Monthly series use period sums of the first numeric measure; breakdowns sort descending by value.",
                 "Charts", "Makes trend direction and ranking unambiguous.")
    for f in filters or []:
        register.add("filter", f"Filter applied: {f}", "Dataset", "User-selected slice; all KPIs and charts use the filtered rows.")
    return register