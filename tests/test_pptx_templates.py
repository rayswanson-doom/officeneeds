from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation

from tools.build_presentation_templates import build_starter
from app.pptx_engine.themes import BUILTIN

ROOT = Path(__file__).resolve().parent.parent


def test_theme_json_files_match_builtins():
    for name, theme in BUILTIN.items():
        data = json.loads((ROOT / "templates" / "presentations" / f"{name}.json").read_text(encoding="utf-8"))
        assert data["background"] == theme.background
        assert data["accent"] == theme.accent


def test_starter_templates_build(tmp_path):
    for name in BUILTIN:
        p = tmp_path / f"{name}_starter.pptx"
        build_starter(name, p)
        assert len(Presentation(p).slides) == 1