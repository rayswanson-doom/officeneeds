from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, Tuple

from app.paths import resource_path

HexColor = str


@dataclass(frozen=True)
class Theme:
    name: str
    background: HexColor
    surface: HexColor
    text: HexColor
    muted: HexColor
    accent: HexColor
    accent_2: HexColor
    positive: HexColor
    negative: HexColor
    title_font: str = "Calibri"
    body_font: str = "Calibri"
    dark: bool = True
    chart_palette: Tuple[HexColor, ...] = field(default_factory=tuple)


BUILTIN: Dict[str, Theme] = {
    "modern_executive": Theme(
        name="modern_executive", background="0F172A", surface="1E293B", text="E2E8F0",
        muted="94A3B8", accent="38BDF8", accent_2="A78BFA", positive="34D399", negative="F87171",
        dark=True, chart_palette=("38BDF8", "A78BFA", "34D399", "FBBF24", "F87171"),
    ),
    "editorial_light": Theme(
        name="editorial_light", background="FAFAF7", surface="FFFFFF", text="1C1917",
        muted="78716C", accent="1D4ED8", accent_2="B45309", positive="15803D", negative="B91C1C",
        title_font="Georgia", body_font="Calibri", dark=False,
        chart_palette=("1D4ED8", "B45309", "15803D", "7C3AED", "B91C1C"),
    ),
    "data_storyteller": Theme(
        name="data_storyteller", background="111827", surface="1F2937", text="F9FAFB",
        muted="9CA3AF", accent="F97316", accent_2="22D3EE", positive="A3E635", negative="FB7185",
        dark=True, chart_palette=("F97316", "22D3EE", "A3E635", "E879F9", "FB7185"),
    ),
}


def load_theme(name: str) -> Theme:
    """Built-in themes first; a JSON file in templates/presentations/ can override or add one."""
    key = (name or "modern_executive").strip().lower()
    path = resource_path("templates", "presentations", f"{key}.json")
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        data["chart_palette"] = tuple(data.get("chart_palette", ()))
        return Theme(**data)
    if key in BUILTIN:
        return BUILTIN[key]
    raise ValueError(f"Unknown presentation theme '{name}'. Known: {sorted(BUILTIN)}.")


def rgb(hex_color: HexColor):
    from pptx.dml.color import RGBColor
    return RGBColor.from_string(hex_color)