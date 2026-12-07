from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

VALID_SOURCE_TYPES = {"sql", "excel", "txt"}
VALID_COLUMN_TYPES = {"text", "integer", "decimal", "date", "boolean"}


@dataclass
class SourceConfig:
    source_type: str
    path: str
    query_or_sheet_or_delimiter: str = ""


@dataclass
class TargetTableConfig:
    sheet_name: str = "Processed_Data"
    columns: List[str] = field(default_factory=list)
    renames: Dict[str, str] = field(default_factory=dict)
    deduplicate_by: List[str] = field(default_factory=list)
    fill_missing_strategy: str = "zero_or_empty"
    types: Dict[str, str] = field(default_factory=dict)
    validations: Dict[str, List[str]] = field(default_factory=dict)
    protect_sheet: bool = False


@dataclass
class FormulaRule:
    target_column: str
    formula_type: str            # custom | if | vlookup | sum | average | count | count_all | pre-built key
    expression: str = ""
    bindings: Dict[str, str] = field(default_factory=dict)   # pre-built params -> post-rename column names


@dataclass
class DashboardConfig:
    enabled: bool = True
    title: str = "Executive Analytics Dashboard"
    theme: str = "executive_dark"
    kpis: List[str] = field(default_factory=list)
    charts: List[str] = field(default_factory=list)
    require_full_dax_and_logic_doc: bool = True


@dataclass
class PresentationConfig:
    enabled: bool = True
    title: str = "Executive Presentation"
    template_name: str = "modern_executive"
    slide_topics: List[str] = field(default_factory=list)
    include_custom_visuals: bool = True


@dataclass
class PipelineSpec:
    source: SourceConfig
    target_table: TargetTableConfig
    formulas: List[FormulaRule] = field(default_factory=list)
    dashboard: DashboardConfig = field(default_factory=DashboardConfig)
    presentation: PresentationConfig = field(default_factory=PresentationConfig)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def validate_spec(raw: Dict[str, Any]) -> List[str]:
    errors: List[str] = []

    source = raw.get("source") or {}
    stype = (source.get("source_type") or "").strip().lower()
    if stype not in VALID_SOURCE_TYPES:
        errors.append(f"Invalid source_type '{stype}'. Expected one of {sorted(VALID_SOURCE_TYPES)}.")
    if not (source.get("path") or "").strip():
        errors.append("source.path is required.")

    target = raw.get("target_table") or {}
    if not (target.get("sheet_name") or "").strip():
        errors.append("target_table.sheet_name is required.")
    for col, kind in (target.get("types") or {}).items():
        if str(kind).strip().lower() not in VALID_COLUMN_TYPES:
            errors.append(f"target_table.types['{col}'] = '{kind}' is not one of {sorted(VALID_COLUMN_TYPES)}.")

    for i, rule in enumerate(raw.get("formulas") or [], start=1):
        if not str(rule.get("target_column", "")).strip():
            errors.append(f"formulas[{i}]: target_column is required.")
        if not str(rule.get("formula_type", "")).strip():
            errors.append(f"formulas[{i}]: formula_type is required.")

    dashboard = raw.get("dashboard") or {}
    if dashboard.get("enabled", True) and not dashboard.get("require_full_dax_and_logic_doc", True):
        errors.append("dashboard.require_full_dax_and_logic_doc must remain True for dashboard reports.")

    return errors