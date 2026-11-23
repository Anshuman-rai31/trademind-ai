"""Evaluation script: compares PPO, SAC, MA crossover, and buy-and-hold.

Trains PPO and SAC agents with N seeds on the training split, evaluates all
four strategies on the *untouched* test split (same data, same costs), and
produces:

  1. A markdown report with mean ± std comparison tables.
  2. Equity-curve comparison chart (PNG).

All results are net of fees and slippage. The test split is never used during
training or hyperparameter selection.

Usage::

    python scripts/evaluate.py --n_seeds 5 --timesteps 10000

    python scripts/evaluate.py --symbol BTC-USD --n_bars 1000 --seeds 0 1 2 3 4

All output files are written to ``output/`` relative to the backend directory.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

# Ensure the backend package is importable when run from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")  # non-interactive backend
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from stable_baselines3.common.vec_env import DummyVecEnv

from trademind.agents.ppo_agent import create_ppo_model
from trademind.agents.sac_agent import create_sac_model
from trademind.agents.baselines import BuyAndHold, MovingAverageCrossover
from trademind.agents.trainer import TrainConfig, Trainer
from trademind.backtest.metrics import compute_metrics, compute_full_metrics
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.models import SplitConfig
from trademind.data.splitter import DataSplitter
from trademind.env.fees import TransactionCostModel
from trademind.env.trading_env import TradingEnv
from trademind.utils.seeded import set_seed


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output"

METRIC_KEYS = [
    "total_return",
    "sharpe",
    "sortino",
    "max_drawdown",
    "volatility",
    "calmar",
]

METRIC_FORMATS: dict[str, str] = {
    "total_return": "{:+.4f}",
    "sharpe": "{:.4f}",
    "sortino": "{:.4f}",
    "max_drawdown": "{:.4f}",
    "volatility": "{:.4f}",
    "calmar": "{:.4f}",
}


# ---------------------------------------------------------------------------
# Strategy runners
# ---------------------------------------------------------------------------

def run_agent(
    agent_type: str,
    train_f: pd.DataFrame,
    train_p: pd.Series,
    val_f: pd.DataFrame,
    val_p: pd.Series,
    test_f: pd.DataFrame,
    test_p: pd.Series,
    seed: int,
    total_timesteps: int,
    lookback: int,
    fee_rate: float,
    slippage_rate: float,
    model_dir: Path,
) -> dict[str, Any]:
    """Train one agent (PPO or SAC) with a given seed, evaluate on test."""
    set_seed(seed)
    cost = TransactionCostModel(fee_rate=fee_rate, slippage_rate=slippage_rate)

    trainer = Trainer(
        cost_model=cost,
        lookback_window=lookback,
        model_dir=model_dir,
    )

    config = TrainConfig(
        agent_type=agent_type,  # type: ignore[arg-type]
        total_timesteps=total_timesteps,
        seed=seed,
        model_name=f"eval_{agent_type}_seed{seed}",
        hyperparams={"n_steps": 256, "batch_size": 64, "n_epochs": 3} if agent_type == "ppo" else
                     {"buffer_size": 5000, "batch_size": 64, "train_freq": 1},
    )

    norm_mean = train_f.mean()
    norm_std = train_f.std()

    # Train.
    train_result = trainer.train(
        train_f, train_p, val_f, val_p, config, symbol="EVAL",
    )

    # Predict on test (deterministic, net of costs).
    predict = trainer.predict(
        model_path=train_result.model_path,
        features=test_f,
        prices=test_p,
        normalize_mean=norm_mean,
        normalize_std=norm_std,
        symbol="EVAL",
    )

    return {
        "equity": predict.equity_curve,
        "metrics": compute_metrics(predict.equity_curve),
        "n_trades": len(predict.trades),
    }


def run_baseline(
    name: str,
    features: pd.DataFrame,
    prices: pd.Series,
    norm_mean: pd.Series,
    norm_std: pd.Series,
    lookback: int,
    fee_rate: float,
    slippage_rate: float,
) -> dict[str, Any]:
    """Run a baseline strategy (buy-and-hold or MA crossover)."""
    cost = TransactionCostModel(fee_rate=fee_rate, slippage_rate=slippage_rate)
    if name == "buy_and_hold":
        strat = BuyAndHold(cost_model=cost)
    elif name == "ma_crossover":
        strat = MovingAverageCrossover(fast_window=10, slow_window=50, cost_model=cost)
    else:
        raise ValueError(f"Unknown baseline: {name}")

    result = strat.run(
        features, prices,
        normalize_mean=norm_mean,
        normalize_std=norm_std,
        symbol="EVAL",
        lookback_window=lookback,
    )

    return {
        "equity": result.equity_curve,
        "metrics": compute_metrics(result.equity_curve),
        "n_trades": len(result.trades),
    }


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def aggregate_runs(runs: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Compute mean and std of each metric across runs."""
    if not runs:
        return {"mean": {}, "std": {}}
    all_metrics = [r["metrics"] for r in runs]
    keys = set()
    for m in all_metrics:
        keys.update(m.keys())

    mean: dict[str, float] = {}
    std: dict[str, float] = {}
    for k in sorted(keys):
        vals = [float(m.get(k, float("nan"))) for m in all_metrics]
        vals = [v for v in vals if not np.isnan(v)]
        if vals:
            mean[k] = float(np.mean(vals))
            std[k] = float(np.std(vals))
        else:
            mean[k] = float("nan")
            std[k] = 0.0
    return {"mean": mean, "std": std}


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def generate_markdown_report(
    results: dict[str, dict[str, Any]],
    n_seeds: int,
    config: dict[str, Any],
    chart_path: str | None,
) -> str:
    """Build the markdown evaluation report."""
    lines: list[str] = []
    lines.append("# TradeMind Evaluation Report\n")
    lines.append(f"**Strategies compared:** {', '.join(results.keys())}")
    lines.append(f"**Seeds:** {n_seeds}")
    lines.append(f"**Train/Val/Test split:** {config['train_ratio']:.0%}/{config['val_ratio']:.0%}/{config['test_ratio']:.0%}")
    lines.append(f"**Timesteps per agent:** {config['total_timesteps']:,}")
    lines.append(f"**Fee rate:** {config['fee_rate']:.4f}")
    lines.append(f"**Slippage rate:** {config['slippage_rate']:.4f}")
    lines.append(f"**All results net of fees and slippage. Test split is out-of-sample.**\n")

    # ── Metrics comparison table ──
    lines.append("## Metrics (mean ± std across seeds)\n")
    header = "| Strategy | " + " | ".join(k.upper().replace("_", " ") for k in METRIC_KEYS) + " |"
    sep = "|----------|" + "|".join(["----------"] * len(METRIC_KEYS)) + "|"
    lines.append(header)
    lines.append(sep)

    for strat_name, strat_data in results.items():
        agg = strat_data["aggregated"]
        row_cells = []
        for k in METRIC_KEYS:
            m = agg["mean"].get(k, float("nan"))
            s = agg["std"].get(k, 0.0)
            fmt = METRIC_FORMATS.get(k, "{:.4f}")
            if np.isnan(m):
                row_cells.append("N/A")
            else:
                row_cells.append(f"{fmt.format(m)} ± {fmt.format(s)}")
        lines.append(f"| {strat_name} | " + " | ".join(row_cells) + " |")

    # ── Trade stats ──
    lines.append("\n## Trade Statistics\n")
    lines.append("| Strategy | N Trades (mean) |")
    lines.append("|----------|----------------|")
    for strat_name, strat_data in results.items():
        n_trades = [r.get("n_trades", 0) for r in strat_data["runs"]]
        mean_trades = float(np.mean(n_trades)) if n_trades else 0.0
        lines.append(f"| {strat_name} | {mean_trades:.1f} |")

    # ── Equity curve chart ──
    if chart_path:
        lines.append(f"\n## Equity Curves\n")
        lines.append(f"![Equity Curves]({chart_path})\n")

    # ── Per-strategy detail ──
    lines.append("\n## Per-Strategy Detail\n")
    for strat_name, strat_data in results.items():
        lines.append(f"### {strat_name}\n")
        agg = strat_data["aggregated"]
        lines.append("| Metric | Mean | Std |")
        lines.append("|--------|------|-----|")
        for k in sorted(agg["mean"].keys()):
            m = agg["mean"][k]
            s = agg["std"][k]
            fmt = METRIC_FORMATS.get(k, "{:.6f}")
            if np.isnan(m):
                lines.append(f"| {k} | N/A | N/A |")
            else:
                lines.append(f"| {k} | {fmt.format(m)} | {fmt.format(s)} |")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Chart generation
# ---------------------------------------------------------------------------

def generate_equity_chart(
    results: dict[str, dict[str, Any]],
    output_path: Path,
) -> str:
    """Generate and save an equity-curve comparison chart as PNG."""
    fig, ax = plt.subplots(figsize=(12, 6))
    fig.patch.set_facecolor("#0A0A0A")
    ax.set_facecolor("#0A0A0A")

    colors = {
        "PPO": "#D9B45A",
        "SAC": "#E8C878",
        "buy_and_hold": "#6B9E6B",
        "ma_crossover": "#9A968E",
    }

    for strat_name, strat_data in results.items():
        runs = strat_data["runs"]
        if not runs:
            continue
        # Plot each seed's equity curve with low alpha.
        for i, run in enumerate(runs):
            eq = run["equity"]
            alpha = 0.3 if len(runs) > 1 else 0.8
            color = colors.get(strat_name, "#EDEAE2")
            ax.plot(eq, color=color, alpha=alpha, linewidth=1)
        # Plot mean equity curve with solid line.
        min_len = min(len(r["equity"]) for r in runs) if runs else 0
        if min_len > 0:
            mean_eq = np.mean([r["equity"][:min_len] for r in runs], axis=0)
            ax.plot(mean_eq, color=colors.get(strat_name, "#EDEAE2"),
                    linewidth=2, label=strat_name)

    ax.set_title("Equity Curves — Out-of-Sample Test Period", color="#EDEAE2", fontsize=13)
    ax.set_xlabel("Bar", color="#9A968E", fontsize=10)
    ax.set_ylabel("Portfolio Value", color="#9A968E", fontsize=10)
    ax.tick_params(colors="#5A5854")
    ax.spines["bottom"].set_color("#222")
    ax.spines["left"].set_color("#222")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", facecolor="#111", edgecolor="#333", labelcolor="#EDEAE2")
    ax.grid(True, color="#1A1A1A", linestyle="--", alpha=0.5)

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    return output_path.name


# ---------------------------------------------------------------------------
# Main evaluation
# ---------------------------------------------------------------------------

def run_evaluation(
    symbol: str = "EVAL",
    n_bars: int = 800,
    n_seeds: int = 5,
    seeds: list[int] | None = None,
    total_timesteps: int = 10_000,
    lookback: int = 20,
    train_ratio: float = 0.6,
    val_ratio: float = 0.2,
    fee_rate: float = 0.001,
    slippage_rate: float = 0.0005,
) -> str:
    """Run the full evaluation and return the markdown report string."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if seeds is None:
        seeds = list(range(n_seeds))

    # 1. Generate data.
    print(f"Generating {n_bars} bars of synthetic data for {symbol}...")
    bars = generate_synthetic_candles(symbol, n_bars=n_bars, seed=0)
    engineer = FeatureEngineer()
    fm = engineer.transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)

    # 2. Chronological split.
    test_ratio = 1.0 - train_ratio - val_ratio
    splitter = DataSplitter(SplitConfig(train_ratio, val_ratio, test_ratio))
    split = splitter.split(features)
    print(f"Split: train={len(split.train)} val={len(split.validation)} test={len(split.test)}")

    # Align prices.
    train_p = prices.reindex(split.train.index).dropna()
    val_p = prices.reindex(split.validation.index).dropna()
    test_p = prices.reindex(split.test.index).dropna()
    train_f = split.train.loc[train_p.index]
    val_f = split.validation.loc[val_p.index]
    test_f = split.test.loc[test_p.index]

    norm_mean = train_f.mean()
    norm_std = train_f.std()

    model_dir = OUTPUT_DIR / "models"
    model_dir.mkdir(exist_ok=True)

    results: dict[str, dict[str, Any]] = {}

    # 3. Train and evaluate RL agents.
    for agent_type in ["PPO", "SAC"]:
        print(f"\n{'='*50}")
        print(f"Training {agent_type} with {len(seeds)} seeds...")
        runs: list[dict[str, Any]] = []
        for seed in seeds:
            print(f"  seed={seed}...", end=" ")
            run = run_agent(
                agent_type=agent_type.lower(),
                train_f=train_f, train_p=train_p,
                val_f=val_f, val_p=val_p,
                test_f=test_f, test_p=test_p,
                seed=seed,
                total_timesteps=total_timesteps,
                lookback=lookback,
                fee_rate=fee_rate,
                slippage_rate=slippage_rate,
                model_dir=model_dir,
            )
            runs.append(run)
            print(f"sharpe={run['metrics'].get('sharpe', 0):.3f}")
        results[agent_type] = {
            "runs": runs,
            "aggregated": aggregate_runs(runs),
        }

    # 4. Run baselines (deterministic, no seeds needed).
    print(f"\n{'='*50}")
    print("Running baselines...")
    for name in ["buy_and_hold", "ma_crossover"]:
        print(f"  {name}...", end=" ")
        run = run_baseline(
            name, test_f, test_p, norm_mean, norm_std,
            lookback, fee_rate, slippage_rate,
        )
        print(f"sharpe={run['metrics'].get('sharpe', 0):.3f}")
        results[name] = {
            "runs": [run],
            "aggregated": aggregate_runs([run]),
        }

    # 5. Generate chart.
    chart_path = generate_equity_chart(results, OUTPUT_DIR / "equity_curves.png")

    # 6. Generate markdown report.
    report = generate_markdown_report(
        results=results,
        n_seeds=len(seeds),
        config={
            "train_ratio": train_ratio,
            "val_ratio": val_ratio,
            "test_ratio": test_ratio,
            "total_timesteps": total_timesteps,
            "fee_rate": fee_rate,
            "slippage_rate": slippage_rate,
        },
        chart_path=chart_path,
    )

    report_file = OUTPUT_DIR / "evaluation_report.md"
    report_file.write_text(report, encoding="utf-8")
    print(f"\n{'='*50}")
    print(f"Report saved to: {report_file}")
    print(f"Chart saved to: {OUTPUT_DIR / 'equity_curves.png'}")
    print(f"\n{report}")
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Evaluate PPO, SAC, MA crossover, and buy-and-hold.")
    p.add_argument("--symbol", default="EVAL", help="Symbol name for the report.")
    p.add_argument("--n_bars", type=int, default=800, help="Bars of synthetic data.")
    p.add_argument("--n_seeds", type=int, default=5, help="Number of RL training seeds.")
    p.add_argument("--seeds", nargs="+", type=int, default=None, help="Explicit seed list.")
    p.add_argument("--timesteps", type=int, default=10_000, help="SB3 training timesteps per agent.")
    p.add_argument("--lookback", type=int, default=20, help="Observation lookback window.")
    p.add_argument("--train_ratio", type=float, default=0.6)
    p.add_argument("--val_ratio", type=float, default=0.2)
    p.add_argument("--fee_rate", type=float, default=0.001)
    p.add_argument("--slippage_rate", type=float, default=0.0005)
    return p.parse_args()


if __name__ == "__main__":
    args = _parse()
    run_evaluation(
        symbol=args.symbol,
        n_bars=args.n_bars,
        n_seeds=args.n_seeds,
        seeds=args.seeds,
        total_timesteps=args.timesteps,
        lookback=args.lookback,
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        fee_rate=args.fee_rate,
        slippage_rate=args.slippage_rate,
    )
