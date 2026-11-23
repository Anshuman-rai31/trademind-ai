"""Feature engineering: strictly causal technical indicators.

Every indicator in this module uses only information available at or before
the current timestamp. Concretely:

* Rolling windows use ``pandas.rolling(window)`` which looks *backwards* and
  never uses ``center=True``.
* Exponential moving averages use ``ewm(adjust=False)`` which is a recursive
  (causal) filter.
* Returns use ``shift(1)`` (past close), never ``shift(-1)`` (future close).

This guarantees no look-ahead leakage: a feature value at time ``t`` is a
function of the bar series up to and including ``t`` only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from trademind.data.models import FeatureMatrix


class FeatureEngineer:
    """Computes a fixed, causal set of technical indicators from OHLCV bars."""

    def __init__(
        self,
        sma_windows: tuple[int, ...] = (10, 20, 50),
        rsi_window: int = 14,
        macd_fast: int = 12,
        macd_slow: int = 26,
        macd_signal: int = 9,
        bollinger_window: int = 20,
        bollinger_k: float = 2.0,
        atr_window: int = 14,
        roc_window: int = 10,
    ) -> None:
        self.sma_windows = sma_windows
        self.rsi_window = rsi_window
        self.macd_fast = macd_fast
        self.macd_slow = macd_slow
        self.macd_signal = macd_signal
        self.bollinger_window = bollinger_window
        self.bollinger_k = bollinger_k
        self.atr_window = atr_window
        self.roc_window = roc_window

    def transform(self, bars: pd.DataFrame, include_target: bool = True) -> FeatureMatrix:
        """Compute features for a chronologically-ordered OHLCV DataFrame.

        Args:
            bars: DataFrame with a DatetimeIndex and columns
                ``open, high, low, close, volume`` sorted ascending by index.
            include_target: when True, attach the next-bar log return as the
                supervised target. The target itself is aligned to the current
                bar (i.e. it represents the *future* return used only as the
                label, never as a feature).

        Returns:
            A :class:`FeatureMatrix` with features and optional target.
        """
        if not isinstance(bars.index, pd.DatetimeIndex):
            raise TypeError("bars must be indexed by a DatetimeIndex")
        if bars.index.is_monotonic_decreasing:
            raise ValueError("bars must be sorted ascending by timestamp (chronological).")

        close = bars["close"]
        high = bars["high"]
        low = bars["low"]
        volume = bars["volume"]

        features = pd.DataFrame(index=bars.index)

        # --- Log return (causal: uses previous close) ---
        features["log_return"] = np.log(close / close.shift(1))

        # --- Simple moving averages (causal rolling mean) ---
        for w in self.sma_windows:
            sma = close.rolling(window=w).mean()
            features[f"sma_{w}"] = sma
            features[f"sma_{w}_ratio"] = close / sma  # price relative to SMA

        # --- RSI (causal rolling gain/loss) ---
        delta = close.diff()  # close[t] - close[t-1]
        gain = delta.clip(lower=0.0)
        loss = -delta.clip(upper=0.0)
        avg_gain = gain.rolling(window=self.rsi_window).mean()
        avg_loss = loss.rolling(window=self.rsi_window).mean()
        rs = avg_gain / avg_loss.replace(0.0, np.nan)
        features["rsi"] = 100.0 - (100.0 / (1.0 + rs))

        # --- MACD (causal EWMA difference) ---
        ema_fast = close.ewm(span=self.macd_fast, adjust=False).mean()
        ema_slow = close.ewm(span=self.macd_slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=self.macd_signal, adjust=False).mean()
        features["macd"] = macd_line
        features["macd_signal"] = signal_line
        features["macd_hist"] = macd_line - signal_line

        # --- Bollinger Bands (causal rolling mean/std) ---
        sma_bb = close.rolling(window=self.bollinger_window).mean()
        std_bb = close.rolling(window=self.bollinger_window).std()
        upper = sma_bb + self.bollinger_k * std_bb
        lower = sma_bb - self.bollinger_k * std_bb
        features["bb_upper"] = upper
        features["bb_lower"] = lower
        features["bb_width"] = (upper - lower) / sma_bb
        features["bb_pct"] = (close - lower) / (upper - lower)

        # --- ATR (causal true-range rolling mean) ---
        prev_close = close.shift(1)
        tr = pd.concat(
            [
                (high - low),
                (high - prev_close).abs(),
                (low - prev_close).abs(),
            ],
            axis=1,
        ).max(axis=1)
        features["atr"] = tr.rolling(window=self.atr_window).mean()
        features["atr_pct"] = features["atr"] / close

        # --- Rate of change (causal) ---
        features["roc"] = (close - close.shift(self.roc_window)) / close.shift(self.roc_window)

        # --- Volume features (causal) ---
        features["volume_sma"] = volume.rolling(window=20).mean()
        features["volume_ratio"] = volume / features["volume_sma"]

        # Drop the warmup rows where indicators are not yet defined.
        features = features.dropna()

        target: pd.Series | None = None
        if include_target:
            # Target is the next-bar log return, aligned to the *current* bar.
            target = np.log(close / close.shift(1)).shift(-1)
            target = target.reindex(features.index)
            target = target.dropna()
            # Keep only rows where both features and target are valid.
            features = features.loc[target.index]

        return FeatureMatrix(features=features, target=target)

    def feature_names(self) -> list[str]:
        """Return the ordered list of feature names this engineer produces."""
        names: list[str] = ["log_return"]
        for w in self.sma_windows:
            names += [f"sma_{w}", f"sma_{w}_ratio"]
        names += ["rsi", "macd", "macd_signal", "macd_hist"]
        names += ["bb_upper", "bb_lower", "bb_width", "bb_pct", "atr", "atr_pct", "roc"]
        names += ["volume_sma", "volume_ratio"]
        return names
