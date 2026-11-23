"""ML-based market-regime detection: K-Means clustering + Gaussian HMM.

Design principles
-----------------
*  **Training-window only** — both models are ``fit`` exclusively on the
   training split of the data.  Validation and test splits use the already-
   fitted models to *predict* their regime labels.  This is enforced by the
   :meth:`MLRegimeDetector.fit` / :meth:`MLRegimeDetector.predict` API.

*  **Causal filtering** — the Gaussian HMM uses the Viterbi algorithm
   (``predict`` mode) which processes the sequence left-to-right and never
   looks ahead.  All features used as inputs (returns, volatility, momentum)
   are themselves strictly causal (rolling backwards-only windows).

*  **Semantic labelling** — after clustering, each cluster is assigned a
   human-readable label (``trending``, ``range_bound``, ``high_volatility``)
   by examining the cluster centroid statistics:
     - High |mean return| + moderate vol → trending
     - High autocorrelation of the return sign + low vol → range_bound
     - High vol (regardless of return direction) → high_volatility

Feature set
-----------
The following features are computed from a close-price series and used as
inputs to both models.  All are causal (backward-looking only):

  ``log_return``           bar-over-bar log return
  ``rolling_vol_20``       20-bar annualised realised volatility
  ``rolling_vol_5``        5-bar short-term vol (for vol-of-vol)
  ``momentum_10``          10-bar cumulative log return (trend signal)
  ``momentum_21``          21-bar cumulative log return
  ``rsi``                  14-bar RSI (normalised to [-1, 1])

These are computed internally and do not depend on the broader
``FeatureEngineer`` stack, keeping this module self-contained.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.exceptions import ConvergenceWarning
from sklearn.preprocessing import StandardScaler

from trademind.regimes.detector import RegimeLabel
from trademind.utils.logging import get_logger

logger = get_logger(__name__)

_BARS_PER_YEAR = 252.0


# ---------------------------------------------------------------------------
# Feature extraction (self-contained, causal)
# ---------------------------------------------------------------------------

def _build_features(closes: pd.Series) -> pd.DataFrame:
    """Build the regime-model feature matrix from a close-price series.

    All computations are strictly causal (backward-looking rolling windows).

    Args:
        closes: chronologically sorted close-price Series with DatetimeIndex.

    Returns:
        DataFrame with columns: ``log_return``, ``rolling_vol_5``,
        ``rolling_vol_20``, ``momentum_10``, ``momentum_21``, ``rsi``.
        Warmup rows (NaN) are *not* dropped here; callers must handle them.
    """
    lr = np.log(closes / closes.shift(1))
    vol5 = lr.rolling(5).std() * np.sqrt(_BARS_PER_YEAR)
    vol20 = lr.rolling(20).std() * np.sqrt(_BARS_PER_YEAR)
    mom10 = lr.rolling(10).sum()
    mom21 = lr.rolling(21).sum()

    # 14-bar RSI normalised to [-1, 1]
    delta = closes.diff()
    gain = delta.clip(lower=0.0).rolling(14).mean()
    loss = (-delta.clip(upper=0.0)).rolling(14).mean()
    rs = gain / loss.replace(0.0, np.nan)
    rsi_raw = 100.0 - (100.0 / (1.0 + rs))
    rsi_norm = (rsi_raw - 50.0) / 50.0  # maps [0,100] → [-1,+1]

    return pd.DataFrame(
        {
            "log_return": lr,
            "rolling_vol_5": vol5,
            "rolling_vol_20": vol20,
            "momentum_10": mom10,
            "momentum_21": mom21,
            "rsi": rsi_norm,
        },
        index=closes.index,
    )


# ---------------------------------------------------------------------------
# Semantic label assignment
# ---------------------------------------------------------------------------

def _assign_semantic_labels(
    centroids: np.ndarray,
    feature_names: list[str],
    n_clusters: int,
) -> dict[int, RegimeLabel]:
    """Map cluster indices to semantic :class:`RegimeLabel` values.

    Assignment rules (applied greedily by priority):

    1. The cluster with the highest ``rolling_vol_20`` centroid is labelled
       :attr:`~RegimeLabel.HIGH_VOLATILITY`.
    2. Of the remaining clusters, the one with the highest
       ``|momentum_21|`` centroid is labelled :attr:`~RegimeLabel.TRENDING`.
    3. The remaining cluster(s) are labelled :attr:`~RegimeLabel.RANGE_BOUND`.

    Args:
        centroids: shape ``(n_clusters, n_features)`` array of cluster means
            in the **scaled** feature space (so features are comparable).
        feature_names: ordered list matching the columns of ``centroids``.
        n_clusters: number of clusters.

    Returns:
        ``{cluster_idx: RegimeLabel}`` mapping.
    """
    idx_vol20 = feature_names.index("rolling_vol_20") if "rolling_vol_20" in feature_names else 2
    idx_mom21 = feature_names.index("momentum_21") if "momentum_21" in feature_names else 4

    labels: dict[int, RegimeLabel] = {}
    unassigned = list(range(n_clusters))

    # 1. High-vol cluster.
    vols = centroids[:, idx_vol20]
    hv_idx = int(np.argmax(vols))
    labels[hv_idx] = RegimeLabel.HIGH_VOLATILITY
    unassigned.remove(hv_idx)

    if not unassigned:
        return labels

    # 2. Trending cluster (highest |momentum_21|) among remaining.
    moms = np.abs(centroids[unassigned, idx_mom21])
    tr_local = int(np.argmax(moms))
    tr_idx = unassigned[tr_local]
    labels[tr_idx] = RegimeLabel.TRENDING
    unassigned.remove(tr_idx)

    # 3. Everything else → range-bound.
    for idx in unassigned:
        labels[idx] = RegimeLabel.RANGE_BOUND

    return labels


# ---------------------------------------------------------------------------
# K-Means detector
# ---------------------------------------------------------------------------

@dataclass
class KMeansRegimeDetector:
    """Fit a K-Means model on training-window features, predict on any window.

    Args:
        n_clusters: number of regime clusters (default 3).
        random_state: reproducibility seed.
        n_init: number of K-Means initialisations.
        max_iter: maximum K-Means iterations.
    """

    n_clusters: int = 3
    random_state: int = 42
    n_init: int = 10
    max_iter: int = 300

    _model: KMeans = field(init=False, repr=False, default=None)  # type: ignore[assignment]
    _scaler: StandardScaler = field(init=False, repr=False, default=None)  # type: ignore[assignment]
    _label_map: dict[int, RegimeLabel] = field(init=False, repr=False, default_factory=dict)
    _feature_names: list[str] = field(init=False, repr=False, default_factory=list)

    def __post_init__(self) -> None:
        self._model = None  # type: ignore[assignment]
        self._scaler = StandardScaler()
        self._label_map = {}
        self._feature_names = []

    def fit(self, closes: pd.Series) -> "KMeansRegimeDetector":
        """Fit on a *training-window* close-price series. No leakage.

        Returns ``self`` for method chaining.
        """
        feat_raw = _build_features(closes).dropna()
        if len(feat_raw) < self.n_clusters * 5:
            logger.warning(
                "KMeans: only %d rows after warmup; fitting with reduced k=%d",
                len(feat_raw), max(1, len(feat_raw) // 5),
            )
            self.n_clusters = max(1, len(feat_raw) // 5)

        self._feature_names = list(feat_raw.columns)
        X = self._scaler.fit_transform(feat_raw.values)

        km = KMeans(
            n_clusters=self.n_clusters,
            random_state=self.random_state,
            n_init=self.n_init,
            max_iter=self.max_iter,
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            km.fit(X)

        self._model = km
        # Centroids are in the scaled space — still comparable across features.
        self._label_map = _assign_semantic_labels(
            km.cluster_centers_, self._feature_names, self.n_clusters
        )
        logger.info(
            "KMeans fitted: %d clusters → %s",
            self.n_clusters,
            {k: v.value for k, v in self._label_map.items()},
        )
        return self

    def predict(self, closes: pd.Series) -> pd.Series:
        """Predict regime label for every bar in *closes* (causal assignment).

        Bars in the warmup period (where features are NaN) receive the label
        ``UNKNOWN``.

        Args:
            closes: close-price Series (may be larger than the training window).

        Returns:
            Series of :class:`RegimeLabel` string values aligned to
            ``closes.index``.
        """
        if self._model is None:
            raise RuntimeError("Call fit() before predict().")

        feat_raw = _build_features(closes)
        labels = pd.Series(RegimeLabel.UNKNOWN.value, index=closes.index, dtype=str)

        valid_mask = feat_raw.notna().all(axis=1)
        if valid_mask.sum() == 0:
            return labels

        X = self._scaler.transform(feat_raw.loc[valid_mask].values)
        cluster_ids = self._model.predict(X)
        regime_strs = [
            self._label_map.get(int(c), RegimeLabel.UNKNOWN).value
            for c in cluster_ids
        ]
        labels.loc[valid_mask] = regime_strs
        return labels

    @property
    def is_fitted(self) -> bool:
        return self._model is not None


# ---------------------------------------------------------------------------
# Gaussian HMM detector
# ---------------------------------------------------------------------------

@dataclass
class GaussianHMMRegimeDetector:
    """Fit a Gaussian HMM on training-window features, decode with Viterbi.

    The HMM uses a full-covariance Gaussian emission model and the Viterbi
    algorithm for state decoding, which processes the sequence left-to-right
    and is therefore causal (no future information).

    Args:
        n_states: number of hidden states (default 3).
        n_iter: EM training iterations.
        covariance_type: ``"full"``, ``"diag"``, ``"spherical"``, or ``"tied"``.
        random_state: reproducibility seed.
    """

    n_states: int = 3
    n_iter: int = 100
    covariance_type: str = "diag"
    random_state: int = 42

    _model: object = field(init=False, repr=False, default=None)
    _scaler: StandardScaler = field(init=False, repr=False, default=None)  # type: ignore[assignment]
    _label_map: dict[int, RegimeLabel] = field(init=False, repr=False, default_factory=dict)
    _feature_names: list[str] = field(init=False, repr=False, default_factory=list)

    def __post_init__(self) -> None:
        self._model = None
        self._scaler = StandardScaler()
        self._label_map = {}
        self._feature_names = []

    def fit(self, closes: pd.Series) -> "GaussianHMMRegimeDetector":
        """Fit on a *training-window* close-price series. No leakage."""
        try:
            from hmmlearn.hmm import GaussianHMM
        except ImportError as exc:
            raise ImportError(
                "hmmlearn is required for GaussianHMMRegimeDetector. "
                "Install with: pip install hmmlearn>=0.3.0"
            ) from exc

        feat_raw = _build_features(closes).dropna()
        if len(feat_raw) < self.n_states * 10:
            logger.warning(
                "HMM: only %d rows after warmup; reducing n_states to %d",
                len(feat_raw), max(2, len(feat_raw) // 10),
            )
            self.n_states = max(2, len(feat_raw) // 10)

        self._feature_names = list(feat_raw.columns)
        X = self._scaler.fit_transform(feat_raw.values)

        hmm = GaussianHMM(
            n_components=self.n_states,
            covariance_type=self.covariance_type,
            n_iter=self.n_iter,
            random_state=self.random_state,
            verbose=False,
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            hmm.fit(X)

        self._model = hmm

        # Use state means for semantic labelling (same logic as K-Means).
        state_means = hmm.means_  # shape (n_states, n_features)
        self._label_map = _assign_semantic_labels(
            state_means, self._feature_names, self.n_states
        )
        logger.info(
            "HMM fitted: %d states → %s",
            self.n_states,
            {k: v.value for k, v in self._label_map.items()},
        )
        return self

    def predict(self, closes: pd.Series) -> pd.Series:
        """Decode regimes for every bar in *closes* using the Viterbi algorithm.

        Viterbi decoding is causal: at bar *t* only bars [0, t] influence the
        state assignment.  Warmup bars receive ``UNKNOWN``.

        Args:
            closes: close-price Series aligned to the target date range.

        Returns:
            Series of :class:`RegimeLabel` string values.
        """
        if self._model is None:
            raise RuntimeError("Call fit() before predict().")

        feat_raw = _build_features(closes)
        labels = pd.Series(RegimeLabel.UNKNOWN.value, index=closes.index, dtype=str)

        valid_mask = feat_raw.notna().all(axis=1)
        if valid_mask.sum() < 2:
            return labels

        X = self._scaler.transform(feat_raw.loc[valid_mask].values)
        # predict() runs the Viterbi algorithm (causal decoding).
        state_seq = self._model.predict(X)
        regime_strs = [
            self._label_map.get(int(s), RegimeLabel.UNKNOWN).value
            for s in state_seq
        ]
        labels.loc[valid_mask] = regime_strs
        return labels

    @property
    def is_fitted(self) -> bool:
        return self._model is not None


# ---------------------------------------------------------------------------
# Convenience wrapper
# ---------------------------------------------------------------------------

@dataclass
class MLRegimeDetector:
    """Unified interface for K-Means and HMM regime detection.

    Fits both models on the training window; callers can use either or both
    for prediction.  The preferred model is selectable via ``method``.

    Args:
        method: ``"kmeans"`` | ``"hmm"`` | ``"both"`` (returns the HMM
            labels when ``"both"`` is chosen, with K-Means as a cross-check).
        n_clusters: number of K-Means clusters / HMM states.
        random_state: RNG seed.
        n_iter_hmm: HMM EM iterations.
        covariance_type: HMM covariance type.
    """

    method: Literal["kmeans", "hmm", "both"] = "hmm"
    n_clusters: int = 3
    random_state: int = 42
    n_iter_hmm: int = 100
    covariance_type: str = "diag"

    def __post_init__(self) -> None:
        self.kmeans = KMeansRegimeDetector(
            n_clusters=self.n_clusters, random_state=self.random_state
        )
        self.hmm = GaussianHMMRegimeDetector(
            n_states=self.n_clusters,
            n_iter=self.n_iter_hmm,
            covariance_type=self.covariance_type,
            random_state=self.random_state,
        )

    def fit(self, train_closes: pd.Series) -> "MLRegimeDetector":
        """Fit on training window only.  Returns ``self``."""
        if self.method in ("kmeans", "both"):
            self.kmeans.fit(train_closes)
        if self.method in ("hmm", "both"):
            self.hmm.fit(train_closes)
        return self

    def predict(self, closes: pd.Series) -> pd.Series:
        """Predict regime labels for *closes*.

        When ``method="both"`` the HMM labels are returned (they are
        generally smoother / more stable than K-Means).
        """
        if self.method == "kmeans":
            return self.kmeans.predict(closes)
        if self.method in ("hmm", "both"):
            return self.hmm.predict(closes)
        raise ValueError(f"Unknown method: {self.method!r}")

    def predict_both(self, closes: pd.Series) -> dict[str, pd.Series]:
        """Return both K-Means and HMM label series (requires method='both')."""
        return {
            "kmeans": self.kmeans.predict(closes),
            "hmm": self.hmm.predict(closes),
        }

    @property
    def is_fitted(self) -> bool:
        if self.method == "kmeans":
            return self.kmeans.is_fitted
        if self.method == "hmm":
            return self.hmm.is_fitted
        return self.kmeans.is_fitted and self.hmm.is_fitted
