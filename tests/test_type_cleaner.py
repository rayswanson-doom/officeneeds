from __future__ import annotations

import pandas as pd

from app.excel_engine.type_cleaner import clean_types, coercion_report


def test_numeric_strips_currency_and_separators():
    df = pd.DataFrame({"Amount": ["$1,200.50", " 300 ", "", None, "bad"]})
    out = clean_types(df, {"Amount": "decimal"})
    assert out["Amount"].iloc[0] == 1200.5
    assert out["Amount"].iloc[1] == 300.0
    assert pd.isna(out["Amount"].iloc[2]) and pd.isna(out["Amount"].iloc[3])


def test_coercion_report_counts_lost_values():
    before = pd.DataFrame({"Amount": ["12", "oops", ""]})
    after = clean_types(before, {"Amount": "decimal"})
    assert coercion_report(before, after, {"Amount": "decimal"}) == {"Amount": 1}


def test_date_normalizes_and_invalid_becomes_blank():
    df = pd.DataFrame({"D": ["2026-01-05", "not a date"]})
    out = clean_types(df, {"D": "date"})
    assert out["D"].iloc[0] == pd.Timestamp("2026-01-05")
    assert pd.isna(out["D"].iloc[1])


def test_boolean_mapping():
    df = pd.DataFrame({"B": ["Yes", "no", "maybe"]})
    out = clean_types(df, {"B": "boolean"})
    assert out["B"].iloc[0] is True or out["B"].iloc[0] == True
    assert out["B"].iloc[1] == False
    assert pd.isna(out["B"].iloc[2])


def test_unknown_type_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        clean_types(pd.DataFrame({"A": [1]}), {"A": "currency"})