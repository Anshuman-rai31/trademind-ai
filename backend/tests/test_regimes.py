"""Tests for the market-regime detector."""

from __future__ import annotations

import pandas as pd
import pytest

from trademind.data.ingestor import generate_synthetic_candles
from trademind.regimes.detector import RegimeDetector, RegimeLabel


@pytest.fixture
def closes() -> pd.Series:
    df = generate_synthetic_candles("T", n_bars=300, seed=42)
    return df["close"]


class TestRegimeDetector:
    def test_detects_a_regime(self, closes: pd.Series) -> None:
        result = RegimeDetector().detect(closes)
        assert result.label != RegimeLabel.UNKNOWN

    def test_confidence_in_range(self, closes: pd.Series) -> None:
        result = RegimeDetector().detect(closes)
        assert 0.0 <= result.confidence <= 1.0

    def test_unknown_for_short_series(self) -> None:
        short = pd.Series([100.0, 101.0, 99.0])
        result = RegimeDetector().detect(short)
        assert result.label == RegimeLabel.UNKNOWN
        assert result.sma_200 is None

    def test_realised_vol_positive(self, closes: pd.Series) -> None:
        result = RegimeDetector().detect(closes)
        assert result.realised_vol is not None
        assert result.realised_vol > 0

    def test_trend_matches_sma(self, closes: pd.Series) -> None:
        result = RegimeDetector().detect(closes)
        latest = float(closes.iloc[-1])
        if result.sma_200 is not None:
            expected = "bullish" if latest > result.sma_200 else "bearish"
            assert result.trend == expected

    def test_label_consistent_with_trend(self, closes: pd.Series) -> None:
        result = RegimeDetector().detect(closes)
        if result.trend == "bullish":
            assert result.label in (RegimeLabel.BULL_LOW_VOL, RegimeLabel.BULL_HIGH_VOL)
        elif result.trend == "bearish":
            assert result.label in (RegimeLabel.BEAR_LOW_VOL, RegimeLabel.BEAR_HIGH_VOL)
