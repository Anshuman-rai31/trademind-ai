"""Market-regime detection module.

Rule-based detector
-------------------
:class:`~trademind.regimes.detector.RegimeDetector` — SMA-200 trend + vol
percentile (fast, interpretable, no fitting required).

ML-based detectors
------------------
:class:`~trademind.regimes.ml_detector.KMeansRegimeDetector`
:class:`~trademind.regimes.ml_detector.GaussianHMMRegimeDetector`
:class:`~trademind.regimes.ml_detector.MLRegimeDetector` — unified wrapper

Both ML detectors must be ``fit()`` on the training window only; they use
the Viterbi algorithm (HMM) or nearest-centroid (K-Means) for causal
prediction on unseen data.
"""

from trademind.regimes.detector import RegimeDetector, RegimeLabel, RegimeResult
from trademind.regimes.ml_detector import (
    GaussianHMMRegimeDetector,
    KMeansRegimeDetector,
    MLRegimeDetector,
)

__all__ = [
    "RegimeDetector",
    "RegimeLabel",
    "RegimeResult",
    "KMeansRegimeDetector",
    "GaussianHMMRegimeDetector",
    "MLRegimeDetector",
]
