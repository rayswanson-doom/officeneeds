from __future__ import annotations

import sys
from pathlib import Path


def app_dir() -> Path:
    """Folder holding the project (dev) or the .exe (frozen). Used for output paths."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(*parts: str) -> Path:
    """Locate bundled resources in dev mode and inside a PyInstaller build."""
    base = Path(getattr(sys, "_MEIPASS", app_dir()))
    return base.joinpath(*parts)