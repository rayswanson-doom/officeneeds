from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from app.dashboard_engine import run_section2
from app.dashboard_engine.filters import FilterSpec
from app.dashboard_engine.dashboard_exporter import LAYOUTS, load_theme_css
from app.spec_schema import DashboardConfig


@pytest.fixture
def shaped():
    return pd.DataFrame({
        "Date": ["2026-01-05", "2026-01-12", "2026-02-02", "2026-02-09", "2026-03-09"],
        "Region": ["North", "South", "West", "South", "West"],
        "Units": [120, 80, 12, 30, 25],
        "Gross_Revenue": [1440.0, 960.0, 1080.0, 600.0, 500.0],
        "Cost": [960.0, 640.0, 720.0, 360.0, 300.0],
        "Budget": [1000.0, 900.0, 1000.0, 500.0, 400.0],
        "Actual": [1100.0, 950.0, 900.0, 480.0, 450.0],
    })


def _cfg(**kw):
    base = dict(enabled=True, title="Sales Dashboard", theme="executive_dark",
                kpis=["Total Revenue", "Gross Margin", "Variance", "Variance %", "Row Count"],
                charts=["Monthly Trend", "Region Breakdown"], require_full_dax_and_logic_doc=True)
    base.update(kw)
    return DashboardConfig(**base)


def test_run_writes_html_markdown_and_json(tmp_path, shaped):
    rep = run_section2(shaped, _cfg(), "Processed_Data", tmp_path, "sales",
                       filters=FilterSpec(categories={"Region": ["North", "South", "West"]}),
                       variance_group="Region", variance_actual="Actual", variance_budget="Budget",
                       date_column="Date")
    assert rep.html_path.exists() and rep.markdown_path.exists() and rep.json_path.exists()
    assert rep.kpi_count == 5
    assert rep.chart_count == 2
    assert rep.dax_count >= 6  # base measures plus time intelligence


def test_html_is_offline_and_contains_docs(tmp_path, shaped):
    rep = run_section2(shaped, _cfg(), "Processed_Data", tmp_path, "sales", date_column="Date")
    page = rep.html_path.read_text(encoding="utf-8")
    assert not re.search(r"(src|href)=[\"']https?://", page)
    assert "@import" not in page
    assert "<svg" in page
    assert 'id="documentation"' in page
    assert "All DAX Formulas" in page
    assert "All Connections / Relationships" in page
    assert "All Applied Business &amp; Analytical Logics" in page


def test_markdown_documentation_has_three_sections(tmp_path, shaped):
    rep = run_section2(shaped, _cfg(), "Processed_Data", tmp_path, "sales")
    md = rep.markdown_path.read_text(encoding="utf-8")
    for heading in ("## 1. All DAX Formulas", "## 2. All Connections / Relationships",
                    "## 3. All Applied Business & Analytical Logics"):
        assert heading in md


def test_unmatched_kpis_are_reported_not_hidden(tmp_path, shaped):
    rep = run_section2(shaped, _cfg(kpis=["Total Revenue", "Customer Lifetime Value"]), "Processed_Data", tmp_path)
    assert any("Customer Lifetime Value" in u for u in rep.unmatched)
    page = rep.html_path.read_text(encoding="utf-8")
    assert "Customer Lifetime Value" in page


def test_filters_are_listed_in_output(tmp_path, shaped):
    rep = run_section2(shaped, _cfg(), "Processed_Data", tmp_path, "f",
                       filters=FilterSpec(categories={"Region": ["North"]}))
    assert rep.filters_applied
    assert "Filters:" in rep.html_path.read_text(encoding="utf-8")


@pytest.mark.parametrize("theme", ["executive_dark", "clean_light", "high_contrast"])
def test_every_theme_loads_and_is_offline(theme):
    css = load_theme_css(theme)
    assert "@import" not in css and "url(http" not in css


@pytest.mark.parametrize("layout", LAYOUTS)
def test_every_layout_renders(tmp_path, shaped, layout):
    rep = run_section2(shaped, _cfg(), "Processed_Data", tmp_path, layout, layout=layout)
    assert f"layout-{layout}" in rep.html_path.read_text(encoding="utf-8")


def test_unknown_layout_rejected(tmp_path, shaped):
    with pytest.raises(ValueError, match="Unknown layout"):
        run_section2(shaped, _cfg(), "Processed_Data", tmp_path, "x", layout="nope")