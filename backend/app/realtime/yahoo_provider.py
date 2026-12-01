"""Yahoo Finance Real-Time Market Data Provider.

Streams near-live market data by polling Yahoo Finance v8 chart APIs for subscribed
instruments and feeding validated MarketQuote objects into the TradeMind real-time pipeline.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

from ..services.yahoo_finance_service import YahooFinanceService
from .base_provider import RealtimeDataProvider
from .models import ConnectionStatus, ConnectionTelemetry, MarketQuote, ProviderConfig
from .subscription import SubscriptionManager
from .validator import RealtimeDataValidator

logger = logging.getLogger(__name__)

YAHOO_DEFAULT_SYMBOLS = [
    "RELIANCE.NS",
    "TCS.NS",
    "INFY.NS",
    "ICICIBANK.NS",
    "SBIN.NS",
    "HDFCBANK.NS",
    "BHARTIARTL.NS",
    "TATAMOTORS.NS",
]


class YahooRealtimeProvider(RealtimeDataProvider):
    """Yahoo Finance real-time market data provider."""

    def __init__(
        self,
        config: Optional[ProviderConfig] = None,
        validator: Optional[RealtimeDataValidator] = None,
        poll_interval_seconds: float = 3.0,
    ):
        cfg = config or ProviderConfig(
            provider_name="yahoo",
            api_key="yahoo_finance_open",
            access_token="session",
            stale_timeout_seconds=20.0,
        )
        token_map = {sym: 900000 + i for i, sym in enumerate(YAHOO_DEFAULT_SYMBOLS)}
        sub_mgr = SubscriptionManager(
            symbol_to_token=token_map,
            max_subscriptions=cfg.max_subscriptions,
            inactive_threshold_seconds=cfg.stale_timeout_seconds * 2.0,
        )
        super().__init__(config=cfg, validator=validator, subscription_manager=sub_mgr)

        self.poll_interval_seconds = poll_interval_seconds
        self.yf_service = YahooFinanceService.get_instance()
        self._is_running = False
        self._thread: Optional[threading.Thread] = None
        self._connect_lock = threading.Lock()

    def authenticate(self) -> bool:
        """Yahoo Finance does not require broker keys."""
        return True

    def connect(self) -> bool:
        with self._connect_lock:
            if self._telemetry.status == ConnectionStatus.CONNECTED:
                return True

            self._telemetry.status = ConnectionStatus.CONNECTING
            self._telemetry.last_error = None
            self._telemetry.connected_at = datetime.now(timezone.utc).isoformat()
            self._telemetry.status = ConnectionStatus.CONNECTED
            self._is_running = True

            # Start background thread to poll Yahoo Finance
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._poll_loop, daemon=True, name="YahooFinancePollThread")
                self._thread.start()

            logger.info("YahooRealtimeProvider connected and polling active.")
            return True

    def disconnect(self) -> bool:
        with self._connect_lock:
            self._is_running = False
            self._telemetry.status = ConnectionStatus.DISCONNECTED
            logger.info("YahooRealtimeProvider disconnected.")
            return True

    def _poll_loop(self) -> None:
        while self._is_running:
            try:
                symbols = self.subscribed_symbols
                if not symbols:
                    symbols = YAHOO_DEFAULT_SYMBOLS[:5]

                quotes = self.yf_service.get_quotes(symbols, force_refresh=True)
                now_iso = datetime.now(timezone.utc).isoformat()

                for sym, q in quotes.items():
                    price = q.get("price")
                    if price is None:
                        continue

                    # Spread estimate for simulation
                    spread = round(price * 0.0003, 2)
                    bid = round(price - spread, 2)
                    ask = round(price + spread, 2)

                    quote = MarketQuote(
                        symbol=sym,
                        last_price=float(price),
                        timestamp=q.get("timestamp", now_iso),
                        volume=int(q.get("volume") or 0),
                        bid_price=bid,
                        ask_price=ask,
                        open_price=q.get("previous_close"),
                        high_price=q.get("day_high"),
                        low_price=q.get("day_low"),
                        close_price=q.get("previous_close"),
                        received_at=now_iso,
                        source="yahoo",
                    )

                    self._telemetry.messages_received += 1
                    self._telemetry.last_message_at = now_iso
                    self._telemetry.last_heartbeat_at = now_iso

                    # Forward through message callback
                    self._on_message(quote)

            except Exception as e:
                logger.error("Error in YahooRealtimeProvider poll loop: %s", e)
                self._telemetry.last_error = str(e)

            time.sleep(self.poll_interval_seconds)
