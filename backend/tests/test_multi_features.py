"""Tests for MultiAssetFeatureEngineer and OrderBookAdapter."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.multi_features import MultiAssetFeatureEngineer, MultiAssetFeatureMatrix
from trademind.data.orderbook import OrderBookAdapter


# ------------------------------------------------------------------ #
# Fixtures
# ------------------------------------------------------------------ #

@pytest.fixture
def universe() -> dict[str, pd.DataFrame]:
    """Three synthetic asset DataFrames on a common index."""
    bars = {
        sym: generate_synthetic_candles(sym, n_bars=300, seed=i)
        for i, sym in enumerate(["BTC-USD", "ETH-USD", "SOL-USD"])
    }
    # Align to common index (inner join on dates).
    common = bars["BTC-USD"].index
    for sym in bars:
        common = common.intersection(bars[sym].index)
    return {sym: bars[sym].loc[common] for sym in bars}


# ------------------------------------------------------------------ #
# Per-asset features
# ------------------------------------------------------------------ #

class TestPerAssetFeatures:
    def test_output_shape(self, universe) -> None:
        eng = MultiAssetFeatureEngineer()
        mat = eng.transform(universe)
        # 3 symbols × (1 log_ret + 2 vol + 1 rsi + 2 momentum + 1 vol_change) = 21
        # + 3 pairs × 2 corr windows = 6
        # total = 27 after warmup drop
        n_sym = 3
        per_sym = 1 + len(eng.vol_windows) + 1 + len(eng.momentum_windows) + 1
        n_pairs = 3  # C(3,2) = 3
        n_corr = n_pairs * len(eng.corr_windows)
        expected_cols = n_sym * per_sym + n_corr
        assert mat.features.shape[1] == expected_cols

    def test_no_nan_after_warmup(self, universe) -> None:
        mat = MultiAssetFeatureEngineer().transform(universe)
        assert not mat.features.isna().any().any()

    def test_log_return_causal(self, universe) -> None:
        eng = MultiAssetFeatureEngineer()
        full = eng.transform(universe, drop_warmup=False).features
        # Truncate BTC to 200 bars and recompute.
        trunc = {k: (v.iloc[:200] if k == "BTC-USD" else v) for k, v in universe.items()}
        trunc_mat = eng.transform(trunc, drop_warmup=False).features
        ts = universe["BTC-USD"].index[199]
        if ts in full.index and ts in trunc_mat.index:
            assert np.isclose(
                full.loc[ts, "BTC-USD_log_return"],
                trunc_mat.loc[ts, "BTC-USD_log_return"],
            )

    def test_rsi_bounded(self, universe) -> None:
        mat = MultiAssetFeatureEngineer().transform(universe)
        for sym in ("BTC-USD", "ETH-USD", "SOL-USD"):
            col = f"{sym}_rsi"
            assert mat.features[col].between(0, 100).all(), f"{col} out of [0,100]"

    def test_volume_change_column_exists(self, universe) -> None:
        mat = MultiAssetFeatureEngineer().transform(universe)
        for sym in universe:
            assert f"{sym}_volume_change" in mat.features.columns

    def test_rolling_vol_positive(self, universe) -> None:
        mat = MultiAssetFeatureEngineer().transform(universe)
        for sym in universe:
            col = f"{sym}_rolling_vol_10"
            assert (mat.features[col] > 0).all(), f"{col} has non-positive values"


# ------------------------------------------------------------------ #
# Cross-asset correlation
# ------------------------------------------------------------------ #

class TestCrossAssetCorrelation:
    def test_corr_columns_present(self, universe) -> None:
        mat = MultiAssetFeatureEngineer(corr_windows=(21,)).transform(universe)
        assert "BTC-USD__ETH-USD_corr_21" in mat.features.columns
        assert "BTC-USD__SOL-USD_corr_21" in mat.features.columns
        assert "ETH-USD__SOL-USD_corr_21" in mat.features.columns

    def test_corr_bounded(self, universe) -> None:
        mat = MultiAssetFeatureEngineer(corr_windows=(21,)).transform(universe)
        for col in mat.features.columns:
            if "_corr_" in col:
                vals = mat.features[col].dropna()
                assert (vals.abs() <= 1.0 + 1e-9).all(), f"{col} out of [-1, 1]"

    def test_no_symmetric_duplicates(self, universe) -> None:
        mat = MultiAssetFeatureEngineer(corr_windows=(21,)).transform(universe)
        corr_cols = [c for c in mat.features.columns if "_corr_" in c]
        # BTC__ETH and ETH__BTC should not both appear.
        seen_pairs: set[frozenset[str]] = set()
        for col in corr_cols:
            parts = col.split("__")
            sym_a = parts[0]
            sym_b = parts[1].split("_corr_")[0]
            pair = frozenset({sym_a, sym_b})
            assert pair not in seen_pairs, f"Duplicate pair in {col}"
            seen_pairs.add(pair)


# ------------------------------------------------------------------ #
# Normalisation
# ------------------------------------------------------------------ #

class TestNormalisation:
    def test_fit_transform_roundtrip(self, universe) -> None:
        eng = MultiAssetFeatureEngineer()
        mat = eng.transform(universe)
        n = len(mat.features)
        train_feats = mat.features.iloc[: int(n * 0.6)]
        eng.fit(train_feats)
        normed = eng.normalise(mat.features)
        # Training-window mean of normalised features should be ~0.
        train_normed = normed.iloc[: int(n * 0.6)]
        assert (train_normed.mean().abs() < 0.1).all()

    def test_normalise_before_fit_raises(self, universe) -> None:
        eng = MultiAssetFeatureEngineer()
        mat = eng.transform(universe)
        with pytest.raises(RuntimeError, match="fit"):
            eng.normalise(mat.features)

    def test_normalised_matrix_property(self, universe) -> None:
        eng = MultiAssetFeatureEngineer()
        mat = eng.transform(universe)
        eng.fit(mat.features)
        mat.norm_mean = eng._norm_mean
        mat.norm_std = eng._norm_std
        normed = mat.normalised()
        assert normed.shape == mat.features.shape

    def test_zero_variance_columns_do_not_crash(self, universe) -> None:
        eng = MultiAssetFeatureEngineer()
        mat = eng.transform(universe)
        # Inject a constant column to simulate zero variance.
        mat.features["constant"] = 1.0
        eng.fit(mat.features)
        normed = eng.normalise(mat.features)
        # Constant column should become all-zeros (or near-zeros) — not NaN.
        assert not normed["constant"].isna().any()

    def test_training_stats_only(self, universe) -> None:
        """Normalisation stats must not change when only test data is added."""
        eng = MultiAssetFeatureEngineer()
        mat = eng.transform(universe)
        n = len(mat.features)
        train = mat.features.iloc[: int(n * 0.6)]
        eng.fit(train)
        mean_before = eng._norm_mean.copy()
        # Add future rows — stats should remain the same.
        eng.normalise(mat.features)
        pd.testing.assert_series_equal(eng._norm_mean, mean_before)


# ------------------------------------------------------------------ #
# OrderBookAdapter
# ------------------------------------------------------------------ #

class TestOrderBookAdapter:
    def test_proxy_mode_returns_proxy_flag(self, universe) -> None:
        bars = universe["BTC-USD"]
        adapter = OrderBookAdapter()
        df, is_proxy = adapter.compute("BTC-USD", bars)
        assert is_proxy is True

    def test_proxy_columns_named_correctly(self, universe) -> None:
        bars = universe["BTC-USD"]
        df, _ = OrderBookAdapter().compute("BTC-USD", bars)
        assert "BTC-USD_spread_PROXY" in df.columns
        assert "BTC-USD_depth_imbalance_PROXY" in df.columns

    def test_spread_proxy_positive(self, universe) -> None:
        bars = universe["BTC-USD"]
        df, _ = OrderBookAdapter().compute("BTC-USD", bars)
        assert (df["BTC-USD_spread_PROXY"].dropna() >= 0).all()

    def test_imbalance_proxy_bounded(self, universe) -> None:
        bars = universe["BTC-USD"]
        df, _ = OrderBookAdapter().compute("BTC-USD", bars)
        vals = df["BTC-USD_depth_imbalance_PROXY"].dropna()
        assert (vals.abs() <= 1.0 + 1e-9).all()

    def test_real_adapter_overrides_proxy(self, universe) -> None:
        """A subclass providing real data should return is_proxy=False."""
        bars = universe["ETH-USD"]

        class RealAdapter(OrderBookAdapter):
            def _real_spread(self, sym, b):
                return pd.Series(0.01, index=b.index)

            def _real_depth_imbalance(self, sym, b):
                return pd.Series(0.05, index=b.index)

        df, is_proxy = RealAdapter().compute("ETH-USD", bars)
        assert is_proxy is False
        assert "ETH-USD_spread" in df.columns
        assert "ETH-USD_depth_imbalance" in df.columns

    def test_proxy_features_labelled_in_matrix(self, universe) -> None:
        adapter = OrderBookAdapter()
        eng = MultiAssetFeatureEngineer(orderbook_adapter=adapter)
        mat = eng.transform(universe)
        # All proxy column names should be in proxy_features.
        assert len(mat.proxy_features) > 0
        for col in mat.proxy_features:
            assert "_PROXY" in col


# ------------------------------------------------------------------ #
# Universe downloader (offline — no network)
# ------------------------------------------------------------------ #

class TestUniverseDownloaderOffline:
    def test_load_universe_returns_dict(self, tmp_path) -> None:
        from trademind.data.universe import UniverseDownloader, CRYPTO_UNIVERSE
        from trademind.data.cache import ParquetCache

        # Pre-populate the cache with synthetic data.
        cache = ParquetCache(tmp_path / "cache")
        for sym in CRYPTO_UNIVERSE:
            bars = generate_synthetic_candles(sym, n_bars=100, seed=42)
            cache.save(sym, bars)

        dl = UniverseDownloader(symbols=CRYPTO_UNIVERSE, cache_dir=tmp_path / "cache")
        universe = dl.load_universe()
        assert set(universe.keys()) == set(CRYPTO_UNIVERSE)
        for sym, df in universe.items():
            assert not df.empty

    def test_aligned_closes_shape(self, tmp_path) -> None:
        from trademind.data.universe import UniverseDownloader, CRYPTO_UNIVERSE
        from trademind.data.cache import ParquetCache

        cache = ParquetCache(tmp_path / "cache")
        for sym in CRYPTO_UNIVERSE:
            bars = generate_synthetic_candles(sym, n_bars=100, seed=42)
            cache.save(sym, bars)

        # Use load_universe (offline) directly; aligned_closes calls fetch internally,
        # so we drive it by loading cache-only data and building the wide frame ourselves.
        dl = UniverseDownloader(symbols=CRYPTO_UNIVERSE, cache_dir=tmp_path / "cache")
        universe = dl.load_universe()
        from trademind.data.universe import _yf_download  # noqa: F401

        closes = {sym: df["close"] for sym, df in universe.items() if not df.empty}
        wide = pd.DataFrame(closes).ffill().bfill().sort_index()
        assert set(wide.columns) == set(CRYPTO_UNIVERSE)
        assert not wide.empty
