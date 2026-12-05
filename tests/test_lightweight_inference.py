"""Unit tests verifying pure-NumPy SB3 MlpPolicy inference equivalence."""
from __future__ import annotations

import numpy as np
from stable_baselines3 import PPO

from backend.app.config import PROJECT_ROOT
from backend.app.rl.lightweight_inference import LightweightPPOPolicy, load_ppo_for_inference


def test_lightweight_ppo_matches_sb3_predict_exactly():
    checkpoint = PROJECT_ROOT / "models" / "checkpoints" / "best_model.zip"
    assert checkpoint.exists()

    light_model = load_ppo_for_inference(checkpoint)
    assert isinstance(light_model, LightweightPPOPolicy)
    assert light_model.observation_space.shape == (12,)

    sb3_model = PPO.load(str(checkpoint), device="cpu")
    rng = np.random.default_rng(123)
    samples = rng.uniform(-5.0, 5.0, size=(100, 12)).astype(np.float32)

    for obs in samples:
        light_act, _ = light_model.predict(obs, deterministic=True)
        sb3_act, _ = sb3_model.predict(obs, deterministic=True)
        assert int(light_act) == int(sb3_act)

    batch_acts, _ = light_model.predict(samples, deterministic=True)
    assert batch_acts.shape == (100,)
    for i, obs in enumerate(samples):
        sb3_act, _ = sb3_model.predict(obs, deterministic=True)
        assert int(batch_acts[i]) == int(sb3_act)
