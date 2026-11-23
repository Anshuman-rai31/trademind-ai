"""Risk overlay: enforces position limits, exposure caps, and drawdown de-risking.

The :class:`RiskOverlay` sits *between* the policy (RL agent or baseline)
and the execution layer (:class:`~trademind.env.portfolio.Portfolio`).  It
intercepts the policy's desired target weights and applies hard constraints:

1. **Max position size** — no single asset may exceed
   :attr:`RiskOverlayConfig.max_position_pct` of portfolio value.

2. **Max exposure** — the sum of all long positions may not exceed
   :attr:`RiskOverlayConfig.max_exposure`.  When the policy asks for more
   than this, all weights are scaled down proportionally.

3. **No leverage** — the sum of all *absolute* position weights may not
   exceed 1.0 (i.e. no borrowing).  This is a special case of max exposure
   with the cap set to 1.0, but is enforced separately so it can be toggled
   independently.

4. **Drawdown circuit-breaker** — when the portfolio drawdown exceeds
   :attr:`RiskOverlayConfig.drawdown_threshold`, the overlay *forces
   de-risking* by scaling all target weights toward zero according to
   :attr:`RiskOverlayConfig.derisk_factor`.  When drawdown exceeds
   :attr:`RiskOverlayConfig.halt_threshold`, all positions are forced flat
   (target weight = 0 for every asset) and trading is halted for the
   remainder of the episode.

The overlay is stateless with respect to the policy — it does not modify
the policy's internal state, only the *actions* it produces.  This keeps it
fully decoupled: the same trained agent can be evaluated with or without
the overlay to measure the risk layer's marginal value.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np


class RiskAction(str, Enum):
    """What the overlay did to the policy's action this bar."""

    PASSTHROUGH = "passthrough"       # no change
    CLIPPED = "clipped"               # individual position clipped
    RESCALED = "rescaled"             # exposure exceeded, all weights scaled
    DE_RISKED = "de_risked"           # drawdown triggered partial de-risking
    HALTED = "halted"                 # circuit-breaker → flat


@dataclass(frozen=True)
class RiskOverlayConfig:
    """All constraints applied by :class:`RiskOverlay`.

    Args:
        max_position_pct: maximum weight per single asset (0–1).
        max_exposure: maximum sum of long position weights (0–1+).
            Set to 1.0 to enforce no leverage for long-only.
        no_leverage: when ``True``, hard-cap total absolute exposure to 1.0
            regardless of ``max_exposure``.
        drawdown_threshold: drawdown fraction (0–1) above which partial
            de-risking begins.
        derisk_factor: fraction to scale weights by when in de-risk mode
            (e.g. 0.5 = cut positions in half).
        halt_threshold: drawdown fraction above which all trading halts
            and positions are forced flat.
    """

    max_position_pct: float = 1.0
    max_exposure: float = 1.0
    no_leverage: bool = True
    drawdown_threshold: float = 0.10
    derisk_factor: float = 0.5
    halt_threshold: float = 0.20

    def __post_init__(self) -> None:
        if not 0 < self.max_position_pct <= 1.0:
            raise ValueError(f"max_position_pct must be in (0, 1], got {self.max_position_pct}")
        if not 0 < self.max_exposure:
            raise ValueError(f"max_exposure must be > 0, got {self.max_exposure}")
        if not 0 <= self.drawdown_threshold <= 1.0:
            raise ValueError(f"drawdown_threshold must be in [0, 1], got {self.drawdown_threshold}")
        if not 0 < self.derisk_factor <= 1.0:
            raise ValueError(f"derisk_factor must be in (0, 1], got {self.derisk_factor}")
        if not self.drawdown_threshold <= self.halt_threshold <= 1.0:
            raise ValueError(
                f"halt_threshold ({self.halt_threshold}) must be >= "
                f"drawdown_threshold ({self.drawdown_threshold}) and <= 1.0"
            )


@dataclass
class RiskOverlaySnapshot:
    """Per-bar snapshot of the overlay's state."""

    action: RiskAction
    drawdown: float
    peak_value: float
    portfolio_value: float
    original_weights: dict[str, float]
    adjusted_weights: dict[str, float]
    is_halted: bool


class RiskOverlay:
    """Applies hard risk constraints to policy actions before execution.

    Usage pattern (single-asset)::

        overlay = RiskOverlay(RiskOverlayConfig(max_position_pct=0.95))
        for bar in range(n_bars):
            raw_action = model.predict(obs)          # policy output
            pv = portfolio.value(prices)
            snap = overlay.update("AAPL", raw_weight, pv)
            portfolio.rebalance("AAPL", snap.adjusted_weights["AAPL"], price, cost_model)

    The overlay tracks a running peak for drawdown calculation.  Call
    :meth:`reset` at the start of each episode.
    """

    def __init__(self, config: RiskOverlayConfig | None = None) -> None:
        self.config = config or RiskOverlayConfig()
        self._peak: float | None = None
        self._halted = False
        # Per-bar history for reporting.
        self.history: list[RiskOverlaySnapshot] = []

    def reset(self) -> None:
        """Clear all state for a new episode."""
        self._peak = None
        self._halted = False
        self.history = []

    def update(
        self,
        symbol: str,
        target_weight: float,
        portfolio_value: float,
    ) -> RiskOverlaySnapshot:
        """Apply risk constraints to a single-asset target weight.

        Args:
            symbol: the asset being traded.
            target_weight: the policy's desired portfolio weight (−1 to +1).
            portfolio_value: current total portfolio value (cash + positions).

        Returns:
            :class:`RiskOverlaySnapshot` with the adjusted weight and risk state.
        """
        # Track peak and drawdown.
        if self._peak is None or portfolio_value > self._peak:
            self._peak = portfolio_value
        drawdown = (self._peak - portfolio_value) / self._peak if self._peak > 0 else 0.0

        original = {symbol: target_weight}
        action = RiskAction.PASSTHROUGH
        adjusted = target_weight

        # --- Circuit-breaker: halt ---
        if drawdown >= self.config.halt_threshold:
            self._halted = True

        if self._halted:
            action = RiskAction.HALTED
            adjusted = 0.0
        elif drawdown >= self.config.drawdown_threshold:
            # --- Partial de-risking ---
            action = RiskAction.DE_RISKED
            adjusted = target_weight * self.config.derisk_factor
        else:
            # --- Max position size clip ---
            if abs(adjusted) > self.config.max_position_pct:
                action = RiskAction.CLIPPED
                adjusted = np.sign(adjusted) * self.config.max_position_pct

            # --- Max exposure / no leverage ---
            total_exposure = abs(adjusted)
            cap = min(self.config.max_exposure, 1.0 if self.config.no_leverage else float("inf"))
            if total_exposure > cap:
                action = RiskAction.RESCALED
                adjusted = adjusted * (cap / total_exposure) if total_exposure > 0 else 0.0

        snap = RiskOverlaySnapshot(
            action=action,
            drawdown=drawdown,
            peak_value=self._peak,
            portfolio_value=portfolio_value,
            original_weights=dict(original),
            adjusted_weights={symbol: adjusted},
            is_halted=self._halted,
        )
        self.history.append(snap)
        return snap

    def update_multi(
        self,
        target_weights: dict[str, float],
        portfolio_value: float,
    ) -> RiskOverlaySnapshot:
        """Apply risk constraints to a multi-asset weight vector.

        Args:
            target_weights: ``{symbol: desired_weight}`` from the policy.
            portfolio_value: current total portfolio value.

        Returns:
            :class:`RiskOverlaySnapshot` with adjusted weights for all symbols.
        """
        if self._peak is None or portfolio_value > self._peak:
            self._peak = portfolio_value
        drawdown = (self._peak - portfolio_value) / self._peak if self._peak > 0 else 0.0

        original = dict(target_weights)
        action = RiskAction.PASSTHROUGH
        adjusted = dict(target_weights)

        # --- Circuit-breaker: halt ---
        if drawdown >= self.config.halt_threshold:
            self._halted = True

        if self._halted:
            action = RiskAction.HALTED
            adjusted = {s: 0.0 for s in target_weights}
        elif drawdown >= self.config.drawdown_threshold:
            # --- Partial de-risking: scale all weights ---
            action = RiskAction.DE_RISKED
            adjusted = {s: w * self.config.derisk_factor for s, w in target_weights.items()}
        else:
            # --- Max position size per asset ---
            for s in adjusted:
                if abs(adjusted[s]) > self.config.max_position_pct:
                    action = RiskAction.CLIPPED
                    adjusted[s] = np.sign(adjusted[s]) * self.config.max_position_pct

            # --- Max exposure / no leverage ---
            total_exposure = sum(abs(w) for w in adjusted.values())
            cap = min(self.config.max_exposure, 1.0 if self.config.no_leverage else float("inf"))
            if total_exposure > cap:
                action = RiskAction.RESCALED
                scale = cap / total_exposure if total_exposure > 0 else 0.0
                adjusted = {s: w * scale for s, w in adjusted.items()}

        snap = RiskOverlaySnapshot(
            action=action,
            drawdown=drawdown,
            peak_value=self._peak,
            portfolio_value=portfolio_value,
            original_weights=original,
            adjusted_weights=adjusted,
            is_halted=self._halted,
        )
        self.history.append(snap)
        return snap

    @property
    def is_halted(self) -> bool:
        return self._halted

    @property
    def n_halted_bars(self) -> int:
        """Number of bars where the overlay forced a halt."""
        return sum(1 for s in self.history if s.action == RiskAction.HALTED)

    @property
    def n_de_risked_bars(self) -> int:
        """Number of bars where the overlay triggered partial de-risking."""
        return sum(1 for s in self.history if s.action == RiskAction.DE_RISKED)

    def summary(self) -> dict[str, float]:
        """Aggregate statistics over the episode."""
        total = len(self.history)
        return {
            "total_bars": float(total),
            "passthrough_bars": float(sum(1 for s in self.history if s.action == RiskAction.PASSTHROUGH)),
            "clipped_bars": float(sum(1 for s in self.history if s.action == RiskAction.CLIPPED)),
            "rescaled_bars": float(sum(1 for s in self.history if s.action == RiskAction.RESCALED)),
            "de_risked_bars": float(self.n_de_risked_bars),
            "halted_bars": float(self.n_halted_bars),
            "max_drawdown_observed": float(max((s.drawdown for s in self.history), default=0.0)),
        }
