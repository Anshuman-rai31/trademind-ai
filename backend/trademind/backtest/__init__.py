"""Backtesting engine and performance metrics."""

from trademind.backtest.engine import BacktestConfig, BacktestEngine, BacktestResult
from trademind.backtest.metrics import (
    compute_drawdown_series,
    compute_full_metrics,
    compute_metrics,
    compute_trade_stats,
    compute_turnover,
    compute_win_loss_stats,
)
from trademind.backtest.replay import ReplayConfig, ReplayEngine, ReplayResult
from trademind.backtest.report import BacktestReport, generate_report

__all__ = [
    "BacktestEngine",
    "BacktestConfig",
    "BacktestResult",
    "ReplayEngine",
    "ReplayConfig",
    "ReplayResult",
    "compute_metrics",
    "compute_trade_stats",
    "compute_full_metrics",
    "compute_drawdown_series",
    "compute_win_loss_stats",
    "compute_turnover",
    "BacktestReport",
    "generate_report",
]
