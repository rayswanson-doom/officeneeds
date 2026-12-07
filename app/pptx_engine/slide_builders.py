from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List

from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

from app.pptx_engine import visuals
from app.pptx_engine.outline import SlideSpec
from app.pptx_engine.themes import Theme, rgb

W, H = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.6)
BuilderFn = Callable[..., None]


def _background(slide, theme: Theme) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(theme.background)


def _text(slide, left, top, width, height, text: str, theme: Theme, size: int = 18,
          bold: bool = False, color: str | None = None, font: str | None = None,
          align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = font or theme.body_font
    run.font.color.rgb = rgb(color or theme.text)
    return box


def _bullets(slide, left, top, width, height, items: List[str], theme: Theme, size: int = 20):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        run = p.add_run()
        run.text = f"\u2022  {item}"
        run.font.size = Pt(size)
        run.font.name = theme.body_font
        run.font.color.rgb = rgb(theme.text)
    return box


def _title(slide, theme: Theme, text: str) -> None:
    _text(slide, MARGIN, Inches(0.4), W - 2 * MARGIN, Inches(0.9), text, theme,
          size=32, bold=True, color=theme.text, font=theme.title_font)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, MARGIN, Inches(1.3), Inches(1.2), Inches(0.06))
    bar.fill.solid()
    bar.fill.fore_color.rgb = rgb(theme.accent)
    bar.line.fill.background()


def _notes(slide, text: str) -> None:
    if text:
        slide.notes_slide.notes_text_frame.text = text


def _picture(slide, path: Path, left, top, width=None, height=None):
    kwargs = {}
    if width is not None:
        kwargs["width"] = width
    if height is not None:
        kwargs["height"] = height
    return slide.shapes.add_picture(str(path), left, top, **kwargs)


def build_title(prs, spec: SlideSpec, theme: Theme, deck_title: str, deck_subtitle: str, author: str, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.35), H)
    band.fill.solid()
    band.fill.fore_color.rgb = rgb(theme.accent)
    band.line.fill.background()
    _text(slide, Inches(1.0), Inches(2.4), Inches(11), Inches(1.6), deck_title, theme,
          size=48, bold=True, font=theme.title_font)
    _text(slide, Inches(1.0), Inches(4.0), Inches(11), Inches(0.9), deck_subtitle, theme,
          size=22, color=theme.muted)
    if author:
        _text(slide, Inches(1.0), Inches(6.4), Inches(11), Inches(0.5), author, theme,
              size=14, color=theme.muted)
    _notes(slide, spec.notes)


def build_agenda(prs, spec: SlideSpec, theme: Theme, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _title(slide, theme, spec.title or "Agenda")
    _bullets(slide, MARGIN, Inches(1.8), W - 2 * MARGIN, Inches(5), spec.bullets, theme, size=22)
    _notes(slide, spec.notes)


def build_takeaways(prs, spec: SlideSpec, theme: Theme, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _title(slide, theme, spec.title or "Key takeaways")
    cols = min(len(spec.bullets), 3) or 1
    gap = Inches(0.3)
    card_w = (W - 2 * MARGIN - gap * (cols - 1)) / cols
    for i, item in enumerate(spec.bullets):
        left = MARGIN + i * (card_w + gap) if i < cols else MARGIN + (i % cols) * (card_w + gap)
        top = Inches(1.9) + (i // cols) * Inches(2.3)
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, int(left), int(top), int(card_w), Inches(2.0))
        card.fill.solid()
        card.fill.fore_color.rgb = rgb(theme.surface)
        card.line.fill.background()
        _text(slide, int(left) + Inches(0.25), int(top) + Inches(0.25), int(card_w) - Inches(0.5),
              Inches(1.5), item, theme, size=18, color=theme.text)
    _notes(slide, spec.notes)


def build_data(prs, spec: SlideSpec, theme: Theme, **_) -> None:
    """Native, editable chart with a short bullet column on the left."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _title(slide, theme, spec.title)
    if spec.bullets:
        _bullets(slide, MARGIN, Inches(1.8), Inches(4.4), Inches(5), spec.bullets, theme, size=18)
    chart_left = Inches(5.4) if spec.bullets else MARGIN
    chart_w = W - chart_left - MARGIN
    data = CategoryChartData()
    data.categories = spec.labels
    data.add_series(spec.series_name or spec.title, spec.values)
    kinds = {"bar": XL_CHART_TYPE.COLUMN_CLUSTERED, "line": XL_CHART_TYPE.LINE_MARKERS, "pie": XL_CHART_TYPE.PIE}
    chart = slide.shapes.add_chart(kinds[spec.chart], chart_left, Inches(1.8), chart_w, Inches(5.2), data).chart
    chart.has_legend = spec.chart == "pie"
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
    if spec.chart != "pie":
        plot = chart.plots[0]
        plot.has_data_labels = True
        plot.data_labels.font.size = Pt(12)
        plot.data_labels.font.color.rgb = rgb(theme.text)
        series = plot.series[0]
        if spec.chart == "bar":
            series.format.fill.solid()
            series.format.fill.fore_color.rgb = rgb(theme.accent)
        chart.category_axis.tick_labels.font.color.rgb = rgb(theme.muted)
        chart.value_axis.tick_labels.font.color.rgb = rgb(theme.muted)
        chart.value_axis.major_gridlines.format.line.color.rgb = rgb(theme.muted)
    _notes(slide, spec.notes)


def build_kpi(prs, spec: SlideSpec, theme: Theme, assets: Path, index: int, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _title(slide, theme, spec.title or "Headline numbers")
    png = visuals.render_kpi_cards(spec.kpis, theme, assets / f"kpi_{index}.png")
    width = W - 2 * MARGIN
    _picture(slide, png, MARGIN, Inches(2.2), width=width)
    if spec.bullets:
        _bullets(slide, MARGIN, Inches(5.4), W - 2 * MARGIN, Inches(1.6), spec.bullets, theme, size=18)
    _notes(slide, spec.notes)


def build_comparison(prs, spec: SlideSpec, theme: Theme, assets: Path, index: int, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _title(slide, theme, spec.title or "Comparison")
    png = visuals.render_comparison(spec.left, spec.right, theme, assets / f"compare_{index}.png")
    _picture(slide, png, MARGIN, Inches(1.8), height=Inches(5.3))
    _notes(slide, spec.notes)


def build_timeline(prs, spec: SlideSpec, theme: Theme, assets: Path, index: int, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _title(slide, theme, spec.title or "Timeline")
    orientation = "horizontal" if len(spec.steps) <= 5 else "vertical"
    png = visuals.render_timeline(spec.steps, theme, assets / f"timeline_{index}.png", orientation)
    if orientation == "horizontal":
        _picture(slide, png, MARGIN, Inches(2.2), width=W - 2 * MARGIN)
    else:
        _picture(slide, png, MARGIN, Inches(1.8), height=Inches(5.4))
    _notes(slide, spec.notes)


def build_process(prs, spec: SlideSpec, theme: Theme, assets: Path, index: int, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _title(slide, theme, spec.title or "Process")
    png = visuals.render_process_flow(spec.steps, theme, assets / f"process_{index}.png")
    _picture(slide, png, MARGIN, Inches(2.4), width=W - 2 * MARGIN)
    _notes(slide, spec.notes)


def build_closing(prs, spec: SlideSpec, theme: Theme, **_) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, theme)
    _text(slide, Inches(1.0), Inches(2.6), Inches(11), Inches(1.4), spec.title or "Thank you", theme,
          size=44, bold=True, font=theme.title_font)
    if spec.subtitle:
        _text(slide, Inches(1.0), Inches(4.1), Inches(11), Inches(0.8), spec.subtitle, theme,
              size=20, color=theme.muted)
    if spec.bullets:
        _bullets(slide, Inches(1.0), Inches(5.0), Inches(11), Inches(2), spec.bullets, theme, size=18)
    _notes(slide, spec.notes)


BUILDERS: Dict[str, BuilderFn] = {
    "title": build_title,
    "agenda": build_agenda,
    "takeaways": build_takeaways,
    "data": build_data,
    "kpi": build_kpi,
    "comparison": build_comparison,
    "timeline": build_timeline,
    "process": build_process,
    "closing": build_closing,
}