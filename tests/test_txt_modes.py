from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from app.ingestion.txt_loader import load_txt


def test_auto_detects_pipe(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("A|B\n1|2\n3|4\n", encoding="utf-8")
    assert load_txt(p).shape == (2, 2)


def test_explicit_tab(tmp_path):
    p = tmp_path / "t.txt"
    p.write_text("A\tB\n1\t2\n", encoding="utf-8")
    assert load_txt(p, "delimited", "\\t").iloc[0]["B"] == 2


def test_fixed_width_spans(tmp_path):
    p = tmp_path / "f.txt"
    p.write_text("Name      Qty\nWidget    10\nGadget    7\n", encoding="utf-8")
    df = load_txt(p, "fixed", "0-10,10-")
    assert list(df.columns) == ["Name", "Qty"]
    assert df["Qty"].tolist() == ["10", "7"]


def test_regex_named_groups(tmp_path):
    p = tmp_path / "r.txt"
    p.write_text("header line\n2026-01-05 North 120\n2026-01-12 South 80\nbad line\n", encoding="utf-8")
    df = load_txt(p, "regex", r"(?P<Date>\S+)\s+(?P<Region>\w+)\s+(?P<Units>\d+)")
    assert list(df.columns) == ["Date", "Region", "Units"]
    assert len(df) == 2


def test_regex_without_groups_rejected(tmp_path):
    p = tmp_path / "r.txt"
    p.write_text("h\nx\n", encoding="utf-8")
    with pytest.raises(ValueError, match="named groups"):
        load_txt(p, "regex", r"\S+")


def test_empty_file_rejected(tmp_path):
    p = tmp_path / "e.txt"
    p.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_txt(p)