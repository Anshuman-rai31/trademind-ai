"""SAC agent factory."""

from __future__ import annotations

from stable_baselines3 import SAC
from stable_baselines3.common.vec_env import VecEnv

_DEFAULT_SAC_HYPERPARAMS: dict[str, object] = {
    "buffer_size": 100_000,
    "batch_size": 256,
    "gamma": 0.99,
    "tau": 0.005,
    "ent_coef": "auto",
    "train_freq": 1,
    "gradient_steps": 1,
}


def create_sac_model(
    env: VecEnv,
    seed: int = 42,
    learning_rate: float = 3e-4,
    hyperparams: dict[str, object] | None = None,
) -> SAC:
    """Create a SAC MlpPolicy model with sensible defaults.

    SAC handles the continuous action space natively and is well-suited to
    portfolio-weight control. Caller-provided ``hyperparams`` override defaults.
    """
    params = {**_DEFAULT_SAC_HYPERPARAMS}
    if hyperparams:
        params.update(hyperparams)
    return SAC(
        policy="MlpPolicy",
        env=env,
        learning_rate=learning_rate,
        seed=seed,
        verbose=0,
        **params,  # type: ignore[arg-type]
    )
