"""Data ingestion: load CSVs or generate synthetic OHLCV data, persist to SQLite."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from trademind.db.schema import Candle
from trademind.utils.seeded import set_seed

# Canonical OHLCV column order.
_OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]


class Ingestor:
    """Ingests market data from external sources into SQLite."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def load_csv(self, path: str | Path, symbol: str, date_col: str = "date") -> int:
        """Load an OHLCV CSV file and persist candles for ``symbol``.

        Expected columns: a date/timestamp column plus ``open, high, low, close,
        volume``. Rows are sorted ascending by date before insertion.
        """
        df = pd.read_csv(path)
        df = df.rename(columns={date_col: "timestamp"})
        missing = [c for c in ["timestamp", *_OHLCV_COLUMNS] if c not in df.columns]
        if missing:
            raise ValueError(f"CSV missing required columns: {missing}")

        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        return self._persist(df, symbol)

    def ingest_dataframe(self, df: pd.DataFrame, symbol: str) -> int:
        """Ingest a DataFrame that already has a DatetimeIndex and OHLCV columns."""
        if not isinstance(df.index, pd.DatetimeIndex):
            df = df.copy()
            df.index = pd.to_datetime(df.index)
        missing = [c for c in _OHLCV_COLUMNS if c not in df.columns]
        if missing:
            raise ValueError(f"DataFrame missing required columns: {missing}")
        df = df.sort_index()
        flat = df.reset_index().rename(columns={df.index.name or "index": "timestamp"})
        return self._persist(flat, symbol)

    def _persist(self, df: pd.DataFrame, symbol: str) -> int:
        records = [
            {
                "symbol": symbol,
                "timestamp": pd.Timestamp(row["timestamp"]).to_pydatetime(),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row.get("volume", 0.0)),
            }
            for _, row in df.iterrows()
        ]
        # Upsert by (symbol, timestamp) so re-ingestion is idempotent.
        for chunk in _chunks(records, 500):
            stmt = sqlite_insert(Candle).values(chunk)
            stmt = stmt.on_conflict_do_nothing(
                index_elements=["symbol", "timestamp"]
            )
            self.session.execute(stmt)
        self.session.commit()
        return len(records)

    def has_symbol(self, symbol: str) -> bool:
        stmt = select(Candle.id).where(Candle.symbol == symbol).limit(1)
        return self.session.execute(stmt).first() is not None


def generate_synthetic_candles(
    symbol: str,
    n_bars: int = 1000,
    start_price: float = 100.0,
    mu: float = 0.0005,
    sigma: float = 0.015,
    seed: int = 42,
    start_date: str = "2020-01-01",
    freq: str = "D",
) -> pd.DataFrame:
    """Generate synthetic OHLCV bars via geometric Brownian motion.

    Useful for deterministic, reproducible testing without external data.
    Returns a DataFrame with a DatetimeIndex and ``open, high, low, close,
    volume`` columns.
    """
    rng = set_seed(seed)
    dates = pd.date_range(start=start_date, periods=n_bars, freq=freq)

    # Geometric Brownian motion log-returns -> close prices.
    log_returns = rng.normal(mu, sigma, size=n_bars)
    log_prices = np.log(start_price) + np.cumsum(log_returns)
    close = np.exp(log_prices)

    # Open = previous close (with a tiny gap), high/low bracket the bar.
    open_ = np.empty_like(close)
    open_[0] = start_price
    open_[1:] = close[:-1] * (1.0 + rng.normal(0.0, 0.002, size=n_bars - 1))

    intrabar = np.abs(rng.normal(0.0, sigma / 2.0, size=n_bars))
    high = np.maximum(open_, close) + intrabar
    low = np.minimum(open_, close) - intrabar
    volume = rng.integers(100_000, 1_000_000, size=n_bars).astype(float)

    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=dates,
    )
    df.index.name = "timestamp"
    return df


def _chunks(seq: list, size: int):
    for i in range(0, len(seq), size):
        yield seq[i : i + size]
