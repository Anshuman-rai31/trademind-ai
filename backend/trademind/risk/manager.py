"""Position-sizing and drawdown-limit risk manager."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RiskConfig:
    """Risk parameters."""

    max_position_pct: float = 1.0    # max single-asset weight
    max_drawdown_pct: float = 0.20   # circuit-breaker drawdown limit (20%)
    daily_loss_limit: float = 0.05   # max daily loss before halt (5%)
    kelly_fraction: float = 0.5      # fractional Kelly for position sizing


@dataclass(frozen=True)
class RiskSnapshot:
    """Current risk state."""

    peak_value: float
    current_value: float
    drawdown: float           # 0–1
    daily_pnl: float          # fraction
    is_halted: bool
    allowed_position: float   # Kelly-scaled max weight (0–1)


class RiskManager:
    """Tracks drawdown and sizes positions via fractional Kelly.

    This is a research/simulation-only component; it has no live-order authority.
    """

    def __init__(self, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig()
        self._peak: float | None = None
        self._prev_close: float | None = None
        self._halted = False

    def update(self, portfolio_value: float) -> RiskSnapshot:
        """Update state with the latest portfolio value and return a snapshot."""
        if self._peak is None or portfolio_value > self._peak:
            self._peak = portfolio_value

        drawdown = (self._peak - portfolio_value) / self._peak if self._peak else 0.0
        daily_pnl = (
            (portfolio_value - self._prev_close) / self._prev_close
            if self._prev_close
            else 0.0
        )
        self._prev_close = portfolio_value

        # Circuit breaker.
        if drawdown >= self.config.max_drawdown_pct or daily_pnl <= -self.config.daily_loss_limit:
            self._halted = True

        # Kelly-fractional position sizing.
        # Simplified: scale down max position proportionally to drawdown proximity.
        headroom = max(0.0, 1.0 - drawdown / self.config.max_drawdown_pct)
        allowed = self.config.max_position_pct * self.config.kelly_fraction * headroom

        return RiskSnapshot(
            peak_value=self._peak,
            current_value=portfolio_value,
            drawdown=drawdown,
            daily_pnl=daily_pnl,
            is_halted=self._halted,
            allowed_position=min(allowed, self.config.max_position_pct),
        )

    def reset(self) -> None:
        """Reset state (e.g. at the start of a new episode)."""
        self._peak = None
        self._prev_close = None
        self._halted = False
