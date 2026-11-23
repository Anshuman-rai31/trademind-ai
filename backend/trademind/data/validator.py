"""OHLCV data quality validation: gap detection and split-event checks.

This module provides :class:`DataValidator`, which inspects a single-symbol
OHLCV DataFrame for:

* **Calendar gaps** — consecutive bars separated by more than a configurable
  number of trading days.
* **Price discontinuities** — overnight return outliers that may indicate
  a dividend or stock-split event that has not been adjusted.
* **OHLC sanity** — high < low, negative prices, zero volume, etc.

All findings are collected into a :class:`ValidationReport` rather than
raising exceptions, so callers can decide how to handle each issue.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np
import pandas as pd


class Severity(str, Enum):
    INFO = "info"
    WARN = "warn"
    ERROR = "error"


@dataclass(frozen=True)
class ValidationIssue:
    severity: Severity
    code: str
    message: str
    timestamp: pd.Timestamp | None = None


@dataclass
class ValidationReport:
    """Aggregated findings from a single :meth:`DataValidator.validate` call."""

    symbol: str
    n_bars: int
    issues: list[ValidationIssue] = field(default_factory=list)

    # Convenience counts.
    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.ERROR]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.WARN]

    @property
    def is_clean(self) -> bool:
        return len(self.errors) == 0

    def summary(self) -> str:
        n_err = len(self.errors)
        n_warn = len(self.warnings)
        return (
            f"{self.symbol}: {self.n_bars} bars — "
            f"{n_err} error(s), {n_warn} warning(s)"
        )


class DataValidator:
    """Validates OHLCV data for a single symbol.

    Args:
        max_gap_days: calendar days between consecutive bars above which a gap
            is flagged (default 4 — covers long weekends).
        split_z_threshold: z-score of overnight log-return above which a
            potential stock-split or ex-dividend event is flagged.
        min_volume: bars with volume strictly below this value are flagged.
    """

    def __init__(
        self,
        max_gap_days: int = 4,
        split_z_threshold: float = 5.0,
        min_volume: float = 0.0,
    ) -> None:
        self.max_gap_days = max_gap_days
        self.split_z_threshold = split_z_threshold
        self.min_volume = min_volume

    def validate(self, df: pd.DataFrame, symbol: str = "UNKNOWN") -> ValidationReport:
        """Run all checks on *df* and return a :class:`ValidationReport`.

        *df* must have a ``DatetimeIndex`` and at least a ``close`` column.
        """
        report = ValidationReport(symbol=symbol, n_bars=len(df))

        if df.empty:
            report.issues.append(
                ValidationIssue(
                    Severity.ERROR,
                    "EMPTY",
                    "DataFrame is empty — no bars to validate.",
                )
            )
            return report

        if not isinstance(df.index, pd.DatetimeIndex):
            report.issues.append(
                ValidationIssue(
                    Severity.ERROR,
                    "BAD_INDEX",
                    "Index is not a DatetimeIndex.",
                )
            )
            return report

        if not df.index.is_monotonic_increasing:
            report.issues.append(
                ValidationIssue(
                    Severity.ERROR,
                    "NOT_SORTED",
                    "DataFrame is not sorted ascending by timestamp.",
                )
            )
            return report

        self._check_gaps(df, report)
        self._check_ohlc_sanity(df, report)
        self._check_splits(df, report)
        self._check_volume(df, report)
        self._check_duplicates(df, report)
        return report

    # ------------------------------------------------------------------ #
    # Individual checks
    # ------------------------------------------------------------------ #

    def _check_gaps(self, df: pd.DataFrame, report: ValidationReport) -> None:
        """Flag calendar-day gaps exceeding ``max_gap_days``."""
        diffs = df.index.to_series().diff().dropna()
        large = diffs[diffs > pd.Timedelta(days=self.max_gap_days)]
        for ts, delta in large.items():
            report.issues.append(
                ValidationIssue(
                    Severity.WARN,
                    "GAP",
                    f"Gap of {delta.days} calendar day(s) ending at {ts.date()}.",
                    timestamp=pd.Timestamp(ts),
                )
            )

    def _check_ohlc_sanity(self, df: pd.DataFrame, report: ValidationReport) -> None:
        """Flag rows where high < low, or any price column is non-positive."""
        if "high" in df.columns and "low" in df.columns:
            bad = df[df["high"] < df["low"]]
            for ts in bad.index:
                report.issues.append(
                    ValidationIssue(
                        Severity.ERROR,
                        "HIGH_LT_LOW",
                        f"high < low at {ts.date()}.",
                        timestamp=pd.Timestamp(ts),
                    )
                )

        for col in ["open", "high", "low", "close"]:
            if col not in df.columns:
                continue
            bad = df[df[col] <= 0]
            for ts in bad.index:
                report.issues.append(
                    ValidationIssue(
                        Severity.ERROR,
                        "NON_POSITIVE_PRICE",
                        f"{col} ≤ 0 at {ts.date()}.",
                        timestamp=pd.Timestamp(ts),
                    )
                )

    def _check_splits(self, df: pd.DataFrame, report: ValidationReport) -> None:
        """Flag overnight returns whose absolute z-score exceeds the threshold.

        A very large overnight return (positive or negative) often indicates a
        stock split, reverse split, or unadjusted dividend event.
        """
        close = df["close"]
        if len(close) < 10:
            return
        log_ret = np.log(close / close.shift(1)).dropna()
        mean = log_ret.mean()
        std = log_ret.std()
        if std < 1e-12:
            return
        z = (log_ret - mean) / std
        outliers = z[z.abs() > self.split_z_threshold]
        for ts, z_val in outliers.items():
            ret_pct = float(np.exp(log_ret.loc[ts]) - 1.0) * 100
            report.issues.append(
                ValidationIssue(
                    Severity.WARN,
                    "POSSIBLE_SPLIT",
                    (
                        f"Overnight return of {ret_pct:+.1f}% at {pd.Timestamp(ts).date()} "
                        f"(z={z_val:.1f}) — possible split/dividend event."
                    ),
                    timestamp=pd.Timestamp(ts),
                )
            )

    def _check_volume(self, df: pd.DataFrame, report: ValidationReport) -> None:
        """Flag rows with volume at or below ``min_volume``."""
        if "volume" not in df.columns:
            return
        bad = df[df["volume"] <= self.min_volume]
        for ts in bad.index:
            report.issues.append(
                ValidationIssue(
                    Severity.WARN,
                    "ZERO_VOLUME",
                    f"Volume ≤ {self.min_volume} at {ts.date()}.",
                    timestamp=pd.Timestamp(ts),
                )
            )

    def _check_duplicates(self, df: pd.DataFrame, report: ValidationReport) -> None:
        """Flag duplicate index timestamps."""
        dups = df.index[df.index.duplicated(keep="first")]
        for ts in dups:
            report.issues.append(
                ValidationIssue(
                    Severity.ERROR,
                    "DUPLICATE_TIMESTAMP",
                    f"Duplicate timestamp at {ts.date()}.",
                    timestamp=pd.Timestamp(ts),
                )
            )
