"""Custom Stable-Baselines3 training callbacks."""

from __future__ import annotations

from typing import Any

from stable_baselines3.common.callbacks import BaseCallback

from trademind.utils.logging import get_logger

logger = get_logger(__name__)


class TrainingLogger(BaseCallback):
    """Logs training progress at a fixed step interval."""

    def __init__(self, log_freq: int = 1000, verbose: int = 0) -> None:
        super().__init__(verbose)
        self.log_freq = log_freq

    def _on_step(self) -> bool:
        if self.n_calls % self.log_freq == 0:
            infos: list[dict[str, Any]] = self.locals.get("infos", [])
            logger.info(
                "step=%d timesteps=%d",
                self.n_calls,
                self.num_timesteps,
            )
            for info in infos:
                if "portfolio_value" in info:
                    logger.debug("portfolio_value=%.2f", info["portfolio_value"])
        return True


class RewardCurveCallback(BaseCallback):
    """Records (timestep, mean_episode_reward) pairs during training.

    The reward curve is stored in :attr:`reward_curve` as a list of
    ``[timestep, mean_reward]`` pairs and can be persisted after training
    for later visualisation.

    ``record_freq`` controls how often a data point is appended. By default
    it aligns with the evaluation frequency so that each entry corresponds
    to one evaluation event.

    Args:
        record_freq: number of SB3 timesteps between recording points.
        eval_reward_source: when ``True`` try to read the most recent
            evaluation reward from the training logger (requires
            ``EvalCallback`` to have run). When ``False`` or unavailable,
            falls back to the episode reward from ``infos``.
    """

    def __init__(
        self,
        record_freq: int = 1_000,
        verbose: int = 0,
    ) -> None:
        super().__init__(verbose)
        self.record_freq = record_freq
        # list of [timestep, mean_reward] pairs
        self.reward_curve: list[list[float]] = []
        self._ep_rewards: list[float] = []

    def _on_step(self) -> bool:
        # Collect completed episode rewards from info dicts.
        infos: list[dict[str, Any]] = self.locals.get("infos", [])
        for info in infos:
            ep_info = info.get("episode")
            if ep_info is not None:
                self._ep_rewards.append(float(ep_info.get("r", 0.0)))
            elif "portfolio_value" in info:
                # Single-step reward proxy when episode info is absent.
                pass

        if self.num_timesteps % self.record_freq == 0:
            if self._ep_rewards:
                mean_r = sum(self._ep_rewards) / len(self._ep_rewards)
                self._ep_rewards = []
            else:
                # No completed episodes in this window; use 0 as placeholder.
                mean_r = 0.0
            self.reward_curve.append([float(self.num_timesteps), mean_r])

        return True

    def _on_training_end(self) -> None:
        """Flush any remaining episode rewards as the last data point."""
        if self._ep_rewards:
            mean_r = sum(self._ep_rewards) / len(self._ep_rewards)
            self.reward_curve.append([float(self.num_timesteps), mean_r])
            self._ep_rewards = []
