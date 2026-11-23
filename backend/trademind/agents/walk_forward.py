"""Walk-forward validation for RL trading agents.

Walk-forward validation is the correct cross-validation technique for
time-series data. It guarantees that every test window only ever follows
its training window in calendar time, preventing any look-ahead leakage.

Rolling-window scheme
---------------------
Given a dataset of T bars and a fold definition:

  ┌──────────────┬──────────┬─────────┐
  │  train (60%) │ val (20%)│test(20%)│
  └──────────────┴──────────┴─────────┘  fold 0

  │→ step_bars →│
  ┌──────────────┬──────────┬─────────┐
  │  train       │ val      │  test   │  fold 1
  └──────────────┴──────────┴─────────┘

Each fold is shifted by ``step_bars`` relative to the previous one.
All folds are trained with ``n_seeds`` random seeds so that variance
across seeds is visible and overfitting to a single initialisation
is avoided.

Each fold × seed combination trains independently, producing:
  * A saved model checkpoint at ``model_dir/{job_id}/fold{f}_seed{s}.zip``
  * A reward curve (list of [timestep, mean_reward] pairs)
  * Test-set performance metrics (Sharpe, total_return, max_drawdown, …)

Results are aggregated across seeds via mean ± std and persisted to
:class:`~trademind.db.schema.TrainingJob` /
:class:`~trademind.db.schema.TrainingJobFold` tables for the API layer.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from stable_baselines3.common.callbacks import EvalCallback
from stable_baselines3.common.vec_env import DummyVecEnv

from trademind.agents.callbacks import RewardCurveCallback, TrainingLogger
from trademind.agents.ppo_agent import create_ppo_model
from trademind.agents.sac_agent import create_sac_model
from trademind.backtest.metrics import compute_metrics
from trademind.config import settings
from trademind.env.fees import TransactionCostModel
from trademind.env.rewards import LogReturnReward
from trademind.env.trading_env import TradingEnv
from trademind.utils.logging import get_logger
from trademind.utils.seeded import set_seed

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class WalkForwardConfig:
    """Configuration for a walk-forward training run.

    Args:
        agent_type: ``"ppo"`` or ``"sac"``.
        symbol: ticker symbol (data must already be in the DB or cache).
        total_timesteps: SB3 training timesteps per fold × seed.
        n_seeds: number of random seeds per fold.
        train_bars: number of bars in each training window.
        val_bars: number of bars in the validation window.
        test_bars: number of bars in the test window.
        step_bars: how many bars to advance the window for each new fold.
            Defaults to ``test_bars`` (non-overlapping test windows).
        min_train_bars: minimum allowable training window; folds with fewer
            bars are skipped.
        fee_rate: proportional commission per trade.
        slippage_rate: proportional slippage per trade.
        lookback_window: observation lookback for the trading env.
        learning_rate: SB3 learning rate.
        hyperparams: extra SB3 hyperparameter overrides.
        eval_freq: SB3 eval + reward-curve recording frequency.
        model_dir: directory for checkpoints.
        seeds: explicit list of seeds (overrides ``n_seeds`` if provided).
    """

    agent_type: Literal["ppo", "sac"] = "ppo"
    symbol: str = "AAPL"
    total_timesteps: int = 50_000
    n_seeds: int = 5
    train_bars: int = 400
    val_bars: int = 100
    test_bars: int = 100
    step_bars: int | None = None          # defaults to test_bars
    min_train_bars: int = 100
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    lookback_window: int = 20
    learning_rate: float = 3e-4
    hyperparams: dict[str, object] = field(default_factory=dict)
    eval_freq: int = 2_000
    model_dir: str | None = None
    seeds: list[int] | None = None        # explicit seeds override n_seeds

    @property
    def effective_seeds(self) -> list[int]:
        if self.seeds:
            return list(self.seeds)
        return list(range(self.n_seeds))

    @property
    def effective_step_bars(self) -> int:
        return self.step_bars if self.step_bars is not None else self.test_bars


# ---------------------------------------------------------------------------
# Per-fold result
# ---------------------------------------------------------------------------

@dataclass
class FoldResult:
    """Results for a single fold × seed combination."""

    fold_idx: int
    seed: int
    agent_type: str
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    val_end: pd.Timestamp
    test_end: pd.Timestamp
    model_path: str
    best_val_reward: float | None
    reward_curve: list[list[float]]   # [[timestep, mean_reward], ...]
    test_metrics: dict[str, float]
    equity_curve: list[float]


@dataclass
class WalkForwardResult:
    """Aggregated results across all folds and seeds."""

    job_id: str
    symbol: str
    agent_type: str
    n_folds: int
    n_seeds: int
    fold_results: list[FoldResult]

    # Aggregate test metrics (mean ± std across folds and seeds).
    mean_metrics: dict[str, float] = field(default_factory=dict)
    std_metrics: dict[str, float] = field(default_factory=dict)

    def aggregate(self) -> None:
        """Compute mean and std of test metrics across all fold × seed runs."""
        if not self.fold_results:
            return
        keys = list(self.fold_results[0].test_metrics.keys())
        for k in keys:
            vals = [fr.test_metrics.get(k, float("nan")) for fr in self.fold_results]
            vals = [v for v in vals if not np.isnan(v)]
            self.mean_metrics[k] = float(np.mean(vals)) if vals else float("nan")
            self.std_metrics[k] = float(np.std(vals)) if vals else float("nan")


# ---------------------------------------------------------------------------
# Walk-forward runner
# ---------------------------------------------------------------------------

class WalkForwardRunner:
    """Executes walk-forward training and evaluation.

    Args:
        config: :class:`WalkForwardConfig` specifying all parameters.
    """

    def __init__(self, config: WalkForwardConfig) -> None:
        self.config = config
        self.model_dir = Path(
            config.model_dir or settings.data_dir / "models" / "wf"
        )
        self.cost_model = TransactionCostModel(
            fee_rate=config.fee_rate,
            slippage_rate=config.slippage_rate,
        )

    def run(
        self,
        features: pd.DataFrame,
        prices: pd.Series,
        job_id: str | None = None,
    ) -> WalkForwardResult:
        """Execute the full walk-forward loop.

        Args:
            features: normalised feature DataFrame with DatetimeIndex.
            prices: close-price Series aligned to features.
            job_id: optional stable identifier (generated if not provided).

        Returns:
            :class:`WalkForwardResult` with per-fold results and aggregate
            metrics.
        """
        job_id = job_id or uuid.uuid4().hex[:12]
        self.model_dir.mkdir(parents=True, exist_ok=True)

        # Align features and prices on common, ascending index.
        common = features.index.intersection(prices.index).sort_values()
        features = features.loc[common]
        prices = prices.loc[common]

        folds = list(self._generate_folds(len(common)))
        logger.info(
            "Walk-forward job=%s symbol=%s folds=%d seeds=%s",
            job_id, self.config.symbol, len(folds), self.config.effective_seeds,
        )

        fold_results: list[FoldResult] = []
        for fold_idx, (tr_start, tr_end, val_end, test_end) in enumerate(folds):
            for seed in self.config.effective_seeds:
                logger.info(
                    "  fold=%d seed=%d  train[%d:%d] val[%d:%d] test[%d:%d]",
                    fold_idx, seed,
                    tr_start, tr_end, tr_end, val_end, val_end, test_end,
                )
                fr = self._run_fold(
                    fold_idx=fold_idx,
                    seed=seed,
                    features=features,
                    prices=prices,
                    tr_start=tr_start,
                    tr_end=tr_end,
                    val_end=val_end,
                    test_end=test_end,
                    job_id=job_id,
                )
                if fr is not None:
                    fold_results.append(fr)

        result = WalkForwardResult(
            job_id=job_id,
            symbol=self.config.symbol,
            agent_type=self.config.agent_type,
            n_folds=len(folds),
            n_seeds=len(self.config.effective_seeds),
            fold_results=fold_results,
        )
        result.aggregate()
        logger.info(
            "Walk-forward complete job=%s  mean_sharpe=%.4f",
            job_id,
            result.mean_metrics.get("sharpe", float("nan")),
        )
        return result

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    def _generate_folds(
        self, n_bars: int
    ) -> list[tuple[int, int, int, int]]:
        """Generate (tr_start, tr_end, val_end, test_end) index tuples.

        All indices are integer row positions.
        """
        cfg = self.config
        step = cfg.effective_step_bars
        window = cfg.train_bars + cfg.val_bars + cfg.test_bars
        folds: list[tuple[int, int, int, int]] = []
        start = 0
        while start + window <= n_bars:
            tr_start = start
            tr_end = start + cfg.train_bars
            val_end = tr_end + cfg.val_bars
            test_end = val_end + cfg.test_bars
            if tr_end - tr_start >= cfg.min_train_bars:
                folds.append((tr_start, tr_end, val_end, test_end))
            start += step
        return folds

    def _run_fold(
        self,
        fold_idx: int,
        seed: int,
        features: pd.DataFrame,
        prices: pd.Series,
        tr_start: int,
        tr_end: int,
        val_end: int,
        test_end: int,
        job_id: str,
    ) -> FoldResult | None:
        """Train and evaluate one fold × seed combination."""
        train_f = features.iloc[tr_start:tr_end]
        val_f = features.iloc[tr_end:val_end]
        test_f = features.iloc[val_end:test_end]
        train_p = prices.iloc[tr_start:tr_end].reindex(train_f.index)
        val_p = prices.iloc[tr_end:val_end].reindex(val_f.index)
        test_p = prices.iloc[val_end:test_end].reindex(test_f.index)

        lw = self.config.lookback_window
        if len(train_f) <= lw or len(val_f) <= lw or len(test_f) <= lw:
            logger.warning(
                "  fold=%d seed=%d skipped — window too small for lookback=%d",
                fold_idx, seed, lw,
            )
            return None

        # Training-window normalization stats (no leakage).
        norm_mean = train_f.mean()
        norm_std = train_f.std()

        set_seed(seed)

        # Build envs.
        train_env = self._make_env(train_f, train_p, norm_mean, norm_std)
        val_env = self._make_env(val_f, val_p, norm_mean, norm_std)
        vec_train = DummyVecEnv([lambda: train_env])
        vec_val = DummyVecEnv([lambda: val_env])

        # Build model.
        model = self._build_model(vec_train, seed)

        # Callbacks.
        model_name = f"fold{fold_idx}_seed{seed}_{self.config.agent_type}"
        ckpt_dir = self.model_dir / job_id / model_name
        ckpt_dir.mkdir(parents=True, exist_ok=True)

        eval_cb = EvalCallback(
            vec_val,
            best_model_save_path=str(ckpt_dir),
            log_path=str(ckpt_dir),
            eval_freq=max(self.config.eval_freq, 1),
            n_eval_episodes=1,
            deterministic=True,
            verbose=0,
        )
        reward_cb = RewardCurveCallback(record_freq=self.config.eval_freq)
        log_cb = TrainingLogger(log_freq=self.config.eval_freq)

        # Train.
        model.learn(
            total_timesteps=self.config.total_timesteps,
            callback=[eval_cb, reward_cb, log_cb],
        )

        # Save final checkpoint.
        model_path = str(ckpt_dir / "final_model.zip")
        model.save(model_path)

        # Extract best val reward from evaluation file.
        best_val_reward: float | None = None
        eval_npz = ckpt_dir / "evaluations.npz"
        if eval_npz.exists():
            try:
                data = np.load(eval_npz)
                if data["results"].size > 0:
                    best_val_reward = float(np.max(data["results"]))
            except Exception:
                pass

        # Evaluate on test split.
        test_metrics, equity = self._evaluate(
            model, test_f, test_p, norm_mean, norm_std
        )

        return FoldResult(
            fold_idx=fold_idx,
            seed=seed,
            agent_type=self.config.agent_type,
            train_start=features.index[tr_start],
            train_end=features.index[tr_end - 1],
            val_end=features.index[val_end - 1],
            test_end=features.index[test_end - 1],
            model_path=model_path,
            best_val_reward=best_val_reward,
            reward_curve=reward_cb.reward_curve,
            test_metrics=test_metrics,
            equity_curve=equity,
        )

    def _make_env(
        self,
        feats: pd.DataFrame,
        prices: pd.Series,
        norm_mean: pd.Series,
        norm_std: pd.Series,
    ) -> TradingEnv:
        return TradingEnv(
            features=feats,
            prices=prices,
            cost_model=self.cost_model,
            reward_fn=LogReturnReward(),
            lookback_window=self.config.lookback_window,
            normalize_mean=norm_mean,
            normalize_std=norm_std,
        )

    def _build_model(self, vec_env: DummyVecEnv, seed: int):  # type: ignore[return]
        hp = dict(self.config.hyperparams)
        if self.config.agent_type == "ppo":
            return create_ppo_model(vec_env, seed=seed,
                                    learning_rate=self.config.learning_rate,
                                    hyperparams=hp)
        if self.config.agent_type == "sac":
            return create_sac_model(vec_env, seed=seed,
                                    learning_rate=self.config.learning_rate,
                                    hyperparams=hp)
        raise ValueError(f"Unknown agent_type: {self.config.agent_type!r}")

    def _evaluate(
        self,
        model,
        feats: pd.DataFrame,
        prices: pd.Series,
        norm_mean: pd.Series,
        norm_std: pd.Series,
    ) -> tuple[dict[str, float], list[float]]:
        """Run the model deterministically over the test split."""
        env = self._make_env(feats, prices, norm_mean, norm_std)
        obs, _ = env.reset()
        done = False
        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, _, terminated, truncated, _ = env.step(action)
            done = terminated or truncated
        equity = env.equity_curve
        metrics = compute_metrics(equity) if equity else {}
        return metrics, equity
