from __future__ import annotations

import pandas as pd
import pytest

from app.dashboard_engine.variance import variance_breakdown


def test_variance_by_group_sorted_worst_first():
    df = pd.DataFrame({
        "Region": ["North", "North", "South"],
        "Actual": [4150.0, 3980.0, 2750.0],
        "Budget": [4000.0, 4200.0, 3000.0],
    })
    rows = variance_breakdown(df, "Region", "Actual", "Budget")
    assert rows[0].group == "South"
    north = next(r for r in rows if r.group == "North")
    assert north.actual == pytest.approx(8130.0)
    assert north.budget == pytest.approx(8200.0)
    assert north.variance == pytest.approx(-70.0)


def test_zero_budget_gives_no_percentage():
    df = pd.DataFrame({"G": ["A"], "Actual": [10.0], "Budget": [0.0]})
    rows = variance_breakdown(df, "G", "Actual", "Budget")
    assert rows[0].variance_pct is None


def test_missing_column_raises():
    with pytest.raises(KeyError):
        variance_breakdown(pd.DataFrame({"G": [1]}), "G", "Actual", "Budget")