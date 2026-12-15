from __future__ import annotations

import json

import pytest

from app.dashboard_engine.dax_generator import (
    DaxMeasure,
    build_measures,
    sumx_example,
    validate_dax_block,
)
from app.dashboard_engine.doc_bundle import (
    DocBundle,
    IncompleteDocumentationError,
    assert_complete,
    to_html_section,
    to_json,
    to_markdown,
)
from app.dashboard_engine.kpi_catalog import resolve_kpis
from app.dashboard_engine.logic_register import LogicRegister, default_logic
from app.dashboard_engine.relationships import (
    Relationship,
    single_fact_model,
    validate_relationships,
)

COLS = ["Date", "Region", "Units", "Gross_Revenue", "Cost", "Budget", "Actual"]
TABLE = "Processed_Data"


def _measures(kpis, date_column=None):
    res = resolve_kpis(kpis, COLS)
    return build_measures(res.resolved, TABLE, date_column)


def _by_name(measures):
    return {m.name: m for m in measures}


# ---------- DAX generation ----------

def test_sum_dax_text_is_exact():
    ms = _by_name(_measures(["Total Revenue"]))
    assert ms["TotalRevenue"].dax == "TotalRevenue =\nSUM('Processed_Data'[Gross_Revenue])"


def test_margin_uses_divide_and_explains_div_zero():
    ms = _by_name(_measures(["Gross Margin"]))
    assert "DIVIDE(" in ms["GrossMargin"].dax
    assert "#DIV/0!" in ms["GrossMargin"].explanation


def test_variance_pct_uses_divide():
    ms = _by_name(_measures(["Variance %"]))
    assert "DIVIDE(" in ms["VariancePct"].dax


def test_row_count_and_distinct_measures():
    ms = _by_name(_measures(["Row Count"]))
    assert ms["RowCount"].dax == "RowCount =\nCOUNTROWS('Processed_Data')"


def test_no_time_intelligence_without_date_column():
    measures = _measures(["Total Revenue"])
    assert all(m.category != "time_intelligence" for m in measures)


def test_time_intelligence_present_with_date_column():
    measures = _measures(["Total Revenue"], date_column="Date")
    names = {m.name for m in measures}
    assert {"TotalRevenue_PriorMonth", "TotalRevenue_MoM_Growth", "TotalRevenue_YTD"} <= names
    mom = _by_name(measures)["TotalRevenue_MoM_Growth"]
    assert "VAR " in mom.dax
    assert "DIVIDE(" in mom.dax
    assert "DATEADD(" in mom.dax


def test_every_measure_has_explanation():
    measures = _measures(["Total Revenue", "Gross Margin", "Variance", "Variance %"], "Date")
    assert measures
    assert all(m.explanation.strip() for m in measures)


def test_sumx_example_is_valid_dax():
    m = sumx_example(TABLE, "Units", "Gross_Revenue")
    assert "SUMX(" in m.dax
    assert validate_dax_block([m]) == []


def test_validate_dax_catches_unbalanced_parentheses():
    bad = DaxMeasure("X", "X = SUM(A[b]", "something", "base")
    problems = validate_dax_block([bad])
    assert any("parentheses" in p for p in problems)


def test_validate_dax_catches_missing_explanation():
    bad = DaxMeasure("X", "X =\nCOUNTROWS('T')", "   ", "base")
    assert any("explanation" in p for p in validate_dax_block([bad]))


# ---------- relationships ----------

def test_single_fact_model_with_date_links_to_calendar():
    rels = single_fact_model(TABLE, "Date")
    assert len(rels) == 1
    assert rels[0].cardinality == "*:1"
    assert rels[0].to_table == "Calendar"
    assert rels[0].active is True
    assert validate_relationships(rels) == []


def test_single_fact_model_without_date_has_no_relationships():
    assert single_fact_model(TABLE, None) == []


def test_two_active_relationships_on_same_pair_rejected():
    a = Relationship("F", "k", "D", "id", "*:1", "Single", True)
    b = Relationship("F", "k", "D", "id", "*:1", "Both", True)
    assert validate_relationships([a, b])


def test_invalid_cardinality_rejected():
    bad = Relationship("F", "k", "D", "id", "many-to-many", "Single", True)
    assert validate_relationships([bad])


# ---------- logic register ----------

def test_default_logic_records_standard_categories():
    reg = default_logic(LogicRegister(), date_column="Date", grain="row",
                        filters=["Region in ['North']"])
    categories = {e.category for e in reg.entries()}
    assert {"grain", "division", "null_handling", "date_alignment", "filter"} <= categories


def test_default_logic_without_date_has_no_date_alignment():
    reg = default_logic(LogicRegister(), date_column=None, grain="row")
    assert "date_alignment" not in {e.category for e in reg.entries()}


# ---------- documentation bundle ----------

def _bundle(**overrides):
    rels = [Relationship(TABLE, "Region", "Regions", "Region", "*:1", "Single", True, "Lookup")]
    base = dict(
        title="T",
        measures=_measures(["Total Revenue"]),
        relationships=rels,
        logic=default_logic(LogicRegister(), date_column=None, grain="row").entries(),
    )
    base.update(overrides)
    return DocBundle(**base)


def test_markdown_contains_all_three_mandated_sections():
    md = to_markdown(_bundle())
    assert "## 1. All DAX Formulas" in md
    assert "## 2. All Connections / Relationships" in md
    assert "## 3. All Applied Business & Analytical Logics" in md
    assert "```dax" in md
    assert "| Cardinality |" in md


def test_html_section_contains_all_three_headings():
    html_text = to_html_section(_bundle())
    assert "All DAX Formulas" in html_text
    assert "All Connections / Relationships" in html_text
    assert "All Applied Business &amp; Analytical Logics" in html_text


def test_json_export_has_all_sections():
    data = json.loads(to_json(_bundle()))
    assert data["dax_formulas"]
    assert data["relationships"]
    assert data["logic"]


def test_html_escapes_formula_text():
    m = DaxMeasure("X", "X =\nCOUNTROWS('A<B')", "Counts <rows>.", "base")
    html_text = to_html_section(_bundle(measures=[m]))
    assert "A&lt;B" in html_text
    assert "<rows>" not in html_text


def test_missing_dax_blocks_markdown_export():
    with pytest.raises(IncompleteDocumentationError, match="DAX"):
        to_markdown(_bundle(measures=[]))


def test_missing_relationships_blocks_json_export():
    with pytest.raises(IncompleteDocumentationError, match="Relationships"):
        to_json(_bundle(relationships=[]))


def test_missing_logic_blocks_html_export():
    with pytest.raises(IncompleteDocumentationError, match="Logic"):
        to_html_section(_bundle(logic=[]))


def test_assert_complete_lists_every_missing_section():
    with pytest.raises(IncompleteDocumentationError) as exc:
        assert_complete(_bundle(measures=[], relationships=[], logic=[]))
    message = str(exc.value)
    assert "DAX" in message and "Relationships" in message and "Logic" in message