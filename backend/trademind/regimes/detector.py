"""Market-regime detector.

Classifies the current market into one of four regimes based on a rolling
200-bar SMA trend filter and a 20-bar realised-volatility percentile.

Regimes
-------
BULL_LOW_VOL   : price above SMA-200, vol in lower 50th pct
BULL_HIGH_VOL  : price above SMA-200, vol in upper 50th pct
BEAR_LOW_VOL   : price below SMA-200, vol in lower 50th pct
BEAR_HIGH_VOL  : price below SMA-200, vol in upper 50th pct
UNKNOWN        : insufficient data (fewer than 200 bars)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd


class RegimeLabel(str, Enum):
    # Rule-based labels (original SMA-200 + vol-percentile detector)
    BULL_LOW_VOL = "bull_low_vol"
    BULL_HIGH_VOL = "bull_high_vol"
    BEAR_LOW_VOL = "bear_low_vol"
    BEAR_HIGH_VOL = "bear_high_vol"
    # ML-derived labels (K-Means / HMM clustering + semantic assignment)
    TRENDING = "trending"
    RANGE_BOUND = "range_bound"
    HIGH_VOLATILITY = "high_volatility"
    # Fallback
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class RegimeResult:
    label: RegimeLabel
    confidence: float          # 0–1 heuristic confidence score
    sma_200: float | None
    realised_vol: float | None # 20-bar annualised vol
    trend: str                 # "bullish" | "bearish" | "unknown"


class RegimeDetector:
    """Classifies the market regime for a close-price series."""

    SMA_WINDOW = 200
    VOL_WINDOW = 20
    BARS_PER_YEAR = 252

    def detect(self, closes: pd.Series) -> RegimeResult:
        """Detect the current regime from a close-price series.

        Args:
            closes: chronologically sorted Series of closing prices.

        Returns:
            :class:`RegimeResult` describing the latest bar's regime.
        """
        if len(closes) < self.VOL_WINDOW + 1:
            return RegimeResult(
                label=RegimeLabel.UNKNOWN,
                confidence=0.0,
                sma_200=None,
                realised_vol=None,
                trend="unknown",
            )

        latest_close = float(closes.iloc[-1])
        log_ret = np.log(closes / closes.shift(1)).dropna()

        # 20-bar realised vol (annualised).
        recent_vol = float(log_ret.iloc[-self.VOL_WINDOW:].std() * np.sqrt(self.BARS_PER_YEAR))

        # SMA-200 trend filter.
        if len(closes) >= self.SMA_WINDOW:
            sma_200 = float(closes.iloc[-self.SMA_WINDOW:].mean())
            trend = "bullish" if latest_close > sma_200 else "bearish"
        else:
            sma_200 = float(closes.mean())
            trend = "bullish" if latest_close > sma_200 else "bearish"

        # Vol regime: compare against 50th percentile of full history.
        all_rolling_vol = (
            log_ret.rolling(self.VOL_WINDOW)
            .std()
            .dropna()
            * np.sqrt(self.BARS_PER_YEAR)
        )
        vol_threshold = float(all_rolling_vol.median()) if len(all_rolling_vol) else recent_vol
        high_vol = recent_vol >= vol_threshold

        # Confidence: how far price is from SMA (% distance), capped at 1.
        pct_from_sma = abs(latest_close - sma_200) / sma_200 if sma_200 else 0.0
        confidence = float(min(pct_from_sma * 10, 1.0))  # 10% away → full confidence

        if trend == "bullish" and not high_vol:
            label = RegimeLabel.BULL_LOW_VOL
        elif trend == "bullish" and high_vol:
            label = RegimeLabel.BULL_HIGH_VOL
        elif trend == "bearish" and not high_vol:
            label = RegimeLabel.BEAR_LOW_VOL
        else:
            label = RegimeLabel.BEAR_HIGH_VOL

        return RegimeResult(
            label=label,
            confidence=confidence,
            sma_200=sma_200,
            realised_vol=recent_vol,
            trend=trend,
        )
