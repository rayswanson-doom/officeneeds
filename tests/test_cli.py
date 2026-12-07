from __future__ import annotations

import pandas as pd
from openpyxl import load_workbook

from app.main import main
from tools.make_sample_data import SAMPLE, generate


def _ensure_samples() -> None:
    if not (SAMPLE / "budget.xlsx").exists() or not (SAMPLE / "sales.xlsx").exists():
        generate(SAMPLE)


def test_help_exits_zero(capsys):
    import pytest
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "run-dashboard" in capsys.readouterr().out


def test_no_arguments_prints_help_and_returns_zero(capsys):
    assert main([]) == 0
    assert "usage" in capsys.readouterr().out.lower()


def test_template_workflow_a(tmp_path):
    _ensure_samples()
    out = tmp_path / "wa.xlsx"
    code = main(["template", "executive_table", "--source-type", "excel",
                 "--path", str(SAMPLE / "sales.xlsx"), "--out", str(out)])
    assert code == 0
    wb = load_workbook(out)
    assert "Executive_Table" in wb.sheetnames
    assert "Audit" in wb.sheetnames


def test_bad_source_returns_error_code(tmp_path, capsys):
    code = main(["template", "executive_table", "--source-type", "excel",
                 "--path", str(tmp_path / "missing.xlsx"), "--out", str(tmp_path / "x.xlsx")])
    assert code == 1
    assert "Error" in capsys.readouterr().err


def test_demo_excel_workflow(tmp_path):
    _ensure_samples()
    out = tmp_path / "demo.xlsx"
    assert main(["run-excel", "--demo", "--out", str(out)]) == 0
    assert "Executive_Table" in load_workbook(out).sheetnames


def test_demo_dashboard_workflow_b_variance_matches_source(tmp_path):
    _ensure_samples()
    assert main(["run-dashboard", "--demo", "--out-dir", str(tmp_path)]) == 0

    budget = pd.read_csv(SAMPLE / "budget.csv")
    total_budget = float(budget["Budget"].sum())
    total_actual = float(budget["Actual"].sum())
    expected_variance = total_actual - total_budget

    html = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert f"{total_budget:,.2f}" in html, "Total Budget missing from dashboard"
    assert f"{total_actual:,.2f}" in html, "Total Actual missing from dashboard"
    assert f"{expected_variance:,.2f}" in html, "Variance missing or wrong"
    assert "Variance by group" in html
    assert 'id="documentation"' in html
    assert (tmp_path / "dashboard_documentation.md").exists()
    assert (tmp_path / "dashboard_documentation.json").exists()


def test_demo_deck_workflow_c(tmp_path):
    assert main(["run-pptx", "--demo", "--out", str(tmp_path / "deck.pptx"),
                 "--assets", str(tmp_path / "assets")]) == 0
    assert (tmp_path / "deck.pptx").exists()


def test_selfcheck_passes_in_dev():
    _ensure_samples()
    assert main(["selfcheck"]) == 0