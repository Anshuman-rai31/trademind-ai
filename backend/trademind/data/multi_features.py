"""Multi-asset feature engineering.

Extends the single-asset :class:`~trademind.data.features.FeatureEngineer`
with features that require data from multiple assets:

Per-asset features (causal, strictly backward-looking):
  * ``{sym}_log_return``        — bar-over-bar log return
  * ``{sym}_rolling_vol_{w}``   — rolling annualised realised volatility
  * ``{sym}_rsi``               — 14-bar Relative Strength Index (0–100)
  * ``{sym}_momentum_{w}``      — risk-adjusted momentum (mean return / vol)
  * ``{sym}_volume_change``     — log change in volume vs prior bar

Cross-asset features (causal):
  * ``{sym_a}__{sym_b}_corr_{w}`` — rolling Pearson correlation of log returns

Optional order-book features via :class:`OrderBookAdapter`:
  * ``{sym}_spread``            — bid-ask spread (proxy when no real LOB)
  * ``{sym}_depth_imbalance``   — (bid_depth - ask_depth) / total depth (proxy)

All proxy features are labelled with a ``_PROXY`` flag in their metadata and
must be tagged in :attr:`MultiAssetFeatureMatrix.proxy_features`.

Normalisation
-------------
Call :meth:`MultiAssetFeatureEngineer.fit` on the training split to compute
per-column mean/std. Then pass those to :meth:`transform` for validation and
test splits. This prevents any training-window statistics from leaking future
information into the model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

if TYPE_CHECKING:  # pragma: no cover
    from trademind.data.orderbook import OrderBookAdapter

_BARS_PER_YEAR = 252.0


# ------------------------------------------------------------------ #
# Output container
# ------------------------------------------------------------------ #

@dataclass
class MultiAssetFeatureMatrix:
    """Feature matrix for a multi-asset universe.

    Attributes:
        features: wide DataFrame indexed by date, one column per feature.
        symbols: tuple of asset symbols present.
        proxy_features: list of column names that are computed from proxy
            (simulated) order-book data, not real LOB feeds.
        norm_mean: per-column mean computed on the *training* split; ``None``
            until :meth:`MultiAssetFeatureEngineer.fit` is called.
        norm_std: per-column std computed on the *training* split; ``None``
            until :meth:`MultiAssetFeatureEngineer.fit` is called.
    """

    features: pd.DataFrame
    symbols: tuple[str, ...]
    proxy_features: list[str] = field(default_factory=list)
    norm_mean: pd.Series | None = None
    norm_std: pd.Series | None = None

    @property
    def is_normalised(self) -> bool:
        return self.norm_mean is not None

    def normalised(self) -> pd.DataFrame:
        """Return a copy of ``features`` normalised by the fitted stats.

        Raises ``RuntimeError`` if :meth:`MultiAssetFeatureEngineer.fit`
        has not been called yet.
        """
        if self.norm_mean is None or self.norm_std is None:
            raise RuntimeError(
                "Call MultiAssetFeatureEngineer.fit(train_data) before normalising."
            )
        std = self.norm_std.copy()
        std[std < 1e-8] = 1.0  # guard against zero-variance columns
        return (self.features - self.norm_mean) / std


# ------------------------------------------------------------------ #
# Main engineer
# ------------------------------------------------------------------ #

class MultiAssetFeatureEngineer:
    """Computes per-asset and cross-asset features for a universe of symbols.

    Args:
        vol_windows: rolling windows (in bars) for realised volatility.
        momentum_windows: windows for risk-adjusted momentum.
        corr_windows: windows for cross-asset return correlation.
        rsi_window: RSI period.
        orderbook_adapter: optional :class:`OrderBookAdapter` for spread /
            depth features. When ``None`` no order-book features are added.
    """

    def __init__(
        self,
        vol_windows: tuple[int, ...] = (10, 21),
        momentum_windows: tuple[int, ...] = (10, 21),
        corr_windows: tuple[int, ...] = (21, 63),
        rsi_window: int = 14,
        orderbook_adapter: "OrderBookAdapter | None" = None,
    ) -> None:
        self.vol_windows = vol_windows
        self.momentum_windows = momentum_windows
        self.corr_windows = corr_windows
        self.rsi_window = rsi_window
        self.orderbook_adapter = orderbook_adapter

        # Fitted normalisation stats (populated by fit()).
        self._norm_mean: pd.Series | None = None
        self._norm_std: pd.Series | None = None

    # ------------------------------------------------------------------ #
    # Normalisation (training-window only)
    # ------------------------------------------------------------------ #

    def fit(self, train_features: pd.DataFrame) -> "MultiAssetFeatureEngineer":
        """Compute mean / std from the *training* window.

        Must be called on the training split *only*. The resulting stats are
        then used to normalise validation and test data via :meth:`transform`.

        Returns ``self`` for method chaining.
        """
        self._norm_mean = train_features.mean()
        self._norm_std = train_features.std()
        return self

    def normalise(self, features: pd.DataFrame) -> pd.DataFrame:
        """Normalise *features* using the training-window stats.

        Raises ``RuntimeError`` if :meth:`fit` has not been called.
        """
        if self._norm_mean is None or self._norm_std is None:
            raise RuntimeError(
                "Call fit(train_features) before normalise()."
            )
        std = self._norm_std.copy()
        std[std < 1e-8] = 1.0
        return (features - self._norm_mean) / std

    # ------------------------------------------------------------------ #
    # Core transform
    # ------------------------------------------------------------------ #

    def transform(
        self,
        universe: dict[str, pd.DataFrame],
        drop_warmup: bool = True,
        normalise: bool = False,
    ) -> MultiAssetFeatureMatrix:
        """Compute all features for every symbol in *universe*.

        Args:
            universe: ``{symbol: OHLCV DataFrame}`` — must be pre-aligned to a
                common date index (use
                :meth:`~trademind.data.universe.UniverseDownloader.aligned_closes`
                then rebuild per-asset DataFrames, or ensure common dates).
            drop_warmup: when ``True``, drop the initial rows where any
                rolling indicator is NaN.
            normalise: when ``True``, normalise using training-window stats.
                :meth:`fit` must have been called first.

        Returns:
            :class:`MultiAssetFeatureMatrix` with all computed features.
        """
        symbols = tuple(universe.keys())
        frames: list[pd.DataFrame] = []
        proxy_cols: list[str] = []

        for sym, bars in universe.items():
            per_asset = self._per_asset(sym, bars)
            frames.append(per_asset)
            if self.orderbook_adapter is not None:
                ob, ob_proxy = self.orderbook_adapter.compute(sym, bars)
                frames.append(ob)
                if ob_proxy:
                    proxy_cols.extend(ob.columns.tolist())

        # Cross-asset correlation (requires all symbols).
        cross = self._cross_asset(universe)
        frames.append(cross)

        combined = pd.concat(frames, axis=1)
        if drop_warmup:
            combined = combined.dropna()

        if normalise:
            combined = self.normalise(combined)

        return MultiAssetFeatureMatrix(
            features=combined,
            symbols=symbols,
            proxy_features=proxy_cols,
            norm_mean=self._norm_mean,
            norm_std=self._norm_std,
        )

    # ------------------------------------------------------------------ #
    # Per-asset features
    # ------------------------------------------------------------------ #

    def _per_asset(self, sym: str, bars: pd.DataFrame) -> pd.DataFrame:
        close = bars["close"]
        volume = bars["volume"] if "volume" in bars.columns else pd.Series(
            np.nan, index=bars.index
        )
        out = pd.DataFrame(index=bars.index)

        # Log return (causal: uses previous close).
        log_ret = np.log(close / close.shift(1))
        out[f"{sym}_log_return"] = log_ret

        # Rolling annualised realised volatility.
        for w in self.vol_windows:
            out[f"{sym}_rolling_vol_{w}"] = (
                log_ret.rolling(w).std() * np.sqrt(_BARS_PER_YEAR)
            )

        # RSI (causal rolling gain/loss).
        out[f"{sym}_rsi"] = _rsi(close, self.rsi_window)

        # Risk-adjusted momentum: mean(log_ret, w) / std(log_ret, w).
        for w in self.momentum_windows:
            roll_mean = log_ret.rolling(w).mean()
            roll_std = log_ret.rolling(w).std()
            out[f"{sym}_momentum_{w}"] = roll_mean / roll_std.replace(0.0, np.nan)

        # Volume change: log change vs prior bar.
        out[f"{sym}_volume_change"] = np.log(
            volume.clip(lower=1e-9) / volume.shift(1).clip(lower=1e-9)
        )

        return out

    # ------------------------------------------------------------------ #
    # Cross-asset features
    # ------------------------------------------------------------------ #

    def _cross_asset(self, universe: dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Rolling Pearson correlation between each pair of log-return series."""
        syms = list(universe.keys())
        log_rets = {
            sym: np.log(df["close"] / df["close"].shift(1))
            for sym, df in universe.items()
        }
        out_frames: list[pd.DataFrame] = []
        pairs_seen: set[frozenset[str]] = set()

        for i, s_a in enumerate(syms):
            for s_b in syms[i + 1:]:
                pair = frozenset({s_a, s_b})
                if pair in pairs_seen:
                    continue
                pairs_seen.add(pair)
                ret_a = log_rets[s_a]
                ret_b = log_rets[s_b]
                # Align on a common index.
                both = pd.concat([ret_a, ret_b], axis=1, join="inner")
                both.columns = [s_a, s_b]
                for w in self.corr_windows:
                    col = f"{s_a}__{s_b}_corr_{w}"
                    corr = both[s_a].rolling(w).corr(both[s_b])
                    out_frames.append(corr.rename(col).to_frame())

        if not out_frames:
            return pd.DataFrame(index=next(iter(universe.values())).index)

        return pd.concat(out_frames, axis=1)


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

def _rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """Causal RSI using a rolling mean of gains and losses."""
    delta = close.diff()
    gain = delta.clip(lower=0.0).rolling(window).mean()
    loss = (-delta.clip(upper=0.0)).rolling(window).mean()
    rs = gain / loss.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))
