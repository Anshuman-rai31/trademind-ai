"""Tests for DataValidator."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.validator import DataValidator, Severity


@pytest.fixture
def clean_bars() -> pd.DataFrame:
    return generate_synthetic_candles("X", n_bars=300, seed=2)


class TestDataValidator:
    def test_clean_data_passes(self, clean_bars) -> None:
        report = DataValidator().validate(clean_bars, "X")
        assert report.is_clean
        assert report.n_bars == 300

    def test_empty_df_is_error(self) -> None:
        report = DataValidator().validate(pd.DataFrame(), "X")
        assert not report.is_clean
        codes = [i.code for i in report.errors]
        assert "EMPTY" in codes

    def test_unsorted_df_is_error(self, clean_bars) -> None:
        report = DataValidator().validate(clean_bars.iloc[::-1], "X")
        assert not report.is_clean
        assert any(i.code == "NOT_SORTED" for i in report.issues)

    def test_gap_detected(self) -> None:
        bars = generate_synthetic_candles("X", n_bars=100, seed=3)
        # Remove rows 40-45 to create a 6-day gap.
        gapped = pd.concat([bars.iloc[:40], bars.iloc[46:]])
        report = DataValidator(max_gap_days=4).validate(gapped, "X")
        gap_issues = [i for i in report.issues if i.code == "GAP"]
        assert len(gap_issues) >= 1

    def test_no_gap_below_threshold(self) -> None:
        bars = generate_synthetic_candles("X", n_bars=100, seed=3,
                                          start_date="2022-01-03", freq="B")  # business days
        report = DataValidator(max_gap_days=4).validate(bars, "X")
        gap_issues = [i for i in report.issues if i.code == "GAP"]
        assert len(gap_issues) == 0

    def test_high_lt_low_is_error(self, clean_bars) -> None:
        bad = clean_bars.copy()
        bad.iloc[10, bad.columns.get_loc("high")] = bad.iloc[10]["low"] - 1.0
        report = DataValidator().validate(bad, "X")
        assert any(i.code == "HIGH_LT_LOW" for i in report.issues)
        assert not report.is_clean

    def test_nonpositive_price_is_error(self, clean_bars) -> None:
        bad = clean_bars.copy()
        bad.iloc[5, bad.columns.get_loc("close")] = -1.0
        report = DataValidator().validate(bad, "X")
        assert any(i.code == "NON_POSITIVE_PRICE" for i in report.issues)

    def test_split_detection(self, clean_bars) -> None:
        bad = clean_bars.copy()
        # Inject a massive overnight jump (simulate a 10× split).
        bad.iloc[50, bad.columns.get_loc("close")] = bad.iloc[49]["close"] * 10
        report = DataValidator(split_z_threshold=3.0).validate(bad, "X")
        assert any(i.code == "POSSIBLE_SPLIT" for i in report.issues)

    def test_zero_volume_warning(self, clean_bars) -> None:
        bad = clean_bars.copy()
        bad.iloc[3, bad.columns.get_loc("volume")] = 0.0
        report = DataValidator(min_volume=0.0).validate(bad, "X")
        assert any(i.code == "ZERO_VOLUME" for i in report.issues)

    def test_duplicate_timestamps(self, clean_bars) -> None:
        dup = pd.concat([clean_bars, clean_bars.iloc[10:11]])
        report = DataValidator().validate(dup, "X")
        assert any(i.code in ("DUPLICATE_TIMESTAMP", "NOT_SORTED") for i in report.issues)

    def test_summary_string(self, clean_bars) -> None:
        report = DataValidator().validate(clean_bars, "X")
        s = report.summary()
        assert "X" in s
        assert "300" in s

    def test_severity_properties(self, clean_bars) -> None:
        report = DataValidator().validate(clean_bars, "X")
        assert isinstance(report.errors, list)
        assert isinstance(report.warnings, list)
