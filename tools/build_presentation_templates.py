from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt

from app.pptx_engine.themes import BUILTIN, rgb

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "templates" / "presentations"


def build_starter(theme_name: str, path: Path) -> None:
    theme = BUILTIN[theme_name]
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    layout = prs.slide_layouts[5]  # title only
    slide = prs.slides.add_slide(layout)
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(theme.background)
    slide.shapes.title.text = f"{theme.name.replace('_', ' ').title()} starter"
    for para in slide.shapes.title.text_frame.paragraphs:
        for run in para.runs:
            run.font.color.rgb = rgb(theme.text)
            run.font.name = theme.title_font
            run.font.size = Pt(40)
    prs.save(path)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name in BUILTIN:
        p = OUT / f"{name}_starter.pptx"
        build_starter(name, p)
        print(f"Wrote {p}")