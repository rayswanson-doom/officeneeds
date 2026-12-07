from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.main import main
from tools.make_sample_data import SAMPLE, generate


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    shutil.copy(SAMPLE / "sales.csv", tmp_path / "sales.csv")
    shutil.copy(SAMPLE / "budget.csv", tmp_path / "budget.csv")
    generate(tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "template" in capsys.readouterr().out


def test_template_workflow_a(workspace):
    out = workspace / "wa.xlsx"
    code = main(["template", "executive_table", "--source-type", "excel",
                 "--path", str(workspace / "sales.xlsx"), "--out", str(out)])
    assert code == 0
    wb = load_workbook(out)
    assert "Executive_Table" in wb.sheetnames
    assert "Audit" in wb.sheetnames


def test_bad_source_returns_error_code(workspace, capsys):
    code = main(["template", "executive_table", "--source-type", "excel",
                 "--path", str(workspace / "missing.xlsx"), "--out", str(workspace / "x.xlsx")])
    assert code == 1
    assert "Error" in capsys.readouterr().err


def test_workflow_b_dashboard(workspace):
    spec = {
        "source": {"source_type": "excel", "path": str(workspace / "sales.xlsx"),
                   "query_or_sheet_or_delimiter": "Sales"},
        "target_table": {"sheet_name": "Processed_Data",
                         "columns": ["Date", "Region", "Units", "Revenue", "Cost"],
                         "renames": {"Revenue": "Gross_Revenue"},
                         "types": {"Units": "integer", "Revenue": "decimal", "Cost": "decimal"},
                         "deduplicate_by": ["Date", "Region", "Revenue"]},
        "formulas": [],
        "dashboard": {"enabled": True, "title": "T", "theme": "executive_dark",
                      "kpis": ["Total Revenue", "Gross Margin", "Row Count"],
                      "charts": ["Monthly Trend", "Region Breakdown"],
                      "require_full_dax_and_logic_doc": True},
    }
    spec_path = workspace / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    code = main(["dashboard", "--spec", str(spec_path), "--out-dir", str(workspace / "d"),
                 "--date-column", "Date", "--variance-group", "Region",
                 "--variance-actual", "Gross_Revenue", "--variance-budget", "Cost"])
    assert code == 0
    html = (workspace / "d" / "dashboard.html").read_text(encoding="utf-8")
    assert 'id="documentation"' in html
    assert (workspace / "d" / "dashboard_documentation.md").exists()


def test_workflow_c_deck(workspace):
    from app.pptx_engine import run_section3  # noqa: F401  (import check)
    sample = Path(__file__).resolve().parent.parent / "templates" / "presentations" / "outline_sample.json"
    code = main(["deck", "--outline", str(sample), "--out", str(workspace / "deck.pptx"),
                 "--assets", str(workspace / "assets")])
    assert code == 0
    assert (workspace / "deck.pptx").exists()