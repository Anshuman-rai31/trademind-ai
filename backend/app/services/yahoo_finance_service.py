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
    "ITC.NS",
    "SUNPHARMA.NS",
    "LT.NS",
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
    "SUNPHARMA.NS": "Sun Pharmaceutical Industries Ltd",
    "LT.NS": "Larsen & Toubro Limited",
}


class YahooFinanceService:
    """Service to fetch live or near-live stock prices from Yahoo Finance."""

    _instance: Optional["YahooFinanceService"] = None

    def __init__(self, cache_ttl_seconds: float = 4.0):
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timestamps: Dict[str, float] = {}
        self._prediction_cache: Dict[str, Dict[str, Any]] = {}
        self._prediction_timestamps: Dict[str, float] = {}
        self._profile_cache: Dict[str, Dict[str, Any]] = {}
        self._profile_timestamps: Dict[str, float] = {}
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

            # If intraday 1d range is empty (e.g. pre-market/holiday), fall back to 5d window
            if not timestamps and rng == "1d" and inv in ("1m", "2m", "5m", "15m", "30m", "1h"):
                fallback_url = f"https://query1.finance.yahoo.com/v8/finance/chart/{norm_sym}?interval={inv}&range=5d"
                fb_resp = self.session.get(fallback_url, timeout=7)
                if fb_resp.status_code == 200:
                    fb_res = fb_resp.json().get("chart", {}).get("result")
                    if fb_res and fb_res[0].get("timestamp"):
                        res_obj = fb_res[0]
                        meta = res_obj.get("meta", meta)
                        timestamps = res_obj.get("timestamp", [])
                        rng = "5d"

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

    def get_analyst_prediction(self, symbol: str, force_refresh: bool = False) -> Dict[str, Any]:
        """Retrieve analyst recommendations, 12-month price targets, volatility, and consensus rating."""
        norm_sym = self.normalize_symbol(symbol)
        now = time.time()

        if not force_refresh and norm_sym in self._prediction_cache:
            if now - self._prediction_timestamps.get(norm_sym, 0) < 120.0:
                return self._prediction_cache[norm_sym]

        strong_buy = 0
        buy = 0
        hold = 0
        sell = 0
        strong_sell = 0
        target_mean: Optional[float] = None
        target_high: Optional[float] = None
        target_low: Optional[float] = None
        current_price: Optional[float] = None
        rec_mean: Optional[float] = None
        num_opinions = 0
        sector = "Equities"
        industry = "NSE Listed"

        try:
            import yfinance as yf

            ticker = yf.Ticker(norm_sym)

            # 1. Recommendation summary breakdown
            try:
                rec_df = ticker.recommendations_summary
                if rec_df is not None and not rec_df.empty:
                    row = rec_df.iloc[0]
                    strong_buy = int(row.get("strongBuy", 0) or 0)
                    buy = int(row.get("buy", 0) or 0)
                    hold = int(row.get("hold", 0) or 0)
                    sell = int(row.get("sell", 0) or 0)
                    strong_sell = int(row.get("strongSell", 0) or 0)
            except Exception:
                pass

            # 2. Price targets
            try:
                targets = ticker.analyst_price_targets or {}
                if isinstance(targets, dict):
                    current_price = targets.get("current") or current_price
                    target_mean = targets.get("mean") or targets.get("median")
                    target_high = targets.get("high")
                    target_low = targets.get("low")
            except Exception:
                pass

            # 3. General metadata & recommendation score
            try:
                info = ticker.info or {}
                rec_mean = info.get("recommendationMean")
                num_opinions = int(info.get("numberOfAnalystOpinions") or 0)
                if target_mean is None:
                    target_mean = info.get("targetMeanPrice")
                if current_price is None:
                    current_price = info.get("currentPrice") or info.get("regularMarketPrice")
                sector = info.get("sector") or sector
                industry = info.get("industry") or industry
            except Exception:
                pass
        except Exception as exc:
            logger.warning("Failed yfinance analyst lookup for %s: %s", norm_sym, exc)

        total_analysts = strong_buy + buy + hold + sell + strong_sell
        opinions_for_target = num_opinions if num_opinions > 0 else total_analysts

        # 4. Calculate real annualized price volatility & trend from 3mo daily candles
        volatility_label = "Average"
        annualized_vol_pct = 24.0
        momentum_ret = 0.0
        try:
            chart = self.get_chart_data(norm_sym, interval="1d", range_str="3mo")
            candles = (chart or {}).get("candles", [])
            if current_price is None and chart:
                current_price = chart.get("price")
            if len(candles) >= 15:
                import math

                closes = [c["close"] for c in candles if c.get("close")]
                rets = [
                    (closes[i] - closes[i - 1]) / closes[i - 1]
                    for i in range(1, len(closes))
                    if closes[i - 1] > 0
                ]
                if rets:
                    mean_r = sum(rets) / len(rets)
                    var_r = sum((r - mean_r) ** 2 for r in rets) / max(1, len(rets) - 1)
                    annualized_vol_pct = round(math.sqrt(var_r) * math.sqrt(252) * 100, 1)
                    if annualized_vol_pct < 20.0:
                        volatility_label = "Low"
                    elif annualized_vol_pct <= 35.0:
                        volatility_label = "Average"
                    else:
                        volatility_label = "High"
                if len(closes) >= 2 and closes[0] > 0:
                    momentum_ret = (closes[-1] - closes[0]) / closes[0]
        except Exception:
            pass

        if current_price is None:
            q = self.get_single_quote(norm_sym)
            if q:
                current_price = q.get("price")

        # 5. Quantitative consensus fallback if analyst coverage is absent
        source_mode = "Analyst & AI Consensus"
        if total_analysts == 0:
            source_mode = "AI Quantitative Consensus"
            if momentum_ret >= 0.08:
                strong_buy, buy, hold, sell, strong_sell = 5, 4, 1, 0, 0
                rec_mean = 1.6
            elif momentum_ret >= 0.01:
                strong_buy, buy, hold, sell, strong_sell = 2, 5, 3, 0, 0
                rec_mean = 2.1
            elif momentum_ret >= -0.05:
                strong_buy, buy, hold, sell, strong_sell = 1, 2, 5, 2, 0
                rec_mean = 2.8
            else:
                strong_buy, buy, hold, sell, strong_sell = 0, 1, 3, 4, 2
                rec_mean = 3.7
            total_analysts = strong_buy + buy + hold + sell + strong_sell
            opinions_for_target = total_analysts

        # Derive recommendation mean if still None
        if rec_mean is None and total_analysts > 0:
            weighted_sum = (
                strong_buy * 1.0
                + buy * 2.0
                + hold * 3.0
                + sell * 4.0
                + strong_sell * 5.0
            )
            rec_mean = round(weighted_sum / total_analysts, 2)
        elif rec_mean is None:
            rec_mean = 2.5

        # Map score (1.0 Strong Buy .. 5.0 Strong Sell) to label & 0..100 gauge position
        rec_mean = float(rec_mean)
        if rec_mean <= 1.65:
            rating = "Strong Buy"
        elif rec_mean <= 2.45:
            rating = "Buy"
        elif rec_mean <= 3.30:
            rating = "Hold"
        elif rec_mean <= 4.15:
            rating = "Sell"
        else:
            rating = "Strong Sell"

        gauge_score = round(max(0.0, min(100.0, ((5.0 - rec_mean) / 4.0) * 100.0)), 1)

        if target_mean is None and current_price:
            expected_mult = 1.0 + max(-0.08, min(0.22, (3.0 - rec_mean) * 0.11))
            target_mean = round(float(current_price) * expected_mult, 2)

        upside_pct = None
        if target_mean and current_price and float(current_price) > 0:
            upside_pct = round(((float(target_mean) - float(current_price)) / float(current_price)) * 100.0, 2)

        industry_rating = "Strong Buy" if rating in ("Strong Buy", "Buy") and momentum_ret >= 0 else rating
        short_sym = norm_sym.replace(".NS", "").replace(".BO", "")
        today_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")

        result = {
            "symbol": norm_sym,
            "short_symbol": short_sym,
            "name": COMPANY_NAMES.get(norm_sym, short_sym),
            "rating": rating,
            "recommendation_mean": round(rec_mean, 2),
            "gauge_score": gauge_score,
            "total_analysts": total_analysts,
            "target_analysts_count": opinions_for_target,
            "source_mode": source_mode,
            "breakdown": {
                "strong_buy": strong_buy,
                "buy": buy,
                "hold": hold,
                "sell": sell,
                "strong_sell": strong_sell,
            },
            "current_price": round(float(current_price), 2) if current_price else None,
            "price_target": {
                "mean": round(float(target_mean), 2) if target_mean else None,
                "high": round(float(target_high), 2) if target_high else None,
                "low": round(float(target_low), 2) if target_low else None,
                "upside_pct": upside_pct,
            },
            "volatility": {
                "label": volatility_label,
                "annualized_pct": annualized_vol_pct,
            },
            "industry": {
                "sector": sector,
                "name": industry,
                "recommendation": industry_rating,
            },
            "last_updated": today_str,
        }

        self._prediction_cache[norm_sym] = result
        self._prediction_timestamps[norm_sym] = now
        return result

    @staticmethod
    def _format_market_cap(raw_cap: Any) -> Optional[str]:
        try:
            cap = float(raw_cap)
        except (TypeError, ValueError):
            return None
        if cap <= 0:
            return None
        if cap >= 1e12:
            return f"₹{cap / 1e12:.2f}T"
        if cap >= 1e9:
            return f"₹{cap / 1e9:.1f}B"
        return f"₹{cap / 1e7:.0f}Cr"

    @staticmethod
    def _compute_technicals(closes: List[float]) -> Dict[str, float]:
        """Compute RSI(14), MACD(12,26,9), and Bollinger Bands(20,2) from closing prices."""
        import numpy as np
        import pandas as pd

        if not closes or len(closes) < 2:
            p = float(closes[-1]) if closes else 0.0
            return {
                "rsi14": 50.0,
                "macd": 0.0,
                "signal": 0.0,
                "bollingerUpper": round(p * 1.03, 2),
                "bollingerLower": round(p * 0.97, 2),
            }

        s = pd.Series(closes, dtype=float)
        delta = s.diff()
        gain = delta.clip(lower=0.0).rolling(window=min(14, len(s)), min_periods=1).mean()
        loss = (-delta.clip(upper=0.0)).rolling(window=min(14, len(s)), min_periods=1).mean()
        rs = gain / loss.replace(0.0, np.nan)
        rsi_series = 100.0 - (100.0 / (1.0 + rs))
        last_rsi = float(rsi_series.iloc[-1]) if not pd.isna(rsi_series.iloc[-1]) else 50.0

        ema12 = s.ewm(span=12, adjust=False).mean()
        ema26 = s.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        sig_line = macd_line.ewm(span=9, adjust=False).mean()

        win = min(20, len(s))
        sma20 = s.rolling(window=win, min_periods=1).mean().iloc[-1]
        std20 = s.rolling(window=win, min_periods=1).std().fillna(0.0).iloc[-1]

        return {
            "rsi14": round(last_rsi, 1),
            "macd": round(float(macd_line.iloc[-1]), 2),
            "signal": round(float(sig_line.iloc[-1]), 2),
            "bollingerUpper": round(float(sma20 + 2.0 * std20), 2),
            "bollingerLower": round(float(max(0.0, sma20 - 2.0 * std20)), 2),
        }

    def get_stock_profile(self, symbol: str, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """Fetch live quote, 30-day historical bars, computed technicals, and fundamentals."""
        norm_sym = self.normalize_symbol(symbol)
        now = time.time()

        if not force_refresh and norm_sym in self._profile_cache:
            if now - self._profile_timestamps.get(norm_sym, 0) < 300.0:
                return self._profile_cache[norm_sym]

        quote = self.get_single_quote(norm_sym, force_refresh=force_refresh)
        chart = self.get_chart_data(norm_sym, interval="1d", range_str="3mo")

        bars = (chart or {}).get("candles") or (chart or {}).get("bars") or []
        closes = [float(b["close"]) for b in bars if b.get("close")]
        tech = self._compute_technicals(closes)

        history = [
            {
                "date": datetime.fromtimestamp(int(b["timestamp"]), tz=timezone.utc).strftime("%Y-%m-%d")
                if isinstance(b.get("timestamp"), (int, float))
                else str(b.get("time") or b.get("timestamp") or "")[:10],
                "open": float(b.get("open") or 0.0),
                "high": float(b.get("high") or 0.0),
                "low": float(b.get("low") or 0.0),
                "close": float(b.get("close") or 0.0),
                "volume": int(b.get("volume") or 0),
            }
            for b in bars[-30:]
        ]

        pe_ratio: Optional[float] = None
        market_cap_str: Optional[str] = None
        high52w: Optional[float] = round(max((h["high"] for h in history), default=0.0), 2) or None
        low52w: Optional[float] = round(min((h["low"] for h in history if h["low"] > 0), default=0.0), 2) or None
        sector: Optional[str] = None
        long_name: Optional[str] = None
        summary: Optional[str] = None

        try:
            import yfinance as yf_pkg

            ticker = yf_pkg.Ticker(norm_sym)
            try:
                fi = ticker.fast_info
                if fi:
                    if fi.get("marketCap"):
                        market_cap_str = self._format_market_cap(fi["marketCap"])
                    if fi.get("yearHigh"):
                        high52w = round(float(fi["yearHigh"]), 2)
                    if fi.get("yearLow"):
                        low52w = round(float(fi["yearLow"]), 2)
            except Exception:
                pass

            try:
                info = ticker.info or {}
                if info.get("trailingPE"):
                    pe_ratio = round(float(info["trailingPE"]), 2)
                elif info.get("forwardPE"):
                    pe_ratio = round(float(info["forwardPE"]), 2)
                if not market_cap_str and info.get("marketCap"):
                    market_cap_str = self._format_market_cap(info["marketCap"])
                if info.get("fiftyTwoWeekHigh"):
                    high52w = round(float(info["fiftyTwoWeekHigh"]), 2)
                if info.get("fiftyTwoWeekLow"):
                    low52w = round(float(info["fiftyTwoWeekLow"]), 2)
                sector = info.get("sector") or info.get("industry")
                long_name = info.get("longName") or info.get("shortName")
                summary = info.get("longBusinessSummary")
            except Exception:
                pass
        except Exception as exc:
            logger.debug("yfinance fundamentals lookup skipped for %s: %s", norm_sym, exc)

        short_sym = norm_sym.replace(".NS", "").replace(".BO", "")
        price_val = (quote or {}).get("price") or (closes[-1] if closes else None)
        if price_val is None:
            return None

        profile = {
            "symbol": short_sym,
            "full_symbol": norm_sym,
            "name": long_name or (quote or {}).get("name") or COMPANY_NAMES.get(norm_sym, short_sym),
            "exchange": (quote or {}).get("exchange") or "NSE",
            "sector": sector,
            "price": round(float(price_val), 2),
            "change24h": round(float((quote or {}).get("change") or 0.0), 2),
            "changePercent": round(float((quote or {}).get("change_percent") or 0.0), 2),
            "isUp": float((quote or {}).get("change") or 0.0) >= 0,
            "marketCap": market_cap_str,
            "peRatio": pe_ratio,
            "high52w": high52w,
            "low52w": low52w,
            "volume": (quote or {}).get("volume"),
            "description": summary,
            "history": history,
            "indicators": tech,
            "is_live": True,
        }

        self._profile_cache[norm_sym] = profile
        self._profile_timestamps[norm_sym] = now
        return profile

    def get_universe_snapshots(
        self, symbols: Optional[List[str]] = None, force_refresh: bool = False
    ) -> List[Dict[str, Any]]:
        """Fetch live quotes + technicals + fundamentals for all tracked NSE universe symbols."""
        target_symbols = symbols if symbols else DEFAULT_NSE_SYMBOLS
        normalized = [self.normalize_symbol(s) for s in target_symbols]
        results: Dict[str, Dict[str, Any]] = {}

        with ThreadPoolExecutor(max_workers=min(len(normalized), 6)) as executor:
            futures = {
                executor.submit(self.get_stock_profile, sym, force_refresh): sym
                for sym in normalized
            }
            for fut in as_completed(futures):
                sym = futures[fut]
                try:
                    prof = fut.result()
                    if prof:
                        results[sym] = prof
                except Exception as exc:
                    logger.debug("Universe snapshot failed for %s: %s", sym, exc)

        return [results[s] for s in normalized if s in results]


