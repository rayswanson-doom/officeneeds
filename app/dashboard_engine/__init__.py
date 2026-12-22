from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import pandas as pd

from app.dashboard_engine.dashboard_exporter import render_dashboard, write_dashboard_html
from app.dashboard_engine.dax_generator import build_measures, validate_dax_block
from app.dashboard_engine.doc_bundle import DocBundle, to_json, to_markdown
from app.dashboard_engine.filters import FilterSpec, apply_filters
from app.dashboard_engine.kpi_catalog import resolve_kpis
from app.dashboard_engine.logic_register import LogicRegister, default_logic
from app.dashboard_engine.model_builder import build_dashboard
from app.dashboard_engine.relationships import single_fact_model, validate_relationships
from app.dashboard_engine.variance import variance_breakdown
from app.spec_schema import DashboardConfig


@dataclass
class Section2Report:
    html_path: Path
    markdown_path: Path
    json_path: Path
    kpi_count: int
    chart_count: int
    dax_count: int
    unmatched: List[str]
    filters_applied: List[str]


def run_section2(
    df: pd.DataFrame,
    cfg: DashboardConfig,
    table_name: str,
    out_dir: Path,
    file_stem: str = "dashboard",
    filters: Optional[FilterSpec] = None,
    layout: str = "executive_command_grid",
    variance_group: Optional[str] = None,
    variance_actual: Optional[str] = None,
    variance_budget: Optional[str] = None,
    date_column: Optional[str] = None,
    grain_note: str = "one row per source record",
) -> Section2Report:
    filters = filters or FilterSpec()
    fr = apply_filters(df, filters)
    frame = fr.frame

    resolution = resolve_kpis(cfg.kpis, list(frame.columns))
    model = build_dashboard(frame, resolution, cfg.charts)
    measures = build_measures(resolution.resolved, table_name, date_column)
    problems = validate_dax_block(measures)
    if problems:
        raise ValueError("DAX validation failed: " + "; ".join(problems))

    logic = LogicRegister()
    default_logic(logic, date_column=date_column, grain=grain_note, filters=fr.applied)
    if variance_group and variance_actual and variance_budget:
        logic.add("threshold", "Variance % blank when budget is zero.", "Variance table",
                  "Avoids division by zero; blank is shown as n/a.")

    rels = single_fact_model(table_name, date_column)
    rel_errors = validate_relationships(rels)
    if rel_errors:
        raise ValueError("Relationship validation failed: " + "; ".join(rel_errors))
    statement = "" if rels else (
        f"Single fact table '{table_name}'. No table-to-table relationships are required: "
        "every measure aggregates this one table."
    )

    variance_rows = None
    if variance_group and variance_actual and variance_budget:
        variance_rows = variance_breakdown(frame, variance_group, variance_actual, variance_budget)

    bundle = DocBundle(
        title=cfg.title,
        measures=measures,
        relationships=rels,
        logic=logic.entries(),
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        extra_notes=[f"Rows in view: {fr.rows_after} of {fr.rows_before}."],
        relationship_statement=statement,
    )

    html_text = render_dashboard(model, cfg.title, layout, cfg.theme, bundle,
                                 variance_rows=variance_rows, filter_notes=fr.applied)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = write_dashboard_html(html_text, out_dir / f"{file_stem}.html")
    md_path = out_dir / f"{file_stem}_documentation.md"
    md_path.write_text(to_markdown(bundle), encoding="utf-8")
    json_path = out_dir / f"{file_stem}_documentation.json"
    json_path.write_text(to_json(bundle), encoding="utf-8")

    return Section2Report(
        html_path=html_path,
        markdown_path=md_path,
        json_path=json_path,
        kpi_count=len(model.kpis),
        chart_count=len(model.charts),
        dax_count=len(measures),
        unmatched=model.unmatched_kpis + model.unmatched_charts,
        filters_applied=fr.applied,
    )