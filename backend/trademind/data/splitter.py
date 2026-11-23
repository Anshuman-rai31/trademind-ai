"""Chronological data splitting — never shuffled, strictly by timestamp."""

from __future__ import annotations

import pandas as pd

from trademind.data.models import SplitConfig, SplitResult


class DataSplitter:
    """Splits a time-indexed dataset into train/validation/test chronologically.

    The split is performed by cumulative proportions on the *sorted* index, so
    every row in ``validation`` strictly follows every row in ``train`` and
    precedes every row in ``test``. No data is shuffled and no future bars ever
    leak into an earlier split.
    """

    def __init__(self, config: SplitConfig | None = None) -> None:
        self.config = config or SplitConfig()

    def split(self, data: pd.DataFrame) -> SplitResult:
        """Split ``data`` (DatetimeIndex required) chronologically."""
        if not isinstance(data.index, pd.DatetimeIndex):
            raise TypeError("data must be indexed by a DatetimeIndex")
        if data.empty:
            raise ValueError("Cannot split an empty dataset.")

        ordered = data.sort_index()
        n = len(ordered)
        train_end = int(n * self.config.train_ratio)
        val_end = train_end + int(n * self.config.validation_ratio)

        train = ordered.iloc[:train_end]
        validation = ordered.iloc[train_end:val_end]
        test = ordered.iloc[val_end:]

        result = SplitResult(train=train, validation=validation, test=test)
        result.assert_chronological()
        return result

    def split_features(
        self,
        features: pd.DataFrame,
        target: pd.Series | None = None,
    ) -> SplitResult | tuple[SplitResult, pd.Series, pd.Series, pd.Series]:
        """Split a feature matrix (and optional aligned target) chronologically.

        When a target is provided, returns the three split DataFrames plus the
        three corresponding target Series, all aligned by index.
        """
        split_result = self.split(features)
        if target is None:
            return split_result
        t_train = target.reindex(split_result.train.index).dropna()
        t_val = target.reindex(split_result.validation.index).dropna()
        t_test = target.reindex(split_result.test.index).dropna()
        return split_result, t_train, t_val, t_test
