"""Tests for data ingestion and loading."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.data.ingestor import generate_synthetic_candles, Ingestor
from trademind.data.loader import DataLoader


class TestSyntheticCandles:
    def test_shape(self) -> None:
        df = generate_synthetic_candles("X", n_bars=500, seed=42)
        assert df.shape == (500, 5)
        assert list(df.columns) == ["open", "high", "low", "close", "volume"]

    def test_index_is_datetime(self) -> None:
        df = generate_synthetic_candles("X", n_bars=100, seed=42)
        assert isinstance(df.index, pd.DatetimeIndex)
        assert df.index.is_monotonic_increasing

    def test_prices_positive(self) -> None:
        df = generate_synthetic_candles("X", n_bars=500, seed=42)
        assert (df[["open", "high", "low", "close"]] > 0).all().all()

    def test_high_ge_low(self) -> None:
        df = generate_synthetic_candles("X", n_bars=500, seed=42)
        assert (df["high"] >= df["low"]).all()

    def test_reproducible(self) -> None:
        df1 = generate_synthetic_candles("X", n_bars=100, seed=42)
        df2 = generate_synthetic_candles("X", n_bars=100, seed=42)
        pd.testing.assert_frame_equal(df1, df2)

    def test_different_seed_differs(self) -> None:
        df1 = generate_synthetic_candles("X", n_bars=100, seed=42)
        df2 = generate_synthetic_candles("X", n_bars=100, seed=99)
        assert not np.allclose(df1["close"].values, df2["close"].values)


class TestIngestLoad:
    def test_ingest_and_load(self, populated_session) -> None:
        loader = DataLoader(populated_session)
        df = loader.load_symbol("TEST")
        assert not df.empty
        assert len(df) == 500
        assert list(df.columns) == ["open", "high", "low", "close", "volume"]

    def test_list_symbols(self, populated_session) -> None:
        loader = DataLoader(populated_session)
        assert "TEST" in loader.list_symbols()

    def test_date_range(self, populated_session) -> None:
        loader = DataLoader(populated_session)
        lo, hi = loader.date_range("TEST")
        assert lo is not None and hi is not None
        assert lo < hi

    def test_idempotent_ingest(self, populated_session) -> None:
        # Re-ingesting the same symbol should not duplicate rows.
        loader = DataLoader(populated_session)
        before = len(loader.load_symbol("TEST"))
        bars = generate_synthetic_candles("TEST", n_bars=500, seed=42)
        Ingestor(populated_session).ingest_dataframe(bars, "TEST")
        after = len(loader.load_symbol("TEST"))
        assert before == after

    def test_empty_symbol_returns_empty(self, session) -> None:
        loader = DataLoader(session)
        df = loader.load_symbol("NONEXISTENT")
        assert df.empty

    def test_has_symbol(self, populated_session) -> None:
        assert Ingestor(populated_session).has_symbol("TEST")
        assert not Ingestor(populated_session).has_symbol("NOPE")
