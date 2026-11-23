"""Parquet-based local cache for downloaded OHLCV data.

Each symbol is stored as a single Parquet file under ``cache_dir``.
Re-loading only fetches rows newer than the cached maximum timestamp,
keeping the cache current with minimal network traffic.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

_OHLCV = ["open", "high", "low", "close", "volume"]


class ParquetCache:
    """Read / write OHLCV DataFrames to per-symbol Parquet files.

    File layout::

        cache_dir/
            AAPL.parquet
            BTC-USD.parquet
            ...

    All DataFrames are stored with a ``DatetimeIndex`` named ``timestamp``
    and float64 columns ``open, high, low, close, volume``.
    """

    def __init__(self, cache_dir: str | Path = "data/cache") -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def path(self, symbol: str) -> Path:
        """Return the Parquet file path for *symbol*."""
        return self.cache_dir / f"{symbol}.parquet"

    def exists(self, symbol: str) -> bool:
        return self.path(symbol).exists()

    def load(self, symbol: str) -> pd.DataFrame:
        """Load the cached DataFrame for *symbol*.

        Returns an empty DataFrame (correct schema) when no cache file exists.
        """
        p = self.path(symbol)
        if not p.exists():
            return _empty()
        df = pd.read_parquet(p)
        df.index = pd.to_datetime(df.index)
        df.index.name = "timestamp"
        return df[_OHLCV].astype("float64")

    def save(self, symbol: str, df: pd.DataFrame) -> None:
        """Persist *df* to the Parquet cache, sorting by timestamp first."""
        if df.empty:
            return
        df = _normalise(df)
        df.to_parquet(self.path(symbol), index=True)

    def update(self, symbol: str, new_bars: pd.DataFrame) -> pd.DataFrame:
        """Merge *new_bars* into the existing cache and save.

        Rows with timestamps already in the cache are silently skipped
        (idempotent). Returns the complete merged DataFrame.
        """
        cached = self.load(symbol)
        if cached.empty:
            merged = _normalise(new_bars)
        else:
            combined = pd.concat([cached, _normalise(new_bars)])
            combined = combined[~combined.index.duplicated(keep="last")]
            merged = combined.sort_index()
        self.save(symbol, merged)
        return merged

    def max_timestamp(self, symbol: str) -> pd.Timestamp | None:
        """Return the latest cached timestamp for *symbol*, or ``None``."""
        df = self.load(symbol)
        if df.empty:
            return None
        return pd.Timestamp(df.index.max())

    def invalidate(self, symbol: str) -> None:
        """Delete the cache file for *symbol*."""
        p = self.path(symbol)
        if p.exists():
            p.unlink()

    def cached_symbols(self) -> list[str]:
        """Return all symbols that have a cache file."""
        return [p.stem for p in sorted(self.cache_dir.glob("*.parquet"))]


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

def _empty() -> pd.DataFrame:
    idx = pd.DatetimeIndex([], name="timestamp")
    return pd.DataFrame(columns=_OHLCV, index=idx, dtype="float64")


def _normalise(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure DatetimeIndex, correct column set, float64, sorted ascending."""
    out = df.copy()
    if not isinstance(out.index, pd.DatetimeIndex):
        out.index = pd.to_datetime(out.index)
    out.index.name = "timestamp"
    # Keep only OHLCV; fill any missing columns with NaN rather than crashing.
    for col in _OHLCV:
        if col not in out.columns:
            out[col] = float("nan")
    out = out[_OHLCV].astype("float64").sort_index()
    return out
