from __future__ import annotations

import json
from typing import Any, Dict

from app.paths import resource_path

TEMPLATE_NAMES = ("executive_table", "financial_model", "operations_tracker")


def load_template(name: str) -> Dict[str, Any]:
    if name not in TEMPLATE_NAMES:
        raise ValueError(f"Unknown template '{name}'. Choose one of {list(TEMPLATE_NAMES)}.")
    path = resource_path("templates", "excel", f"{name}_template.json")
    return json.loads(path.read_text(encoding="utf-8"))