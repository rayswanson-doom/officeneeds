from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

from app.pptx_engine.deck_builder import build_deck
from app.pptx_engine.outline import DeckOutline, outline_from_dict


@dataclass
class Section3Report:
    deck_path: Path
    slide_count: int
    slide_types: list
    theme: str


def run_section3(outline: Dict[str, Any] | DeckOutline, out_path: Path, assets_dir: Path | None = None) -> Section3Report:
    deck = outline if isinstance(outline, DeckOutline) else outline_from_dict(outline)
    path = build_deck(deck, Path(out_path), assets_dir)
    return Section3Report(path, len(deck.slides), [s.type for s in deck.slides], deck.theme)