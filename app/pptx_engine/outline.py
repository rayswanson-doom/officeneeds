from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SLIDE_TYPES = {"title", "agenda", "takeaways", "data", "kpi", "comparison", "timeline", "process", "closing"}
CHART_KINDS = {"bar", "line", "pie"}


@dataclass
class SlideSpec:
    type: str
    title: str = ""
    subtitle: str = ""
    bullets: List[str] = field(default_factory=list)
    notes: str = ""
    # data slides
    chart: Optional[str] = None            # bar | line | pie
    labels: List[str] = field(default_factory=list)
    values: List[float] = field(default_factory=list)
    series_name: str = ""
    # kpi slides
    kpis: List[Dict[str, Any]] = field(default_factory=list)   # {"label", "value", "delta"}
    # comparison slides
    left: Dict[str, Any] = field(default_factory=dict)         # {"heading", "bullets"}
    right: Dict[str, Any] = field(default_factory=dict)
    # timeline / process slides
    steps: List[Dict[str, str]] = field(default_factory=list)  # {"label", "detail"}


@dataclass
class DeckOutline:
    title: str
    subtitle: str
    author: str
    theme: str
    slides: List[SlideSpec]


def outline_from_dict(raw: Dict[str, Any]) -> DeckOutline:
    errors = validate_outline(raw)
    if errors:
        raise ValueError("Invalid deck outline:\n- " + "\n- ".join(errors))
    slides = [SlideSpec(**_known(s, SlideSpec)) for s in raw["slides"]]
    return DeckOutline(
        title=raw["title"], subtitle=raw.get("subtitle", ""), author=raw.get("author", ""),
        theme=raw.get("theme", "modern_executive"), slides=slides,
    )


def _known(d: Dict[str, Any], cls) -> Dict[str, Any]:
    allowed = set(cls.__dataclass_fields__)
    return {k: v for k, v in d.items() if k in allowed}


def validate_outline(raw: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if not str(raw.get("title", "")).strip():
        errors.append("Deck title is required.")
    slides = raw.get("slides")
    if not isinstance(slides, list) or not slides:
        errors.append("At least one slide is required.")
        return errors
    if slides[0].get("type") != "title":
        errors.append("The first slide must be type 'title'.")
    for i, s in enumerate(slides, start=1):
        t = s.get("type")
        if t not in SLIDE_TYPES:
            errors.append(f"Slide {i}: unknown type '{t}'.")
            continue
        if t == "data":
            if s.get("chart") not in CHART_KINDS:
                errors.append(f"Slide {i}: data slides need chart in {sorted(CHART_KINDS)}.")
            labels, values = s.get("labels", []), s.get("values", [])
            if not labels or len(labels) != len(values):
                errors.append(f"Slide {i}: labels and values must be non-empty and the same length.")
            if any(not isinstance(v, (int, float)) for v in values):
                errors.append(f"Slide {i}: all values must be numbers.")
        if t == "kpi" and not s.get("kpis"):
            errors.append(f"Slide {i}: kpi slides need at least one entry in kpis.")
        if t in {"timeline", "process"} and not s.get("steps"):
            errors.append(f"Slide {i}: {t} slides need steps.")
        if t == "comparison" and not (s.get("left") and s.get("right")):
            errors.append(f"Slide {i}: comparison slides need left and right.")
        if t == "takeaways" and not s.get("bullets"):
            errors.append(f"Slide {i}: takeaways slides need bullets.")
    return errors