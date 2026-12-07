from __future__ import annotations

import sys
from pathlib import Path


def app_dir() -> Path:
    """Folder holding the project (dev) or the .exe (frozen). Used for output paths."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(*parts: str) -> Path:
    """Bundled resources: the PyInstaller temp folder when frozen, the project folder in dev."""
    base = Path(getattr(sys, "_MEIPASS", app_dir()))
    return base.joinpath(*parts)


def resolve_input(p: str | Path) -> Path:
    """Locate a user-supplied input file.

    Absolute paths are used as given. Relative paths are tried next to the app first,
    then inside the bundle, so `sample_data/sales.xlsx` works in dev and in the .exe.
    """
    path = Path(p)
    if path.is_absolute():
        return path
    for candidate in (app_dir() / path, resource_path(*path.parts)):
        if candidate.exists():
            return candidate
    return app_dir() / path