"""Performance metrics computed from an equity curve.

All metrics are derived from portfolio values that are already *net* of fees
and slippage. Returns are per-bar; annualisation uses ``bars_per_year`` (252
for daily data by default).
"""

from __future__ import annotations

import numpy as np


def compute_metrics(
    equity_curve: list[float] | np.ndarray,
    bars_per_year: int = 252,
    risk_free_rate: float = 0.0,
) -> dict[str, float]:
    """Compute a standard set of performance metrics from an equity curve.

    Args:
        equity_curve: chronological list of portfolio values (net of costs).
        bars_per_year: trading bars per year for annualisation (252 = daily).
        risk_free_rate: annualised risk-free rate for Sharpe/Sortino.

    Returns:
        Dict with total_return, annual_return, volatility, sharpe, sortino,
        max_drawdown, calmar, and bar count.
    """
    equity = np.asarray(equity_curve, dtype=np.float64)
    n = len(equity)
    if n < 2:
        return {
            "total_return": 0.0,
            "annual_return": 0.0,
            "volatility": 0.0,
            "sharpe": 0.0,
            "sortino": 0.0,
            "max_drawdown": 0.0,
            "calmar": 0.0,
            "n_bars": float(n),
        }

    # Per-bar log returns.
    returns = np.log(equity[1:] / equity[:-1])
    n_ret = len(returns)

    total_return = float(equity[-1] / equity[0]) - 1.0

    # Annualised return (CAGR from the holding period).
    years = n_ret / bars_per_year
    annual_return = float((equity[-1] / equity[0]) ** (1.0 / years) - 1.0) if years > 0 else 0.0

    # Annualised volatility.
    vol = float(np.std(returns, ddof=1)) * np.sqrt(bars_per_year) if n_ret > 1 else 0.0

    # Risk-free per-bar rate.
    rf_per_bar = (1.0 + risk_free_rate) ** (1.0 / bars_per_year) - 1.0
    excess = returns - rf_per_bar
    mean_excess = float(np.mean(excess))

    # Sharpe ratio (annualised).
    std_excess = float(np.std(excess, ddof=1)) if n_ret > 1 else 0.0
    if std_excess > 1e-12:
        sharpe = mean_excess / std_excess * np.sqrt(bars_per_year)
    elif mean_excess > 0:
        # Zero volatility with positive mean excess return: perfect Sharpe.
        sharpe = float("inf")
    else:
        sharpe = 0.0

    # Sortino ratio (annualised, downside deviation only).
    downside = returns[returns < 0.0]
    downside_std = float(np.std(downside, ddof=1)) if len(downside) > 1 else 0.0
    sortino = (mean_excess / downside_std * np.sqrt(bars_per_year)) if downside_std > 1e-12 else 0.0

    # Maximum drawdown.
    running_max = np.maximum.accumulate(equity)
    drawdowns = (running_max - equity) / running_max
    max_dd = float(np.max(drawdowns))

    # Calmar ratio (annual return / max drawdown).
    calmar = annual_return / max_dd if max_dd > 1e-12 else 0.0

    return {
        "total_return": total_return,
        "annual_return": annual_return,
        "volatility": vol,
        "sharpe": float(sharpe),
        "sortino": float(sortino),
        "max_drawdown": max_dd,
        "calmar": float(calmar),
        "n_bars": float(n),
    }


def compute_trade_stats(trades: list[dict[str, float]]) -> dict[str, float]:
    """Summarise trade-level statistics from a trade log."""
    if not trades:
        return {"n_trades": 0.0, "total_fees": 0.0, "total_slippage": 0.0, "total_cost": 0.0}
    fees = sum(t.get("fee", 0.0) for t in trades)
    slippage = sum(t.get("slippage", 0.0) for t in trades)
    return {
        "n_trades": float(len(trades)),
        "total_fees": float(fees),
        "total_slippage": float(slippage),
        "total_cost": float(fees + slippage),
    }


def compute_drawdown_series(equity_curve: list[float] | np.ndarray) -> list[float]:
    """Return the per-bar drawdown fraction series (0 = at peak).

    Drawdown at bar *t* is ``(peak_so_far - equity[t]) / peak_so_far``.
    """
    equity = np.asarray(equity_curve, dtype=np.float64)
    if len(equity) == 0:
        return []
    running_max = np.maximum.accumulate(equity)
    drawdowns = (running_max - equity) / running_max
    return [float(d) for d in drawdowns]


def compute_win_loss_stats(trades: list[dict[str, float]]) -> dict[str, float]:
    """Compute win rate, average win, average loss, and profit factor.

    A trade is classified as a "win" if its direction-adjusted notional is
    positive (i.e. a buy that should profit from a price rise, or a sell
    that profits from a fall — proxied by the ``direction`` field sign ×
    the trade's PnL contribution).  When per-trade PnL is not available,
    we use the ``direction`` × ``notional`` heuristic: buys are wins when
    the position later closes above cost; here we approximate by using
    the sign of the trade's notional-weighted direction.

    For the replay engine, win/loss is determined by comparing consecutive
    portfolio values around each trade.
    """
    if not trades:
        return {
            "win_rate": 0.0,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "profit_factor": 0.0,
            "n_wins": 0.0,
            "n_losses": 0.0,
        }

    # Use the `pnl` field if present (set by the replay engine); otherwise
    # fall back to direction * notional as a rough proxy.
    pnls: list[float] = []
    for t in trades:
        if "pnl" in t:
            pnls.append(float(t["pnl"]))
        else:
            direction = t.get("direction", 0)
            notional = t.get("notional", 0.0)
            pnls.append(direction * notional * 0.001)  # tiny proxy

    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]

    n_wins = len(wins)
    n_losses = len(losses)
    total = n_wins + n_losses

    win_rate = n_wins / total if total > 0 else 0.0
    avg_win = float(np.mean(wins)) if wins else 0.0
    avg_loss = float(np.mean(losses)) if losses else 0.0
    gross_profit = sum(wins) if wins else 0.0
    gross_loss = abs(sum(losses)) if losses else 0.0
    profit_factor = gross_profit / gross_loss if gross_loss > 1e-12 else float("inf")

    return {
        "win_rate": float(win_rate),
        "avg_win": float(avg_win),
        "avg_loss": float(avg_loss),
        "profit_factor": float(profit_factor) if np.isfinite(profit_factor) else 999.0,
        "n_wins": float(n_wins),
        "n_losses": float(n_losses),
    }


def compute_turnover(weights_history: list[dict[str, float]] | None = None) -> float:
    """Compute total one-way turnover from a weight-change history.

    Turnover at each bar is ``sum(|w_t - w_{t-1}|) / 2``; total turnover is
    the sum across all bars.

    Args:
        weights_history: list of per-bar ``{symbol: weight}`` dicts.  When
            ``None`` or too short, returns 0.0.
    """
    if not weights_history or len(weights_history) < 2:
        return 0.0
    total = 0.0
    for i in range(1, len(weights_history)):
        prev = weights_history[i - 1]
        curr = weights_history[i]
        all_syms = set(prev) | set(curr)
        total += sum(abs(curr.get(s, 0.0) - prev.get(s, 0.0)) for s in all_syms) / 2.0
    return float(total)


def compute_full_metrics(
    equity_curve: list[float] | np.ndarray,
    trades: list[dict[str, float]] | None = None,
    weights_history: list[dict[str, float]] | None = None,
    bars_per_year: int = 252,
    risk_free_rate: float = 0.0,
) -> dict[str, float]:
    """One-call metrics computation returning every metric the prompt requires.

    This merges :func:`compute_metrics`, :func:`compute_trade_stats`,
    :func:`compute_win_loss_stats`, :func:`compute_turnover`, and adds a
    drawdown series summary — all in one dict.

    Args:
        equity_curve: per-bar portfolio values (net of costs).
        trades: optional trade log (list of dicts).
        weights_history: optional per-bar weight dicts for turnover.
        bars_per_year: annualisation factor.
        risk_free_rate: annualised risk-free rate.

    Returns:
        Dict with all performance, trade, win/loss, and turnover metrics.
    """
    perf = compute_metrics(equity_curve, bars_per_year=bars_per_year,
                           risk_free_rate=risk_free_rate)
    trade_stats = compute_trade_stats(trades or [])
    win_loss = compute_win_loss_stats(trades or [])
    turnover = compute_turnover(weights_history)

    dd_series = compute_drawdown_series(equity_curve)
    avg_drawdown = float(np.mean(dd_series)) if dd_series else 0.0

    result = {
        **perf,
        **trade_stats,
        **win_loss,
        "turnover": turnover,
        "avg_drawdown": avg_drawdown,
    }
    return result
