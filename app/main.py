from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.dashboard_engine import run_section2
from app.dashboard_engine.filters import FilterSpec
from app.demo import DEMO_DASHBOARD_OPTIONS, DEMO_DASHBOARD_SPEC
from app.excel_engine.formula_builder import FormulaError
from app.excel_engine.schema_shaper import ShapeError
from app.paths import app_dir, resolve_input, resource_path
from app.pipeline import pipeline_spec_from_dict, prepare_table, run_section1
from app.pptx_engine import run_section3
from app.spec_schema import PipelineSpec
from app.templates_loader import TEMPLATE_NAMES, load_template
from app.wizard import run_wizard

USER_ERRORS = (ValueError, FileNotFoundError, KeyError, FormulaError, ShapeError)

REQUIRED_RESOURCES = (
    ("templates", "excel", "executive_table_template.json"),
    ("templates", "excel", "default_style.json"),
    ("templates", "dashboards", "executive_dark.css"),
    ("templates", "presentations", "outline_sample.json"),
    ("sample_data", "sales.csv"),
    ("sample_data", "sales.xlsx"),
    ("sample_data", "budget.xlsx"),
)


# ---------- helpers ----------

def _out(p: str) -> Path:
    """Outputs are written next to the app (or the .exe), unless an absolute path is given."""
    path = Path(p)
    return path if path.is_absolute() else app_dir() / path


def _read_spec(p: str) -> Dict[str, Any]:
    return json.loads(resolve_input(p).read_text(encoding="utf-8"))


def _load_spec(spec_dict: Dict[str, Any]) -> PipelineSpec:
    spec = pipeline_spec_from_dict(spec_dict)
    spec.source.path = str(resolve_input(spec.source.path))
    return spec


def _template_spec(name: str, source_type: str, path: str, extra: str) -> Dict[str, Any]:
    tpl = load_template(name)
    return {
        "source": {"source_type": source_type, "path": path, "query_or_sheet_or_delimiter": extra},
        "target_table": copy.deepcopy(tpl["target_table"]),
        "formulas": copy.deepcopy(tpl["formulas"]),
        "dashboard": {"enabled": True, "require_full_dax_and_logic_doc": True},
    }


def _parse_categories(items: Optional[List[str]]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for item in items or []:
        col, _, values = item.partition("=")
        out[col.strip()] = [v.strip() for v in values.split(",") if v.strip()]
    return out


def _print_workbook(rep) -> None:
    print(f"Workbook: {rep.output_path} ({rep.rows} rows, {len(rep.columns)} columns)")
    if rep.row_formula_targets:
        print("Row formulas:", ", ".join(rep.row_formula_targets))
    if rep.aggregate_targets:
        print("Summary metrics:", ", ".join(rep.aggregate_targets))


def _pause_if_interactive() -> None:
    """Only pause when a person can actually press Enter.

    Scripts, CI, and the verification step run the .exe with no terminal input,
    so they must never wait for a keypress.
    """
    if not getattr(sys, "frozen", False):
        return
    stdin = sys.stdin
    if stdin is None or not stdin.isatty():
        return
    try:
        input("\nPress Enter to close...")
    except EOFError:
        pass


# ---------- commands ----------

def cmd_wizard(args) -> int:
    spec = run_wizard(output_json_path=_out(args.spec_out))
    print(f"Spec saved: {_out(args.spec_out)}")
    spec.source.path = str(resolve_input(spec.source.path))
    _print_workbook(run_section1(spec, _out(args.out)))
    return 0


def cmd_run_excel(args) -> int:
    if args.demo:
        spec_dict = _template_spec("executive_table", "excel", "sample_data/sales.xlsx", "Sales")
        out = args.out or "output/demo_excel.xlsx"
    elif args.spec:
        spec_dict = _read_spec(args.spec)
        out = args.out or "output/Processed_Data.xlsx"
    else:
        raise ValueError("Provide --spec <file> or --demo.")
    _print_workbook(run_section1(_load_spec(spec_dict), _out(out)))
    return 0


def cmd_template(args) -> int:
    spec_dict = _template_spec(args.name, args.source_type, args.path, args.extra)
    out = args.out or f"output/{args.name}.xlsx"
    _print_workbook(run_section1(_load_spec(spec_dict), _out(out)))
    return 0


def cmd_run_dashboard(args) -> int:
    if args.demo:
        spec_dict = copy.deepcopy(DEMO_DASHBOARD_SPEC)
        opts: Dict[str, Any] = dict(DEMO_DASHBOARD_OPTIONS)
    elif args.spec:
        spec_dict = _read_spec(args.spec)
        opts = {}
    else:
        raise ValueError("Provide --spec <file> or --demo.")

    overrides = {
        "date_column": args.date_column, "date_start": args.date_start, "date_end": args.date_end,
        "variance_group": args.variance_group, "variance_actual": args.variance_actual,
        "variance_budget": args.variance_budget,
    }
    opts.update({k: v for k, v in overrides.items() if v})

    spec = _load_spec(spec_dict)
    shaped = prepare_table(spec)   # same shaping path as the workbook
    filters = FilterSpec(
        date_column=opts.get("date_column"),
        date_start=opts.get("date_start"),
        date_end=opts.get("date_end"),
        categories=_parse_categories(args.category),
    )
    rep = run_section2(
        shaped, spec.dashboard, spec.target_table.sheet_name, _out(args.out_dir),
        file_stem=args.stem, filters=filters, layout=args.layout,
        variance_group=opts.get("variance_group"),
        variance_actual=opts.get("variance_actual"),
        variance_budget=opts.get("variance_budget"),
        date_column=opts.get("date_column"),
    )
    print(f"Dashboard: {rep.html_path}")
    print(f"Documentation: {rep.markdown_path}")
    print(f"Documentation: {rep.json_path}")
    print(f"KPIs: {rep.kpi_count}  Charts: {rep.chart_count}  DAX measures: {rep.dax_count}")
    for u in rep.unmatched:
        print(f"Not matched: {u}")
    return 0


def cmd_run_pptx(args) -> int:
    outline_path = resolve_input(args.outline or "templates/presentations/outline_sample.json")
    raw = json.loads(outline_path.read_text(encoding="utf-8"))
    out = args.out or "output/demo_deck.pptx"
    assets = _out(args.assets) if args.assets else None
    rep = run_section3(raw, _out(out), assets)
    print(f"Deck: {rep.deck_path} ({rep.slide_count} slides, theme {rep.theme})")
    return 0


def cmd_generate_samples(args) -> int:
    from tools.make_sample_data import generate
    for path in generate(app_dir() / "sample_data"):
        print(f"Generated {path}")
    return 0


def cmd_selfcheck(args) -> int:
    """Run inside the bundle: confirms every required resource is packed and readable."""
    missing = []
    for parts in REQUIRED_RESOURCES:
        ok = resource_path(*parts).exists()
        print(f"{'OK     ' if ok else 'MISSING'} {'/'.join(parts)}")
        if not ok:
            missing.append("/".join(parts))
    if missing:
        raise FileNotFoundError(f"Missing bundled resources: {missing}")
    print("Bundle self-check passed.")
    return 0


# ---------- parser ----------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="OfficeNeeds", description="Offline Excel, dashboard and deck generator.")
    sub = parser.add_subparsers(dest="cmd")

    w = sub.add_parser("wizard", help="Answer questions, save a spec, build the workbook")
    w.add_argument("--spec-out", default="output/pipeline_spec.json")
    w.add_argument("--out", default="output/Processed_Data.xlsx")
    w.set_defaults(func=cmd_wizard)

    for name in ("run", "run-excel"):
        r = sub.add_parser(name, help="Workflow A: build the .xlsx from a spec file or --demo")
        r.add_argument("--spec")
        r.add_argument("--demo", action="store_true")
        r.add_argument("--out")
        r.set_defaults(func=cmd_run_excel)

    t = sub.add_parser("template", help="Build the .xlsx from a bundled template")
    t.add_argument("name", choices=TEMPLATE_NAMES)
    t.add_argument("--source-type", required=True, choices=["sql", "excel", "txt"])
    t.add_argument("--path", required=True)
    t.add_argument("--extra", default="")
    t.add_argument("--out")
    t.set_defaults(func=cmd_template)

    for name in ("dashboard", "run-dashboard"):
        d = sub.add_parser(name, help="Workflow B: dashboard HTML + DAX/logic/relationship docs")
        d.add_argument("--spec")
        d.add_argument("--demo", action="store_true")
        d.add_argument("--out-dir", default="output")
        d.add_argument("--stem", default="dashboard")
        d.add_argument("--layout", default="executive_command_grid")
        d.add_argument("--date-column")
        d.add_argument("--date-start")
        d.add_argument("--date-end")
        d.add_argument("--category", action="append", help="COLUMN=val1,val2 (repeatable)")
        d.add_argument("--variance-group")
        d.add_argument("--variance-actual")
        d.add_argument("--variance-budget")
        d.set_defaults(func=cmd_run_dashboard)

    for name in ("deck", "run-pptx"):
        p = sub.add_parser(name, help="Workflow C: .pptx deck from an outline JSON")
        p.add_argument("--outline")
        p.add_argument("--demo", action="store_true", help="Use the bundled sample outline (default)")
        p.add_argument("--out")
        p.add_argument("--assets")
        p.set_defaults(func=cmd_run_pptx)

    g = sub.add_parser("generate-samples", help="Regenerate sample_data/ from sales.csv and budget.csv (dev)")
    g.set_defaults(func=cmd_generate_samples)

    s = sub.add_parser("selfcheck", help="Verify bundled resources are present")
    s.set_defaults(func=cmd_selfcheck)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    parser = build_parser()
    if not argv:
        parser.print_help()
        _pause_if_interactive()
        return 0
    args = parser.parse_args(argv)
    try:
        code = args.func(args)
    except USER_ERRORS as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        code = 1
    _pause_if_interactive()
    return code


if __name__ == "__main__":
    raise SystemExit(main())