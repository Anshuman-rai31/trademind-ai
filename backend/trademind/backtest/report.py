"""Backtest report generation (human-readable summaries)."""

from __future__ import annotations

from dataclasses import dataclass

from trademind.backtest.engine import BacktestResult


@dataclass
class BacktestReport:
    """A formatted textual report derived from a :class:`BacktestResult`."""

    session_id: str
    text: str


def generate_report(result: BacktestResult) -> BacktestReport:
    """Produce a concise textual summary of a backtest result."""
    m = result.metrics
    lines = [
        f"=== Backtest Report (session {result.session_id}) ===",
        f"Agent:   {result.agent_type}",
        f"Symbol:  {result.symbol}",
        f"Split:   train={result.split_sizes[0]} val={result.split_sizes[1]} test={result.split_sizes[2]}",
        "",
        "Performance (net of fees & slippage):",
        f"  Total Return:    {m.get('total_return', 0):+.4%}",
        f"  Annual Return:    {m.get('annual_return', 0):+.4%}",
        f"  Volatility:       {m.get('volatility', 0):.4%}",
        f"  Sharpe Ratio:     {m.get('sharpe', 0):.4f}",
        f"  Sortino Ratio:    {m.get('sortino', 0):.4f}",
        f"  Max Drawdown:     {m.get('max_drawdown', 0):.4%}",
        f"  Calmar Ratio:     {m.get('calmar', 0):.4f}",
        "",
        "Trading:",
        f"  Trades:           {int(m.get('n_trades', 0))}",
        f"  Total Fees:       ${m.get('total_fees', 0):,.2f}",
        f"  Total Slippage:   ${m.get('total_slippage', 0):,.2f}",
        f"  Total Cost:       ${m.get('total_cost', 0):,.2f}",
        f"  Bars Evaluated:   {int(m.get('n_bars', 0))}",
    ]
    if result.train_reward is not None:
        lines.append(f"\n  Best Val Reward:  {result.train_reward:.4f}")
    lines.append("=" * 42)
    return BacktestReport(session_id=result.session_id, text="\n".join(lines))
