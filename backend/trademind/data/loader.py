"""Load persisted market data from SQLite into typed DataFrames."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from trademind.db.schema import Candle


class DataLoader:
    """Reads OHLCV candles from the database."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def load_symbol(
        self,
        symbol: str,
        start: pd.Timestamp | str | None = None,
        end: pd.Timestamp | str | None = None,
    ) -> pd.DataFrame:
        """Load candles for ``symbol`` as a chronologically-sorted DataFrame.

        Args:
            symbol: ticker symbol to load.
            start: optional inclusive start timestamp.
            end: optional exclusive end timestamp.
        """
        stmt = select(
            Candle.timestamp,
            Candle.open,
            Candle.high,
            Candle.low,
            Candle.close,
            Candle.volume,
        ).where(Candle.symbol == symbol)

        if start is not None:
            stmt = stmt.where(Candle.timestamp >= pd.Timestamp(start).to_pydatetime())
        if end is not None:
            stmt = stmt.where(Candle.timestamp < pd.Timestamp(end).to_pydatetime())
        stmt = stmt.order_by(Candle.timestamp)

        rows = self.session.execute(stmt).all()
        if not rows:
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"]
            ).astype(float)

        df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
        df = df.set_index("timestamp")
        df.index = pd.to_datetime(df.index)
        return df.astype(float)

    def list_symbols(self) -> list[str]:
        """Return the distinct symbols present in the candle store."""
        stmt = select(Candle.symbol).distinct().order_by(Candle.symbol)
        return [r[0] for r in self.session.execute(stmt).all()]

    def date_range(self, symbol: str) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
        """Return (min, max) timestamps for ``symbol``, or (None, None) if empty."""
        stmt = select(Candle.timestamp).where(Candle.symbol == symbol).order_by(Candle.timestamp)
        rows = self.session.execute(stmt).all()
        if not rows:
            return None, None
        return pd.Timestamp(rows[0][0]), pd.Timestamp(rows[-1][0])
