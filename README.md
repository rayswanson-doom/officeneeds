# OfficeNeeds

Offline Windows tool that turns SQL, Excel/CSV, or TXT data into a formatted Excel workbook, an interactive dashboard with full DAX and logic documentation, and a styled PowerPoint deck. It runs without internet access and needs no separate runtime when packaged as `OfficeNeeds.exe`.

## Workflows

| Workflow | Command | Output |
|---|---|---|
| A. Data -> formula workbook | `OfficeNeeds template <name> --source-type ... --path ...` or `OfficeNeeds wizard` | `.xlsx` with data sheet, Summary, Audit |
| B. Requirements -> dashboard | `OfficeNeeds dashboard --spec ...` | `.html`, DAX/logic `.md`, `.json` |
| C. Requirements -> deck | `OfficeNeeds deck --outline ...` | `.pptx` with native charts and generated visuals |

## Architecture

See `docs/ARCHITECTURE.md` for the module layout and `docs/pipeline_dataflow.mmd` for the data flow.

- `app/ingestion/` loads SQLite (read-only, single SELECT), Excel/CSV, and TXT (delimited, fixed-width, regex).
- `app/excel_engine/` shapes tables, applies formulas, and writes the workbook.
- `app/dashboard_engine/` filters, computes KPIs, and renders HTML with documentation.
- `app/pptx_engine/` builds slides from an outline with themes and speaker notes.
- `app/wizard.py` and `app/spec_schema.py` define and validate the spec.

## Sourced repositories

Code and patterns adapted from public projects are credited here. Adaptations are referenced in the module docstrings.

- `inject3r/pyinstaller-gui`: PyInstaller build argument handling, `--add-data` bundling, build log capture.
- `rahulgurujala/excel-helper`: workbook helper patterns (formula setting, ranges, styling, autofit).
- `god233012yamil/Excel-Automation-Using-Python`: worksheet management, formula handling, formatting, validation and protection.
- `fayazam33/Business_Analytics_Project`: date and type normalization, filtering, variance breakdown concepts.
- `plotly/dash`: layout and cross-filter structure concepts.
- `tomleelong/pptx`: programmatic deck creation, outline structure, multi-layout builders.

Status: the maintainers of these repositories have not reviewed this code. Where a file was supplied for adaptation, its attribution is in the module docstring. Where it was not, the code follows the library's documented API and no code was copied.

## Bundled templates

- `templates/excel/`: executive_table, financial_model, operations_tracker (JSON layouts; `tools/build_templates.py` writes `.xlsx` starters).
- `templates/dashboards/`: executive_dark, clean_light, high_contrast themes (CSS, no external fonts).
- `templates/presentations/`: modern_executive, editorial_light, data_storyteller (themes), outline_sample.json.
- `sample_data/`: sales.csv (source), plus generated sales.xlsx, sales.sqlite, sales.txt, sales_fixed.txt, budget.xlsx.

## DAX and logic transparency

Every dashboard export includes three sections, enforced in code:

1. All DAX Formulas: every measure with an explanation, including time intelligence and `DIVIDE` for ratios.
2. All Connections / Relationships: cardinality, cross-filter direction, and active status.
3. All Applied Business & Analytical Logics: cleaning, null handling, division policy, date alignment, filters, and grain.

If any section is empty, the export fails rather than shipping incomplete documentation. The DAX is structurally checked (balanced brackets and parentheses) but has not been executed in Power BI. Test measures in Power BI Desktop before relying on them.

## Build the offline .exe

Requires Windows and Python 3.11 or later.

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python tools\make_sample_data.py
python tools\build_templates.py
python tools\build_presentation_templates.py
python -m pytest -q
pyinstaller --noconfirm --clean OfficeNeeds.spec
python tools\verify_build.py
```

Output: `dist\OfficeNeeds.exe`. Build logs go to `build_logs\`.

## Usage

```bat
OfficeNeeds.exe --help
OfficeNeeds.exe template executive_table --source-type excel --path sample_data\sales.xlsx --out output\sales_table.xlsx
OfficeNeeds.exe template financial_model --source-type excel --path sample_data\budget.xlsx --out output\budget_model.xlsx
OfficeNeeds.exe run --spec templates\specs\sample_sales_spec.json --out output\run.xlsx
OfficeNeeds.exe dashboard --spec templates\specs\sample_sales_spec.json --date-column Date --variance-group Region --variance-actual Actual --variance-budget Budget
OfficeNeeds.exe deck --outline templates\presentations\outline_sample.json --out output\deck.pptx
```

Outputs go to `output\` next to the executable.

## Development

```bash
python -m pytest -q
python -m app.main --help
```

## Security notes

- The SQL loader opens SQLite read-only and accepts one SELECT or WITH statement.
- Spec files are data. No field is evaluated as Python or as a formula outside the formula builder.
- Sheet protection is an editing guard, not access control.
- The application makes no network calls. Verify with the offline steps above.

## License

To be decided by the repository owner before publishing.