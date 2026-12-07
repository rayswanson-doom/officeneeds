from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.excel_engine.formula_builder import FormulaError
from app.excel_engine.schema_shaper import ShapeError
from app.paths import app_dir
from app.pipeline import pipeline_spec_from_dict, run_section1
from app.spec_schema import PipelineSpec
from app.wizard import run_wizard


def _resolve(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else app_dir() / path


def _anchor_source(spec: PipelineSpec) -> None:
    """Resolve a relative source path against the app folder (works in dev and in the .exe)."""
    src = Path(spec.source.path)
    if not src.is_absolute():
        spec.source.path = str(app_dir() / src)


def _report(report) -> None:
    print(f"\nWrote: {report.output_path}")
    print(f"Rows: {report.rows}  Columns: {len(report.columns)}")
    if report.row_formula_targets:
        print(f"Row formulas: {', '.join(report.row_formula_targets)}")
    if report.aggregate_targets:
        print(f"Summary metrics: {', '.join(report.aggregate_targets)}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="OfficeNeeds")
    sub = parser.add_subparsers(dest="cmd")

    w = sub.add_parser("wizard", help="Answer questions and write a pipeline spec")
    w.add_argument("--spec-out", default="output/pipeline_spec.json")

    r = sub.add_parser("run", help="Run Section 1 from an existing spec JSON")
    r.add_argument("--spec", required=True)
    r.add_argument("--out", default="output/Processed_Data.xlsx")

    args = parser.parse_args(argv)
    frozen = getattr(sys, "frozen", False)

    try:
        if args.cmd == "run":
            spec = pipeline_spec_from_dict(json.loads(_resolve(args.spec).read_text(encoding="utf-8")))
            _anchor_source(spec)
            _report(run_section1(spec, _resolve(args.out)))
        else:
            spec_path = _resolve(getattr(args, "spec_out", "output/pipeline_spec.json"))
            spec = run_wizard(output_json_path=spec_path)
            print(f"\nSpec saved: {spec_path}")
            _anchor_source(spec)
            out = app_dir() / "output" / "Processed_Data.xlsx"
            _report(run_section1(spec, out))
    except (ValueError, FileNotFoundError, FormulaError, ShapeError) as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        code = 1
    else:
        code = 0

    if frozen:
        input("\nPress Enter to close...")
    return code


if __name__ == "__main__":
    raise SystemExit(main())