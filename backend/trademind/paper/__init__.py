"""Paper-trading engine: simulated execution with no live capital."""

from trademind.paper.broker import FillResult, SimulatedBroker
from trademind.paper.loop import (
    PaperLoopConfig,
    PaperTickResult,
    PaperTradingLoop,
    get_active_loop,
    register_loop,
    stop_active_loop,
)
from trademind.paper.trader import PaperTrader, PaperTraderConfig, PaperTraderState

__all__ = [
    "PaperTrader",
    "PaperTraderConfig",
    "PaperTraderState",
    "SimulatedBroker",
    "FillResult",
    "PaperTradingLoop",
    "PaperLoopConfig",
    "PaperTickResult",
    "get_active_loop",
    "register_loop",
    "stop_active_loop",
]
