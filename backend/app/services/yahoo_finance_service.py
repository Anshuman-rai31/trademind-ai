"""Yahoo Finance Live Market Data Service.

Provides real-time and near-live stock price quotes for Indian equities (NSE)
and global equities using Yahoo Finance v8/v7 endpoints with automatic session
management, concurrency, and caching.
"""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

# Default NSE Equities Watchlist
DEFAULT_NSE_SYMBOLS = [
    "RELIANCE.NS",
    "TCS.NS",
    "INFY.NS",
    "ICICIBANK.NS",
    "SBIN.NS",
    "HDFCBANK.NS",
    "BHARTIARTL.NS",
    "TATAMOTORS.NS",
]

COMPANY_NAMES = {
    "RELIANCE.NS": "Reliance Industries Limited",
    "TCS.NS": "Tata Consultancy Services Limited",
    "INFY.NS": "Infosys Limited",
    "ICICIBANK.NS": "ICICI Bank Limited",
    "SBIN.NS": "State Bank of India",
    "HDFCBANK.NS": "HDFC Bank Limited",
    "BHARTIARTL.NS": "Bharti Airtel Limited",
    "TATAMOTORS.NS": "Tata Motors Limited",
    "ITC.NS": "ITC Limited",
    "LT.NS": "Larsen & Toubro Limited",
}


class YahooFinanceService:
    """Service to fetch live or near-live stock prices from Yahoo Finance."""

    _instance: Optional["YahooFinanceService"] = None

    def __init__(self, cache_ttl_seconds: float = 4.0):
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timestamps: Dict[str, float] = {}
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json,text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        })

    @classmethod
    def get_instance(cls) -> "YahooFinanceService":
        if cls._instance is None:
            cls._instance = YahooFinanceService()
        return cls._instance

    @staticmethod
    def normalize_symbol(symbol: str) -> str:
        s = symbol.strip().upper()
        if not s.endswith(".NS") and not s.endswith(".BO") and not "." in s:
            s = f"{s}.NS"
        return s

    def get_single_quote(self, symbol: str, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        norm_sym = self.normalize_symbol(symbol)
        now = time.time()

        # Check cache
        if not force_refresh and norm_sym in self._cache:
            if now - self._cache_timestamps.get(norm_sym, 0) < self.cache_ttl_seconds:
                return self._cache[norm_sym]

        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{norm_sym}?interval=1d&range=1d"
        try:
            resp = self.session.get(url, timeout=5)
            if resp.status_code != 200:
                logger.warning("Yahoo Finance returned status %d for %s", resp.status_code, norm_sym)
                return self._cache.get(norm_sym)

            data = resp.json()
            chart_res = data.get("chart", {}).get("result")
            if not chart_res:
                return self._cache.get(norm_sym)

            meta = chart_res[0].get("meta", {})
            price = meta.get("regularMarketPrice")
            prev_close = meta.get("chartPreviousClose") or meta.get("previousClose")

            if price is None and prev_close is not None:
                price = prev_close

            if price is None:
                return self._cache.get(norm_sym)

            change = round(price - prev_close, 2) if prev_close else 0.0
            change_pct = round((change / prev_close) * 100, 2) if prev_close else 0.0

            short_sym = norm_sym.replace(".NS", "").replace(".BO", "")
            company_name = COMPANY_NAMES.get(norm_sym, meta.get("shortName") or short_sym)

            quote_data = {
                "symbol": norm_sym,
                "short_symbol": short_sym,
                "name": company_name,
                "price": round(float(price), 2),
                "previous_close": round(float(prev_close), 2) if prev_close else None,
                "change": change,
                "change_percent": change_pct,
                "day_high": meta.get("regularMarketDayHigh"),
                "day_low": meta.get("regularMarketDayLow"),
                "volume": meta.get("regularMarketVolume", 0),
                "currency": meta.get("currency", "INR"),
                "exchange": meta.get("exchangeName", "NSE"),
                "market_state": meta.get("marketState", "REGULAR"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": "Yahoo Finance (Live / Near-Real-Time)",
                "is_live": True,
            }

            self._cache[norm_sym] = quote_data
            self._cache_timestamps[norm_sym] = now
            return quote_data

        except Exception as e:
            logger.error("Error fetching live quote for %s from Yahoo Finance: %s", norm_sym, e)
            return self._cache.get(norm_sym)

    def get_quotes(self, symbols: Optional[List[str]] = None, force_refresh: bool = False) -> Dict[str, Dict[str, Any]]:
        target_symbols = symbols if symbols else DEFAULT_NSE_SYMBOLS
        normalized = [self.normalize_symbol(s) for s in target_symbols]
        results: Dict[str, Dict[str, Any]] = {}

        # Fetch in parallel with thread pool for rapid execution
        with ThreadPoolExecutor(max_workers=min(len(normalized), 8)) as executor:
            future_to_sym = {
                executor.submit(self.get_single_quote, sym, force_refresh): sym
                for sym in normalized
            }
            for future in as_completed(future_to_sym):
                sym = future_to_sym[future]
                try:
                    q = future.result()
                    if q:
                        results[sym] = q
                except Exception as e:
                    logger.warning("Failed to resolve quote for %s: %s", sym, e)

        return results

    def get_chart_data(
        self,
        symbol: str,
        interval: str = "5m",
        range_str: str = "1d",
    ) -> Optional[Dict[str, Any]]:
        """Fetch historical and live intraday chart data with OHLCV bars."""
        norm_sym = self.normalize_symbol(symbol)
        valid_intervals = {"1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h", "1d", "5d", "1wk", "1mo"}
        valid_ranges = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "max"}

        inv = interval if interval in valid_intervals else "5m"
        rng = range_str if range_str in valid_ranges else "1d"

        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{norm_sym}?interval={inv}&range={rng}"
        try:
            resp = self.session.get(url, timeout=7)
            if resp.status_code != 200:
                logger.warning("Yahoo Finance chart returned status %d for %s", resp.status_code, norm_sym)
                return None

            data = resp.json()
            chart_res = data.get("chart", {}).get("result")
            if not chart_res:
                return None

            res_obj = chart_res[0]
            meta = res_obj.get("meta", {})
            timestamps = res_obj.get("timestamp", [])
            indicators = res_obj.get("indicators", {}).get("quote", [{}])[0]

            opens = indicators.get("open", [])
            highs = indicators.get("high", [])
            lows = indicators.get("low", [])
            closes = indicators.get("close", [])
            volumes = indicators.get("volume", [])

            candles = []
            for i, ts in enumerate(timestamps):
                c = closes[i] if i < len(closes) else None
                if c is None:
                    continue
                o = opens[i] if i < len(opens) and opens[i] is not None else c
                h = highs[i] if i < len(highs) and highs[i] is not None else max(o, c)
                l = lows[i] if i < len(lows) and lows[i] is not None else min(o, c)
                v = volumes[i] if i < len(volumes) and volumes[i] is not None else 0

                dt_str = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
                candles.append({
                    "timestamp": ts,
                    "time": dt_str,
                    "open": round(float(o), 2),
                    "high": round(float(h), 2),
                    "low": round(float(l), 2),
                    "close": round(float(c), 2),
                    "volume": int(v),
                })

            price = meta.get("regularMarketPrice") or (candles[-1]["close"] if candles else 0.0)
            prev_close = meta.get("chartPreviousClose") or meta.get("previousClose") or price
            change = round(price - prev_close, 2) if prev_close else 0.0
            change_pct = round((change / prev_close) * 100, 2) if prev_close else 0.0

            short_sym = norm_sym.replace(".NS", "").replace(".BO", "")
            company_name = COMPANY_NAMES.get(norm_sym, meta.get("shortName") or short_sym)

            return {
                "symbol": norm_sym,
                "short_symbol": short_sym,
                "name": company_name,
                "price": round(float(price), 2),
                "previous_close": round(float(prev_close), 2) if prev_close else None,
                "change": change,
                "change_percent": change_pct,
                "day_high": meta.get("regularMarketDayHigh"),
                "day_low": meta.get("regularMarketDayLow"),
                "volume": meta.get("regularMarketVolume", 0),
                "currency": meta.get("currency", "INR"),
                "exchange": meta.get("exchangeName", "NSE"),
                "interval": inv,
                "range": rng,
                "candles_count": len(candles),
                "candles": candles,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error("Error fetching live chart for %s: %s", norm_sym, e)
            return None

