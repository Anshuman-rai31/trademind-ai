"""Lightweight Pure-NumPy Inference Loader for Stable-Baselines3 PPO MlpPolicy.

Loads saved SB3 `.zip` checkpoints (`best_model.zip`, `final_model.zip`) directly
via stdlib (`zipfile`, `pickle`, `json`) + `numpy` without importing `torch` or
`stable_baselines3` at runtime, preventing 250+ MB memory spikes on small cloud
containers (e.g. Render 512 MB tier). Falls back automatically to `PPO.load`
for non-standard architectures or stochastic sampling.
"""
from __future__ import annotations

import io
import json
import logging
import pickle
import zipfile
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SpaceSpec:
    """Minimal observation_space stub matching Gymnasium Box.shape contract."""

    shape: Tuple[int, ...]


def _resolve_activation(activation_str: str) -> Callable[[np.ndarray], np.ndarray]:
    lower = (activation_str or "").lower()
    if "tanh" in lower or not lower:
        return np.tanh
    if "leakyrelu" in lower:
        return lambda x: np.where(x > 0, x, 0.01 * x)
    if "relu" in lower:
        return lambda x: np.maximum(x, 0.0)
    if "sigmoid" in lower:
        return lambda x: 1.0 / (1.0 + np.exp(-np.clip(x, -60.0, 60.0)))
    if "identity" in lower:
        return lambda x: x
    raise ValueError(f"Unsupported activation function for lightweight inference: {activation_str}")


def _extract_sb3_mlp_state(zip_path: Path) -> Tuple[int, Callable[[np.ndarray], np.ndarray], Dict[str, np.ndarray]]:
    """Extract observation dimension, activation, and policy tensors from an SB3 PPO zip."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        data_meta = json.loads(zf.read("data").decode("utf-8"))
        action_space_meta = data_meta.get("action_space") or {}
        action_type = str(action_space_meta.get(":type:", ""))
        if "Discrete" not in action_type:
            raise ValueError(f"Unsupported action_space for lightweight inference: {action_type}")

        obs_space_meta = data_meta.get("observation_space") or {}
        obs_shape = obs_space_meta.get("_shape") or []
        if not obs_shape:
            raise ValueError("Missing observation_space _shape in SB3 checkpoint metadata.")
        obs_dim = int(obs_shape[0])

        policy_kwargs = data_meta.get("policy_kwargs") or {}
        activation_fn = _resolve_activation(str(policy_kwargs.get("activation_fn", "Tanh")))

        policy_bytes = zf.read("policy.pth")

    with zipfile.ZipFile(io.BytesIO(policy_bytes), "r") as pz:
        storages: Dict[str, np.ndarray] = {}

        def _dtype_for_storage(storage_cls: Any) -> Tuple[np.dtype, int]:
            name = str(storage_cls)
            if "DoubleStorage" in name:
                return np.dtype(np.float64), 8
            if "FloatStorage" in name or "TypedStorage" in name or storage_cls is str:
                return np.dtype(np.float32), 4
            raise pickle.UnpicklingError(f"Unsupported storage type: {name}")

        def _rebuild_tensor(storage: np.ndarray, offset: int, size: Tuple[int, ...], stride: Tuple[int, ...], *_args: Any) -> np.ndarray:
            item_bytes = storage.dtype.itemsize
            byte_strides = tuple(int(s) * item_bytes for s in stride)
            view = np.lib.stride_tricks.as_strided(
                storage[int(offset):],
                shape=tuple(int(d) for d in size),
                strides=byte_strides,
            )
            return view.astype(np.float32, copy=True)

        class _TorchStorageUnpickler(pickle.Unpickler):
            def persistent_load(self, pid: Any) -> np.ndarray:
                if not isinstance(pid, tuple) or len(pid) < 5 or pid[0] != "storage":
                    raise pickle.UnpicklingError(f"Unexpected persistent id: {pid!r}")
                _, storage_cls, key, _location, _count = pid[:5]
                key_str = str(key)
                if key_str not in storages:
                    dt, _ = _dtype_for_storage(storage_cls)
                    raw = pz.read(f"archive/data/{key_str}")
                    storages[key_str] = np.frombuffer(raw, dtype=dt)
                return storages[key_str]

            def find_class(self, module: str, name: str) -> Any:
                if module == "torch._utils" and name == "_rebuild_tensor_v2":
                    return _rebuild_tensor
                if module == "collections" and name == "OrderedDict":
                    return OrderedDict
                if module == "torch":
                    return name
                raise pickle.UnpicklingError(f"Disallowed pickle class: {module}.{name}")

        state_dict = _TorchStorageUnpickler(io.BytesIO(pz.read("archive/data.pkl"))).load()

    if not isinstance(state_dict, dict):
        raise ValueError("Loaded SB3 policy state_dict is not a dictionary.")

    return obs_dim, activation_fn, state_dict


class LightweightPPOPolicy:
    """Pure-NumPy deterministic inference wrapper compatible with SB3 PPO.predict."""

    def __init__(
        self,
        zip_path: Path,
        obs_dim: int,
        activation_fn: Callable[[np.ndarray], np.ndarray],
        state_dict: Dict[str, np.ndarray],
    ) -> None:
        self.zip_path = zip_path
        self.observation_space = SpaceSpec(shape=(obs_dim,))
        self._activation_fn = activation_fn

        # Extract policy MLP hidden layers in numeric layer index order
        layer_indices: List[int] = []
        for k in state_dict:
            if k.startswith("mlp_extractor.policy_net.") and k.endswith(".weight"):
                parts = k.split(".")
                if len(parts) == 4 and parts[2].isdigit():
                    layer_indices.append(int(parts[2]))
        layer_indices.sort()

        if not layer_indices or "action_net.weight" not in state_dict or "action_net.bias" not in state_dict:
            raise ValueError("Checkpoint missing expected MlpPolicy policy_net/action_net weights.")

        self._hidden_layers: List[Tuple[np.ndarray, Optional[np.ndarray]]] = []
        for idx in layer_indices:
            w = state_dict[f"mlp_extractor.policy_net.{idx}.weight"]
            b = state_dict.get(f"mlp_extractor.policy_net.{idx}.bias")
            self._hidden_layers.append((w.T.copy(), b.copy() if b is not None else None))

        self._action_w_t = state_dict["action_net.weight"].T.copy()
        self._action_b = state_dict["action_net.bias"].copy()
        self._sb3_fallback: Any = None

    def predict(
        self,
        observation: Union[np.ndarray, List[float]],
        deterministic: bool = True,
    ) -> Tuple[Any, None]:
        """Run deterministic forward pass through policy network without PyTorch."""
        if not deterministic:
            if self._sb3_fallback is None:
                from stable_baselines3 import PPO

                self._sb3_fallback = PPO.load(str(self.zip_path), device="cpu")
            return self._sb3_fallback.predict(observation, deterministic=False)

        obs = np.asarray(observation, dtype=np.float32)
        is_batched = obs.ndim == 2
        x = obs if is_batched else obs.reshape(1, -1)

        for w_t, b in self._hidden_layers:
            x = x @ w_t
            if b is not None:
                x = x + b
            x = self._activation_fn(x)

        logits = x @ self._action_w_t + self._action_b
        actions = np.argmax(logits, axis=1).astype(np.int64)
        if is_batched:
            return actions, None
        return np.int64(actions[0]), None


def load_ppo_for_inference(path: Path) -> Any:
    """Load an SB3 PPO checkpoint via lightweight NumPy reader, falling back to SB3 if needed."""
    resolved = Path(path)
    try:
        obs_dim, activation_fn, state_dict = _extract_sb3_mlp_state(resolved)
        return LightweightPPOPolicy(resolved, obs_dim, activation_fn, state_dict)
    except Exception as exc:
        logger.warning(
            "Lightweight SB3 loader unavailable for %s (%s); falling back to stable_baselines3.PPO.load",
            resolved.name,
            exc,
        )
        from stable_baselines3 import PPO

        return PPO.load(str(resolved), device="cpu")
