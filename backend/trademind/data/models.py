"""Typed data containers for market bars, feature matrices, and splits."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass(frozen=True)
class BarData:
    """A single normalised OHLCV bar."""

    timestamp: pd.Timestamp
    open: float
    high: float
    low: float
    close: float
    volume: float

    @property
    def typical_price(self) -> float:
        return (self.high + self.low + self.close) / 3.0


@dataclass
class FeatureMatrix:
    """A feature matrix produced by :class:`FeatureEngineer`.

    Attributes:
        features: DataFrame indexed by timestamp with feature columns, ordered
            chronologically and guaranteed free of look-ahead leakage.
        target: optional aligned next-bar log-return target for supervised use.
        feature_names: ordered list of feature column names.
    """

    features: pd.DataFrame
    target: pd.Series | None = None
    feature_names: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.feature_names:
            self.feature_names = list(self.features.columns)


@dataclass(frozen=True)
class SplitConfig:
    """Configuration for chronological train/validation/test splitting.

    All proportions are relative to the full dataset and must sum to <= 1.0.
    The split is performed purely on timestamp ordering — never shuffled —
    which guarantees no future data leaks into earlier splits.
    """

    train_ratio: float = 0.6
    validation_ratio: float = 0.2
    test_ratio: float = 0.2

    def __post_init__(self) -> None:
        total = self.train_ratio + self.validation_ratio + self.test_ratio
        if not abs(total - 1.0) < 1e-9:
            raise ValueError(
                f"Split ratios must sum to 1.0, got {total:.6f}"
            )
        if any(r < 0 for r in (self.train_ratio, self.validation_ratio, self.test_ratio)):
            raise ValueError("Split ratios must be non-negative.")


@dataclass(frozen=True)
class SplitResult:
    """The three chronologically ordered slices produced by :class:`DataSplitter`."""

    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame

    @property
    def sizes(self) -> tuple[int, int, int]:
        return len(self.train), len(self.validation), len(self.test)

    def assert_chronological(self) -> None:
        """Verify that max(train) < min(val) <= max(val) < min(test)."""
        if len(self.train) and len(self.validation):
            assert self.train.index.max() < self.validation.index.min(), (
                "Train data must precede validation data (chronological split violated)."
            )
        if len(self.validation) and len(self.test):
            assert self.validation.index.max() < self.test.index.min(), (
                "Validation data must precede test data (chronological split violated)."
            )
