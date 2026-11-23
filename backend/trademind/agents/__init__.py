"""RL agent training pipelines (PPO, SAC) via Stable-Baselines3."""

# Import order matters: trainer must load before baselines and walk_forward
# to avoid a circular import through backtest.__init__ → backtest.engine.
from trademind.agents.callbacks import RewardCurveCallback, TrainingLogger
from trademind.agents.ppo_agent import create_ppo_model
from trademind.agents.sac_agent import create_sac_model
from trademind.agents.trainer import PredictResult, TrainConfig, TrainResult, Trainer
from trademind.agents.manager import AgentManager
from trademind.agents.baselines import BaselineResult, BuyAndHold, MovingAverageCrossover
from trademind.agents.walk_forward import (
    FoldResult,
    WalkForwardConfig,
    WalkForwardResult,
    WalkForwardRunner,
)

__all__ = [
    # callbacks
    "TrainingLogger",
    "RewardCurveCallback",
    # factories
    "create_ppo_model",
    "create_sac_model",
    # trainer
    "TrainConfig",
    "Trainer",
    "TrainResult",
    "PredictResult",
    # manager
    "AgentManager",
    # walk-forward
    "WalkForwardConfig",
    "WalkForwardRunner",
    "WalkForwardResult",
    "FoldResult",
    # baselines
    "BuyAndHold",
    "MovingAverageCrossover",
    "BaselineResult",
]
