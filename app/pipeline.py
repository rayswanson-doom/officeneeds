from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from app.excel_engine.formula_builder import FormulaError, ResolvedFormula, resolve_formula, resolve_prebuilt
from app.excel_engine.formula_library import AGGREGATE_RULES, ROW_RULES
from app.excel_engine.schema_shaper import build_schema_rows, shape_table
from app.excel_engine.type_cleaner import clean_types
from app.excel_engine.workbook_exporter import export_workbook
from app.ingestion import load_source
from app.spec_schema import (
    DashboardConfig,
    FormulaRule,
    PipelineSpec,
    PresentationConfig,
    SourceConfig,
    TargetTableConfig,
    validate_spec,
)

PREBUILT_KEYS = set(AGGREGATE_RULES) | set(ROW_RULES)


@dataclass
class Section1Report:
    output_path: Path
    rows: int
    columns: List[str]
    row_formula_targets: List[str] = field(default_factory=list)
    aggregate_targets: List[str] = field(default_factory=list)


def _fields(d: Dict[str, Any], cls, where: str) -> Dict[str, Any]:
    """Reject unknown keys so a misspelled setting fails instead of being ignored."""
    allowed = set(cls.__dataclass_fields__)
    unknown = sorted(set(d) - allowed)
    if unknown:
        raise ValueError(f"Unknown key(s) in {where}: {unknown}. Allowed: {sorted(allowed)}")
    return dict(d)


def pipeline_spec_from_dict(raw: Dict[str, Any]) -> PipelineSpec:
    errors = validate_spec(raw)
    if errors:
        raise ValueError("Invalid pipeline spec:\n- " + "\n- ".join(errors))

    s = _fields(raw["source"], SourceConfig, "source")
    t = _fields(raw["target_table"], TargetTableConfig, "target_table")
    return PipelineSpec(
        source=SourceConfig(
            source_type=s["source_type"].strip().lower(),
            path=s["path"],
            query_or_sheet_or_delimiter=s.get("query_or_sheet_or_delimiter", ""),
        ),
        target_table=TargetTableConfig(**t),
        formulas=[FormulaRule(**_fields(f, FormulaRule, f"formulas[{i}]"))
                  for i, f in enumerate(raw.get("formulas") or [], start=1)],
        dashboard=DashboardConfig(**_fields(raw.get("dashboard") or {}, DashboardConfig, "dashboard")),
        presentation=PresentationConfig(**_fields(raw.get("presentation") or {}, PresentationConfig, "presentation")),
    )


def prepare_table(spec: PipelineSpec, raw: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Single shaping path for the workbook AND the dashboard:
    load -> select/dedup/fill/rename -> declared types.

    Pass `raw` to skip loading (used by tests).
    """
    frame = raw if raw is not None else load_source(spec.source)
    shaped = shape_table(frame, spec.target_table)
    return clean_types(shaped, spec.target_table.types)


def resolve_rule(rule: FormulaRule, columns: List[str], n_rows: int, sheet: str) -> ResolvedFormula:
    key = (rule.formula_type or "").strip().lower()
    if key in PREBUILT_KEYS:
        return resolve_prebuilt(rule.target_column, key, rule.bindings or {}, columns, n_rows, sheet)
    return resolve_formula(rule, columns, n_rows, sheet)


def run_section1(spec: PipelineSpec, output_path: Path) -> Section1Report:
    shaped = prepare_table(spec)
    columns = list(shaped.columns)
    sheet = spec.target_table.sheet_name

    unknown = [c for c in spec.target_table.validations if c not in columns]
    if unknown:
        raise ValueError(
            f"Validation column(s) {unknown} are not in the shaped table. "
            f"Available columns: {columns}. Validation names use post-rename columns."
        )

    resolved: List[ResolvedFormula] = []
    seen = set()
    for rule in spec.formulas:
        rf = resolve_rule(rule, columns, len(shaped), sheet)
        if rf.target in seen:
            raise FormulaError(f"Duplicate formula target '{rf.target}'.")
        seen.add(rf.target)
        resolved.append(rf)

    schema_rows = build_schema_rows(shaped, spec.target_table.renames)
    out = export_workbook(
        shaped, resolved, Path(output_path), sheet, schema_rows,
        validations=spec.target_table.validations or None,
        protect=spec.target_table.protect_sheet,
    )
    return Section1Report(
        output_path=out,
        rows=len(shaped),
        columns=columns,
        row_formula_targets=[f.target for f in resolved if f.mode == "row"],
        aggregate_targets=[f.target for f in resolved if f.mode == "aggregate"],
    )