from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from app.excel_engine.formula_builder import FormulaError, resolve_formula
from app.excel_engine.schema_shaper import build_schema_rows, shape_table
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


@dataclass
class Section1Report:
    output_path: Path
    rows: int
    columns: List[str]
    row_formula_targets: List[str] = field(default_factory=list)
    aggregate_targets: List[str] = field(default_factory=list)


def pipeline_spec_from_dict(raw: Dict[str, Any]) -> PipelineSpec:
    errors = validate_spec(raw)
    if errors:
        raise ValueError("Invalid pipeline spec:\n- " + "\n- ".join(errors))

    s = raw["source"]
    t = raw["target_table"]
    return PipelineSpec(
        source=SourceConfig(
            source_type=s["source_type"].strip().lower(),
            path=s["path"],
            query_or_sheet_or_delimiter=s.get("query_or_sheet_or_delimiter", ""),
        ),
        target_table=TargetTableConfig(
            sheet_name=t["sheet_name"],
            columns=list(t.get("columns", [])),
            renames=dict(t.get("renames", {})),
            deduplicate_by=list(t.get("deduplicate_by", [])),
            fill_missing_strategy=t.get("fill_missing_strategy", "zero_or_empty"),
        ),
        formulas=[FormulaRule(**f) for f in raw.get("formulas", [])],
        dashboard=DashboardConfig(**raw["dashboard"]) if raw.get("dashboard") else DashboardConfig(),
        presentation=PresentationConfig(**raw["presentation"]) if raw.get("presentation") else PresentationConfig(),
    )


def run_section1(spec: PipelineSpec, output_path: Path) -> Section1Report:
    raw = load_source(spec.source)
    shaped = shape_table(raw, spec.target_table)
    columns = list(shaped.columns)
    sheet = spec.target_table.sheet_name

    resolved = []
    seen = set()
    for rule in spec.formulas:
        rf = resolve_formula(rule, columns, len(shaped), sheet)
        if rf.target in seen:
            raise FormulaError(f"Duplicate formula target '{rf.target}'.")
        seen.add(rf.target)
        resolved.append(rf)

    schema_rows = build_schema_rows(shaped, spec.target_table.renames)
    out = export_workbook(shaped, resolved, Path(output_path), sheet, schema_rows)

    return Section1Report(
        output_path=out,
        rows=len(shaped),
        columns=columns,
        row_formula_targets=[f.target for f in resolved if f.mode == "row"],
        aggregate_targets=[f.target for f in resolved if f.mode == "aggregate"],
    )