from __future__ import annotations

import html
from pathlib import Path
from typing import List

from app.dashboard_engine.dax_generator import DaxMeasure
from app.dashboard_engine.model_builder import ChartSeries, DashboardModel

THEMES = {
    "executive_dark": {"bg": "#0f172a", "panel": "#1e293b", "text": "#e2e8f0", "accent": "#38bdf8", "muted": "#94a3b8"},
    "clean_light": {"bg": "#f8fafc", "panel": "#ffffff", "text": "#0f172a", "accent": "#2563eb", "muted": "#64748b"},
    "high_contrast": {"bg": "#000000", "panel": "#111111", "text": "#ffffff", "accent": "#facc15", "muted": "#d4d4d4"},
}


def _bar_svg(series: ChartSeries, accent: str, text: str) -> str:
    width, height, pad = 520, 260, 40
    if not series.values:
        return "<p>No data.</p>"
    max_v = max(series.values) or 1.0
    n = len(series.values)
    slot = (width - 2 * pad) / n
    bars = []
    for i, (label, v) in enumerate(zip(series.labels, series.values)):
        bh = (max(v, 0) / max_v) * (height - 2 * pad)
        x = pad + i * slot + slot * 0.15
        y = height - pad - bh
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{slot * 0.7:.1f}" height="{bh:.1f}" fill="{accent}"/>'
            f'<text x="{x + slot * 0.35:.1f}" y="{height - pad + 14}" font-size="10" text-anchor="middle" fill="{text}">{html.escape(label)}</text>'
        )
    return f'<svg viewBox="0 0 {width} {height}" width="100%">{"".join(bars)}</svg>'


def _line_svg(series: ChartSeries, accent: str, text: str) -> str:
    width, height, pad = 520, 260, 40
    if not series.values:
        return "<p>No data.</p>"
    max_v = max(series.values) or 1.0
    n = len(series.values)
    step = (width - 2 * pad) / max(n - 1, 1)
    pts = []
    for i, v in enumerate(series.values):
        x = pad + i * step
        y = height - pad - (max(v, 0) / max_v) * (height - 2 * pad)
        pts.append(f"{x:.1f},{y:.1f}")
    labels = "".join(
        f'<text x="{pad + i * step:.1f}" y="{height - pad + 14}" font-size="10" text-anchor="middle" fill="{text}">{html.escape(l)}</text>'
        for i, l in enumerate(series.labels)
    )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%">'
        f'<polyline points="{" ".join(pts)}" fill="none" stroke="{accent}" stroke-width="2"/>{labels}</svg>'
    )


def _chart_svg(series: ChartSeries, t: dict) -> str:
    return _line_svg(series, t["accent"], t["text"]) if series.kind == "line" else _bar_svg(series, t["accent"], t["text"])


def render_html(model: DashboardModel, title: str, theme: str, measures: List[DaxMeasure]) -> str:
    t = THEMES.get(theme, THEMES["executive_dark"])
    kpi_cards = "".join(
        f'<div class="card"><div class="label">{html.escape(k.name)}</div>'
        f'<div class="value">{html.escape(k.formatted)}</div>'
        f'<div class="desc">{html.escape(k.description)}</div></div>'
        for k in model.kpis
    )
    chart_panels = "".join(
        f'<section class="panel"><h2>{html.escape(c.title)}</h2>{_chart_svg(c, t)}</section>'
        for c in model.charts
    )
    notes = []
    if model.unmatched_kpis:
        notes.append("KPIs not matched: " + ", ".join(html.escape(x) for x in model.unmatched_kpis))
    if model.unmatched_charts:
        notes.append("Charts not matched: " + ", ".join(html.escape(x) for x in model.unmatched_charts))
    notes_html = f'<p class="note">{" | ".join(notes)}</p>' if notes else ""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
body{{margin:0;padding:24px;font-family:Segoe UI,Calibri,Arial,sans-serif;background:{t['bg']};color:{t['text']}}}
h1{{margin:0 0 16px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:24px}}
.card,.panel{{background:{t['panel']};border-radius:10px;padding:16px}}
.label{{color:{t['muted']};font-size:13px}}
.value{{font-size:28px;font-weight:600;color:{t['accent']};margin:6px 0}}
.desc{{color:{t['muted']};font-size:12px}}
.charts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:16px}}
.note{{color:{t['muted']};font-size:12px;margin-top:20px}}
</style></head>
<body>
<h1>{html.escape(title)}</h1>
<div class="grid">{kpi_cards or '<p class="note">No KPIs configured.</p>'}</div>
<div class="charts">{chart_panels}</div>
{notes_html}
<p class="note">Measures and logic: see the accompanying DAX document.</p>
</body></html>"""


def write_dashboard(model: DashboardModel, title: str, theme: str, measures: List[DaxMeasure],
                    html_path: Path) -> Path:
    html_path = Path(html_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(render_html(model, title, theme, measures), encoding="utf-8")
    return html_path


def write_dax_doc(markdown: str, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
    return path