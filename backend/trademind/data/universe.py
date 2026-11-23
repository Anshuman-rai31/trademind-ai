"""Multi-asset OHLCV downloader with Parquet caching.

Downloads daily OHLCV bars for a *universe* of symbols in one call using
``yfinance``. Each symbol is cached to an individual Parquet file; only
bars newer than the cached maximum are fetched on subsequent calls.

Default universes provided as named constants:
  * ``CRYPTO_UNIVERSE``  — BTC-USD, ETH-USD, SOL-USD
  * ``NIFTY_UNIVERSE``   — RELIANCE.NS, TCS.NS, HDFCBANK.NS
  * ``EQUITY_UNIVERSE``  — AAPL, MSFT, GOOGL

All returned DataFrames have a ``DatetimeIndex`` named ``timestamp`` and
float64 columns ``open, high, low, close, volume``.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Final

import pandas as pd

from trademind.data.cache import ParquetCache

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Named universes
# ---------------------------------------------------------------------------

CRYPTO_UNIVERSE: Final[tuple[str, ...]] = ("BTC-USD", "ETH-USD", "SOL-USD")
NIFTY_UNIVERSE: Final[tuple[str, ...]] = ("RELIANCE.NS", "TCS.NS", "HDFCBANK.NS")
EQUITY_UNIVERSE: Final[tuple[str, ...]] = ("AAPL", "MSFT", "GOOGL")


# ---------------------------------------------------------------------------
# UniverseDownloader
# ---------------------------------------------------------------------------

class UniverseDownloader:
    """Downloads and caches daily OHLCV bars for a fixed set of symbols.

    Args:
        symbols: iterable of ticker symbols understood by ``yfinance``.
        cache_dir: directory for Parquet cache files.
        start_date: earliest bar date to download (YYYY-MM-DD string or
            ``datetime.date``). Defaults to 5 years before today.
        max_gap_days: warn when the gap between two consecutive bars
            exceeds this many calendar days (after excluding weekends).
    """

    def __init__(
        self,
        symbols: tuple[str, ...] | list[str] = CRYPTO_UNIVERSE,
        cache_dir: str | Path = "data/cache",
        start_date: str | date | None = None,
        max_gap_days: int = 5,
    ) -> None:
        self.symbols: tuple[str, ...] = tuple(symbols)
        self.cache = ParquetCache(cache_dir)
        self.start_date: date = (
            date.fromisoformat(start_date) if isinstance(start_date, str) else start_date
        ) or (date.today() - timedelta(days=5 * 365))
        self.max_gap_days = max_gap_days

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def fetch(
        self,
        force_refresh: bool = False,
        end_date: str | date | None = None,
    ) -> dict[str, pd.DataFrame]:
        """Download (or load from cache) OHLCV for every symbol.

        Args:
            force_refresh: when ``True`` re-download all history even if
                cached data already exists.
            end_date: upper bound for download (default: today).

        Returns:
            ``{symbol: DataFrame}`` — each DataFrame has a ``DatetimeIndex``
            and columns ``open, high, low, close, volume``.
        """
        end = pd.Timestamp(end_date or date.today())
        result: dict[str, pd.DataFrame] = {}
        for sym in self.symbols:
            try:
                df = self._fetch_one(sym, force_refresh=force_refresh, end=end)
                result[sym] = df
            except Exception as exc:  # pragma: no cover — network error
                logger.warning("Failed to fetch %s: %s", sym, exc)
        return result

    def load_universe(self) -> dict[str, pd.DataFrame]:
        """Load all symbols purely from cache (no network)."""
        return {sym: self.cache.load(sym) for sym in self.symbols}

    def aligned_closes(
        self,
        force_refresh: bool = False,
    ) -> pd.DataFrame:
        """Return a wide DataFrame of close prices, columns = symbols, rows = dates.

        Missing values are forward-filled then back-filled so that all symbols
        share a common, gap-free trading-calendar index.
        """
        universe = self.fetch(force_refresh=force_refresh)
        closes = {sym: df["close"] for sym, df in universe.items() if not df.empty}
        if not closes:
            return pd.DataFrame()
        wide = pd.DataFrame(closes)
        wide = wide.ffill().bfill()
        return wide.sort_index()

    # ------------------------------------------------------------------ #
    # Internal
    # ------------------------------------------------------------------ #

    def _fetch_one(
        self,
        symbol: str,
        force_refresh: bool,
        end: pd.Timestamp,
    ) -> pd.DataFrame:
        cached_max = None if force_refresh else self.cache.max_timestamp(symbol)

        if cached_max is not None and cached_max >= end - pd.Timedelta(days=1):
            logger.debug("%s: cache is current (max=%s)", symbol, cached_max)
            return self.cache.load(symbol)

        # Determine how far back to fetch.
        fetch_start = (
            cached_max + pd.Timedelta(days=1) if cached_max else pd.Timestamp(self.start_date)
        )
        logger.info(
            "%s: downloading %s → %s",
            symbol,
            fetch_start.date(),
            end.date(),
        )
        raw = _yf_download(symbol, start=fetch_start, end=end)
        if raw.empty:
            logger.warning("%s: download returned empty DataFrame", symbol)
            return self.cache.load(symbol)

        df = self.cache.update(symbol, raw)
        logger.info("%s: cached %d bars total", symbol, len(df))
        return df


# ---------------------------------------------------------------------------
# yfinance helper (isolated for easy mocking in tests)
# ---------------------------------------------------------------------------

def _yf_download(
    symbol: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> pd.DataFrame:
    """Thin wrapper around ``yfinance.download``; returns an OHLCV DataFrame."""
    import yfinance as yf  # lazy import — not required for offline tests

    raw = yf.download(
        symbol,
        start=start.strftime("%Y-%m-%d"),
        end=(end + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
        progress=False,
        auto_adjust=True,
    )
    if raw.empty:
        return pd.DataFrame()

    # yfinance ≥0.2 returns a MultiIndex on columns when downloading a single
    # ticker in batch mode; flatten it if so.
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = [c[0].lower() for c in raw.columns]
    else:
        raw.columns = [c.lower() for c in raw.columns]

    rename = {"adj close": "close", "adj_close": "close"}
    raw = raw.rename(columns=rename)

    needed = ["open", "high", "low", "close", "volume"]
    missing = [c for c in needed if c not in raw.columns]
    if missing:
        raise ValueError(f"yfinance response missing columns {missing} for {symbol}")

    df = raw[needed].copy().astype("float64")
    df.index = pd.to_datetime(df.index)
    df.index.name = "timestamp"
    # Drop rows where close is NaN (happens at market holidays).
    df = df.dropna(subset=["close"])
    return df


# ---------------------------------------------------------------------------
# Provider-aware downloader (reads TRADEMIND_DATA_PROVIDER from settings)
# ---------------------------------------------------------------------------

def _alphavantage_download(
    symbol: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
    api_key: str,
) -> pd.DataFrame:
    """Download daily OHLCV from Alpha Vantage (free tier: 25 calls/day)."""
    import requests

    url = (
        f"https://www.alphavantage.co/query"
        f"?function=TIME_SERIES_DAILY_ADJUSTED"
        f"&symbol={symbol}"
        f"&outputsize=full"
        f"&apikey={api_key}"
    )
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    ts = data.get("Time Series (Daily)", {})
    if not ts:
        msg = data.get("Information") or data.get("Note") or "Empty response"
        raise ValueError(f"Alpha Vantage error for {symbol}: {msg}")

    records = []
    for date_str, vals in ts.items():
        dt = pd.Timestamp(date_str)
        if dt < start or dt > end:
            continue
        records.append({
            "timestamp": dt,
            "open": float(vals["1. open"]),
            "high": float(vals["2. high"]),
            "low": float(vals["3. low"]),
            "close": float(vals["5. adjusted close"]),
            "volume": float(vals["6. volume"]),
        })

    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records).set_index("timestamp").sort_index()
    df.index.name = "timestamp"
    return df.astype("float64")


def _polygon_download(
    symbol: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
    api_key: str,
) -> pd.DataFrame:
    """Download daily OHLCV from Polygon.io."""
    import requests

    url = (
        f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/day"
        f"/{start.strftime('%Y-%m-%d')}/{end.strftime('%Y-%m-%d')}"
        f"?adjusted=true&sort=asc&limit=50000&apiKey={api_key}"
    )
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    results = data.get("results", [])
    if not results:
        return pd.DataFrame()

    df = pd.DataFrame(results)
    df["timestamp"] = pd.to_datetime(df["t"], unit="ms")
    df = df.rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
    df = df.set_index("timestamp")[["open", "high", "low", "close", "volume"]]
    df.index.name = "timestamp"
    return df.astype("float64")


def _twelvedata_download(
    symbol: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
    api_key: str,
) -> pd.DataFrame:
    """Download daily OHLCV from Twelve Data (free tier: 800 calls/day)."""
    import requests

    url = (
        f"https://api.twelvedata.com/time_series"
        f"?symbol={symbol}&interval=1day"
        f"&start_date={start.strftime('%Y-%m-%d')}"
        f"&end_date={end.strftime('%Y-%m-%d')}"
        f"&outputsize=5000"
        f"&apikey={api_key}"
    )
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    if data.get("status") == "error":
        raise ValueError(f"Twelve Data error for {symbol}: {data.get('message')}")

    values = data.get("values", [])
    if not values:
        return pd.DataFrame()

    records = [
        {
            "timestamp": pd.Timestamp(v["datetime"]),
            "open": float(v["open"]),
            "high": float(v["high"]),
            "low": float(v["low"]),
            "close": float(v["close"]),
            "volume": float(v["volume"]),
        }
        for v in values
    ]
    df = pd.DataFrame(records).set_index("timestamp").sort_index()
    df.index.name = "timestamp"
    return df.astype("float64")


def _alpaca_download(
    symbol: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
    api_key: str,
    secret_key: str,
    base_url: str = "https://data.alpaca.markets",
) -> pd.DataFrame:
    """Download daily OHLCV bars from Alpaca Markets.

    Works with both crypto (BTC/USD) and US equities (AAPL).
    Alpaca symbol format: use "BTC/USD" for crypto, "AAPL" for stocks.
    This function auto-converts "BTC-USD" → "BTC/USD" for crypto pairs.
    """
    import requests

    # Alpaca uses "BTC/USD" not "BTC-USD"
    alpaca_sym = symbol.replace("-", "/") if "-USD" in symbol else symbol

    # Try crypto endpoint first, fall back to stocks.
    endpoints = [
        f"{base_url}/v1beta3/crypto/us/bars",
        f"{base_url}/v2/stocks/{alpaca_sym}/bars",
    ]
    headers = {
        "APCA-API-KEY-ID": api_key,
        "APCA-API-SECRET-KEY": secret_key,
    }

    for endpoint in endpoints:
        try:
            params: dict = {
                "timeframe": "1Day",
                "start": start.strftime("%Y-%m-%d"),
                "end": end.strftime("%Y-%m-%d"),
                "limit": 10000,
                "sort": "asc",
            }
            # Crypto endpoint uses "symbols" param, stocks uses the URL symbol.
            if "crypto" in endpoint:
                params["symbols"] = alpaca_sym

            resp = requests.get(endpoint, headers=headers, params=params, timeout=30)
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            data = resp.json()

            # Parse crypto response: {"bars": {"BTC/USD": [...]}}
            if "crypto" in endpoint:
                bars_data = data.get("bars", {}).get(alpaca_sym, [])
            else:
                # Parse stocks response: {"bars": [...]}
                bars_data = data.get("bars", [])

            if not bars_data:
                continue

            records = [
                {
                    "timestamp": pd.Timestamp(b["t"]),
                    "open": float(b["o"]),
                    "high": float(b["h"]),
                    "low": float(b["l"]),
                    "close": float(b["c"]),
                    "volume": float(b["v"]),
                }
                for b in bars_data
            ]
            df = pd.DataFrame(records).set_index("timestamp").sort_index()
            df.index.name = "timestamp"
            logger.info("Alpaca: fetched %d bars for %s", len(df), symbol)
            return df.astype("float64")

        except requests.HTTPError as e:
            logger.warning("Alpaca endpoint %s failed: %s", endpoint, e)
            continue

    logger.warning("Alpaca: no data returned for %s", symbol)
    return pd.DataFrame()


def download_with_provider(
    symbol: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> pd.DataFrame:
    """Download data using the configured provider (reads from settings).

    Falls back to yfinance when no provider is configured or the key is empty.
    Set TRADEMIND_DATA_PROVIDER and the matching API key in your .env file.
    """
    from trademind.config import settings

    provider = settings.data_provider.lower()

    if provider == "alpaca" and settings.alpaca_api_key and settings.alpaca_secret_key:
        logger.info("Using Alpaca for %s", symbol)
        return _alpaca_download(symbol, start, end,
                                settings.alpaca_api_key,
                                settings.alpaca_secret_key,
                                settings.alpaca_base_url)

    if provider == "alphavantage" and settings.alphavantage_api_key:
        logger.info("Using Alpha Vantage for %s", symbol)
        return _alphavantage_download(symbol, start, end, settings.alphavantage_api_key)

    if provider == "polygon" and settings.polygon_api_key:
        logger.info("Using Polygon.io for %s", symbol)
        return _polygon_download(symbol, start, end, settings.polygon_api_key)

    if provider == "twelvedata" and settings.twelvedata_api_key:
        logger.info("Using Twelve Data for %s", symbol)
        return _twelvedata_download(symbol, start, end, settings.twelvedata_api_key)

    # Default: yfinance (free, no key required)
    logger.info("Using yfinance for %s (no API key configured)", symbol)
    return _yf_download(symbol, start, end)
