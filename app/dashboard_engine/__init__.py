from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List

import pandas as pd

from app.dashboard_engine.dashboard_exporter import write_dashboard, write_dax_doc
from app.dashboard_engine.dax_generator import build_measures, relationship_notes, render_dax_markdown
from app.dashboard_engine.kpi_catalog import resolve_kpis
from app.dashboard_engine.model_builder import build_dashboard
from app.spec_schema import DashboardConfig


@dataclass
class Section2Report:
    html_path: Path
    dax_path: Path
    kpi_count: int
    chart_count: int
    unmatched: List[str]


def run_section2(df: pd.DataFrame, cfg: DashboardConfig, table_name: str,
                 out_dir: Path, file_stem: str = "dashboard") -> Section2Report:
    """Build the dashboard HTML and the DAX/logic document from the shaped table.

    `df` is the shaped table (the same one Section 1 wrote). `table_name` is the
    worksheet name the DAX references.
    """
    resolution = resolve_kpis(cfg.kpis, list(df.columns))
    model = build_dashboard(df, resolution, cfg.charts)
    measures = build_measures(resolution.resolved, table_name)
    markdown = render_dax_markdown(measures, relationship_notes(table_name), table_name)

    out_dir = Path(out_dir)
    html_path = write_dashboard(model, cfg.title, cfg.theme, measures, out_dir / f"{file_stem}.html")
    dax_path = write_dax_doc(markdown, out_dir / f"{file_stem}_DAX_and_Logic.md")

    return Section2Report(
        html_path=html_path,
        dax_path=dax_path,
        kpi_count=len(model.kpis),
        chart_count=len(model.charts),
        unmatched=model.unmatched_kpis + model.unmatched_charts,
    )