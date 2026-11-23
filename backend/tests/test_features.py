"""Tests for the feature engineering module (causality + correctness)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles


@pytest.fixture
def bars() -> pd.DataFrame:
    return generate_synthetic_candles("TEST", n_bars=300, seed=1)


class TestCausality:
    """Verify no look-ahead leakage: a feature at time t only depends on data up to t."""

    def test_sma_is_causal(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        full = eng.transform(bars, include_target=False).features
        # Truncate data at index 250 and recompute.
        truncated = eng.transform(bars.iloc[:251], include_target=False).features
        ts = bars.index[250]
        # SMA values must match at the boundary since SMA(50) only uses past data.
        assert np.isclose(full.loc[ts, "sma_50"], truncated.loc[ts, "sma_50"])

    def test_rsi_is_causal(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        full = eng.transform(bars, include_target=False).features
        truncated = eng.transform(bars.iloc[:201], include_target=False).features
        ts = bars.index[200]
        assert np.isclose(full.loc[ts, "rsi"], truncated.loc[ts, "rsi"])

    def test_macd_is_causal(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        full = eng.transform(bars, include_target=False).features
        truncated = eng.transform(bars.iloc[:150], include_target=False).features
        ts = bars.index[149]
        assert np.isclose(full.loc[ts, "macd"], truncated.loc[ts, "macd"])

    def test_log_return_is_causal(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        full = eng.transform(bars, include_target=False).features
        truncated = eng.transform(bars.iloc[:100], include_target=False).features
        ts = bars.index[99]
        assert np.isclose(full.loc[ts, "log_return"], truncated.loc[ts, "log_return"])


class TestCorrectness:
    def test_no_nan_after_warmup(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        fm = eng.transform(bars, include_target=False)
        assert not fm.features.isna().any().any(), "Features contain NaN after warmup."

    def test_feature_names_match(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        fm = eng.transform(bars, include_target=False)
        assert fm.feature_names == eng.feature_names()

    def test_rsi_bounded(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        fm = eng.transform(bars, include_target=False)
        assert fm.features["rsi"].between(0, 100).all()

    def test_bollinger_ordering(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        fm = eng.transform(bars, include_target=False)
        assert (fm.features["bb_upper"] >= fm.features["bb_lower"]).all()

    def test_requires_datetime_index(self) -> None:
        eng = FeatureEngineer()
        df = pd.DataFrame(
            {"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 100.0},
            index=pd.RangeIndex(0, 100),
        )
        with pytest.raises(TypeError):
            eng.transform(df)

    def test_rejects_descending_index(self, bars: pd.DataFrame) -> None:
        eng = FeatureEngineer()
        with pytest.raises(ValueError):
            eng.transform(bars.iloc[::-1])
