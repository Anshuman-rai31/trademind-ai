"""Order-book feature adapter.

Provides :class:`OrderBookAdapter`, which adds ``spread`` and
``depth_imbalance`` features to a bar DataFrame.

**When real Level-2 / LOB data is available**, subclass
:class:`OrderBookAdapter` and override :meth:`_real_spread` and
:meth:`_real_depth_imbalance` to return actual bid/ask series.

**When no real LOB data is available** (the default), all features are
computed as *proxies* from OHLCV data:

* ``spread``          — ``(high - low) / close``  (intraday range as a
  fraction of close; a rough proxy for the effective bid-ask spread).
* ``depth_imbalance`` — ``(close - open) / (high - low)``  (normalised
  close position within the bar; a rough proxy for which side the order
  book is heavier on).

Both proxies are labelled with the suffix ``_PROXY`` in the returned
column names and collected in the ``proxy_features`` list of
:class:`~trademind.data.multi_features.MultiAssetFeatureMatrix`.

Usage::

    adapter = OrderBookAdapter()            # proxy mode
    features_df, is_proxy = adapter.compute("BTC-USD", bars)

    class MyRealAdapter(OrderBookAdapter):
        def _real_spread(self, symbol, bars): ...
        def _real_depth_imbalance(self, symbol, bars): ...

    real_adapter = MyRealAdapter()
    features_df, is_proxy = real_adapter.compute("BTC-USD", bars)
    # is_proxy == False when real implementations are provided
"""

from __future__ import annotations

import numpy as np
import pandas as pd


class OrderBookAdapter:
    """Computes spread and depth-imbalance features for a single asset.

    Override :meth:`_real_spread` and :meth:`_real_depth_imbalance` in a
    subclass when real LOB data is available.
    """

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def compute(
        self, symbol: str, bars: pd.DataFrame
    ) -> tuple[pd.DataFrame, bool]:
        """Compute order-book features for *symbol*.

        Returns:
            ``(features_df, is_proxy)`` — ``is_proxy`` is ``True`` when the
            values are derived from OHLCV proxies, ``False`` when sourced from
            real LOB data.
        """
        real_spread = self._real_spread(symbol, bars)
        real_imbalance = self._real_depth_imbalance(symbol, bars)

        if real_spread is not None and real_imbalance is not None:
            df = pd.DataFrame(
                {
                    f"{symbol}_spread": real_spread,
                    f"{symbol}_depth_imbalance": real_imbalance,
                },
                index=bars.index,
            )
            return df, False

        # Fall back to OHLCV proxies.
        df = self._proxy_features(symbol, bars)
        return df, True

    def is_proxy_mode(self, symbol: str, bars: pd.DataFrame) -> bool:
        """Return ``True`` if this adapter will use proxy data for *symbol*."""
        return (
            self._real_spread(symbol, bars) is None
            or self._real_depth_imbalance(symbol, bars) is None
        )

    # ------------------------------------------------------------------ #
    # Override in subclasses for real LOB data
    # ------------------------------------------------------------------ #

    def _real_spread(
        self, symbol: str, bars: pd.DataFrame
    ) -> pd.Series | None:  # pragma: no cover
        """Return a Series of bid-ask spreads aligned to *bars.index*, or None.

        Override in a subclass when real L2 data is available.
        """
        return None

    def _real_depth_imbalance(
        self, symbol: str, bars: pd.DataFrame
    ) -> pd.Series | None:  # pragma: no cover
        """Return a Series of depth imbalances aligned to *bars.index*, or None.

        Override in a subclass when real L2 data is available.
        """
        return None

    # ------------------------------------------------------------------ #
    # Proxy computation (OHLCV-derived)
    # ------------------------------------------------------------------ #

    def _proxy_features(self, symbol: str, bars: pd.DataFrame) -> pd.DataFrame:
        """Compute OHLCV-proxy approximations of spread and depth imbalance.

        Column names are suffixed with ``_PROXY`` to make the data-source
        explicit to downstream consumers.

        Formulae
        --------
        ``spread_PROXY``
            ``(high - low) / close`` — proportional intraday range; correlates
            with the effective bid-ask spread in many empirical studies.

        ``depth_imbalance_PROXY``
            ``(close - open) / (high - low + ε)`` — where the bar closes
            relative to its range. Positive → bullish pressure (proxy for
            bid-side depth dominating); negative → bearish.
        """
        high = bars["high"]
        low = bars["low"]
        close = bars["close"]
        open_ = bars["open"]

        spread = (high - low) / close.replace(0.0, np.nan)

        hl_range = (high - low).replace(0.0, np.nan)
        imbalance = (close - open_) / hl_range
        imbalance = imbalance.clip(-1.0, 1.0)

        return pd.DataFrame(
            {
                f"{symbol}_spread_PROXY": spread,
                f"{symbol}_depth_imbalance_PROXY": imbalance,
            },
            index=bars.index,
        )
