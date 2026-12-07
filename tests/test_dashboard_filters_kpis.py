from __future__ import annotations

import pandas as pd
import pytest

from app.dashboard_engine.filters import FilterSpec, apply_filters, available_values
from app.dashboard_engine.kpi_catalog import resolve_kpis
from app.dashboard_engine.model_builder import build_dashboard


@pytest.fixture
def df():
    return pd.DataFrame({
        "Date": ["2026-01-05", "2026-02-02", "2026-02-16", "2026-03-09"],
        "Region": ["North", "West", "North", "South"],
        "Units": [120, 12, 180, 25],
        "Gross_Revenue": [1440.0, 1080.0, 720.0, 500.0],
        "Cost": [960.0, 720.0, 360.0, 300.0],
        "Budget": [1000.0, 1000.0, 500.0, 400.0],
        "Actual": [1100.0, 900.0, 650.0, 450.0],
    })


def test_date_range_is_inclusive(df):
    r = apply_filters(df, FilterSpec(date_column="Date", date_start="2026-02-01", date_end="2026-02-16"))
    assert r.rows_after == 2
    assert "Date >= 2026-02-01" in " ".join(r.applied)


def test_category_filter_and_log(df):
    r = apply_filters(df, FilterSpec(categories={"Region": ["North"]}))
    assert set(r.frame["Region"]) == {"North"}
    assert r.applied == ["Region in ['North']"]


def test_filters_compose(df):
    r = apply_filters(df, FilterSpec(date_column="Date", date_start="2026-02-01",
                                     categories={"Region": ["North"]}))
    assert r.rows_after == 1


def test_unknown_filter_column_raises(df):
    with pytest.raises(KeyError):
        apply_filters(df, FilterSpec(categories={"Nope": ["x"]}))


def test_available_values_sorted(df):
    vals = available_values(df, ["Region"])
    assert vals == {"Region": ["North", "South", "West"]}


def test_kpi_resolution_includes_variance_and_distinct(df):
    res = resolve_kpis(["Variance", "Variance %", "Distinct Regions"], list(df.columns))
    assert [k.definition.name for k in res.resolved] == ["Variance", "Variance %", "Distinct Regions"]
    assert res.unmatched == []


def test_variance_and_pct_values(df):
    res = resolve_kpis(["Variance", "Variance %"], list(df.columns))
    model = build_dashboard(df, res, [])
    v = {k.name: k.value for k in model.kpis}
    assert v["Variance"] == pytest.approx(sum(df["Actual"]) - sum(df["Budget"]))
    assert v["Variance %"] == pytest.approx((sum(df["Actual"]) - sum(df["Budget"])) / sum(df["Budget"]))


def test_variance_pct_blank_when_budget_zero():
    d = pd.DataFrame({"Budget": [0.0], "Actual": [5.0]})
    model = build_dashboard(d, resolve_kpis(["Variance %"], list(d.columns)), [])
    assert model.kpis[0].value is None