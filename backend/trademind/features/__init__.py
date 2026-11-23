"""Features module — causal technical-indicator engineering.

Re-exports the :class:`FeatureEngineer` that lives in ``trademind.data.features``
so callers can import from either location.
"""

from trademind.data.features import FeatureEngineer

__all__ = ["FeatureEngineer"]
