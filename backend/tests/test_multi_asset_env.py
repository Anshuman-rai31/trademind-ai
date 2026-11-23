"""Tests for the multi-asset Gymnasium environment.

Covers:
  * AdvancedCostModel (spread + size-dependent slippage)
  * MultiAssetPortfolio accounting (value, weights, turnover, fee deduction)
  * RollingSharpePenaltyReward and DifferentialSharpePenaltyReward
  * MultiAssetTradingEnv — observation shape, action modes, episode mechanics
  * Portfolio accounting invariants: cash + invested = total value at all times
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from trademind.data.ingestor import generate_synthetic_candles
from trademind.env.fees import AdvancedCostModel, TransactionCostModel
from trademind.env.multi_asset_env import (
    MultiAssetEnvConfig,
    MultiAssetTradingEnv,
    _N_REGIMES,
)
from trademind.env.portfolio import MultiAssetPortfolio, TradeResult
from trademind.env.rewards import (
    DifferentialSharpePenaltyReward,
    RollingSharpePenaltyReward,
)


# =========================================================================
# Shared fixtures
# =========================================================================

SYMBOLS = ("BTC", "ETH", "SOL")
N_BARS = 300
SEED = 7


@pytest.fixture
def universe() -> dict[str, pd.DataFrame]:
    return {
        sym: generate_synthetic_candles(sym, n_bars=N_BARS, seed=i + SEED)
        for i, sym in enumerate(SYMBOLS)
    }


@pytest.fixture
def prices(universe) -> dict[str, pd.Series]:
    return {sym: df["close"] for sym, df in universe.items()}


@pytest.fixture
def features(universe) -> pd.DataFrame:
    """Simple multi-asset feature matrix from log returns."""
    from trademind.data.multi_features import MultiAssetFeatureEngineer

    eng = MultiAssetFeatureEngineer(
        vol_windows=(10,), momentum_windows=(10,), corr_windows=(21,)
    )
    mat = eng.transform(universe)
    return mat.features


@pytest.fixture
def basic_cfg() -> MultiAssetEnvConfig:
    return MultiAssetEnvConfig(
        initial_capital=100_000.0,
        lookback_window=20,
        max_position=1.0,
        max_invested=0.95,
        fee_rate=0.001,
        half_spread_rate=0.0002,
        base_slippage_rate=0.0005,
        impact_coeff=0.1,
        action_mode="continuous",
        reward_mode="rolling_sharpe",
        lambda_dd=0.1,
        lambda_to=0.05,
        use_advanced_costs=True,
    )


@pytest.fixture
def cont_env(features, prices, basic_cfg) -> MultiAssetTradingEnv:
    return MultiAssetTradingEnv(
        features=features,
        prices=prices,
        symbols=SYMBOLS,
        config=basic_cfg,
    )


@pytest.fixture
def disc_env(features, prices) -> MultiAssetTradingEnv:
    cfg = MultiAssetEnvConfig(action_mode="discrete", discrete_step=0.1,
                              use_advanced_costs=False)
    return MultiAssetTradingEnv(
        features=features,
        prices=prices,
        symbols=SYMBOLS,
        config=cfg,
    )


# =========================================================================
# AdvancedCostModel
# =========================================================================

class TestAdvancedCostModel:
    def test_no_trade_returns_reference_price(self) -> None:
        m = AdvancedCostModel()
        assert m.execution_price(100.0, 0) == 100.0

    def test_buy_price_higher_than_mid(self) -> None:
        m = AdvancedCostModel(half_spread_rate=0.002, base_slippage_rate=0.0)
        assert m.execution_price(100.0, 1) > 100.0

    def test_sell_price_lower_than_mid(self) -> None:
        m = AdvancedCostModel(half_spread_rate=0.002, base_slippage_rate=0.0)
        assert m.execution_price(100.0, -1) < 100.0

    def test_fee_correct(self) -> None:
        m = AdvancedCostModel(fee_rate=0.002, half_spread_rate=0.0,
                              base_slippage_rate=0.0, impact_coeff=0.0)
        cost = m.costs(10_000.0)
        assert cost.fee == pytest.approx(20.0)

    def test_size_impact_grows_with_order_size(self) -> None:
        m = AdvancedCostModel(base_slippage_rate=0.0, impact_coeff=0.1,
                              adv=1_000_000.0)
        price_small = m.execution_price(100.0, 1, shares=100.0)
        price_large = m.execution_price(100.0, 1, shares=100_000.0)
        assert price_large > price_small, "Larger order should have more impact"

    def test_no_adv_falls_back_to_base_slippage(self) -> None:
        m = AdvancedCostModel(base_slippage_rate=0.001, adv=None)
        p = m.execution_price(100.0, 1, shares=999_999.0)
        expected = 100.0 * (1.0 + 0.0002 + 0.001)  # spread + base
        assert p == pytest.approx(expected, rel=1e-6)

    def test_negative_rates_rejected(self) -> None:
        with pytest.raises(ValueError):
            AdvancedCostModel(fee_rate=-0.01)
        with pytest.raises(ValueError):
            AdvancedCostModel(adv=-100.0)

    def test_as_basic_compat(self) -> None:
        m = AdvancedCostModel(fee_rate=0.001, half_spread_rate=0.0002,
                              base_slippage_rate=0.0005)
        basic = m.as_basic()
        assert basic.fee_rate == pytest.approx(0.001)
        assert basic.slippage_rate == pytest.approx(0.0007)

    def test_costs_total_is_fee_plus_slippage(self) -> None:
        m = AdvancedCostModel(fee_rate=0.001, half_spread_rate=0.001,
                              base_slippage_rate=0.0)
        cost = m.costs(10_000.0)
        assert cost.total == pytest.approx(cost.fee + cost.slippage)


# =========================================================================
# MultiAssetPortfolio accounting
# =========================================================================

class TestMultiAssetPortfolio:
    def test_initial_state(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        assert p.cash == 100_000.0
        assert all(p.positions[s] == 0.0 for s in SYMBOLS)

    def test_value_all_cash(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        assert p.value(prices) == pytest.approx(100_000.0)

    def test_weights_all_cash(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        w = p.weights(prices)
        assert all(v == 0.0 for v in w.values())

    def test_cash_weight_initially_one(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        assert p.cash_weight(prices) == pytest.approx(1.0)

    def test_rebalance_reduces_cash(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        target = {"BTC": 0.5, "ETH": 0.25, "SOL": 0.0}
        trades, turnover = p.rebalance_all(target, prices, model)
        assert p.cash < 100_000.0  # cash spent on buying

    def test_portfolio_value_accounting(self) -> None:
        """cash + invested = total value after rebalancing."""
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        target = {"BTC": 0.4, "ETH": 0.3, "SOL": 0.1}
        p.rebalance_all(target, prices, model)
        invested = sum(p.positions[s] * prices[s] for s in SYMBOLS)
        assert p.cash + invested == pytest.approx(p.value(prices), rel=1e-9)

    def test_fees_reduce_total_value(self) -> None:
        """With fees > 0 total value after trading is less than initial capital."""
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.01, slippage_rate=0.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        p.rebalance_all({"BTC": 0.5, "ETH": 0.3, "SOL": 0.1}, prices, model)
        assert p.value(prices) < 100_000.0

    def test_sells_before_buys(self) -> None:
        """Selling first ensures cash is available for subsequent buys."""
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        # First rebalance: buy BTC heavily.
        p.rebalance_all({"BTC": 0.9, "ETH": 0.0, "SOL": 0.0}, prices, model)
        assert p.positions["BTC"] > 0
        # Second rebalance: switch to ETH (must sell BTC first).
        p.rebalance_all({"BTC": 0.0, "ETH": 0.9, "SOL": 0.0}, prices, model)
        assert p.positions["BTC"] < 0.1  # nearly all sold
        assert p.positions["ETH"] > 0.0

    def test_turnover_zero_for_hold(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        # First rebalance to get a position.
        p.rebalance_all({"BTC": 0.4, "ETH": 0.3, "SOL": 0.1}, prices, model)
        # Hold: rebalance to *same* weights.
        w = p.weights(prices)
        _, to = p.rebalance_all(w, prices, model)
        assert to == pytest.approx(0.0, abs=1e-6)

    def test_turnover_max_for_full_reversal(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        # All in BTC.
        p.rebalance_all({"BTC": 0.95, "ETH": 0.0, "SOL": 0.0}, prices, model)
        # Flip to all ETH.
        _, to = p.rebalance_all({"BTC": 0.0, "ETH": 0.95, "SOL": 0.0}, prices, model)
        assert to > 0.4  # high turnover

    def test_negative_weights_clamped(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        # Negative target weight should be clamped to 0 (no shorting).
        p.rebalance_all({"BTC": -0.5, "ETH": 0.3, "SOL": 0.1}, prices, model)
        assert p.positions.get("BTC", 0.0) >= 0.0

    def test_advanced_cost_model_usable(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = AdvancedCostModel(fee_rate=0.001, half_spread_rate=0.0002,
                                  base_slippage_rate=0.0005)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        trades, _ = p.rebalance_all({"BTC": 0.3, "ETH": 0.2, "SOL": 0.1}, prices, model)
        assert isinstance(trades, list)

    def test_price_rise_increases_value(self) -> None:
        p = MultiAssetPortfolio(symbols=SYMBOLS, initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        prices = {"BTC": 30_000.0, "ETH": 2_000.0, "SOL": 100.0}
        p.rebalance_all({"BTC": 0.5, "ETH": 0.0, "SOL": 0.0}, prices, model)
        prices_up = {"BTC": 33_000.0, "ETH": 2_000.0, "SOL": 100.0}
        assert p.value(prices_up) > p.value(prices)


# =========================================================================
# Reward functions
# =========================================================================

class TestRollingSharpePenaltyReward:
    def test_reset_clears_state(self) -> None:
        r = RollingSharpePenaltyReward(window=5)
        r.step(100.0, 110.0)
        r.reset()
        assert r._returns == []
        assert r._peak is None

    def test_positive_for_steady_growth(self) -> None:
        r = RollingSharpePenaltyReward(window=20, lambda_dd=0.0, lambda_to=0.0)
        equity = 100_000.0
        reward_sum = 0.0
        for _ in range(25):
            new_equity = equity * 1.001
            reward_sum += r.step(equity, new_equity, turnover=0.0)
            equity = new_equity
        # After warmup the rolling Sharpe should be positive.
        assert reward_sum > 0.0

    def test_drawdown_penalty_applied(self) -> None:
        r_no_dd = RollingSharpePenaltyReward(window=5, lambda_dd=0.0, lambda_to=0.0)
        r_with_dd = RollingSharpePenaltyReward(window=5, lambda_dd=1.0, lambda_to=0.0)
        # First build up a peak.
        for v in [100.0, 105.0, 110.0, 112.0]:
            r_no_dd.step(v, v * 1.01)
            r_with_dd.step(v, v * 1.01)
        # Now drop.
        r1 = r_no_dd.step(112.0, 100.0)
        r2 = r_with_dd.step(112.0, 100.0)
        assert r2 < r1, "Drawdown penalty should reduce reward"

    def test_turnover_penalty_applied(self) -> None:
        r_no_to = RollingSharpePenaltyReward(window=5, lambda_dd=0.0, lambda_to=0.0)
        r_with_to = RollingSharpePenaltyReward(window=5, lambda_dd=0.0, lambda_to=1.0)
        for _ in range(6):
            r_no_to.step(100.0, 101.0, turnover=0.5)
            r_with_to.step(100.0, 101.0, turnover=0.5)
        assert r_with_to._returns  # both updated
        r1 = r_no_to.step(100.0, 101.0, turnover=0.5)
        r2 = r_with_to.step(100.0, 101.0, turnover=0.5)
        assert r2 < r1

    def test_wipeout_returns_negative(self) -> None:
        r = RollingSharpePenaltyReward(window=5)
        assert r.step(100.0, 0.0) == pytest.approx(-1.0)

    def test_bounded_by_sharpe_clip(self) -> None:
        r = RollingSharpePenaltyReward(window=5, lambda_dd=0.0, lambda_to=0.0,
                                        sharpe_clip=3.0)
        for _ in range(6):
            reward = r.step(100.0, 200.0)  # enormous return
            assert abs(reward) <= 3.0 + 1e-9


class TestDifferentialSharpePenaltyReward:
    def test_reset_clears_state(self) -> None:
        r = DifferentialSharpePenaltyReward()
        r.step(100.0, 110.0)
        r.reset()
        assert r._a == 0.0
        assert r._b == 0.0

    def test_penalises_drawdown(self) -> None:
        r_no = DifferentialSharpePenaltyReward(lambda_dd=0.0)
        r_yes = DifferentialSharpePenaltyReward(lambda_dd=1.0)
        for _ in range(10):
            r_no.step(100.0, 110.0)
            r_yes.step(100.0, 110.0)
        r1 = r_no.step(110.0, 80.0)   # drawdown from peak
        r2 = r_yes.step(110.0, 80.0)
        assert r2 < r1

    def test_bounded(self) -> None:
        r = DifferentialSharpePenaltyReward(diff_sharpe_clip=2.0, lambda_dd=0.0, lambda_to=0.0)
        for _ in range(20):
            reward = r.step(100.0, 300.0)
            # The diff-sharpe component itself is clipped; penalties can push below.
            assert reward >= -3.0


# =========================================================================
# MultiAssetTradingEnv
# =========================================================================

class TestMultiAssetEnvObservation:
    def test_observation_space_shape(self, cont_env) -> None:
        cfg = cont_env.config
        expected = (
            cfg.lookback_window * cont_env.n_features
            + cont_env.n_assets
            + 1
            + _N_REGIMES
        )
        assert cont_env.observation_space.shape == (expected,)

    def test_reset_returns_correct_shape(self, cont_env) -> None:
        obs, info = cont_env.reset()
        assert obs.shape == cont_env.observation_space.shape
        assert obs.dtype == np.float32

    def test_step_returns_correct_obs_shape(self, cont_env) -> None:
        cont_env.reset()
        action = cont_env.action_space.sample()
        obs, *_ = cont_env.step(action)
        assert obs.shape == cont_env.observation_space.shape

    def test_regime_onehot_sums_to_one(self, cont_env) -> None:
        obs, _ = cont_env.reset()
        regime_slice = obs[-_N_REGIMES:]
        assert regime_slice.sum() == pytest.approx(1.0)

    def test_weights_in_obs_initially_zero(self, cont_env) -> None:
        obs, _ = cont_env.reset()
        n_feat_flat = cont_env.config.lookback_window * cont_env.n_features
        weights_slice = obs[n_feat_flat : n_feat_flat + cont_env.n_assets]
        np.testing.assert_allclose(weights_slice, 0.0, atol=1e-6)

    def test_cash_fraction_initially_one(self, cont_env) -> None:
        obs, _ = cont_env.reset()
        n_feat_flat = cont_env.config.lookback_window * cont_env.n_features
        cash_idx = n_feat_flat + cont_env.n_assets
        assert obs[cash_idx] == pytest.approx(1.0, abs=1e-5)

    def test_obs_no_nan(self, cont_env) -> None:
        obs, _ = cont_env.reset()
        assert not np.isnan(obs).any()

    def test_obs_changes_after_step(self, cont_env) -> None:
        obs0, _ = cont_env.reset()
        action = cont_env.action_space.sample()
        obs1, *_ = cont_env.step(action)
        assert not np.array_equal(obs0, obs1)

    def test_regime_from_series(self, features, prices) -> None:
        regime = pd.Series("bull_low_vol", index=features.index)
        env = MultiAssetTradingEnv(
            features=features, prices=prices, symbols=SYMBOLS,
            regime_series=regime,
            config=MultiAssetEnvConfig(lookback_window=20),
        )
        obs, _ = env.reset()
        regime_slice = obs[-_N_REGIMES:]
        assert regime_slice[0] == pytest.approx(1.0)  # BULL_LOW_VOL → index 0


class TestMultiAssetEnvAction:
    def test_continuous_action_space(self, cont_env) -> None:
        assert cont_env.action_space.shape == (len(SYMBOLS),)

    def test_discrete_action_space(self, disc_env) -> None:
        from gymnasium import spaces
        assert isinstance(disc_env.action_space, spaces.MultiDiscrete)
        assert len(disc_env.action_space.nvec) == len(SYMBOLS)
        assert all(disc_env.action_space.nvec == 3)

    def test_softmax_weights_sum_leq_max_invested(self, cont_env) -> None:
        logits = np.array([1.0, 2.0, 0.5], dtype=np.float32)
        w = cont_env._softmax_weights(logits)
        # Allow a small float32 rounding tolerance.
        assert sum(w.values()) <= cont_env.config.max_invested + 1e-6

    def test_softmax_weights_nonnegative(self, cont_env) -> None:
        logits = np.array([-5.0, 5.0, 0.0], dtype=np.float32)
        w = cont_env._softmax_weights(logits)
        assert all(v >= 0.0 for v in w.values())

    def test_discrete_buy_increases_weight(self, disc_env) -> None:
        disc_env.reset()
        prices = disc_env._bar_prices(disc_env._step_idx)
        # Buy first asset.
        action_buy = np.array([1, 0, 0], dtype=np.int64)
        w_before = disc_env.portfolio.weights(prices).get(SYMBOLS[0], 0.0)
        w_new = disc_env._discrete_weights(action_buy, prices)
        assert w_new[SYMBOLS[0]] > w_before

    def test_discrete_sell_decreases_weight(self, disc_env) -> None:
        disc_env.reset()
        # First buy to establish a position.
        action_buy = np.array([1, 0, 0], dtype=np.int64)
        disc_env.step(action_buy)
        prices = disc_env._bar_prices(disc_env._step_idx)
        w_pos = disc_env.portfolio.weights(prices).get(SYMBOLS[0], 0.0)
        action_sell = np.array([2, 0, 0], dtype=np.int64)
        w_new = disc_env._discrete_weights(action_sell, prices)
        assert w_new[SYMBOLS[0]] <= w_pos

    def test_discrete_hold_keeps_weight(self, disc_env) -> None:
        disc_env.reset()
        disc_env.step(np.array([1, 0, 0], dtype=np.int64))
        prices = disc_env._bar_prices(disc_env._step_idx)
        w_before = disc_env.portfolio.weights(prices).copy()
        action_hold = np.array([0, 0, 0], dtype=np.int64)
        w_new = disc_env._discrete_weights(action_hold, prices)
        assert w_new[SYMBOLS[0]] == pytest.approx(w_before.get(SYMBOLS[0], 0.0), abs=1e-9)


class TestMultiAssetEnvEpisode:
    def test_terminates(self, cont_env) -> None:
        cont_env.reset()
        terminated = False
        steps = 0
        while not terminated and steps < len(cont_env.features) + 10:
            action = cont_env.action_space.sample()
            _, _, terminated, truncated, _ = cont_env.step(action)
            steps += 1
        assert terminated or truncated

    def test_reward_is_scalar(self, cont_env) -> None:
        cont_env.reset()
        action = cont_env.action_space.sample()
        _, reward, *_ = cont_env.step(action)
        assert isinstance(reward, float)
        assert not math.isnan(reward)

    def test_equity_curve_grows_with_steps(self, cont_env) -> None:
        cont_env.reset()
        for _ in range(10):
            action = cont_env.action_space.sample()
            _, _, terminated, _, _ = cont_env.step(action)
            if terminated:
                break
        assert len(cont_env.equity_curve) > 0

    def test_trade_log_populated(self, cont_env) -> None:
        cont_env.reset()
        # Use a non-zero action to force trades.
        action = np.ones(len(SYMBOLS), dtype=np.float32)
        cont_env.step(action)
        assert len(cont_env.trade_log) > 0

    def test_info_contains_expected_keys(self, cont_env) -> None:
        cont_env.reset()
        action = cont_env.action_space.sample()
        _, _, _, _, info = cont_env.step(action)
        for key in ("step", "timestamp", "portfolio_value", "cash", "weights", "turnover"):
            assert key in info

    def test_step_before_reset_raises(self, cont_env) -> None:
        with pytest.raises(RuntimeError):
            cont_env.step(cont_env.action_space.sample())

    def test_max_steps_truncates(self, features, prices) -> None:
        cfg = MultiAssetEnvConfig(lookback_window=20, max_steps=5,
                                  use_advanced_costs=False)
        env = MultiAssetTradingEnv(features=features, prices=prices,
                                   symbols=SYMBOLS, config=cfg)
        env.reset()
        truncated = False
        for _ in range(10):
            _, _, _, truncated, _ = env.step(env.action_space.sample())
            if truncated:
                break
        assert truncated

    def test_portfolio_value_nonnegative(self, cont_env) -> None:
        cont_env.reset()
        for _ in range(20):
            action = cont_env.action_space.sample()
            _, _, terminated, _, info = cont_env.step(action)
            assert info["portfolio_value"] >= 0.0
            if terminated:
                break

    def test_differential_sharpe_env(self, features, prices) -> None:
        cfg = MultiAssetEnvConfig(reward_mode="differential_sharpe",
                                  use_advanced_costs=False)
        env = MultiAssetTradingEnv(features=features, prices=prices,
                                   symbols=SYMBOLS, config=cfg)
        env.reset()
        action = env.action_space.sample()
        _, reward, *_ = env.step(action)
        assert isinstance(reward, float)

    def test_portfolio_accounting_invariant(self, cont_env) -> None:
        """At every step: cash + invested_value == portfolio_value."""
        cont_env.reset()
        for _ in range(15):
            action = cont_env.action_space.sample()
            _, _, terminated, _, _ = cont_env.step(action)
            p = cont_env.portfolio
            prices = cont_env._bar_prices(cont_env._step_idx)
            invested = sum(
                p.positions.get(s, 0.0) * prices[s] for s in SYMBOLS
            )
            assert p.cash + invested == pytest.approx(p.value(prices), rel=1e-9)
            if terminated:
                break

    def test_insufficient_bars_raises(self, features, prices) -> None:
        cfg = MultiAssetEnvConfig(lookback_window=len(features))
        with pytest.raises(ValueError):
            MultiAssetTradingEnv(features=features, prices=prices,
                                 symbols=SYMBOLS, config=cfg)
