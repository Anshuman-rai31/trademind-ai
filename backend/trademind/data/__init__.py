"""Data layer: ingestion, storage, feature engineering, chronological splitting."""

from trademind.data.cache import ParquetCache
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import Ingestor, generate_synthetic_candles
from trademind.data.loader import DataLoader
from trademind.data.models import BarData, FeatureMatrix, SplitConfig, SplitResult
from trademind.data.multi_features import MultiAssetFeatureEngineer, MultiAssetFeatureMatrix
from trademind.data.orderbook import OrderBookAdapter
from trademind.data.splitter import DataSplitter
from trademind.data.universe import (
    CRYPTO_UNIVERSE,
    EQUITY_UNIVERSE,
    NIFTY_UNIVERSE,
    UniverseDownloader,
)
from trademind.data.validator import DataValidator, ValidationReport, ValidationIssue, Severity

__all__ = [
    # original
    "BarData",
    "FeatureMatrix",
    "SplitConfig",
    "SplitResult",
    "FeatureEngineer",
    "Ingestor",
    "generate_synthetic_candles",
    "DataLoader",
    "DataSplitter",
    # new
    "ParquetCache",
    "UniverseDownloader",
    "CRYPTO_UNIVERSE",
    "EQUITY_UNIVERSE",
    "NIFTY_UNIVERSE",
    "DataValidator",
    "ValidationReport",
    "ValidationIssue",
    "Severity",
    "MultiAssetFeatureEngineer",
    "MultiAssetFeatureMatrix",
    "OrderBookAdapter",
]
