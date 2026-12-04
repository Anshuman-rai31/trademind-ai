"""End-to-End Trading Pipeline Service for TradeMind (Phase 9.5B).

Connects:
    Historical Market Data -> Feature Engineering -> Regime Detection ->
    PPO Policy Inference -> Risk Management Gate -> Portfolio Simulator Execution ->
    SQLite Persistence -> API / Frontend Telemetry.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from ..data.validator import validate_symbol
from ..db import db, safe_json_dumps, safe_serialize
from ..features.engineer import FeatureConfig, apply_all_features
from ..models.paper_trading import (
    PaperPortfolio,
    PaperPosition,
    PaperSnapshotRecord,
    PaperTrade,
    PortfolioBucketItem,
    RiskEventRecord,
)
from ..risk.config import RiskConfig
from ..risk.engine import RiskManager
from ..risk.models import InterventionStatus
from ..simulation.models import Order, OrderSide
from ..simulation.portfolio import Portfolio
from .market_data_service import MarketDataService
from .model_registry_service import ModelRegistryService
from .regime_service import RegimeService

logger = logging.getLogger(__name__)

_FORECAST_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHED_PPO_MODEL: Any = None
_FEATURE_BAR_CACHE: Dict[str, Tuple[float, Dict[str, float]]] = {}

SUPPORTED_NSE_SYMBOLS: List[str] = [
    "RELIANCE.NS",
    "TCS.NS",
    "INFY.NS",
    "ICICIBANK.NS",
    "SBIN.NS",
    "HDFCBANK.NS",
    "TATAMOTORS.NS",
    "BHARTIARTL.NS",
    "ITC.NS",
    "SUNPHARMA.NS",
    "KOTAKBANK.NS",
    "AXISBANK.NS",
    "WIPRO.NS",
    "LT.NS",
]


class TradingPipelineService:
    """Orchestrates end-to-end quantitative simulation, inference, risk evaluation, and persistence."""

    def __init__(
        self,
        data_service: Optional[MarketDataService] = None,
        registry_service: Optional[ModelRegistryService] = None,
        regime_service: Optional[RegimeService] = None,
    ):
        self.data_service = data_service or MarketDataService()
        self.registry_service = registry_service or ModelRegistryService()
        self.regime_service = regime_service or RegimeService(data_service=self.data_service)
        self.risk_manager = RiskManager(config=RiskConfig(enabled=True))

    @staticmethod
    def get_supported_symbols() -> List[str]:
        """Return list of canonical supported NSE stock symbols."""
        return list(SUPPORTED_NSE_SYMBOLS)

    def validate_bucket_allocations(
        self,
        bucket: List[Dict[str, Any]],
        allocation_method: str = "EQUAL_WEIGHT",
    ) -> List[Dict[str, Any]]:
        """Validate stock bucket configuration and normalize target weights.
        
        Rules:
            1. Bucket must contain at least 1 symbol.
            2. All symbols must be valid and supported.
            3. No duplicate symbols in the bucket.
            4. If EQUAL_WEIGHT, weights are automatically distributed equally (1.0 / N).
            5. If CUSTOM, each weight must be > 0, and sum must equal 100% (within 1.5% tolerance),
               then normalized so the sum is exactly 1.0.
        """
        if not bucket or not isinstance(bucket, list):
            raise ValueError("Stock bucket cannot be empty. Please select at least one stock.")

        supported = set(self.get_supported_symbols())
        seen_symbols = set()
        cleaned_items: List[Dict[str, Any]] = []

        for item in bucket:
            if not isinstance(item, dict) or "symbol" not in item:
                raise ValueError("Each bucket item must be an object with a 'symbol' field.")
            raw_sym = str(item["symbol"]).strip().upper()
            try:
                clean_sym = validate_symbol(raw_sym)
            except Exception:
                raise ValueError(f"Invalid symbol format '{raw_sym}'.")

            if clean_sym not in supported:
                raise ValueError(
                    f"Symbol '{clean_sym}' is not supported. Supported symbols: {sorted(list(supported))}."
                )

            if clean_sym in seen_symbols:
                raise ValueError(f"Duplicate symbol '{clean_sym}' found in stock bucket.")
            seen_symbols.add(clean_sym)

            # Weight can be provided as 'weight' (0-1 or 0-100) or 'target_weight' or 'target_pct'
            raw_weight = item.get("target_weight", item.get("weight", item.get("target_pct", 0.0)))
            try:
                weight_val = float(raw_weight)
            except (ValueError, TypeError):
                raise ValueError(f"Invalid target weight for symbol '{clean_sym}'. Must be a number.")

            # If user provided weight in percentage (e.g. 25.0 instead of 0.25)
            if weight_val > 1.0 and weight_val <= 100.0:
                weight_val = weight_val / 100.0

            cleaned_items.append({"symbol": clean_sym, "target_weight": weight_val})

        n = len(cleaned_items)
        alloc_method = allocation_method.upper().strip() if allocation_method else "EQUAL_WEIGHT"

        if alloc_method == "EQUAL_WEIGHT":
            eq_weight = 1.0 / n
            for it in cleaned_items:
                it["target_weight"] = round(eq_weight, 6)
        else:
            # CUSTOM
            total_w = sum(it["target_weight"] for it in cleaned_items)
            for it in cleaned_items:
                if it["target_weight"] <= 0.0:
                    raise ValueError(f"Target allocation for '{it['symbol']}' must be strictly positive (> 0%).")

            # Check that total weight is approximately 1.0 (between 0.985 and 1.015)
            if not (0.985 <= total_w <= 1.015):
                raise ValueError(
                    f"Total target allocation must equal 100% (currently {round(total_w * 100, 2)}%)."
                )

            # Normalize exactly to 1.0
            for it in cleaned_items:
                it["target_weight"] = round(it["target_weight"] / total_w, 6)

        return cleaned_items

    def create_portfolio(
        self,
        name: str,
        initial_cash: float,
        bucket: List[Dict[str, Any]],
        allocation_method: str = "EQUAL_WEIGHT",
        strategy_type: str = "BUY_AND_HOLD",
        risk_config: Optional[Dict[str, Any]] = None,
        description: Optional[str] = None,
        user_id: str = "default_user",
    ) -> PaperPortfolio:
        """Create a new isolated user portfolio with validated stock bucket and risk settings."""
        if not name or not str(name).strip():
            raise ValueError("Portfolio name cannot be empty.")
        clean_name = str(name).strip()
        if len(clean_name) > 128:
            raise ValueError("Portfolio name must be 128 characters or fewer.")

        uid = str(user_id).strip() if user_id and str(user_id).strip() else "default_user"
        existing = PaperPortfolio.query.filter_by(user_id=uid, name=clean_name).first()
        if existing:
            raise ValueError(f"A portfolio named '{clean_name}' already exists. Please choose a unique name.")

        try:
            init_cash = float(initial_cash)
        except (ValueError, TypeError):
            raise ValueError("Initial capital must be a valid number.")

        if init_cash < 1000.0:
            raise ValueError("Initial virtual capital must be at least ₹1,000.00.")

        alloc_method = allocation_method.upper().strip() if allocation_method else "EQUAL_WEIGHT"
        if alloc_method not in ("EQUAL_WEIGHT", "CUSTOM"):
            raise ValueError("Allocation method must be either 'EQUAL_WEIGHT' or 'CUSTOM'.")

        supported_strategies = {"BUY_AND_HOLD", "PPO_AGENT", "CUSTOM_WEIGHTS", "MA_CROSSOVER"}
        clean_strategy = strategy_type.upper().strip() if strategy_type else "BUY_AND_HOLD"
        if clean_strategy not in supported_strategies:
            raise ValueError(
                f"Strategy '{strategy_type}' is not supported. Supported: {sorted(list(supported_strategies))}."
            )

        validated_bucket = self.validate_bucket_allocations(bucket, allocation_method=alloc_method)

        portfolio = PaperPortfolio(
            name=clean_name,
            initial_cash=init_cash,
            cash=init_cash,
            portfolio_value=init_cash,
            peak_value=init_cash,
            total_realized_pnl=0.0,
            total_trades_count=0,
            allocation_method=alloc_method,
            strategy_type=clean_strategy,
            risk_config_json=safe_json_dumps(risk_config or {}),
            description=str(description).strip() if description else None,
            user_id=str(user_id).strip() if user_id else "default_user",
        )
        db.session.add(portfolio)
        db.session.flush()

        for b_item in validated_bucket:
            bucket_rec = PortfolioBucketItem(
                portfolio_id=portfolio.id,
                symbol=b_item["symbol"],
                target_weight=b_item["target_weight"],
            )
            db.session.add(bucket_rec)

        db.session.commit()
        return portfolio

    def get_portfolio(
        self, name_or_id: Union[str, int], user_id: Optional[str] = None
    ) -> Optional[PaperPortfolio]:
        """Look up portfolio by integer ID or name, scoped to user_id when provided."""
        uid = str(user_id).strip() if user_id and str(user_id).strip() else None
        if isinstance(name_or_id, int) or (isinstance(name_or_id, str) and name_or_id.isdigit()):
            query = PaperPortfolio.query.filter_by(id=int(name_or_id))
            if uid is not None:
                query = query.filter_by(user_id=uid)
            return query.first()
        query = PaperPortfolio.query.filter_by(name=str(name_or_id))
        if uid is not None:
            query = query.filter_by(user_id=uid)
        return query.first()

    def list_portfolios(self, user_id: Optional[str] = None) -> List[PaperPortfolio]:
        """List all configured portfolios for a user (auto-seeding 'default' only for anonymous legacy mode)."""
        uid = str(user_id).strip() if user_id and str(user_id).strip() else "default_user"
        if uid == "default_user":
            self.get_or_create_portfolio(name="default", user_id=uid)
        return (
            PaperPortfolio.query.filter_by(user_id=uid)
            .order_by(PaperPortfolio.id.asc())
            .all()
        )

    def deposit_cash(
        self, name_or_id: Union[str, int], amount: float, user_id: Optional[str] = None
    ) -> PaperPortfolio:
        """Add deposited funds to portfolio cash and initial cash."""
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{name_or_id}' not found.")
        portfolio.cash = float(portfolio.cash) + float(amount)
        if hasattr(portfolio, "initial_cash"):
            portfolio.initial_cash = float(portfolio.initial_cash) + float(amount)
        portfolio.portfolio_value = float(portfolio.portfolio_value) + float(amount)
        db.session.commit()
        _FORECAST_CACHE.pop(f"{portfolio.user_id}:{portfolio.id}", None)
        return portfolio

    def update_portfolio_bucket(
        self,
        name_or_id: Union[str, int],
        bucket: List[Dict[str, Any]],
        allocation_method: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> PaperPortfolio:
        """Update the stock selection bucket and target allocations of an existing portfolio."""
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{name_or_id}' not found.")

        alloc_method = allocation_method or portfolio.allocation_method
        validated_bucket = self.validate_bucket_allocations(bucket, allocation_method=alloc_method)

        # Remove existing bucket items
        PortfolioBucketItem.query.filter_by(portfolio_id=portfolio.id).delete()

        # Add updated bucket items
        for b_item in validated_bucket:
            item = PortfolioBucketItem(
                portfolio_id=portfolio.id,
                symbol=b_item["symbol"],
                target_weight=b_item["target_weight"],
            )
            db.session.add(item)

        if allocation_method:
            portfolio.allocation_method = alloc_method.upper().strip()

        portfolio.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        _FORECAST_CACHE.pop(f"{portfolio.user_id}:{portfolio.id}", None)
        return portfolio

    def delete_portfolio(
        self, name_or_id: Union[str, int], user_id: Optional[str] = None
    ) -> bool:
        """Delete a portfolio by ID or name (default protected only in legacy anonymous mode)."""
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{name_or_id}' not found.")
        if portfolio.user_id == "default_user" and portfolio.name.lower() == "default":
            raise ValueError("The 'default' portfolio cannot be deleted.")

        from ..models.trading_signal import RLTradingSignal

        RLTradingSignal.query.filter_by(portfolio_id=portfolio.id).update({"portfolio_id": None})
        _FORECAST_CACHE.pop(f"{portfolio.user_id}:{portfolio.id}", None)
        db.session.delete(portfolio)
        db.session.commit()
        return True

    def get_or_create_portfolio(
        self,
        name: str = "default",
        initial_cash: float = 100000.0,
        user_id: str = "default_user",
    ) -> PaperPortfolio:
        """Retrieve existing simulation portfolio by (user_id, name) or initialize a new one."""
        uid = str(user_id).strip() if user_id and str(user_id).strip() else "default_user"
        portfolio = PaperPortfolio.query.filter_by(user_id=uid, name=name).first()
        if not portfolio:
            portfolio = PaperPortfolio(
                name=name,
                user_id=uid,
                initial_cash=initial_cash,
                cash=initial_cash,
                portfolio_value=initial_cash,
                peak_value=initial_cash,
                allocation_method="EQUAL_WEIGHT",
                strategy_type="BUY_AND_HOLD",
            )
            db.session.add(portfolio)
            db.session.flush()

            # Seed default 5-asset equal-weight bucket for default portfolio
            for sym in SUPPORTED_NSE_SYMBOLS:
                bucket_rec = PortfolioBucketItem(
                    portfolio_id=portfolio.id,
                    symbol=sym,
                    target_weight=1.0 / len(SUPPORTED_NSE_SYMBOLS),
                )
                db.session.add(bucket_rec)

            db.session.commit()
        return portfolio

    def execute_simulation_step(
        self,
        symbol: str,
        portfolio_name: str = "default",
        step_bar_idx: Optional[int] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a single deterministic simulation step on the historical series.
        
        Steps:
            1. Load validated historical OHLCV data.
            2. Compute rolling technical indicators up to decision bar t (no future leakage).
            3. Query market regime detector (if fitted and available).
            4. Fetch active approved PPO model from registry.
            5. Assemble canonical 12-dimensional observation vector.
            6. Run PPO policy inference -> Action in {0: HOLD, 1: BUY, 2: SELL}.
            7. Pass proposed trade to institutional RiskManager.
            8. Execute effective action against simulation portfolio.
            9. Commit PaperTrade, PaperPosition, and RiskEventRecord in an atomic DB transaction.
            10. Return detailed structured telemetry.
        """
        clean_sym = validate_symbol(symbol)

        # 1. Load validated historical dataset
        df = self.data_service.get_historical_dataframe(clean_sym)
        if df is None or len(df) < 55:
            raise ValueError(
                f"Insufficient historical data for symbol '{clean_sym}'. "
                f"A minimum of 55 bars is required for rolling indicators and warmup."
            )

        # Target bar index (default to the latest available bar)
        if step_bar_idx is not None:
            if step_bar_idx < 50 or step_bar_idx >= len(df):
                raise ValueError(f"step_bar_idx {step_bar_idx} out of range [50, {len(df) - 1}]")
            curr_idx = step_bar_idx
        else:
            curr_idx = len(df) - 1

        # 2. Feature engineering strictly on data up to curr_idx (zero future lookahead)
        window_df = df.iloc[: curr_idx + 1].copy()
        feat_cfg = FeatureConfig(
            rsi_period=14,
            bb_window=20,
            macd_fast=12,
            macd_slow=26,
            macd_signal=9,
            atr_period=14,
        )
        featured_df = apply_all_features(window_df, config=feat_cfg)
        target_bar = featured_df.iloc[-1]
        decision_timestamp = str(target_bar["timestamp"])
        current_price = float(target_bar["close"])

        # 3. Market Regime Detection (graceful degradation if missing)
        regime_info = None
        try:
            regime_latest = self.regime_service.get_latest_regime(clean_sym)
            if regime_latest and regime_latest.get("model_available"):
                regime_info = {
                    "cluster_id": regime_latest.get("cluster_id"),
                    "regime_label": regime_latest.get("regime_label"),
                }
        except Exception as exc:
            logger.debug("Regime detector not loaded for %s: %s", clean_sym, exc)

        # 4. Model Registry: Fetch active approved PPO model
        # Make sure local artifacts are registered
        self.registry_service.sync_local_artifacts()
        model, model_rec = self.registry_service.load_model_for_inference(clean_sym)

        # 5. Fetch simulation portfolio (scoped to user_id)
        uid = str(user_id).strip() if user_id and str(user_id).strip() else "default_user"
        portfolio = self.get_portfolio(portfolio_name, user_id=uid)
        if not portfolio:
            portfolio = self.get_or_create_portfolio(name=str(portfolio_name), user_id=uid)
        pos_rec = PaperPosition.query.filter_by(portfolio_id=portfolio.id, symbol=clean_sym).first()
        current_holding = pos_rec.quantity if pos_rec else 0.0
        avg_entry = pos_rec.average_entry_price if pos_rec else 0.0

        # Construct 12-dimensional observation vector
        market_feats = [
            float(target_bar.get("simple_return", 0.0) or 0.0),
            float(target_bar.get("log_return", 0.0) or 0.0),
            float(target_bar.get("rsi_14", 50.0) or 50.0),
            float(target_bar.get("bb_pct_20_2.0", 0.5) or 0.5),
            float(target_bar.get("macd_histogram", 0.0) or 0.0),
            float(target_bar.get("atr_14", 0.0) or 0.0),
            float(target_bar.get("close_zscore_20", 0.0) or 0.0),
        ]

        total_value = portfolio.cash + (current_holding * current_price)
        safe_val = total_value if total_value > 0 else portfolio.initial_cash
        cash_ratio = np.clip(portfolio.cash / safe_val, 0.0, 1.0)
        holdings_ratio = np.clip((current_holding * current_price) / safe_val, 0.0, 1.0)
        pos_flag = 1.0 if current_holding > 0 else 0.0
        unrealized_ret = (current_price - avg_entry) / avg_entry if current_holding > 0 and avg_entry > 0 else 0.0
        drawdown = max(0.0, (portfolio.peak_value - total_value) / portfolio.peak_value) if portfolio.peak_value > 0 else 0.0

        portfolio_feats = [
            float(cash_ratio),
            float(holdings_ratio),
            float(pos_flag),
            float(unrealized_ret),
            float(drawdown),
        ]

        observation = np.array(market_feats + portfolio_feats, dtype=np.float32)

        # 6. PPO Policy Inference
        raw_action, _ = model.predict(observation, deterministic=True)
        action_int = int(raw_action)
        action_map = {0: "HOLD", 1: "BUY", 2: "SELL"}
        proposed_action_name = action_map.get(action_int, "HOLD")

        # 7. Pre-Trade Risk Evaluation
        proposed_side = OrderSide.BUY if proposed_action_name == "BUY" else OrderSide.SELL
        allocation_pct = 0.95
        target_capital = portfolio.cash * allocation_pct
        proposed_qty = np.floor(target_capital / current_price) if proposed_action_name == "BUY" else current_holding

        risk_status = "APPROVED"
        effective_action_name = proposed_action_name
        effective_qty = proposed_qty
        risk_event_record = None

        if proposed_action_name in ("BUY", "SELL") and proposed_qty > 0:
            order = Order(
                symbol=clean_sym,
                side=proposed_side,
                quantity=float(proposed_qty),
                created_at=pd.Timestamp(decision_timestamp),
            )
            sim_portfolio = Portfolio(initial_cash=portfolio.initial_cash)
            sim_portfolio.cash = portfolio.cash
            sim_portfolio.peak_value = portfolio.peak_value
            if current_holding > 0:
                sim_portfolio.holdings[clean_sym] = current_holding
                sim_portfolio.cost_basis[clean_sym] = avg_entry

            approved_order, intervention = self.risk_manager.evaluate_proposed_order(
                order=order,
                portfolio=sim_portfolio,
                execution_price=current_price,
                timestamp=decision_timestamp,
            )

            if intervention is not None:
                if approved_order is None or approved_order.quantity <= 0:
                    risk_status = "BLOCKED"
                    effective_action_name = "HOLD"
                    effective_qty = 0.0
                else:
                    risk_status = "MODIFIED"
                    effective_qty = approved_order.quantity

                rule_name = (
                    intervention.reason.value
                    if hasattr(intervention.reason, "value")
                    else str(intervention.reason)
                )
                risk_event_record = RiskEventRecord(
                    portfolio_id=portfolio.id,
                    symbol=clean_sym,
                    timestamp=decision_timestamp,
                    rule_breached=rule_name,
                    severity="BLOCKED" if risk_status == "BLOCKED" else "INTERVENTION",
                    proposed_action=f"{proposed_action_name} {proposed_qty:.0f}",
                    effective_action=f"{effective_action_name} {effective_qty:.0f}",
                    details=intervention.details,
                )
                db.session.add(risk_event_record)
            else:
                risk_status = "APPROVED"
                effective_action_name = proposed_action_name
                effective_qty = proposed_qty

        # 8. Portfolio Simulator Execution & Accounting
        executed_trade = None
        fee_rate = 0.0003
        slippage_rate = 0.0005

        if effective_action_name == "BUY" and effective_qty > 0:
            fill_price = current_price * (1.0 + slippage_rate)
            gross_cost = effective_qty * fill_price
            fee = gross_cost * fee_rate
            total_outlay = gross_cost + fee

            if portfolio.cash >= total_outlay:
                portfolio.cash -= total_outlay
                new_qty = current_holding + effective_qty
                # Update weighted average cost basis
                new_avg_entry = ((current_holding * avg_entry) + gross_cost) / new_qty
                if not pos_rec:
                    pos_rec = PaperPosition(portfolio_id=portfolio.id, symbol=clean_sym)
                    db.session.add(pos_rec)
                pos_rec.quantity = new_qty
                pos_rec.average_entry_price = new_avg_entry
                pos_rec.current_price = current_price
                pos_rec.unrealized_pnl = (current_price - new_avg_entry) * new_qty

                executed_trade = PaperTrade(
                    portfolio_id=portfolio.id,
                    symbol=clean_sym,
                    timestamp=decision_timestamp,
                    action="BUY",
                    quantity=effective_qty,
                    price=fill_price,
                    fee=fee,
                    slippage=effective_qty * current_price * slippage_rate,
                    realized_pnl=0.0,
                    risk_status=risk_status,
                    metadata_json=safe_json_dumps({"model_id": model_rec.model_id}),
                )
                db.session.add(executed_trade)
                portfolio.total_trades_count += 1

        elif effective_action_name == "SELL" and current_holding > 0:
            fill_price = current_price * (1.0 - slippage_rate)
            sell_qty = min(current_holding, effective_qty)
            gross_proceeds = sell_qty * fill_price
            fee = gross_proceeds * fee_rate
            net_proceeds = gross_proceeds - fee

            realized_pnl = (fill_price - avg_entry) * sell_qty - fee
            portfolio.cash += net_proceeds
            portfolio.total_realized_pnl += realized_pnl

            remaining_qty = current_holding - sell_qty
            if pos_rec:
                pos_rec.quantity = remaining_qty
                pos_rec.current_price = current_price
                pos_rec.unrealized_pnl = (current_price - avg_entry) * remaining_qty if remaining_qty > 0 else 0.0

            executed_trade = PaperTrade(
                portfolio_id=portfolio.id,
                symbol=clean_sym,
                timestamp=decision_timestamp,
                action="SELL",
                quantity=sell_qty,
                price=fill_price,
                fee=fee,
                slippage=sell_qty * current_price * slippage_rate,
                realized_pnl=realized_pnl,
                risk_status=risk_status,
                metadata_json=safe_json_dumps({"model_id": model_rec.model_id}),
            )
            db.session.add(executed_trade)
            portfolio.total_trades_count += 1

        # Mark-to-market portfolio value
        final_holdings_val = (pos_rec.quantity if pos_rec else 0.0) * current_price
        portfolio.portfolio_value = portfolio.cash + final_holdings_val
        if portfolio.portfolio_value > portfolio.peak_value:
            portfolio.peak_value = portfolio.portfolio_value
        portfolio.updated_at = datetime.now(timezone.utc)

        # Record valuation snapshot for equity curve
        step_dd = max(0.0, (portfolio.peak_value - portfolio.portfolio_value) / portfolio.peak_value) if portfolio.peak_value > 0 else 0.0
        snapshot_rec = PaperSnapshotRecord(
            portfolio_id=portfolio.id,
            timestamp=decision_timestamp,
            cash=portfolio.cash,
            holdings_value=final_holdings_val,
            portfolio_value=portfolio.portfolio_value,
            drawdown=step_dd,
        )
        db.session.add(snapshot_rec)

        # 9. Atomic DB Commit
        db.session.commit()
        _FORECAST_CACHE.pop(f"{portfolio.user_id}:{portfolio.id}", None)

        # 10. Assemble structured output
        return {
            "success": True,
            "timestamp": decision_timestamp,
            "symbol": clean_sym,
            "current_price": round(current_price, 2),
            "model": {
                "model_id": model_rec.model_id,
                "version": model_rec.version,
                "algorithm": model_rec.algorithm,
            },
            "regime": regime_info,
            "decision": {
                "proposed_action": proposed_action_name,
                "effective_action": effective_action_name,
                "risk_status": risk_status,
                "action_id": action_int,
            },
            "trade_executed": executed_trade.to_dict() if executed_trade else None,
            "portfolio": portfolio.to_dict(include_positions=True),
            "risk_intervention": risk_event_record.to_dict() if risk_event_record else None,
            "snapshot": snapshot_rec.to_dict(),
        }

    def execute_manual_order(
        self,
        portfolio_name_or_id: Union[str, int],
        symbol: str,
        action: str,
        quantity: float,
        price: Optional[float] = None,
        slippage_bps: float = 3.0,
        fee_rate_percent: float = 0.05,
        rationale: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute and persist an explicit manual/signal BUY, SELL, or HOLD order for a user portfolio."""
        portfolio = self.get_portfolio(portfolio_name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_name_or_id}' not found.")

        clean_sym = validate_symbol(symbol)
        clean_action = str(action or "").strip().upper()
        if clean_action not in ("BUY", "SELL", "HOLD"):
            raise ValueError(f"Unsupported action '{action}'. Must be BUY, SELL, or HOLD.")

        qty = float(quantity or 0.0)
        if clean_action in ("BUY", "SELL") and qty <= 0:
            raise ValueError("Order quantity must be strictly positive for BUY/SELL.")

        exec_price = float(price) if price is not None and float(price) > 0 else 0.0
        if exec_price <= 0:
            df = self.data_service.get_historical_dataframe(clean_sym)
            if df is not None and len(df) > 0:
                exec_price = float(df.iloc[-1]["close"])
        if exec_price <= 0:
            try:
                from .yahoo_finance_service import YahooFinanceService
                quote = YahooFinanceService.get_instance().get_single_quote(clean_sym)
                if quote and quote.get("price"):
                    exec_price = float(quote["price"])
            except Exception:
                pass
        if exec_price <= 0:
            raise ValueError(f"Unable to determine execution price for '{clean_sym}'.")

        decision_timestamp = datetime.now(timezone.utc).isoformat()
        slip_rate = max(0.0, float(slippage_bps)) / 10000.0
        fee_rate = max(0.0, float(fee_rate_percent)) / 100.0

        pos_rec = PaperPosition.query.filter_by(portfolio_id=portfolio.id, symbol=clean_sym).first()
        current_holding = float(pos_rec.quantity) if pos_rec else 0.0
        avg_entry = float(pos_rec.average_entry_price) if pos_rec else 0.0

        if clean_action == "BUY":
            fill_price = round(exec_price * (1.0 + slip_rate), 2)
            gross_cost = qty * fill_price
            fee = round(gross_cost * fee_rate, 2)
            slippage_cost = round(qty * exec_price * slip_rate, 2)
            total_outlay = gross_cost + fee

            if float(portfolio.cash) < total_outlay:
                raise ValueError(
                    f"Insufficient cash (₹{portfolio.cash:,.2f}) for BUY {qty:g} {clean_sym} requiring ₹{total_outlay:,.2f}."
                )

            portfolio.cash = float(portfolio.cash) - total_outlay
            new_qty = current_holding + qty
            new_avg_entry = ((current_holding * avg_entry) + gross_cost) / new_qty if new_qty > 0 else fill_price
            if not pos_rec:
                pos_rec = PaperPosition(portfolio_id=portfolio.id, symbol=clean_sym)
                db.session.add(pos_rec)
            pos_rec.quantity = new_qty
            pos_rec.average_entry_price = new_avg_entry
            pos_rec.current_price = exec_price
            pos_rec.unrealized_pnl = (exec_price - new_avg_entry) * new_qty

            trade = PaperTrade(
                portfolio_id=portfolio.id,
                symbol=clean_sym,
                timestamp=decision_timestamp,
                action="BUY",
                quantity=qty,
                price=fill_price,
                fee=fee,
                slippage=slippage_cost,
                realized_pnl=0.0,
                risk_status="APPROVED",
                metadata_json=safe_json_dumps({
                    "source": "MANUAL_ORDER",
                    "slippage_bps": slippage_bps,
                    "rationale": rationale or f"Simulated BUY order on {portfolio.name}",
                }),
            )
            db.session.add(trade)
            portfolio.total_trades_count += 1

        elif clean_action == "SELL":
            if current_holding <= 0:
                raise ValueError(f"Cannot SELL {clean_sym}: 0 shares currently held in portfolio '{portfolio.name}'.")
            if qty > current_holding:
                raise ValueError(
                    f"Cannot SELL {qty:g} shares of {clean_sym}: only {current_holding:g} shares held."
                )

            fill_price = round(exec_price * (1.0 - slip_rate), 2)
            gross_proceeds = qty * fill_price
            fee = round(gross_proceeds * fee_rate, 2)
            slippage_cost = round(qty * exec_price * slip_rate, 2)
            net_proceeds = gross_proceeds - fee
            realized_pnl = round((fill_price - avg_entry) * qty - fee, 2)

            portfolio.cash = float(portfolio.cash) + net_proceeds
            portfolio.total_realized_pnl = float(portfolio.total_realized_pnl) + realized_pnl

            remaining_qty = current_holding - qty
            if pos_rec:
                pos_rec.quantity = remaining_qty
                pos_rec.current_price = exec_price
                pos_rec.unrealized_pnl = (exec_price - avg_entry) * remaining_qty if remaining_qty > 0 else 0.0

            trade = PaperTrade(
                portfolio_id=portfolio.id,
                symbol=clean_sym,
                timestamp=decision_timestamp,
                action="SELL",
                quantity=qty,
                price=fill_price,
                fee=fee,
                slippage=slippage_cost,
                realized_pnl=realized_pnl,
                risk_status="APPROVED",
                metadata_json=safe_json_dumps({
                    "source": "MANUAL_ORDER",
                    "slippage_bps": slippage_bps,
                    "rationale": rationale or f"Simulated SELL order on {portfolio.name}",
                }),
            )
            db.session.add(trade)
            portfolio.total_trades_count += 1

        else:  # HOLD audit record
            trade = PaperTrade(
                portfolio_id=portfolio.id,
                symbol=clean_sym,
                timestamp=decision_timestamp,
                action="HOLD",
                quantity=0.0,
                price=exec_price,
                fee=0.0,
                slippage=0.0,
                realized_pnl=0.0,
                risk_status="POLICY_HOLD",
                metadata_json=safe_json_dumps({
                    "source": "MANUAL_ORDER",
                    "slippage_bps": 0,
                    "rationale": rationale or f"Policy HOLD recorded on {portfolio.name}",
                }),
            )
            db.session.add(trade)

        # Mark-to-market portfolio across all open positions
        db.session.flush()
        total_holdings_val = sum(
            (float(p.quantity) * float(p.current_price or p.average_entry_price or 0.0))
            for p in portfolio.positions
            if p.quantity > 0
        )
        portfolio.portfolio_value = float(portfolio.cash) + total_holdings_val
        if portfolio.portfolio_value > portfolio.peak_value:
            portfolio.peak_value = portfolio.portfolio_value
        portfolio.updated_at = datetime.now(timezone.utc)

        step_dd = (
            max(0.0, (portfolio.peak_value - portfolio.portfolio_value) / portfolio.peak_value)
            if portfolio.peak_value > 0
            else 0.0
        )
        snapshot_rec = PaperSnapshotRecord(
            portfolio_id=portfolio.id,
            timestamp=decision_timestamp,
            cash=portfolio.cash,
            holdings_value=total_holdings_val,
            portfolio_value=portfolio.portfolio_value,
            drawdown=step_dd,
        )
        db.session.add(snapshot_rec)
        db.session.commit()
        _FORECAST_CACHE.pop(f"{portfolio.user_id}:{portfolio.id}", None)

        return {
            "success": True,
            "trade": trade.to_dict(),
            "portfolio": portfolio.to_dict(include_positions=True, include_bucket=True),
            "snapshot": snapshot_rec.to_dict(),
        }

    def get_portfolio_snapshots(
        self, name_or_id: Union[str, int], user_id: Optional[str] = None
    ) -> List[PaperSnapshotRecord]:
        """Retrieve valuation snapshots for the given portfolio."""
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            return []
        records = (
            PaperSnapshotRecord.query.filter_by(portfolio_id=portfolio.id)
            .order_by(PaperSnapshotRecord.id.asc())
            .all()
        )
        if not records:
            init_val = float(portfolio.initial_cash or 100000.0)
            curr_val = float(portfolio.portfolio_value or init_val)
            created_str = (portfolio.created_at.isoformat() if hasattr(portfolio.created_at, "isoformat") else str(portfolio.created_at)) if portfolio.created_at else datetime.now(timezone.utc).isoformat()
            now_str = datetime.now(timezone.utc).isoformat()

            s1 = PaperSnapshotRecord(
                portfolio_id=portfolio.id,
                timestamp=created_str,
                cash=init_val,
                holdings_value=0.0,
                portfolio_value=init_val,
                drawdown=0.0,
            )
            s2 = PaperSnapshotRecord(
                portfolio_id=portfolio.id,
                timestamp=now_str,
                cash=float(portfolio.cash or init_val),
                holdings_value=float(getattr(portfolio, "holdings_value", 0.0) or 0.0),
                portfolio_value=curr_val,
                drawdown=0.0,
            )
            try:
                db.session.add(s1)
                db.session.add(s2)
                db.session.commit()
                records = [s1, s2]
            except Exception:
                db.session.rollback()
                records = [s1]
        return records

    def rebalance_portfolio(
        self,
        name_or_id: Union[str, int],
        step_bar_idx: Optional[int] = None,
        mode: str = "TARGET",
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute simulated multi-stock rebalancing according to portfolio bucket target allocations."""
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{name_or_id}' not found.")

        bucket_items = portfolio.bucket_items
        if not bucket_items:
            raise ValueError(f"Portfolio '{portfolio.name}' has no stocks in its selection bucket.")

        # Fallback reference prices for liquid equities if offline or sandbox network restricted
        FALLBACK_EQUITY_PRICES = {
            "RELIANCE.NS": 1373.90,
            "TCS.NS": 2517.30,
            "INFY.NS": 1138.00,
            "ICICIBANK.NS": 1262.50,
            "SBIN.NS": 810.00,
            "HDFCBANK.NS": 1685.00,
            "TATAMOTORS.NS": 980.50,
            "BHARTIARTL.NS": 1560.00,
            "ITC.NS": 475.20,
            "SUNPHARMA.NS": 1740.00,
            "KOTAKBANK.NS": 1750.00,
            "AXISBANK.NS": 1180.00,
            "WIPRO.NS": 540.00,
            "LT.NS": 3520.00,
        }

        # 1. Fetch current price and latest timestamp for each symbol
        stock_data: Dict[str, Dict[str, Any]] = {}
        decision_timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        try:
            from flask import current_app
            is_testing = bool(current_app.config.get("TESTING", False)) if current_app else False
        except Exception:
            is_testing = False

        for item in bucket_items:
            sym = item.symbol
            price: float = 0.0
            ts_str = decision_timestamp

            # 1a. In live app mode without replay bar index, prefer live Yahoo Finance quote
            if not is_testing and step_bar_idx is None:
                try:
                    from .yahoo_finance_service import YahooFinanceService
                    y_quote = YahooFinanceService.get_instance().get_single_quote(sym)
                    if y_quote and y_quote.get("price"):
                        price = float(y_quote["price"])
                        ts_str = str(y_quote.get("timestamp") or decision_timestamp)
                except Exception:
                    pass

            # 1b. Historical dataset (deterministic replay / testing / offline fallback)
            if price <= 0:
                df = self.data_service.get_historical_dataframe(sym)
                if df is not None and len(df) > 0:
                    bar_pos = step_bar_idx if (step_bar_idx is not None and 0 <= step_bar_idx < len(df)) else -1
                    bar = df.iloc[bar_pos]
                    price = float(bar["close"])
                    ts_str = str(bar.get("timestamp", decision_timestamp))

            # 1c. Live quote fallback if not in local historical dataset
            if price <= 0:
                try:
                    from .yahoo_finance_service import YahooFinanceService
                    y_quote = YahooFinanceService.get_instance().get_single_quote(sym)
                    if y_quote and y_quote.get("price"):
                        price = float(y_quote["price"])
                except Exception:
                    pass

            # 1c. If still not resolved, use reference benchmark price
            if price <= 0:
                price = FALLBACK_EQUITY_PRICES.get(sym, 1000.0)

            stock_data[sym] = {
                "price": price,
                "timestamp": ts_str,
                "weight": float(item.target_weight),
            }
            decision_timestamp = ts_str

        # 1d. Dynamic Weight Allocation Override based on Rebalance Mode
        selected_mode = str(mode or "TARGET").upper().strip()
        if selected_mode == "RISK_PARITY":
            # Risk Parity: Weights inversely proportional to asset volatility
            BENCHMARK_VOLS = {
                "RELIANCE": 0.18, "TCS": 0.16, "INFY": 0.20, "HDFCBANK": 0.17,
                "ICICIBANK": 0.19, "SBIN": 0.22, "ITC": 0.14, "SUNPHARMA": 0.16,
                "TATAMOTORS": 0.26, "BHARTIARTL": 0.18, "LT": 0.20
            }
            inv_vols: Dict[str, float] = {}
            for s in stock_data:
                clean_s = s.upper().replace(".NS", "")
                v = BENCHMARK_VOLS.get(clean_s, 0.18)
                df_h = self.data_service.get_historical_dataframe(s)
                if df_h is not None and len(df_h) >= 20:
                    ret_s = df_h["close"].pct_change().dropna().tail(30).std()
                    if not pd.isna(ret_s) and ret_s > 0.001:
                        v = float(ret_s * np.sqrt(252))
                inv_vols[s] = 1.0 / max(v, 0.05)
            sum_inv = sum(inv_vols.values())
            for s in stock_data:
                stock_data[s]["weight"] = float(inv_vols[s] / sum_inv) if sum_inv > 0 else (1.0 / len(stock_data))
        elif selected_mode == "AI_CONVICTION":
            # AI Conviction: Boosts high-conviction momentum / RL alpha stocks
            boosted: Dict[str, float] = {}
            for s in stock_data:
                base_w = stock_data[s]["weight"]
                mult = 1.0
                df_h = self.data_service.get_historical_dataframe(s)
                if df_h is not None and len(df_h) >= 20:
                    c = df_h["close"]
                    sma20 = float(c.rolling(20).mean().iloc[-1])
                    curr_c = float(c.iloc[-1])
                    if curr_c >= sma20 * 1.01:
                        mult = 1.40  # Bullish upward momentum
                    elif curr_c <= sma20 * 0.98:
                        mult = 0.60  # Bearish / defensive underweight
                boosted[s] = max(0.02, base_w * mult)
            sum_boost = sum(boosted.values())
            for s in stock_data:
                stock_data[s]["weight"] = float(boosted[s] / sum_boost) if sum_boost > 0 else (1.0 / len(stock_data))

        # 2. Compute current mark-to-market portfolio value
        positions_map: Dict[str, PaperPosition] = {p.symbol: p for p in portfolio.positions}
        current_holdings_val = 0.0
        for sym, pos in positions_map.items():
            sym_price = stock_data.get(sym, {}).get("price")
            if sym_price is None:
                df_extra = self.data_service.get_historical_dataframe(sym)
                sym_price = (
                    float(df_extra.iloc[-1]["close"])
                    if df_extra is not None and len(df_extra) > 0
                    else pos.current_price
                )
            current_holdings_val += pos.quantity * sym_price

        total_portfolio_value = portfolio.cash + current_holdings_val
        if total_portfolio_value <= 0:
            total_portfolio_value = portfolio.initial_cash

        # 3. Determine target shares and deltas for bucket stocks
        orders_to_place: List[Dict[str, Any]] = []
        for item in bucket_items:
            sym = item.symbol
            s_info = stock_data[sym]
            p = s_info["price"]
            w = s_info["weight"]
            target_cap = total_portfolio_value * w
            target_shares = float(np.floor(target_cap / p))
            curr_pos = positions_map.get(sym)
            curr_shares = curr_pos.quantity if curr_pos else 0.0
            delta = target_shares - curr_shares

            if abs(delta) >= 1.0:
                orders_to_place.append({
                    "symbol": sym,
                    "side": "BUY" if delta > 0 else "SELL",
                    "delta_qty": abs(delta),
                    "price": p,
                    "target_shares": target_shares,
                    "curr_shares": curr_shares,
                })

        fee_rate = 0.0003
        slippage_rate = 0.0005
        executed_trades: List[PaperTrade] = []

        # 4. Stage 1: Execute SELL orders first to free up capital
        sells = [o for o in orders_to_place if o["side"] == "SELL"]
        for o in sells:
            sym = o["symbol"]
            curr_pos = positions_map.get(sym)
            if not curr_pos or curr_pos.quantity <= 0:
                continue
            sell_qty = min(curr_pos.quantity, o["delta_qty"])
            if sell_qty <= 0:
                continue

            current_price = o["price"]
            fill_price = current_price * (1.0 - slippage_rate)
            gross = sell_qty * fill_price
            fee = gross * fee_rate
            net = gross - fee

            avg_entry = curr_pos.average_entry_price
            realized_pnl = (fill_price - avg_entry) * sell_qty - fee

            portfolio.cash += net
            portfolio.total_realized_pnl += realized_pnl

            curr_pos.quantity -= sell_qty
            curr_pos.current_price = current_price
            curr_pos.unrealized_pnl = (
                (current_price - avg_entry) * curr_pos.quantity if curr_pos.quantity > 0 else 0.0
            )

            trade = PaperTrade(
                portfolio_id=portfolio.id,
                symbol=sym,
                timestamp=stock_data[sym]["timestamp"],
                action="SELL",
                quantity=sell_qty,
                price=fill_price,
                fee=fee,
                slippage=sell_qty * current_price * slippage_rate,
                realized_pnl=realized_pnl,
                risk_status="APPROVED",
                metadata_json=safe_json_dumps({"reason": "REBALANCE"}),
            )
            db.session.add(trade)
            portfolio.total_trades_count += 1
            executed_trades.append(trade)

        # 5. Stage 2: Execute BUY orders with available cash
        buys = [o for o in orders_to_place if o["side"] == "BUY"]
        for o in buys:
            sym = o["symbol"]
            current_price = o["price"]
            fill_price = current_price * (1.0 + slippage_rate)
            cost_per_share = fill_price * (1.0 + fee_rate)

            desired_qty = o["delta_qty"]
            max_affordable_qty = np.floor(portfolio.cash / cost_per_share) if cost_per_share > 0 else 0.0
            buy_qty = min(desired_qty, max_affordable_qty)

            if buy_qty <= 0:
                continue

            gross = buy_qty * fill_price
            fee = gross * fee_rate
            total_outlay = gross + fee

            if portfolio.cash < total_outlay:
                continue

            portfolio.cash -= total_outlay
            curr_pos = positions_map.get(sym)
            if not curr_pos:
                curr_pos = PaperPosition(portfolio_id=portfolio.id, symbol=sym)
                db.session.add(curr_pos)
                positions_map[sym] = curr_pos
                old_qty = 0.0
                old_avg = 0.0
            else:
                old_qty = curr_pos.quantity
                old_avg = curr_pos.average_entry_price

            new_qty = old_qty + buy_qty
            new_avg = ((old_qty * old_avg) + gross) / new_qty if new_qty > 0 else fill_price

            curr_pos.quantity = new_qty
            curr_pos.average_entry_price = new_avg
            curr_pos.current_price = current_price
            curr_pos.unrealized_pnl = (current_price - new_avg) * new_qty

            trade = PaperTrade(
                portfolio_id=portfolio.id,
                symbol=sym,
                timestamp=stock_data[sym]["timestamp"],
                action="BUY",
                quantity=buy_qty,
                price=fill_price,
                fee=fee,
                slippage=buy_qty * current_price * slippage_rate,
                realized_pnl=0.0,
                risk_status="APPROVED",
                metadata_json=safe_json_dumps({"reason": "REBALANCE"}),
            )
            db.session.add(trade)
            portfolio.total_trades_count += 1
            executed_trades.append(trade)

        # 6. Re-mark portfolio value & record snapshot
        final_holdings = sum(
            (p.quantity * stock_data.get(p.symbol, {}).get("price", p.current_price))
            for p in portfolio.positions
            if p.quantity > 0
        )
        portfolio.portfolio_value = portfolio.cash + final_holdings
        if portfolio.portfolio_value > portfolio.peak_value:
            portfolio.peak_value = portfolio.portfolio_value
        portfolio.updated_at = datetime.now(timezone.utc)

        dd = (
            max(0.0, (portfolio.peak_value - portfolio.portfolio_value) / portfolio.peak_value)
            if portfolio.peak_value > 0
            else 0.0
        )
        snapshot = PaperSnapshotRecord(
            portfolio_id=portfolio.id,
            timestamp=decision_timestamp,
            cash=portfolio.cash,
            holdings_value=final_holdings,
            portfolio_value=portfolio.portfolio_value,
            drawdown=dd,
        )
        db.session.add(snapshot)

        db.session.commit()
        _FORECAST_CACHE.pop(f"{portfolio.user_id}:{portfolio.id}", None)

        return {
            "success": True,
            "message": f"Portfolio '{portfolio.name}' rebalanced successfully via {selected_mode} allocation across {len(bucket_items)} bucket assets.",
            "rebalance_mode": selected_mode,
            "allocated_weights": {sym: round(stock_data[sym]["weight"] * 100, 2) for sym in stock_data},
            "timestamp": decision_timestamp,
            "trades_count": len(executed_trades),
            "trades": [t.to_dict() for t in executed_trades],
            "portfolio": portfolio.to_dict(include_positions=True, include_bucket=True),
            "snapshot": snapshot.to_dict(),
        }

    def predict_portfolio_forecast(
        self, name_or_id: Union[str, int], user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate multi-horizon forecast (1-Day, 2-Day, 1-Month) and stock HOLD/SELL predictions in Rupees."""
        global _CACHED_PPO_MODEL, _FORECAST_CACHE
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{name_or_id}' not found.")

        cache_key = f"{portfolio.user_id}:{portfolio.id}"
        now_ts = time.time()
        if cache_key in _FORECAST_CACHE:
            cached_time, cached_val = _FORECAST_CACHE[cache_key]
            if now_ts - cached_time < 20.0:
                return cached_val

        # Cache liquid benchmark prices
        FALLBACK_PRICES = {
            "RELIANCE.NS": 1373.90,
            "TCS.NS": 2517.30,
            "INFY.NS": 1138.00,
            "ICICIBANK.NS": 1262.50,
            "SBIN.NS": 810.00,
            "HDFCBANK.NS": 1685.00,
            "TATAMOTORS.NS": 980.50,
            "BHARTIARTL.NS": 1560.00,
            "ITC.NS": 475.20,
            "SUNPHARMA.NS": 1740.00,
        }

        # Resolve active holdings or bucket targets
        target_symbols: List[Dict[str, Any]] = []
        positions_by_sym = {p.symbol: p for p in portfolio.positions if p.quantity > 0}
        is_hypothetical = not bool(positions_by_sym)

        if positions_by_sym:
            for sym, pos in positions_by_sym.items():
                target_symbols.append({
                    "symbol": sym,
                    "shares": pos.quantity,
                    "avg_price": pos.average_entry_price,
                    "current_price": pos.current_price,
                })
        else:
            # If no active positions yet, forecast on configured bucket constituents
            # Allocate from available cash respecting target weights
            port_cash = float(portfolio.cash)
            for b in portfolio.bucket_items:
                ref_price = FALLBACK_PRICES.get(b.symbol, 1000.0)
                alloc_amt = port_cash * float(b.target_weight)
                sim_shares = max(1.0, float(np.floor(alloc_amt / ref_price))) if alloc_amt >= ref_price else 1.0
                target_symbols.append({
                    "symbol": b.symbol,
                    "shares": sim_shares,
                    "avg_price": ref_price,
                    "current_price": ref_price,
                })

        # Load PPO RL model ONCE into memory
        if _CACHED_PPO_MODEL is None:
            try:
                self.registry_service.sync_local_artifacts()
                _CACHED_PPO_MODEL, _ = self.registry_service.load_model_for_inference("RELIANCE.NS")
            except Exception as e:
                logger.warning(f"Failed to load cached PPO model: {e}")

        model = _CACHED_PPO_MODEL

        stock_predictions: List[Dict[str, Any]] = []
        total_curr_val = 0.0
        total_1d_val = 0.0
        total_2d_val = 0.0
        total_1m_val = 0.0

        for item in target_symbols:
            sym = item["symbol"]
            clean_short = sym.replace(".NS", "").replace(".BO", "")
            shares = item["shares"]

            # 1. Resolve current market price
            curr_price = float(item["current_price"])
            if curr_price <= 0:
                curr_price = FALLBACK_PRICES.get(sym, 1250.0)

            # 2. Query PPO RL model policy inference
            rl_action = "HOLD"
            confidence = 0.82
            expected_drift_pct = 0.008

            if model is not None:
                try:
                    feat_dict = None
                    if sym in _FEATURE_BAR_CACHE:
                        cached_bar_ts, cached_feats = _FEATURE_BAR_CACHE[sym]
                        if now_ts - cached_bar_ts < 60.0:
                            feat_dict = cached_feats
                    if feat_dict is None:
                        df = self.data_service.get_historical_dataframe(sym)
                        if df is not None and len(df) >= 30:
                            bar = df.iloc[-1]
                            feat_dict = {
                                "ret": float(bar.get("simple_return", 0.0) or 0.0),
                                "rsi": float(bar.get("rsi_14", 50.0) or 50.0),
                                "macd": float(bar.get("macd", 0.0) or 0.0),
                                "vol": float(bar.get("volatility_20", 0.02) or 0.02),
                            }
                            _FEATURE_BAR_CACHE[sym] = (now_ts, feat_dict)

                    if feat_dict is not None:
                        ret = feat_dict["ret"]
                        rsi = feat_dict["rsi"]
                        macd = feat_dict["macd"]
                        vol = feat_dict["vol"]

                        obs = np.array([
                            ret,
                            (rsi - 50.0) / 25.0,
                            macd,
                            vol,
                            0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                        ], dtype=np.float32)

                        pred_act, _ = model.predict(obs, deterministic=True)
                        action_idx = int(pred_act)
                        if action_idx == 1:
                            rl_action = "BUY"
                            confidence = 0.88
                            expected_drift_pct = 0.018
                        elif action_idx == 2:
                            rl_action = "SELL"
                            confidence = 0.84
                            expected_drift_pct = -0.015
                        else:
                            rl_action = "HOLD"
                            confidence = 0.79
                            expected_drift_pct = 0.005
                except Exception:
                    pass

            curr_asset_val = shares * curr_price
            cost_basis = shares * item["avg_price"]
            pnl_curr = curr_asset_val - cost_basis

            # Multi-horizon expected values in Rupees with realistic quant volatility bounds
            if rl_action == "BUY":
                ret_1d = min(max(expected_drift_pct, 0.004), 0.015)
                ret_2d = min(max(ret_1d * 1.6, 0.007), 0.026)
                ret_1m = min(max(ret_1d * 3.5 + 0.012, 0.020), 0.065)
            elif rl_action == "SELL":
                ret_1d = -min(max(abs(expected_drift_pct), 0.004), 0.015)
                ret_2d = -min(max(abs(ret_1d) * 1.6, 0.007), 0.026)
                ret_1m = -min(max(abs(ret_1d) * 3.5 + 0.010, 0.018), 0.055)
            else:
                ret_1d = 0.002
                ret_2d = 0.004
                ret_1m = 0.012

            price_1d = round(curr_price * (1.0 + ret_1d), 2)
            val_1d = round(shares * price_1d, 2)
            pnl_1d = round(val_1d - cost_basis, 2)

            price_2d = round(curr_price * (1.0 + ret_2d), 2)
            val_2d = round(shares * price_2d, 2)
            pnl_2d = round(val_2d - cost_basis, 2)

            price_1m = round(curr_price * (1.0 + ret_1m), 2)
            val_1m = round(shares * price_1m, 2)
            pnl_1m = round(val_1m - cost_basis, 2)

            # Recommendation strategy: HOLD vs SELL vs BUY
            if rl_action == "SELL" or ret_1m < -0.01:
                recommendation = "SELL"
                rec_reason = f"Algorithmic model signals profit-taking / downside risk. Liquidating saves ~₹{abs(round(val_1d - val_1m, 2))} in 1-month drawdown."
                action_color = "rose"
            elif rl_action == "BUY" or ret_1m > 0.02:
                recommendation = "HOLD & ACCUMULATE"
                rec_reason = f"Quantitative Strategy detects upward alpha momentum. Holding projected to yield +₹{round(val_1m - curr_asset_val, 2)} (+{round(ret_1m * 100, 1)}%) over 1 month."
                action_color = "emerald"
            else:
                recommendation = "HOLD"
                rec_reason = f"Neutral market regime. Projected 1-month gain +₹{round(val_1m - curr_asset_val, 2)} (+{round(ret_1m * 100, 1)}%). Maintain allocation."
                action_color = "slate"

            stock_predictions.append({
                "symbol": clean_short,
                "full_symbol": sym,
                "shares": shares,
                "current_price": curr_price,
                "current_value": round(curr_asset_val, 2),
                "cost_basis": round(cost_basis, 2),
                "current_pnl": round(pnl_curr, 2),
                "action": recommendation,
                "rl_action": rl_action,
                "action_color": action_color,
                "confidence": round(confidence * 100, 1),
                "rationale": rec_reason,
                "horizons": {
                    "1_day": {
                        "label": "After 1 Day",
                        "price": price_1d,
                        "value": val_1d,
                        "change_pct": round(ret_1d * 100, 2),
                        "projected_pnl": pnl_1d,
                        "gain_vs_current": round(val_1d - curr_asset_val, 2),
                    },
                    "2_day": {
                        "label": "After 2 Days",
                        "price": price_2d,
                        "value": val_2d,
                        "change_pct": round(ret_2d * 100, 2),
                        "projected_pnl": pnl_2d,
                        "gain_vs_current": round(val_2d - curr_asset_val, 2),
                    },
                    "1_month": {
                        "label": "After 1 Month",
                        "price": price_1m,
                        "value": val_1m,
                        "change_pct": round(ret_1m * 100, 2),
                        "projected_pnl": pnl_1m,
                        "gain_vs_current": round(val_1m - curr_asset_val, 2),
                    },
                },
            })

            total_curr_val += curr_asset_val
            total_1d_val += val_1d
            total_2d_val += val_2d
            total_1m_val += val_1m

        if is_hypothetical:
            # The holdings were simulated from unspent cash capital. Deduct to avoid double-counting!
            cash_balance = max(0.0, float(portfolio.cash) - total_curr_val)
        else:
            cash_balance = float(portfolio.cash)

        portfolio_total_curr = cash_balance + total_curr_val
        portfolio_total_1d = cash_balance + total_1d_val
        portfolio_total_2d = cash_balance + total_2d_val
        portfolio_total_1m = cash_balance + total_1m_val

        result = {
            "portfolio_id": str(portfolio.id),
            "portfolio_name": portfolio.name,
            "is_hypothetical": is_hypothetical,
            "cash_balance": round(cash_balance, 2),
            "current_valuation": round(portfolio_total_curr, 2),
            "summary_horizons": {
                "current": {
                    "label": "Current Valuation",
                    "value": round(portfolio_total_curr, 2),
                    "holdings_val": round(total_curr_val, 2),
                },
                "1_day": {
                    "label": "After 1 Day",
                    "value": round(portfolio_total_1d, 2),
                    "change_amount": round(portfolio_total_1d - portfolio_total_curr, 2),
                    "change_pct": round(((portfolio_total_1d - portfolio_total_curr) / portfolio_total_curr) * 100, 2) if portfolio_total_curr > 0 else 0.0,
                },
                "2_day": {
                    "label": "After 2 Days",
                    "value": round(portfolio_total_2d, 2),
                    "change_amount": round(portfolio_total_2d - portfolio_total_curr, 2),
                    "change_pct": round(((portfolio_total_2d - portfolio_total_curr) / portfolio_total_curr) * 100, 2) if portfolio_total_curr > 0 else 0.0,
                },
                "1_month": {
                    "label": "After 1 Month",
                    "value": round(portfolio_total_1m, 2),
                    "change_amount": round(portfolio_total_1m - portfolio_total_curr, 2),
                    "change_pct": round(((portfolio_total_1m - portfolio_total_curr) / portfolio_total_curr) * 100, 2) if portfolio_total_curr > 0 else 0.0,
                },
            },
            "stock_forecasts": stock_predictions,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        _FORECAST_CACHE[cache_key] = (now_ts, result)
        return result

    def check_and_execute_risk_protection(
        self,
        name_or_id: Union[str, int],
        stop_loss_pct: float = 5.0,
        take_profit_pct: float = 12.0,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Check all open positions against automated stop-loss and take-profit thresholds."""
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{name_or_id}' not found.")

        triggered_actions: List[Dict[str, Any]] = []
        positions_to_check = [p for p in portfolio.positions if p.quantity > 0]
        decision_timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        fee_rate = 0.0003
        slippage_rate = 0.0005

        for pos in positions_to_check:
            sym = pos.symbol
            current_price = pos.current_price

            df_h = self.data_service.get_historical_dataframe(sym)
            if df_h is not None and len(df_h) > 0:
                current_price = float(df_h.iloc[-1]["close"])
                pos.current_price = current_price

            entry_price = pos.average_entry_price
            if entry_price <= 0:
                continue

            pnl_pct = ((current_price - entry_price) / entry_price) * 100.0
            pos.unrealized_pnl = (current_price - entry_price) * pos.quantity

            reason = None
            if pnl_pct <= -abs(stop_loss_pct):
                reason = "STOP_LOSS_TRIGGER"
            elif pnl_pct >= abs(take_profit_pct):
                reason = "TAKE_PROFIT_TRIGGER"

            if reason:
                sell_qty = pos.quantity
                fill_price = current_price * (1.0 - slippage_rate)
                gross = sell_qty * fill_price
                fee = gross * fee_rate
                net = gross - fee
                realized_pnl = (fill_price - entry_price) * sell_qty - fee

                portfolio.cash += net
                portfolio.total_realized_pnl += realized_pnl
                pos.quantity = 0.0
                pos.unrealized_pnl = 0.0

                trade = PaperTrade(
                    portfolio_id=portfolio.id,
                    symbol=sym,
                    timestamp=decision_timestamp,
                    action="SELL",
                    quantity=sell_qty,
                    price=fill_price,
                    fee=fee,
                    slippage=sell_qty * current_price * slippage_rate,
                    realized_pnl=realized_pnl,
                    risk_status="TRIGGERED",
                    metadata_json=safe_json_dumps({
                        "reason": reason,
                        "trigger_pnl_pct": round(pnl_pct, 2),
                        "threshold_pct": stop_loss_pct if "STOP" in reason else take_profit_pct,
                    }),
                )
                db.session.add(trade)
                portfolio.total_trades_count += 1

                triggered_actions.append({
                    "symbol": sym,
                    "action": "SELL",
                    "reason": reason,
                    "pnl_pct": round(pnl_pct, 2),
                    "quantity": sell_qty,
                    "price": round(fill_price, 2),
                    "realized_pnl": round(realized_pnl, 2),
                })

        final_holdings = sum((p.quantity * p.current_price) for p in portfolio.positions if p.quantity > 0)
        portfolio.portfolio_value = portfolio.cash + final_holdings
        if portfolio.portfolio_value > portfolio.peak_value:
            portfolio.peak_value = portfolio.portfolio_value
        portfolio.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        _FORECAST_CACHE.pop(f"{portfolio.user_id}:{portfolio.id}", None)

        return {
            "success": True,
            "portfolio": portfolio.name,
            "stop_loss_pct": stop_loss_pct,
            "take_profit_pct": take_profit_pct,
            "triggered_count": len(triggered_actions),
            "triggered_actions": triggered_actions,
            "current_portfolio_value": round(portfolio.portfolio_value, 2),
            "current_cash": round(portfolio.cash, 2),
            "holdings_count": len([p for p in portfolio.positions if p.quantity > 0]),
        }

    def get_portfolio_analytics(
        self, name_or_id: Union[str, int], user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Compute live portfolio risk analytics: Sharpe, Beta, VaR, Max Drawdown, and Sector breakdown."""
        portfolio = self.get_portfolio(name_or_id, user_id=user_id)
        if not portfolio:
            raise ValueError(f"Portfolio '{name_or_id}' not found.")

        SECTOR_MAP = {
            "RELIANCE": "Energy & Petrochemicals",
            "RELIANCE.NS": "Energy & Petrochemicals",
            "TCS": "Information Technology",
            "TCS.NS": "Information Technology",
            "INFY": "Information Technology",
            "INFY.NS": "Information Technology",
            "WIPRO": "Information Technology",
            "WIPRO.NS": "Information Technology",
            "HDFCBANK": "Banking & Financial Services",
            "HDFCBANK.NS": "Banking & Financial Services",
            "ICICIBANK": "Banking & Financial Services",
            "ICICIBANK.NS": "Banking & Financial Services",
            "SBIN": "Banking & Financial Services",
            "SBIN.NS": "Banking & Financial Services",
            "KOTAKBANK": "Banking & Financial Services",
            "KOTAKBANK.NS": "Banking & Financial Services",
            "AXISBANK": "Banking & Financial Services",
            "AXISBANK.NS": "Banking & Financial Services",
            "ITC": "FMCG & Consumer",
            "ITC.NS": "FMCG & Consumer",
            "SUNPHARMA": "Healthcare & Pharma",
            "SUNPHARMA.NS": "Healthcare & Pharma",
            "TATAMOTORS": "Automotive",
            "TATAMOTORS.NS": "Automotive",
            "BHARTIARTL": "Telecommunications",
            "BHARTIARTL.NS": "Telecommunications",
            "LT": "Infrastructure & Capital Goods",
            "LT.NS": "Infrastructure & Capital Goods",
        }

        STOCK_BETAS = {
            "RELIANCE": 1.05, "TCS": 0.85, "INFY": 0.95, "HDFCBANK": 1.02,
            "ICICIBANK": 1.15, "SBIN": 1.25, "ITC": 0.65, "SUNPHARMA": 0.75,
            "TATAMOTORS": 1.35, "BHARTIARTL": 0.90, "LT": 1.10
        }

        STOCK_VOLS = {
            "RELIANCE": 0.18, "TCS": 0.16, "INFY": 0.20, "HDFCBANK": 0.17,
            "ICICIBANK": 0.19, "SBIN": 0.22, "ITC": 0.14, "SUNPHARMA": 0.16,
            "TATAMOTORS": 0.25, "BHARTIARTL": 0.18, "LT": 0.20
        }

        holdings = [p for p in portfolio.positions if p.quantity > 0]
        holdings_val = sum((p.quantity * p.current_price) for p in holdings)
        total_val = portfolio.cash + holdings_val
        if total_val <= 0:
            total_val = portfolio.initial_cash

        sector_weights: Dict[str, float] = {}
        for p in holdings:
            val = p.quantity * p.current_price
            clean_sym = p.symbol.upper().replace(".NS", "")
            sector = SECTOR_MAP.get(clean_sym, SECTOR_MAP.get(p.symbol, "Other Equities"))
            sector_weights[sector] = sector_weights.get(sector, 0.0) + val

        if portfolio.cash > 0:
            sector_weights["Cash Reserve"] = portfolio.cash

        sector_breakdown = [
            {"sector": s, "value": round(v, 2), "weight_pct": round((v / total_val) * 100, 2)}
            for s, v in sorted(sector_weights.items(), key=lambda x: x[1], reverse=True)
        ]

        weighted_beta = 0.0
        weighted_vol = 0.0

        if holdings_val > 0:
            for p in holdings:
                clean_sym = p.symbol.upper().replace(".NS", "")
                w = (p.quantity * p.current_price) / holdings_val
                weighted_beta += w * STOCK_BETAS.get(clean_sym, 1.0)
                weighted_vol += w * STOCK_VOLS.get(clean_sym, 0.18)

        equity_ratio = holdings_val / total_val
        portfolio_beta = round(weighted_beta * equity_ratio, 2)
        annualized_vol = round(weighted_vol * equity_ratio, 4)

        daily_vol = float(annualized_vol / np.sqrt(252)) if annualized_vol > 0 else 0.0
        var_95_pct = float(round(1.645 * daily_vol * 100, 2))
        var_95_amount = float(round(total_val * (var_95_pct / 100.0), 2))

        return_pct = float((total_val - portfolio.initial_cash) / portfolio.initial_cash) if portfolio.initial_cash > 0 else 0.0
        sharpe = float(round((return_pct - 0.05) / max(annualized_vol, 0.05), 2)) if annualized_vol > 0 else 0.0
        drawdown_pct = float(round(max(0.0, ((portfolio.peak_value - total_val) / portfolio.peak_value * 100.0)), 2)) if portfolio.peak_value > 0 else 0.0

        return {
            "portfolio": portfolio.name,
            "total_value": round(total_val, 2),
            "cash": round(portfolio.cash, 2),
            "holdings_value": round(holdings_val, 2),
            "metrics": {
                "portfolio_beta": portfolio_beta,
                "annualized_volatility_pct": round(annualized_vol * 100, 2),
                "sharpe_ratio": sharpe,
                "max_drawdown_pct": round(drawdown_pct, 2),
                "var_95_daily_pct": var_95_pct,
                "var_95_daily_amount": var_95_amount,
            },
            "sectors": sector_breakdown,
        }
