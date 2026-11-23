"""PPO agent factory."""

from __future__ import annotations

from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import VecEnv

_DEFAULT_PPO_HYPERPARAMS: dict[str, object] = {
    "n_steps": 2048,
    "batch_size": 64,
    "gamma": 0.99,
    "gae_lambda": 0.95,
    "clip_range": 0.2,
    "ent_coef": 0.01,
    "n_epochs": 10,
}


def create_ppo_model(
    env: VecEnv,
    seed: int = 42,
    learning_rate: float = 3e-4,
    hyperparams: dict[str, object] | None = None,
) -> PPO:
    """Create a PPO MlpPolicy model with sensible defaults.

    Caller-provided ``hyperparams`` override the defaults.
    """
    params = {**_DEFAULT_PPO_HYPERPARAMS}
    if hyperparams:
        params.update(hyperparams)
    return PPO(
        policy="MlpPolicy",
        env=env,
        learning_rate=learning_rate,
        seed=seed,
        verbose=0,
        **params,  # type: ignore[arg-type]
    )
