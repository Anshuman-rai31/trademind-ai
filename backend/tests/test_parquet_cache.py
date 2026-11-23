"""Tests for ParquetCache."""

from __future__ import annotations

import pandas as pd
import pytest

from trademind.data.cache import ParquetCache
from trademind.data.ingestor import generate_synthetic_candles


@pytest.fixture
def cache(tmp_path) -> ParquetCache:
    return ParquetCache(cache_dir=tmp_path / "cache")


@pytest.fixture
def bars() -> pd.DataFrame:
    return generate_synthetic_candles("X", n_bars=200, seed=1)


class TestParquetCache:
    def test_save_and_load(self, cache, bars) -> None:
        cache.save("X", bars)
        loaded = cache.load("X")
        expected = bars[["open","high","low","close","volume"]].astype("float64")
        # Parquet round-trip drops the DateOffset freq — check_freq=False.
        pd.testing.assert_frame_equal(loaded, expected, check_names=False, check_freq=False)

    def test_load_missing_returns_empty(self, cache) -> None:
        df = cache.load("NOPE")
        assert df.empty
        assert list(df.columns) == ["open","high","low","close","volume"]

    def test_exists(self, cache, bars) -> None:
        assert not cache.exists("X")
        cache.save("X", bars)
        assert cache.exists("X")

    def test_update_merges_and_deduplicates(self, cache, bars) -> None:
        first = bars.iloc[:100]
        second = bars.iloc[80:]  # overlapping rows 80-99
        cache.update("X", first)
        merged = cache.update("X", second)
        assert len(merged) == len(bars)  # exact 200 unique rows

    def test_max_timestamp(self, cache, bars) -> None:
        cache.save("X", bars)
        assert cache.max_timestamp("X") == pd.Timestamp(bars.index.max())

    def test_max_timestamp_missing(self, cache) -> None:
        assert cache.max_timestamp("NOPE") is None

    def test_invalidate(self, cache, bars) -> None:
        cache.save("X", bars)
        cache.invalidate("X")
        assert not cache.exists("X")

    def test_cached_symbols(self, cache, bars) -> None:
        cache.save("A", bars)
        cache.save("B", bars)
        assert sorted(cache.cached_symbols()) == ["A", "B"]

    def test_index_is_datetimeindex(self, cache, bars) -> None:
        cache.save("X", bars)
        loaded = cache.load("X")
        assert isinstance(loaded.index, pd.DatetimeIndex)
        assert loaded.index.name == "timestamp"

    def test_save_empty_is_noop(self, cache) -> None:
        empty = pd.DataFrame(columns=["open","high","low","close","volume"])
        cache.save("X", empty)  # should not raise, should not create file
        assert not cache.exists("X")

    def test_chronological_order_preserved(self, cache, bars) -> None:
        cache.save("X", bars)
        loaded = cache.load("X")
        assert loaded.index.is_monotonic_increasing
