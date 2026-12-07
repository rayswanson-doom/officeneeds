from __future__ import annotations

import html
from pathlib import Path
from typing import List, Optional

from app.dashboard_engine.doc_bundle import DocBundle, to_html_section
from app.dashboard_engine.model_builder import ChartSeries, DashboardModel
from app.dashboard_engine.variance import VarianceRow
from app.paths import resource_path

LAYOUTS = ("executive_command_grid", "financial_variance", "operational_funnel")


def load_theme_css(theme: str) -> str:
    path = resource_path("templates", "dashboards", f"{theme}.css")
    if not path.exists():
        raise ValueError(f"Unknown dashboard theme '{theme}'.")
    return path.read_text(encoding="utf-8")


def _bar_svg(series: ChartSeries) -> str:
    w, h, pad = 520, 240, 36
    if not series.values:
        return '<p class="empty">No data.</p>'
    mx = max(max(series.values), 0) or 1.0
    slot = (w - 2 * pad) / len(series.values)
    parts = []
    for i, (lab, v) in enumerate(zip(series.labels, series.values)):
        bh = (max(v, 0) / mx) * (h - 2 * pad)
        x = pad + i * slot + slot * 0.15
        parts.append(f'<rect class="bar" x="{x:.1f}" y="{h - pad - bh:.1f}" width="{slot * 0.7:.1f}" height="{bh:.1f}"/>'
                     f'<text x="{x + slot * 0.35:.1f}" y="{h - pad + 14}" text-anchor="middle">{html.escape(lab)}</text>')
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(series.title)}">{"".join(parts)}</svg>'


def _line_svg(series: ChartSeries) -> str:
    w, h, pad = 520, 240, 36
    if not series.values:
        return '<p class="empty">No data.</p>'
    mx = max(max(series.values), 0) or 1.0
    step = (w - 2 * pad) / max(len(series.values) - 1, 1)
    pts, labels = [], []
    for i, (lab, v) in enumerate(zip(series.labels, series.values)):
        x = pad + i * step
        pts.append(f"{x:.1f},{h - pad - (max(v, 0) / mx) * (h - 2 * pad):.1f}")
        labels.append(f'<text x="{x:.1f}" y="{h - pad + 14}" text-anchor="middle">{html.escape(lab)}</text>')
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(series.title)}">'
            f'<polyline class="line" points="{" ".join(pts)}"/>{"".join(labels)}</svg>')


def chart_svg(series: ChartSeries) -> str:
    return _line_svg(series) if series.kind == "line" else _bar_svg(series)


def variance_table(rows: List[VarianceRow]) -> str:
    if not rows:
        return '<p class="empty">No variance data.</p>'
    body = "".join(
        f"<tr><td>{html.escape(r.group)}</td><td class='num'>{r.actual:,.2f}</td>"
        f"<td class='num'>{r.budget:,.2f}</td><td class='num {'neg' if r.variance < 0 else 'pos'}'>{r.variance:,.2f}</td>"
        f"<td class='num'>{'n/a' if r.variance_pct is None else f'{r.variance_pct * 100:,.1f}%'}</td></tr>"
        for r in rows
    )
    return ("<table><thead><tr><th>Group</th><th>Actual</th><th>Budget</th><th>Variance</th><th>Variance %</th>"
            f"</tr></thead><tbody>{body}</tbody></table>")


def render_dashboard(model: DashboardModel, title: str, layout: str, theme: str,
                     docs: DocBundle, variance_rows: Optional[List[VarianceRow]] = None,
                     filter_notes: Optional[List[str]] = None) -> str:
    if layout not in LAYOUTS:
        raise ValueError(f"Unknown layout '{layout}'. Choose one of {LAYOUTS}.")
    css = load_theme_css(theme)
    kpis = "".join(
        f'<div class="card"><div class="label">{html.escape(k.name)}</div>'
        f'<div class="value">{html.escape(k.formatted)}</div>'
        f'<div class="desc">{html.escape(k.description)}</div></div>'
        for k in model.kpis
    ) or '<p class="empty">No KPIs configured.</p>'
    charts = "".join(f'<section class="panel"><h2>{html.escape(c.title)}</h2>{chart_svg(c)}</section>'
                     for c in model.charts)
    variance = (f'<section class="panel wide"><h2>Variance by group</h2>{variance_table(variance_rows)}</section>'
                if variance_rows is not None else "")
    filters = ""
    if filter_notes:
        filters = '<p class="filters">Filters: ' + " | ".join(html.escape(f) for f in filter_notes) + "</p>"
    unmatched = []
    if model.unmatched_kpis:
        unmatched.append("KPIs not matched: " + ", ".join(html.escape(x) for x in model.unmatched_kpis))
    if model.unmatched_charts:
        unmatched.append("Charts not matched: " + ", ".join(html.escape(x) for x in model.unmatched_charts))
    notes = f'<p class="note">{" | ".join(unmatched)}</p>' if unmatched else ""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>{css}</style></head>
<body class="layout-{html.escape(layout)}">
<header><h1>{html.escape(title)}</h1>{filters}</header>
<main>
  <div class="kpi-grid">{kpis}</div>
  <div class="chart-grid">{charts}{variance}</div>
  {notes}
</main>
{to_html_section(docs)}
</body></html>"""


def write_dashboard_html(html_text: str, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_text, encoding="utf-8")
    return path