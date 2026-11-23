"""Ablation script: agent with regimes vs. agent without regimes.

Usage
-----
    python scripts/ablation_regime.py --symbol AAPL --timesteps 50000

The script runs PPO twice on identical data with identical seeds:
  1. **With regimes** — the ``TradingEnv`` observation includes a one-hot
     regime vector produced by :class:`~trademind.regimes.ml_detector.MLRegimeDetector`.
  2. **Without regimes** — the ``TradingEnv`` observation is the baseline
     feature window + portfolio weight only.

Both agents are trained on the same training split, evaluated on the same
test split, and compared on Sharpe ratio, total return, max drawdown, and
number of trades.

Design: the regime detector is fitted *only* on the training split. The
regime labels for the test split are produced by running the already-fitted
detector on the test closes (causal prediction, no re-fitting).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure the backend package is importable when run from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv

from trademind.agents.ppo_agent import create_ppo_model
from trademind.backtest.metrics import compute_metrics
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.models import SplitConfig
from trademind.data.splitter import DataSplitter
from trademind.env.fees import TransactionCostModel
from trademind.env.rewards import LogReturnReward
from trademind.env.trading_env import TradingEnv
from trademind.regimes.ml_detector import MLRegimeDetector
from trademind.utils.seeded import set_seed


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_env(
    features: pd.DataFrame,
    prices: pd.Series,
    norm_mean: pd.Series,
    norm_std: pd.Series,
    cost_model: TransactionCostModel,
    lookback: int,
    regime_series: pd.Series | None,
) -> TradingEnv:
    return TradingEnv(
        features=features,
        prices=prices,
        cost_model=cost_model,
        reward_fn=LogReturnReward(),
        lookback_window=lookback,
        normalize_mean=norm_mean,
        normalize_std=norm_std,
        regime_series=regime_series,
    )


def _evaluate(
    model: PPO,
    features: pd.DataFrame,
    prices: pd.Series,
    norm_mean: pd.Series,
    norm_std: pd.Series,
    cost_model: TransactionCostModel,
    lookback: int,
    regime_series: pd.Series | None,
) -> dict[str, float]:
    env = _make_env(features, prices, norm_mean, norm_std, cost_model, lookback, regime_series)
    obs, _ = env.reset()
    done = False
    while not done:
        action, _ = model.predict(obs, deterministic=True)
        obs, _, terminated, truncated, _ = env.step(action)
        done = terminated or truncated
    equity = env.equity_curve
    metrics = compute_metrics(equity) if equity else {}
    metrics["n_trades"] = float(len(env.trade_log))
    return metrics


# ---------------------------------------------------------------------------
# Main ablation
# ---------------------------------------------------------------------------

def run_ablation(
    symbol: str,
    n_bars: int,
    total_timesteps: int,
    seeds: list[int],
    lookback: int,
    train_ratio: float,
    val_ratio: float,
    n_clusters: int,
    fee_rate: float,
    slippage_rate: float,
) -> None:
    print(f"\n{'='*62}")
    print(f"  Ablation: regime vs. no-regime  |  symbol={symbol}")
    print(f"  timesteps={total_timesteps}  seeds={seeds}  n_clusters={n_clusters}")
    print(f"{'='*62}")

    # ---- Data -------------------------------------------------------
    bars = generate_synthetic_candles(symbol, n_bars=n_bars, seed=0)
    fm = FeatureEngineer().transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)

    splitter = DataSplitter(SplitConfig(train_ratio, val_ratio, 1 - train_ratio - val_ratio))
    split = splitter.split(features)

    train_f = split.train.loc[prices.reindex(split.train.index).dropna().index]
    val_f   = split.validation.loc[prices.reindex(split.validation.index).dropna().index]
    test_f  = split.test.loc[prices.reindex(split.test.index).dropna().index]
    train_p = prices.reindex(train_f.index)
    val_p   = prices.reindex(val_f.index)
    test_p  = prices.reindex(test_f.index)

    norm_mean = train_f.mean()
    norm_std  = train_f.std()
    cost      = TransactionCostModel(fee_rate=fee_rate, slippage_rate=slippage_rate)

    # ---- Regime labels ----------------------------------------------
    # Fit only on training closes — no test data seen.
    detector = MLRegimeDetector(method="hmm", n_clusters=n_clusters, random_state=42)
    detector.fit(train_p)

    train_regimes = detector.predict(train_p)
    val_regimes   = detector.predict(val_p)
    test_regimes  = detector.predict(test_p)

    print("\nRegime distribution on test split:")
    print(test_regimes.value_counts().to_string())

    results: dict[str, list[dict[str, float]]] = {"with_regime": [], "no_regime": []}

    for seed in seeds:
        print(f"\n  seed={seed}", end="  ")
        for condition, regime_train, regime_val, regime_test in [
            ("with_regime", train_regimes, val_regimes, test_regimes),
            ("no_regime", None, None, None),
        ]:
            set_seed(seed)

            vec_train = DummyVecEnv([
                lambda: _make_env(train_f, train_p, norm_mean, norm_std, cost,
                                  lookback, regime_train)
            ])
            vec_val = DummyVecEnv([
                lambda: _make_env(val_f, val_p, norm_mean, norm_std, cost,
                                  lookback, regime_val)
            ])

            hp: dict[str, object] = {
                "n_steps": min(512, len(train_f) - lookback - 1),
                "batch_size": 64,
                "n_epochs": 5,
            }
            model = create_ppo_model(vec_train, seed=seed, hyperparams=hp)
            model.learn(total_timesteps=total_timesteps)

            m = _evaluate(model, test_f, test_p, norm_mean, norm_std, cost,
                          lookback, regime_test)
            results[condition].append(m)
            print(f"{condition}→sharpe={m.get('sharpe', 0):.3f}", end="  ")

    # ---- Summary table ----------------------------------------------
    print(f"\n\n{'─'*62}")
    print(f"{'Metric':<20}  {'With Regime (mean±std)':>26}  {'No Regime (mean±std)':>26}")
    print(f"{'─'*62}")
    key_metrics = ["total_return", "sharpe", "max_drawdown", "n_trades"]
    for k in key_metrics:
        wr = [r.get(k, 0.0) for r in results["with_regime"]]
        nr = [r.get(k, 0.0) for r in results["no_regime"]]
        wr_s = f"{np.mean(wr):+.4f} ± {np.std(wr):.4f}"
        nr_s = f"{np.mean(nr):+.4f} ± {np.std(nr):.4f}"
        print(f"  {k:<18}  {wr_s:>26}  {nr_s:>26}")
    print(f"{'─'*62}\n")

    # Return difference for programmatic use.
    sharpe_diff = np.mean([r.get("sharpe", 0) for r in results["with_regime"]]) \
                - np.mean([r.get("sharpe", 0) for r in results["no_regime"]])
    print(f"  ΔSharpe (regime - no_regime) = {sharpe_diff:+.4f}")
    print()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ablation: regime vs no-regime PPO agent.")
    p.add_argument("--symbol", default="SYNTH", help="Ticker symbol (or 'SYNTH' for synthetic data)")
    p.add_argument("--n_bars", type=int, default=800, help="Bars of synthetic data to generate")
    p.add_argument("--timesteps", type=int, default=10_000, help="SB3 training timesteps")
    p.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2, 3, 4], help="Random seeds")
    p.add_argument("--lookback", type=int, default=20, help="Observation lookback window")
    p.add_argument("--train_ratio", type=float, default=0.6)
    p.add_argument("--val_ratio", type=float, default=0.2)
    p.add_argument("--n_clusters", type=int, default=3, help="Number of HMM states / K-Means clusters")
    p.add_argument("--fee_rate", type=float, default=0.001)
    p.add_argument("--slippage_rate", type=float, default=0.0005)
    return p.parse_args()


if __name__ == "__main__":
    args = _parse()
    run_ablation(
        symbol=args.symbol,
        n_bars=args.n_bars,
        total_timesteps=args.timesteps,
        seeds=args.seeds,
        lookback=args.lookback,
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        n_clusters=args.n_clusters,
        fee_rate=args.fee_rate,
        slippage_rate=args.slippage_rate,
    )
