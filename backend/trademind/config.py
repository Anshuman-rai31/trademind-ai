"""Typed application configuration via pydantic-settings."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Global configuration loaded from environment / defaults.

    Centralizes all tunable knobs so no magic numbers are scattered
    across the codebase. Values can be overridden with environment
    variables prefixed with ``TRADEMIND_``.
    """

    model_config = SettingsConfigDict(
        env_prefix="TRADEMIND_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Paths ---
    data_dir: Path = Field(default=Path("data"), description="Directory for SQLite DB and artifacts.")
    db_url: str = Field(default="sqlite:///data/trademind.db", description="SQLite connection string.")

    # --- Data ---
    default_symbol: str = Field(default="AAPL", description="Default trading symbol.")
    lookback_window: int = Field(default=20, description="Number of past bars in the observation window.")

    # --- Fees & slippage (all results are net of these) ---
    fee_rate: float = Field(default=0.001, description="Proportional fee per trade (e.g. 0.001 = 10 bps).")
    slippage_rate: float = Field(default=0.0005, description="Proportional slippage per trade (5 bps).")

    # --- Environment ---
    initial_capital: float = Field(default=100_000.0, description="Starting portfolio cash.")
    max_position: float = Field(default=1.0, description="Maximum portfolio weight per asset (1.0 = 100%).")
    reward_scale: float = Field(default=1.0, description="Scaling factor applied to step reward.")

    # --- Training ---
    seed: int = Field(default=42, description="Global RNG seed for reproducibility.")
    total_timesteps: int = Field(default=50_000, description="Default SB3 training timesteps.")

    # --- API ---
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8000)

    # --- Data provider ---
    # "yfinance" (default, free, no key) | "alpaca" | "alphavantage" | "polygon" | "twelvedata"
    data_provider: str = Field(default="yfinance", description="Market data provider.")
    alpaca_api_key: str = Field(default="", description="Alpaca API key.")
    alpaca_secret_key: str = Field(default="", description="Alpaca secret key.")
    alpaca_base_url: str = Field(default="https://data.alpaca.markets", description="Alpaca data URL.")
    alphavantage_api_key: str = Field(default="", description="Alpha Vantage API key.")
    polygon_api_key: str = Field(default="", description="Polygon.io API key.")
    twelvedata_api_key: str = Field(default="", description="Twelve Data API key.")

    def ensure_dirs(self) -> None:
        """Create the data directory if it does not yet exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
