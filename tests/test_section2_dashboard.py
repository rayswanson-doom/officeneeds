from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from app.dashboard_engine import run_section2
from app.dashboard_engine.dashboard_exporter import render_html
from app.dashboard_engine.dax_generator import build_measures, render_dax_markdown
from app.dashboard_engine.kpi_catalog import resolve_kpis
from app.dashboard_engine.model_builder import build_chart, build_dashboard
from app.spec_schema import DashboardConfig


@pytest.fixture
def shaped() -> pd.DataFrame:
    return pd.DataFrame({
        "Date": ["2026-01-05", "2026-01-12", "2026-02-02", "2026-02-09"],
        "Region": ["North", "South", "West", "South"],
        "Units": [120, 80, 12, 30],
        "Gross_Revenue": [1440.0, 960.0, 1080.0, 600.0],
        "Cost": [960.0, 640.0, 720.0, 360.0],
    })


def test_kpi_resolution_maps_renamed_columns(shaped):
    res = resolve_kpis(["Total Revenue", "Net Margin", "Row Count"], list(shaped.columns))
    assert [k.definition.name for k in res.resolved] == ["Total Revenue", "Net Margin", "Row Count"]
    assert res.resolved[0].columns["revenue"] == "Gross_Revenue"
    assert res.unmatched == []


def test_unknown_kpi_is_reported_not_invented(shaped):
    res = resolve_kpis(["Customer Lifetime Value"], list(shaped.columns))
    assert res.resolved == []
    assert res.unmatched == ["Customer Lifetime Value"]


def test_kpi_missing_column_is_reported(shaped):
    res = resolve_kpis(["Total Units"], ["Date", "Region"])
    assert res.resolved == []
    assert len(res.unmatched) == 1


def test_kpi_values_are_correct(shaped):
    res = resolve_kpis(["Total Revenue", "Total Cost", "Gross Margin", "Row Count"], list(shaped.columns))
    model = build_dashboard(shaped, res, [])
    values = {k.name: k.value for k in model.kpis}
    assert values["Total Revenue"] == pytest.approx(4080.0)
    assert values["Total Cost"] == pytest.approx(2680.0)
    assert values["Row Count"] == 4
    assert values["Gross Margin"] == pytest.approx((4080 - 2680) / 4080)


def test_margin_is_blank_when_revenue_is_zero():
    df = pd.DataFrame({"Gross_Revenue": [0.0], "Cost": [5.0]})
    res = resolve_kpis(["Net Margin"], list(df.columns))
    model = build_dashboard(df, res, [])
    assert model.kpis[0].value is None
    assert model.kpis[0].formatted == "n/a"


def test_trend_chart_groups_by_month(shaped):
    chart = build_chart(shaped, "Monthly Trend")
    assert chart.kind == "line"
    assert chart.labels == ["2026-01", "2026-02"]
    assert chart.values == pytest.approx([2400.0, 1680.0])


def test_breakdown_chart_by_text_column(shaped):
    chart = build_chart(shaped, "Region Breakdown")
    assert chart.kind == "bar"
    assert sum(chart.values) == pytest.approx(shaped["Units"].sum())
    assert chart.values == sorted(chart.values, reverse=True)


def test_unknown_chart_is_reported(shaped):
    model = build_dashboard(shaped, resolve_kpis([], list(shaped.columns)), ["Sankey Flow"])
    assert model.charts == []
    assert model.unmatched_charts == ["Sankey Flow"]


def test_dax_measures_reference_table_and_columns(shaped):
    res = resolve_kpis(["Total Revenue", "Net Margin", "Row Count"], list(shaped.columns))
    measures = build_measures(res.resolved, "Processed_Data")
    dax = {m.name: m.dax for m in measures}
    assert dax["Total Revenue"] == "TotalRevenue = SUM('Processed_Data'[Gross_Revenue])"
    assert dax["Row Count"] == "RowCount = COUNTROWS('Processed_Data')"
    assert "DIVIDE" in dax["Net Margin"]
    assert all(m.explanation for m in measures)


def test_dax_markdown_includes_relationships(shaped):
    res = resolve_kpis(["Total Cost"], list(shaped.columns))
    md = render_dax_markdown(build_measures(res.resolved, "T"), ["Single fact table"], "T")
    assert "```dax" in md
    assert "Relationships and Connections" in md


def test_html_is_self_contained_and_escapes_titles(shaped):
    res = resolve_kpis(["Total Revenue"], list(shaped.columns))
    model = build_dashboard(shaped, res, ["Monthly Trend"])
    page = render_html(model, "<script>x</script>", "executive_dark", [])
    assert "<script>x</script>" not in page
    assert "&lt;script&gt;" in page
    assert "http://" not in page and "https://" not in page
    assert "<svg" in page


def test_run_section2_writes_both_files(tmp_path, shaped):
    cfg = DashboardConfig(enabled=True, title="Test", theme="clean_light",
                          kpis=["Total Revenue", "Sankey"], charts=["Monthly Trend"])
    report = run_section2(shaped, cfg, "Processed_Data", tmp_path, "sales")
    assert report.html_path.exists() and report.dax_path.exists()
    assert report.kpi_count == 1
    assert report.chart_count == 1
    assert any("Sankey" in u for u in report.unmatched)