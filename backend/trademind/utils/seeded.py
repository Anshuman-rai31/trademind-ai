"""Seeded random number generation for reproducible experiments."""

from __future__ import annotations

import random

import numpy as np


def set_seed(seed: int) -> np.random.Generator:
    """Seed Python, NumPy and return a seeded ``Generator``.

    Centralising seeding here guarantees deterministic data generation and
    training across runs, which is essential for trustworthy backtests.
    """
    random.seed(seed)
    np.random.seed(seed)
    try:
        # Seed torch if available (training reproducibility).
        import torch

        torch.manual_seed(seed)
    except Exception:  # pragma: no cover - torch optional at runtime
        pass
    return np.random.default_rng(seed)
