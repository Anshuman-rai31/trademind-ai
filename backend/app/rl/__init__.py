"""TradeMind Phase 5 & 6 Reinforcement Learning Package.

Provides Gymnasium-compatible trading environments and Stable-Baselines3 PPO
agent training, validation-based model selection, artifact persistence, and
comparative benchmark evaluation against Phase 4 strategies.
"""

from gymnasium.envs.registration import register

from .actions import TradingAction
from .config import EnvConfig
from .environment import TradingEnvironment

register(
    id="TradeMind-v0",
    entry_point="backend.app.rl.environment:TradingEnvironment",
)

_TRAINING_EXPORTS = {
    "TestBenchmarkReport",
    "TrainingConfig",
    "TrainingResult",
    "ValidationCallback",
    "evaluate_on_test_period",
    "evaluate_policy_in_env",
    "prepare_splits_with_warmup",
    "train_ppo_agent",
}


def __getattr__(name: str):
    if name in _TRAINING_EXPORTS:
        from . import training

        return getattr(training, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    # Environment & Actions
    "TradingAction",
    "EnvConfig",
    "TradingEnvironment",
    # Training & Evaluation
    "TrainingConfig",
    "TrainingResult",
    "ValidationCallback",
    "TestBenchmarkReport",
    "train_ppo_agent",
    "evaluate_policy_in_env",
    "evaluate_on_test_period",
    "prepare_splits_with_warmup",
]
