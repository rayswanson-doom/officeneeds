from __future__ import annotations

from pathlib import Path
from typing import List

from pptx import Presentation
from pptx.util import Inches

from app.pptx_engine.outline import DeckOutline
from app.pptx_engine.slide_builders import BUILDERS
from app.pptx_engine.themes import load_theme


def build_deck(outline: DeckOutline, out_path: Path, assets_dir: Path | None = None) -> Path:
    """Render an outline to a .pptx file. Charts are native; visuals are PNGs in `assets_dir`."""
    theme = load_theme(outline.theme)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    assets = Path(assets_dir) if assets_dir else out_path.parent / f"{out_path.stem}_assets"
    assets.mkdir(parents=True, exist_ok=True)

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    for i, spec in enumerate(outline.slides, start=1):
        builder = BUILDERS[spec.type]
        kwargs = dict(
            prs=prs, spec=spec, theme=theme, assets=assets, index=i,
            deck_title=outline.title, deck_subtitle=outline.subtitle, author=outline.author,
        )
        builder(**kwargs)

    prs.core_properties.title = outline.title
    prs.core_properties.author = outline.author
    prs.save(out_path)
    return out_path


def slide_types(outline: DeckOutline) -> List[str]:
    return [s.type for s in outline.slides]