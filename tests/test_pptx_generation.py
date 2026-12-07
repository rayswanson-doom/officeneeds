from __future__ import annotations

import json
from pathlib import Path

import pytest
from pptx import Presentation

from app.pptx_engine import run_section3
from app.pptx_engine.outline import outline_from_dict
from app.pptx_engine.themes import BUILTIN, load_theme

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "templates" / "presentations" / "outline_sample.json"


def _slide_text(slide) -> str:
    parts = []
    for shape in slide.shapes:
        if shape.has_text_frame:
            parts.append(shape.text_frame.text)
    return " ".join(parts)


def test_full_sample_deck_has_every_slide_type(tmp_path):
    raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
    rep = run_section3(raw, tmp_path / "deck.pptx", tmp_path / "assets")
    assert rep.deck_path.exists()
    assert rep.slide_count == len(raw["slides"])
    prs = Presentation(rep.deck_path)
    assert len(prs.slides) == rep.slide_count
    assert set(rep.slide_types) == {"title", "agenda", "kpi", "data", "comparison",
                                    "process", "timeline", "takeaways", "closing"}


@pytest.mark.parametrize("theme", sorted(BUILTIN))
def test_every_theme_builds_a_deck(tmp_path, theme):
    raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
    raw["theme"] = theme
    rep = run_section3(raw, tmp_path / f"{theme}.pptx", tmp_path / f"a_{theme}")
    assert rep.theme == theme
    assert Presentation(rep.deck_path).slides


def test_data_slide_uses_native_chart(tmp_path):
    raw = {"title": "T", "slides": [
        {"type": "title"},
        {"type": "data", "chart": "bar", "title": "Bars", "labels": ["a", "b"], "values": [1, 2]},
    ]}
    rep = run_section3(raw, tmp_path / "d.pptx", tmp_path / "a")
    slide = Presentation(rep.deck_path).slides[1]
    assert any(shape.has_chart for shape in slide.shapes)


def test_visual_slides_embed_pictures(tmp_path):
    raw = {"title": "T", "slides": [
        {"type": "title"},
        {"type": "process", "title": "P", "steps": [{"label": "a", "detail": "b"}]},
    ]}
    rep = run_section3(raw, tmp_path / "v.pptx", tmp_path / "a")
    slide = Presentation(rep.deck_path).slides[1]
    assert any(shape.shape_type == 13 for shape in slide.shapes)  # 13 = PICTURE


def test_speaker_notes_written(tmp_path):
    raw = {"title": "T", "slides": [{"type": "title", "notes": "Say hello"}]}
    rep = run_section3(raw, tmp_path / "n.pptx", tmp_path / "a")
    slide = Presentation(rep.deck_path).slides[0]
    assert slide.notes_slide.notes_text_frame.text == "Say hello"


def test_title_and_author_in_properties(tmp_path):
    raw = {"title": "Quarterly", "author": "Ops", "slides": [{"type": "title"}]}
    rep = run_section3(raw, tmp_path / "p.pptx", tmp_path / "a")
    prs = Presentation(rep.deck_path)
    assert prs.core_properties.title == "Quarterly"
    assert prs.core_properties.author == "Ops"


def test_invalid_outline_fails_before_writing(tmp_path):
    out = tmp_path / "bad.pptx"
    with pytest.raises(ValueError):
        run_section3({"title": "T", "slides": [{"type": "agenda"}]}, out, tmp_path / "a")
    assert not out.exists()


def test_custom_theme_from_json_overrides_builtin(tmp_path, monkeypatch):
    import app.pptx_engine.themes as themes
    custom = tmp_path / "presentations"
    custom.mkdir()
    (custom / "modern_executive.json").write_text(json.dumps({
        "name": "modern_executive", "background": "000000", "surface": "111111", "text": "FFFFFF",
        "muted": "AAAAAA", "accent": "FF0000", "accent_2": "00FF00", "positive": "00FF00",
        "negative": "FF0000", "title_font": "Calibri", "body_font": "Calibri", "dark": True,
        "chart_palette": ["FF0000"]}), encoding="utf-8")
    monkeypatch.setattr(themes, "resource_path", lambda *parts: custom.joinpath(*parts[2:]) if parts[:2] == ("templates", "presentations") else Path(*parts))
    assert load_theme("modern_executive").background == "000000"


def test_unknown_theme_rejected():
    with pytest.raises(ValueError, match="Unknown presentation theme"):
        load_theme("neon_circus")