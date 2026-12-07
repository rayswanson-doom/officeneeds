from __future__ import annotations

import pytest

from app.pptx_engine.outline import outline_from_dict, validate_outline


def _base(slides):
    return {"title": "T", "theme": "modern_executive", "slides": slides}


def test_valid_outline_parses():
    raw = _base([{"type": "title"}, {"type": "takeaways", "bullets": ["a"]}])
    deck = outline_from_dict(raw)
    assert [s.type for s in deck.slides] == ["title", "takeaways"]


def test_first_slide_must_be_title():
    assert any("first slide" in e for e in validate_outline(_base([{"type": "agenda"}])))


def test_unknown_slide_type_reported():
    errs = validate_outline(_base([{"type": "title"}, {"type": "pie-chart"}]))
    assert any("unknown type" in e for e in errs)


def test_data_slide_needs_matching_lengths():
    errs = validate_outline(_base([{"type": "title"},
                                   {"type": "data", "chart": "bar", "labels": ["a", "b"], "values": [1]}]))
    assert any("same length" in e for e in errs)


def test_data_values_must_be_numeric():
    errs = validate_outline(_base([{"type": "title"},
                                   {"type": "data", "chart": "bar", "labels": ["a"], "values": ["x"]}]))
    assert any("numbers" in e for e in errs)


@pytest.mark.parametrize("slide, needle", [
    ({"type": "kpi", "kpis": []}, "kpi"),
    ({"type": "timeline", "steps": []}, "steps"),
    ({"type": "process", "steps": []}, "steps"),
    ({"type": "comparison", "left": {"heading": "a"}}, "comparison"),
    ({"type": "takeaways", "bullets": []}, "bullets"),
])
def test_slide_requirements(slide, needle):
    errs = validate_outline(_base([{"type": "title"}, slide]))
    assert any(needle in e for e in errs)


def test_invalid_outline_raises_with_all_errors():
    with pytest.raises(ValueError, match="Invalid deck outline"):
        outline_from_dict({"title": "", "slides": []})


def test_unknown_keys_are_ignored():
    raw = _base([{"type": "title", "mystery": 1}])
    assert outline_from_dict(raw).slides[0].type == "title"