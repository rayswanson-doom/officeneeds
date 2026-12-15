from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, List, Optional

from app.spec_schema import (
    DashboardConfig,
    FormulaRule,
    PipelineSpec,
    PresentationConfig,
    SourceConfig,
    TargetTableConfig,
    validate_spec,
)


def _prompt_csv_list(ask: Callable[[str], str], prompt_text: str) -> List[str]:
    raw = ask(prompt_text).strip()
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def run_wizard(
    ask: Callable[[str], str] = input,
    say: Callable[[str], None] = print,
    output_json_path: Optional[Path] = None,
) -> PipelineSpec:
    say("=== OfficeNeeds Offline Pipeline Wizard ===")

    # 1. Data source
    while True:
        stype = ask("Data source type (sql / excel / txt): ").strip().lower()
        if stype in {"sql", "excel", "txt"}:
            break
        say("Please enter 'sql', 'excel', or 'txt'.")

    source_path = ask("Path to data file (.sqlite/.db, .xlsx/.csv, or .txt): ").strip()
    if stype == "sql":
        extra = ask("SQL SELECT query (leave blank for full table dump): ").strip()
    elif stype == "excel":
        extra = ask("Worksheet name (leave blank for first/active sheet): ").strip()
    else:
        extra = ask("TXT delimiter (e.g., ',', '\\t', '|', or 'auto'): ").strip() or "auto"

    # 2. Target Excel table look & feel + formulas
    sheet_name = ask("Target Excel sheet name [Processed_Data]: ").strip() or "Processed_Data"
    columns = _prompt_csv_list(ask, "Desired columns in order (comma-separated, blank for all): ")
    renames_list = _prompt_csv_list(ask, "Column renames as old=new (comma-separated, optional): ")
    renames = {}
    for pair in renames_list:
        if "=" in pair:
            old_col, new_col = pair.split("=", 1)
            renames[old_col.strip()] = new_col.strip()

    dedup_by = _prompt_csv_list(ask, "Deduplicate rows by columns (comma-separated, optional): ")
    fill_strategy = ask("Missing value strategy [zero_or_empty / drop_rows / ffill]: ").strip() or "zero_or_empty"

    formulas: List[FormulaRule] = []
    while True:
        add_f = ask("Add an Excel formula column/row? (y/n): ").strip().lower()
        if add_f != "y":
            break
        col_name = ask("  Target column or label name: ").strip()
        f_type = ask("  Formula type (sum / average / count / if / vlookup / custom): ").strip().lower() or "custom"
        expr = ask("  Excel formula expression (e.g. =SUM(D2:D50) or =IF(E2>0,'Profit','Loss')): ").strip()
        if col_name and expr:
            formulas.append(FormulaRule(target_column=col_name, formula_type=f_type, expression=expr))

    # 3. Dashboard + mandatory DAX & logic documentation
    dash_enabled = ask("Generate extensive reporting dashboard with full DAX & logic docs? (Y/n): ").strip().lower() != "n"
    dash_title = ask("Dashboard title [Executive Analytics Dashboard]: ").strip() or "Executive Analytics Dashboard"
    dash_theme = ask("Dashboard theme [executive_dark / clean_light / high_contrast]: ").strip() or "executive_dark"
    kpis = _prompt_csv_list(ask, "Key KPIs (comma-separated, e.g. Total Revenue, Net Margin, YoY Growth): ")
    charts = _prompt_csv_list(ask, "Charts/visuals (comma-separated, e.g. Monthly Trend, Category Bar, Breakdown): ")

    # 4. Presentation & PPTX requirements
    pptx_enabled = ask("Generate innovative visual presentation (.pptx)? (Y/n): ").strip().lower() != "n"
    pptx_title = ask("Presentation title [Executive Summary Deck]: ").strip() or "Executive Summary Deck"
    pptx_template = ask("PPTX design template [modern_executive / editorial_light / data_storyteller]: ").strip() or "modern_executive"
    slide_topics = _prompt_csv_list(ask, "Slide sections/topics (comma-separated): ")
    custom_visuals = ask("Include custom rendered diagrams/charts/visual callouts? (Y/n): ").strip().lower() != "n"

    spec = PipelineSpec(
        source=SourceConfig(source_type=stype, path=source_path, query_or_sheet_or_delimiter=extra),
        target_table=TargetTableConfig(
            sheet_name=sheet_name,
            columns=columns,
            renames=renames,
            deduplicate_by=dedup_by,
            fill_missing_strategy=fill_strategy,
        ),
        formulas=formulas,
        dashboard=DashboardConfig(
            enabled=dash_enabled,
            title=dash_title,
            theme=dash_theme,
            kpis=kpis,
            charts=charts,
            require_full_dax_and_logic_doc=True,
        ),
        presentation=PresentationConfig(
            enabled=pptx_enabled,
            title=pptx_title,
            template_name=pptx_template,
            slide_topics=slide_topics,
            include_custom_visuals=custom_visuals,
        ),
    )

    errors = validate_spec(spec.to_dict())
    if errors:
        raise ValueError("Invalid pipeline spec:\n- " + "\n- ".join(errors))

    if output_json_path is not None:
        output_json_path.parent.mkdir(parents=True, exist_ok=True)
        output_json_path.write_text(json.dumps(spec.to_dict(), indent=2), encoding="utf-8")

    return spec