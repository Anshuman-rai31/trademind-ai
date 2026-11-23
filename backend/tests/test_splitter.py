"""Tests for chronological data splitting."""

from __future__ import annotations

import pandas as pd
import pytest

from trademind.data.models import SplitConfig, SplitResult
from trademind.data.splitter import DataSplitter
from trademind.data.ingestor import generate_synthetic_candles


@pytest.fixture
def features() -> pd.DataFrame:
    bars = generate_synthetic_candles("X", n_bars=200, seed=7)
    from trademind.data.features import FeatureEngineer

    return FeatureEngineer().transform(bars, include_target=False).features


class TestSplitter:
    def test_chronological_order(self, features: pd.DataFrame) -> None:
        result = DataSplitter(SplitConfig(0.6, 0.2, 0.2)).split(features)
        assert result.train.index.max() < result.validation.index.min()
        assert result.validation.index.max() < result.test.index.min()

    def test_no_overlap(self, features: pd.DataFrame) -> None:
        result = DataSplitter().split(features)
        train_idx = set(result.train.index)
        val_idx = set(result.validation.index)
        test_idx = set(result.test.index)
        assert not train_idx & val_idx
        assert not val_idx & test_idx
        assert not train_idx & test_idx

    def test_sizes_proportional(self, features: pd.DataFrame) -> None:
        result = DataSplitter(SplitConfig(0.5, 0.3, 0.2)).split(features)
        n = len(features)
        assert result.sizes == (n // 2, int(n * 0.3), n - n // 2 - int(n * 0.3))

    def test_union_covers_all(self, features: pd.DataFrame) -> None:
        result = DataSplitter().split(features)
        assert len(result.train) + len(result.validation) + len(result.test) == len(features)

    def test_invalid_ratios_raise(self) -> None:
        with pytest.raises(ValueError):
            SplitConfig(0.5, 0.3, 0.3)  # sums to 1.1

    def test_negative_ratio_raises(self) -> None:
        with pytest.raises(ValueError):
            SplitConfig(-0.1, 0.5, 0.6)

    def test_assert_chronological_passes(self, features: pd.DataFrame) -> None:
        result = DataSplitter().split(features)
        result.assert_chronological()  # should not raise

    def test_empty_raises(self) -> None:
        with pytest.raises(ValueError):
            DataSplitter().split(pd.DataFrame(index=pd.DatetimeIndex([])))

    def test_non_datetime_raises(self) -> None:
        with pytest.raises(TypeError):
            DataSplitter().split(pd.DataFrame({"a": [1, 2, 3]}, index=pd.RangeIndex(3)))
