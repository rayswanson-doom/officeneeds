from __future__ import annotations

from pathlib import Path

from PIL import Image

from app.pptx_engine import visuals
from app.pptx_engine.themes import BUILTIN


def _is_png(path: Path) -> bool:
    with Image.open(path) as im:
        return im.format == "PNG" and im.width > 200 and im.height > 100


def test_kpi_cards_render(tmp_path):
    p = visuals.render_kpi_cards(
        [{"label": "Revenue", "value": "$4,080", "delta": "+6%"},
         {"label": "Cost", "value": "$2,680", "delta": "-2%"}],
        BUILTIN["modern_executive"], tmp_path / "kpi.png")
    assert _is_png(p)


def test_timeline_horizontal_and_vertical(tmp_path):
    steps = [{"label": f"S{i}", "detail": "d"} for i in range(3)]
    assert _is_png(visuals.render_timeline(steps, BUILTIN["editorial_light"], tmp_path / "h.png", "horizontal"))
    many = [{"label": f"S{i}", "detail": "d"} for i in range(7)]
    assert _is_png(visuals.render_timeline(many, BUILTIN["editorial_light"], tmp_path / "v.png", "vertical"))


def test_process_flow_render(tmp_path):
    p = visuals.render_process_flow([{"label": "A", "detail": "x"}, {"label": "B", "detail": "y"}],
                                    BUILTIN["data_storyteller"], tmp_path / "p.png")
    assert _is_png(p)


def test_comparison_and_stat_chart(tmp_path):
    t = BUILTIN["modern_executive"]
    assert _is_png(visuals.render_comparison({"heading": "L", "bullets": ["a"]},
                                             {"heading": "R", "bullets": ["b"]}, t, tmp_path / "c.png"))
    assert _is_png(visuals.render_stat_chart(["x", "y"], [1, 2], t, tmp_path / "s.png", "T"))


def test_creates_parent_directories(tmp_path):
    p = visuals.render_kpi_cards([{"label": "a", "value": "1"}], BUILTIN["modern_executive"],
                                 tmp_path / "deep" / "nested" / "k.png")
    assert p.exists()