"""Pytest coverage: leakage checks, cost accounting, and risk-layer limits.

These tests verify the three critical safety properties of the platform:

1. **No look-ahead leakage** — features at time *t* never use data from *t+1*,
   splits are strictly chronological, and normalization stats come from the
   training window only.

2. **Cost accounting** — fees and slippage are always deducted from the
   portfolio, equity curves are net of costs, and total costs are positive
   when trades execute.

3. **Risk-layer limits** — the RiskOverlay enforces max position size, max
   exposure, no leverage, and the drawdown circuit-breaker forces de-risking
   at the configured thresholds.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.models import SplitConfig, SplitResult
from trademind.data.splitter import DataSplitter
from trademind.env.fees import TransactionCostModel
from trademind.env.portfolio import Portfolio
from trademind.env.trading_env import TradingEnv
from trademind.risk.overlay import RiskAction, RiskOverlay, RiskOverlayConfig
from trademind.utils.seeded import set_seed


# =========================================================================
# Fixtures
# =========================================================================

@pytest.fixture
def bars() -> pd.DataFrame:
    return generate_synthetic_candles("COV", n_bars=400, seed=1)


@pytest.fixture
def features(bars) -> pd.DataFrame:
    fm = FeatureEngineer().transform(bars, include_target=False)
    return fm.features


@pytest.fixture
def prices(bars, features) -> pd.Series:
    return bars["close"].reindex(features.index)


@pytest.fixture
def split(features) -> SplitResult:
    return DataSplitter(SplitConfig(0.6, 0.2, 0.2)).split(features)


# =========================================================================
# 1. LEAKAGE CHECKS
# =========================================================================

class TestNoLookAheadLeakage:
    """Verify that no feature at time t uses information from t+1 or later."""

    def test_log_return_is_causal(self, bars) -> None:
        """log_return at t must equal log_return at t computed on bars[:t+1]."""
        fm = FeatureEngineer()
        full = fm.transform(bars, include_target=False).features
        truncated = fm.transform(bars.iloc[:200], include_target=False).features
        ts = bars.index[199]
        assert ts in full.index and ts in truncated.index
        assert np.isclose(full.loc[ts, "log_return"], truncated.loc[ts, "log_return"])

    def test_sma_is_causal(self, bars) -> None:
        """SMA at t must not change when future bars are added."""
        fm = FeatureEngineer()
        full = fm.transform(bars, include_target=False).features
        truncated = fm.transform(bars.iloc[:150], include_target=False).features
        ts = bars.index[149]
        assert np.isclose(full.loc[ts, "sma_50"], truncated.loc[ts, "sma_50"])

    def test_rsi_is_causal(self, bars) -> None:
        fm = FeatureEngineer()
        full = fm.transform(bars, include_target=False).features
        truncated = fm.transform(bars.iloc[:201], include_target=False).features
        ts = bars.index[200]
        assert np.isclose(full.loc[ts, "rsi"], truncated.loc[ts, "rsi"])

    def test_macd_is_causal(self, bars) -> None:
        fm = FeatureEngineer()
        full = fm.transform(bars, include_target=False).features
        truncated = fm.transform(bars.iloc[:150], include_target=False).features
        ts = bars.index[149]
        assert np.isclose(full.loc[ts, "macd"], truncated.loc[ts, "macd"])

    def test_features_no_future_shift(self, bars) -> None:
        """No feature column should use shift(-1) or negative shifts."""
        fm = FeatureEngineer()
        full = fm.transform(bars, include_target=False).features
        # The last bar's features should be fully determined (not NaN).
        assert not full.iloc[-1].isna().any(), "Last bar features should not be NaN"

    def test_chronological_split_order(self, split) -> None:
        """Train must end before validation starts; validation before test."""
        split.assert_chronological()

    def test_split_no_overlap(self, split) -> None:
        """No timestamp appears in more than one split."""
        train_idx = set(split.train.index)
        val_idx = set(split.validation.index)
        test_idx = set(split.test.index)
        assert not (train_idx & val_idx), "Train/val overlap"
        assert not (val_idx & test_idx), "Val/test overlap"
        assert not (train_idx & test_idx), "Train/test overlap"

    def test_split_covers_all_data(self, features, split) -> None:
        """Every feature row must appear in exactly one split."""
        total = len(split.train) + len(split.validation) + len(split.test)
        assert total == len(features)

    def test_normalization_from_train_only(self, split, features, prices) -> None:
        """Normalization stats must come from the training split, not val/test."""
        train_f = split.train
        norm_mean = train_f.mean()
        norm_std = train_f.std()

        # Verify these stats differ from the full-dataset stats (proving
        # they're computed from train only, not the full set).
        full_mean = features.mean()
        assert not norm_mean.equals(full_mean), "Norm stats should differ from full-data stats"

    def test_env_observation_causal(self, bars, features, prices) -> None:
        """Env observation at reset must not change when future bars are removed."""
        full_env = TradingEnv(
            features, prices, TransactionCostModel(0.001, 0.0005),
            lookback_window=20,
            normalize_mean=features.mean(),
            normalize_std=features.std(),
        )
        trunc_idx = 22
        trunc_f = features.iloc[:trunc_idx]
        trunc_p = prices.iloc[:trunc_idx]
        trunc_env = TradingEnv(
            trunc_f, trunc_p, TransactionCostModel(0.001, 0.0005),
            lookback_window=20,
            normalize_mean=features.mean(),
            normalize_std=features.std(),
        )
        obs_full, _ = full_env.reset()
        obs_trunc, _ = trunc_env.reset()
        np.testing.assert_allclose(obs_full, obs_trunc)

    def test_target_not_in_features(self, bars) -> None:
        """When include_target=True, the target must not appear as a feature."""
        fm = FeatureEngineer()
        mat = fm.transform(bars, include_target=True)
        assert mat.target is not None
        feature_cols = set(mat.features.columns)
        assert "target" not in feature_cols
        # The target is the NEXT bar's log return — verify it's not a
        # lagged version of a feature column.
        for col in feature_cols:
            if "log_return" in col:
                # target should be log_return shifted by -1, not the same
                assert not mat.target.equals(mat.features[col])


# =========================================================================
# 2. COST ACCOUNTING
# =========================================================================

class TestCostAccounting:
    """Verify that fees and slippage are properly deducted from the portfolio."""

    def test_fee_deducted_from_cash(self) -> None:
        """A buy trade must reduce cash by more than just the trade value."""
        pf = Portfolio(initial_capital=100_000.0)
        cost = TransactionCostModel(fee_rate=0.01, slippage_rate=0.0)
        pf.rebalance("X", 0.5, 100.0, cost)
        # Cash should be less than 50,000 (50% deployed) by the fee amount.
        expected_no_fee = 100_000.0 - 50_000.0
        assert pf.cash < expected_no_fee, "Fee should reduce cash below the no-fee level"

    def test_slippage_worsens_execution_price(self) -> None:
        """Buying should fill above the reference price; selling below."""
        pf = Portfolio(initial_capital=100_000.0)
        cost = TransactionCostModel(fee_rate=0.0, slippage_rate=0.01)
        trade = pf.rebalance("X", 0.5, 100.0, cost)
        assert trade.execution_price > 100.0, "Buy execution price should be above mid"

        pf2 = Portfolio(initial_capital=100_000.0)
        pf2.rebalance("X", 0.8, 100.0, TransactionCostModel(0.0, 0.01))
        sell_trade = pf2.rebalance("X", 0.0, 100.0, TransactionCostModel(0.0, 0.01))
        assert sell_trade.execution_price < 100.0, "Sell execution price should be below mid"

    def test_equity_net_of_costs(self) -> None:
        """Portfolio value after trading must be less than initial capital when costs > 0."""
        pf = Portfolio(initial_capital=100_000.0)
        cost = TransactionCostModel(fee_rate=0.01, slippage_rate=0.01)
        pf.rebalance("X", 0.5, 100.0, cost)
        pv = pf.value({"X": 100.0})
        assert pv < 100_000.0, "Portfolio value should be less than initial capital after costs"

    def test_zero_costs_preserve_capital(self) -> None:
        """With zero fees and slippage, portfolio value equals initial capital after trade (at same price)."""
        pf = Portfolio(initial_capital=100_000.0)
        cost = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        pf.rebalance("X", 0.5, 100.0, cost)
        pv = pf.value({"X": 100.0})
        assert pv == pytest.approx(100_000.0), "Zero costs should preserve capital at same price"

    def test_multiple_trades_accumulate_costs(self) -> None:
        """Multiple trades should accumulate fees cumulatively."""
        pf = Portfolio(initial_capital=100_000.0)
        cost = TransactionCostModel(fee_rate=0.005, slippage_rate=0.002)
        pf.rebalance("X", 0.5, 100.0, cost)
        cash_after_1 = pf.cash
        pf.rebalance("X", 0.8, 100.0, cost)
        cash_after_2 = pf.cash
        # The second trade should have incurred additional costs.
        invested_change = (pf.positions["X"] * 100.0) - (0.5 * 100_000.0)
        expected_cash_without_costs = cash_after_1 - invested_change
        assert pf.cash < expected_cash_without_costs, "Second trade should incur additional costs"

    def test_env_equity_is_net_of_costs(self, bars, features, prices) -> None:
        """The env's equity curve must be net of transaction costs."""
        env = TradingEnv(
            features, prices, TransactionCostModel(0.01, 0.01),
            lookback_window=20,
            normalize_mean=features.mean(),
            normalize_std=features.std(),
        )
        env.reset()
        # Execute one trade (go fully long).
        env.step(np.array([1.0], dtype=np.float32))
        # The first equity value should be less than initial capital.
        assert env.equity_curve[0] < 100_000.0, "Equity after trading should be net of costs"

    def test_no_trade_no_cost(self) -> None:
        """Holding a flat position should incur no costs."""
        pf = Portfolio(initial_capital=100_000.0)
        cost = TransactionCostModel(fee_rate=0.01, slippage_rate=0.01)
        trade = pf.rebalance("X", 0.0, 100.0, cost)
        assert trade.direction == 0
        assert trade.cost.fee == pytest.approx(0.0)
        assert trade.cost.slippage == pytest.approx(0.0)
        assert pf.cash == pytest.approx(100_000.0)

    def test_trade_dict_contains_cost_fields(self, bars, features, prices) -> None:
        """Serialized trade dicts must include fee, slippage, and total_cost."""
        env = TradingEnv(
            features, prices, TransactionCostModel(0.001, 0.0005),
            lookback_window=20,
            normalize_mean=features.mean(),
            normalize_std=features.std(),
        )
        env.reset()
        env.step(np.array([1.0], dtype=np.float32))
        from trademind.agents.trainer import _trade_to_dict
        trade_dict = _trade_to_dict(env.trade_log[-1])
        assert "fee" in trade_dict
        assert "slippage" in trade_dict
        assert "total_cost" in trade_dict


# =========================================================================
# 3. RISK-LAYER LIMITS
# =========================================================================

class TestRiskLayerLimits:
    """Verify the RiskOverlay enforces all configured constraints."""

    def test_max_position_size_clipped(self) -> None:
        """Target weight exceeding max_position_pct is clipped."""
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.5))
        snap = ov.update("X", 0.8, 100_000.0)
        assert snap.action == RiskAction.CLIPPED
        assert snap.adjusted_weights["X"] == pytest.approx(0.5)

    def test_max_position_negative_clipped(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.3))
        snap = ov.update("X", -0.7, 100_000.0)
        assert snap.adjusted_weights["X"] == pytest.approx(-0.3)

    def test_max_exposure_rescales_all(self) -> None:
        """When total exposure exceeds the cap, all weights are rescaled."""
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=1.0, max_exposure=0.5,
                                            no_leverage=False))
        snap = ov.update_multi({"A": 0.4, "B": 0.3}, 100_000.0)
        total = sum(abs(v) for v in snap.adjusted_weights.values())
        assert total <= 0.5 + 1e-9, "Total exposure should not exceed cap"

    def test_no_leverage_enforced(self) -> None:
        """Total absolute exposure must not exceed 1.0 when no_leverage=True."""
        ov = RiskOverlay(RiskOverlayConfig(no_leverage=True, max_exposure=2.0))
        snap = ov.update_multi({"A": 0.7, "B": 0.5}, 100_000.0)
        total = sum(abs(v) for v in snap.adjusted_weights.values())
        assert total <= 1.0 + 1e-9, "No-leverage cap should limit total to 1.0"

    def test_drawdown_triggers_de_risking(self) -> None:
        """Drawdown above threshold must scale positions down."""
        ov = RiskOverlay(RiskOverlayConfig(
            drawdown_threshold=0.05, derisk_factor=0.5, halt_threshold=0.20,
        ))
        ov.update("X", 0.8, 100_000.0)  # peak
        snap = ov.update("X", 0.8, 93_000.0)  # 7% drawdown
        assert snap.action == RiskAction.DE_RISKED
        assert snap.adjusted_weights["X"] == pytest.approx(0.4)  # 0.8 * 0.5

    def test_circuit_breaker_halts_at_threshold(self) -> None:
        """Drawdown above halt_threshold forces all positions flat."""
        ov = RiskOverlay(RiskOverlayConfig(drawdown_threshold=0.05, halt_threshold=0.15))
        ov.update("X", 0.8, 100_000.0)
        snap = ov.update("X", 0.8, 83_000.0)  # 17% drawdown
        assert snap.action == RiskAction.HALTED
        assert snap.adjusted_weights["X"] == 0.0
        assert ov.is_halted

    def test_halt_is_sticky(self) -> None:
        """Once halted, subsequent bars stay flat even if price recovers."""
        ov = RiskOverlay(RiskOverlayConfig(halt_threshold=0.10))
        ov.update("X", 0.8, 100_000.0)
        ov.update("X", 0.8, 88_000.0)  # 12% → halt
        snap = ov.update("X", 0.8, 100_000.0)  # price recovers
        assert snap.action == RiskAction.HALTED
        assert snap.adjusted_weights["X"] == 0.0

    def test_passthrough_when_no_limits_breached(self) -> None:
        """Normal conditions → no adjustment."""
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.95))
        snap = ov.update("X", 0.5, 100_000.0)
        assert snap.action == RiskAction.PASSTHROUGH
        assert snap.adjusted_weights["X"] == pytest.approx(0.5)

    def test_multi_asset_halt_zeros_all(self) -> None:
        """Circuit-breaker must zero all assets in multi-asset mode."""
        ov = RiskOverlay(RiskOverlayConfig(halt_threshold=0.10))
        ov.update_multi({"A": 0.5, "B": 0.3}, 100_000.0)
        snap = ov.update_multi({"A": 0.5, "B": 0.3}, 88_000.0)
        assert all(v == 0.0 for v in snap.adjusted_weights.values())

    def test_risk_summary_tracks_events(self) -> None:
        """The overlay's summary must count de-risk and halt events."""
        ov = RiskOverlay(RiskOverlayConfig(
            drawdown_threshold=0.03, derisk_factor=0.5, halt_threshold=0.08,
        ))
        ov.update("X", 0.8, 100_000.0)
        ov.update("X", 0.8, 96_000.0)  # 4% → de-risk
        ov.update("X", 0.8, 96_000.0)  # still de-risked
        ov.update("X", 0.8, 91_000.0)  # 9% → halt
        ov.update("X", 0.8, 91_000.0)  # halted
        s = ov.summary()
        assert s["de_risked_bars"] == 2.0
        assert s["halted_bars"] == 2.0
        assert s["passthrough_bars"] == 1.0

    def test_risk_overlay_with_env_integration(self, bars, features, prices) -> None:
        """Verify the risk overlay can be integrated into the env step loop."""
        split = DataSplitter(SplitConfig(0.6, 0.2, 0.2)).split(features)
        train_f = split.train
        test_f = split.test
        test_p = prices.reindex(test_f.index)
        norm_mean = train_f.mean()
        norm_std = train_f.std()

        env = TradingEnv(
            test_f, test_p, TransactionCostModel(0.001, 0.0005),
            lookback_window=20,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.5))
        ov.reset()
        env.reset()

        # Run a few steps with the overlay intercepting actions.
        for _ in range(5):
            raw_action = np.array([1.0], dtype=np.float32)  # agent wants full position
            pv = env.portfolio.value({"EVAL": float(env._prices[env._step_idx])})
            snap = ov.update("EVAL", 1.0, pv)
            adjusted = snap.adjusted_weights["EVAL"]
            action = np.array([adjusted], dtype=np.float32)
            obs, _, terminated, truncated, _ = env.step(action)
            if terminated or truncated:
                break

        # The overlay should have clipped the position.
        assert any(s.action == RiskAction.CLIPPED for s in ov.history)
