"""Paper Trading & End-to-End Simulation REST API Routes (Phase 9.5B).

Provides endpoints for triggering simulation inference steps, retrieving current
paper trading portfolio balances, positions, executed orders, and risk interventions.
"""
from __future__ import annotations

import logging
import math
from flask import request

from ...auth import get_effective_user_id
from ...data.validator import validate_symbol
from ...db import db
from ...models.paper_trading import PaperPortfolio, PaperTrade, RiskEventRecord
from ...services.trading_pipeline_service import TradingPipelineService
from .auth import get_or_create_user_workspace
from . import api_bp, api_error, api_response

logger = logging.getLogger(__name__)
MAX_VIRTUAL_AMOUNT = 1_000_000_000.0


def _parse_finite_float(
    raw_value,
    *,
    field_name: str,
    positive: bool = False,
    non_negative: bool = False,
    max_value: float = MAX_VIRTUAL_AMOUNT,
) -> float:
    """Parse numeric payload safely, rejecting booleans, NaN, Infinity, and out-of-range inputs."""
    if isinstance(raw_value, bool) or raw_value is None:
        raise ValueError(f"{field_name} must be a finite number.")
    val = float(raw_value)
    if not math.isfinite(val):
        raise ValueError(f"{field_name} must be a finite number.")
    if positive and val <= 0:
        raise ValueError(f"{field_name} must be positive.")
    if non_negative and val < 0:
        raise ValueError(f"{field_name} must be non-negative.")
    if val > max_value:
        raise ValueError(f"{field_name} exceeds maximum allowed limit.")
    return val


@api_bp.route("/trading/step", methods=["POST"])
def execute_trading_step():
    """Execute a single paper trading simulation step using active PPO model & risk validation.
    
    Payload:
        symbol: str (e.g. 'RELIANCE.NS')
        portfolio: Optional[str] (defaults to 'default')
        bar_idx: Optional[int] (specific historical bar index for replay, defaults to latest)
    """
    payload = request.get_json(silent=True) or {}
    symbol = payload.get("symbol")
    if not symbol:
        return api_error(message="Field 'symbol' is required.", code="INVALID_PARAMETER", status_code=400)

    portfolio_name = payload.get("portfolio", "default")
    bar_idx = payload.get("bar_idx")
    uid = get_effective_user_id()

    service = TradingPipelineService()
    try:
        result = service.execute_simulation_step(
            symbol=symbol,
            portfolio_name=portfolio_name,
            step_bar_idx=bar_idx,
            user_id=uid,
        )
        return api_response(data=result, status_code=200)
    except FileNotFoundError as exc:
        return api_error(message=str(exc), code="MODEL_UNAVAILABLE", status_code=503)
    except ValueError as exc:
        msg = str(exc)
        if "No active or approved PPO model" in msg:
            return api_error(message=msg, code="MODEL_UNAVAILABLE", status_code=503)
        return api_error(message=msg, code="BAD_REQUEST", status_code=400)
    except Exception as exc:
        return api_error(message=f"Simulation step failed: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios", methods=["GET"])
def list_portfolios():
    """List all simulation portfolios owned by the active authenticated user."""
    uid = get_effective_user_id()
    service = TradingPipelineService()
    portfolios = service.list_portfolios(user_id=uid)
    return api_response(data=[p.to_dict(include_positions=True, include_bucket=True) for p in portfolios])


@api_bp.route("/trading/portfolios", methods=["POST"])
def create_portfolio():
    """Create a new paper trading portfolio with configured stock bucket."""
    payload = request.get_json(silent=True) or {}
    name = payload.get("name")
    if not name or not str(name).strip():
        return api_error(message="Field 'name' is required.", code="INVALID_PARAMETER", status_code=400)

    bucket = payload.get("bucket", [])
    if not bucket:
        return api_error(message="Stock bucket must contain at least one stock.", code="EMPTY_BUCKET", status_code=400)

    initial_cash = payload.get("initial_cash", 100000.0)
    alloc_method = payload.get("allocation_method", "EQUAL_WEIGHT")
    strategy_type = payload.get("strategy_type", "BUY_AND_HOLD")
    risk_config = payload.get("risk_config", {})
    description = payload.get("description")
    # Always bind portfolio ownership to verified caller UID (never spoofable via payload)
    user_id = get_effective_user_id()

    service = TradingPipelineService()
    try:
        portfolio = service.create_portfolio(
            name=name,
            initial_cash=initial_cash,
            bucket=bucket,
            allocation_method=alloc_method,
            strategy_type=strategy_type,
            risk_config=risk_config,
            description=description,
            user_id=user_id,
        )
        return api_response(data=portfolio.to_dict(include_positions=True, include_bucket=True), status_code=201)
    except ValueError as exc:
        return api_error(message=str(exc), code="VALIDATION_ERROR", status_code=400)
    except Exception as exc:
        return api_error(message=f"Failed to create portfolio: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios/<name_or_id>", methods=["GET"])
def get_portfolio_detail(name_or_id: str):
    """Retrieve detailed state of a specific user-owned portfolio."""
    uid = get_effective_user_id()
    service = TradingPipelineService()
    portfolio = service.get_portfolio(name_or_id, user_id=uid)
    if not portfolio:
        return api_error(message=f"Portfolio '{name_or_id}' not found.", code="NOT_FOUND", status_code=404)
    return api_response(data=portfolio.to_dict(include_positions=True, include_bucket=True))


@api_bp.route("/trading/portfolios/<name_or_id>/bucket", methods=["PUT"])
def update_portfolio_bucket(name_or_id: str):
    """Update stock bucket selection and target allocations for a user-owned portfolio."""
    payload = request.get_json(silent=True) or {}
    bucket = payload.get("bucket")
    if not bucket:
        return api_error(message="Field 'bucket' is required and cannot be empty.", code="INVALID_PARAMETER", status_code=400)

    uid = get_effective_user_id()
    alloc_method = payload.get("allocation_method")
    service = TradingPipelineService()
    try:
        portfolio = service.update_portfolio_bucket(
            name_or_id=name_or_id,
            bucket=bucket,
            allocation_method=alloc_method,
            user_id=uid,
        )
        return api_response(data=portfolio.to_dict(include_positions=True, include_bucket=True))
    except ValueError as exc:
        return api_error(message=str(exc), code="VALIDATION_ERROR", status_code=400)
    except Exception as exc:
        return api_error(message=f"Failed to update bucket: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios/<name_or_id>/rebalance", methods=["POST"])
def rebalance_portfolio(name_or_id: str):
    """Execute simulated rebalancing across configured stock bucket assets."""
    payload = request.get_json(silent=True) or {}
    bar_idx = payload.get("bar_idx")
    mode = payload.get("mode", "TARGET")
    uid = get_effective_user_id()
    service = TradingPipelineService()
    try:
        result = service.rebalance_portfolio(name_or_id=name_or_id, step_bar_idx=bar_idx, mode=mode, user_id=uid)
        return api_response(data=result, status_code=200)
    except ValueError as exc:
        return api_error(message=str(exc), code="BAD_REQUEST", status_code=400)
    except Exception as exc:
        return api_error(message=f"Rebalance failed: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios/<name_or_id>/risk-check", methods=["POST"])
def check_portfolio_risk_protection(name_or_id: str):
    """Execute automated stop-loss and take-profit checks across open positions."""
    payload = request.get_json(silent=True) or {}
    stop_loss = float(payload.get("stop_loss_pct", 5.0))
    take_profit = float(payload.get("take_profit_pct", 12.0))
    uid = get_effective_user_id()
    service = TradingPipelineService()
    try:
        result = service.check_and_execute_risk_protection(
            name_or_id=name_or_id,
            stop_loss_pct=stop_loss,
            take_profit_pct=take_profit,
            user_id=uid,
        )
        return api_response(data=result, status_code=200)
    except ValueError as exc:
        return api_error(message=str(exc), code="BAD_REQUEST", status_code=400)
    except Exception as exc:
        return api_error(message=f"Risk protection check failed: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios/<name_or_id>/analytics", methods=["GET"])
def get_portfolio_analytics(name_or_id: str):
    """Retrieve comprehensive risk analytics: Sharpe, Beta vs Nifty 50, VaR, and Sector breakdown."""
    uid = get_effective_user_id()
    service = TradingPipelineService()
    try:
        analytics = service.get_portfolio_analytics(name_or_id, user_id=uid)
        return api_response(data=analytics, status_code=200)
    except ValueError as exc:
        return api_error(message=str(exc), code="BAD_REQUEST", status_code=400)
    except Exception as exc:
        return api_error(message=f"Failed to calculate analytics: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios/<name_or_id>/snapshots", methods=["GET"])
def get_portfolio_snapshots(name_or_id: str):
    """Retrieve historical valuation snapshots for plotting the portfolio equity curve."""
    uid = get_effective_user_id()
    service = TradingPipelineService()
    portfolio = service.get_portfolio(name_or_id, user_id=uid)
    if not portfolio:
        return api_error(message=f"Portfolio '{name_or_id}' not found.", code="NOT_FOUND", status_code=404)

    snapshots = service.get_portfolio_snapshots(portfolio.id, user_id=uid)
    return api_response(data=[s.to_dict() for s in snapshots])


@api_bp.route("/trading/portfolios/<name_or_id>/forecast", methods=["GET"])
def get_portfolio_forecast(name_or_id: str):
    """Generate multi-horizon AI valuation predictions (1-day, 2-day, 1-month) for any portfolio."""
    uid = get_effective_user_id()
    service = TradingPipelineService()
    try:
        forecast = service.predict_portfolio_forecast(name_or_id, user_id=uid)
        return api_response(data=forecast, status_code=200)
    except ValueError as exc:
        return api_error(message=str(exc), code="NOT_FOUND", status_code=404)
    except Exception as exc:
        return api_error(message=f"Forecast generation failed: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios/<name_or_id>", methods=["DELETE"])
def delete_portfolio(name_or_id: str):
    """Delete a custom user-owned portfolio."""
    uid = get_effective_user_id()
    service = TradingPipelineService()
    try:
        service.delete_portfolio(name_or_id, user_id=uid)
        return api_response(data={"deleted": True, "name_or_id": name_or_id})
    except ValueError as exc:
        return api_error(message=str(exc), code="BAD_REQUEST", status_code=400)
    except Exception as exc:
        return api_error(message=f"Failed to delete portfolio: {exc}", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolio", methods=["GET"])
def get_paper_portfolio():
    """Retrieve current paper trading portfolio valuation, cash, and open positions for caller."""
    uid = get_effective_user_id()
    name = request.args.get("name") or request.args.get("portfolio") or "default"
    service = TradingPipelineService()
    portfolio = service.get_portfolio(name, user_id=uid)
    if not portfolio:
        portfolio = service.get_or_create_portfolio(name=name, user_id=uid)

    return api_response(data=portfolio.to_dict(include_positions=True, include_bucket=True))


@api_bp.route("/trading/trades", methods=["GET"])
def list_paper_trades():
    """List paginated executed simulation trades scoped to the authenticated user."""
    uid = get_effective_user_id()
    explicit_name = request.args.get("name") or request.args.get("portfolio")
    service = TradingPipelineService()

    try:
        page = max(1, int(request.args.get("page", 1)))
        limit = min(500, max(1, int(request.args.get("limit", 100))))
    except ValueError:
        return api_error(message="page and limit must be positive integers.", status_code=400)

    if explicit_name:
        portfolio = service.get_portfolio(explicit_name, user_id=uid)
        if not portfolio:
            return api_response(data=[], meta={"count": 0, "total_count": 0, "page": 1, "total_pages": 0})
        query = PaperTrade.query.filter_by(portfolio_id=portfolio.id).order_by(PaperTrade.id.desc())
    else:
        query = (
            PaperTrade.query.join(PaperPortfolio, PaperTrade.portfolio_id == PaperPortfolio.id)
            .filter(PaperPortfolio.user_id == uid)
            .order_by(PaperTrade.id.desc())
        )

    total_count = query.count()
    total_pages = (total_count + limit - 1) // limit if total_count > 0 else 0
    trades = query.offset((page - 1) * limit).limit(limit).all()

    return api_response(
        data=[t.to_dict() for t in trades],
        meta={"count": len(trades), "total_count": total_count, "page": page, "total_pages": total_pages},
    )


@api_bp.route("/trading/orders", methods=["POST"])
def execute_manual_order():
    """Execute and persist a manual or signal-driven BUY, SELL, or HOLD order for a user portfolio."""
    payload = request.get_json(silent=True) or {}
    symbol = payload.get("symbol")
    action = payload.get("action")
    portfolio_ref = payload.get("portfolio") or payload.get("portfolio_id") or "default"
    quantity = payload.get("quantity", 0)
    price = payload.get("price")
    slippage_bps = payload.get("slippage_bps", 3.0)
    fee_rate_percent = payload.get("fee_rate_percent", 0.05)
    rationale = payload.get("rationale")

    if not symbol:
        return api_error(message="Field 'symbol' is required.", code="INVALID_PARAMETER", status_code=400)
    if not action:
        return api_error(message="Field 'action' is required (BUY, SELL, or HOLD).", code="INVALID_PARAMETER", status_code=400)

    uid = get_effective_user_id()
    try:
        parsed_qty = _parse_finite_float(
            quantity if quantity is not None else 0,
            field_name="quantity",
            non_negative=True,
        )
        parsed_price = (
            _parse_finite_float(price, field_name="price", positive=True)
            if price is not None
            else None
        )
        parsed_slip = _parse_finite_float(
            slippage_bps, field_name="slippage_bps", non_negative=True, max_value=1000.0
        )
        parsed_fee = _parse_finite_float(
            fee_rate_percent, field_name="fee_rate_percent", non_negative=True, max_value=10.0
        )
    except (TypeError, ValueError) as exc:
        return api_error(message=str(exc), code="INVALID_PARAMETER", status_code=400)

    service = TradingPipelineService()
    try:
        result = service.execute_manual_order(
            portfolio_name_or_id=portfolio_ref,
            symbol=symbol,
            action=action,
            quantity=parsed_qty,
            price=parsed_price,
            slippage_bps=parsed_slip,
            fee_rate_percent=parsed_fee,
            rationale=rationale,
            user_id=uid,
        )
        return api_response(data=result, status_code=201)
    except ValueError as exc:
        return api_error(message=str(exc), code="ORDER_REJECTED", status_code=400)
    except Exception:
        logger.exception("Manual order execution failed")
        return api_error(message="Order execution failed due to an internal error.", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/portfolios/<name_or_id>/deposit", methods=["POST"])
def deposit_portfolio_cash(name_or_id: str):
    """Deposit money into a user-owned portfolio cash balance."""
    payload = request.get_json(silent=True) or {}
    uid = get_effective_user_id()
    service = TradingPipelineService()
    try:
        amount = _parse_finite_float(payload.get("amount"), field_name="Deposit amount", positive=True)
    except (TypeError, ValueError) as exc:
        return api_error(message=str(exc), code="INVALID_INPUT", status_code=400)

    try:
        portfolio = service.deposit_cash(name_or_id, amount, user_id=uid)
        return api_response(data=portfolio.to_dict(), status_code=200)
    except ValueError as exc:
        return api_error(message=str(exc), code="NOT_FOUND", status_code=404)
    except Exception:
        logger.exception("Portfolio cash deposit failed")
        return api_error(message="Deposit failed due to an internal error.", code="SERVER_ERROR", status_code=500)


@api_bp.route("/trading/risk-events", methods=["GET"])
def list_risk_events():
    """List paginated pre-trade risk management intervention events scoped to caller."""
    uid = get_effective_user_id()
    symbol = request.args.get("symbol")
    portfolio_param = request.args.get("portfolio") or request.args.get("name")

    try:
        page = max(1, int(request.args.get("page", 1)))
        limit = min(500, max(1, int(request.args.get("limit", 100))))
    except ValueError:
        return api_error(message="page and limit must be positive integers.", status_code=400)

    if portfolio_param:
        service = TradingPipelineService()
        portfolio = service.get_portfolio(portfolio_param, user_id=uid)
        if not portfolio:
            return api_response(data=[], meta={"count": 0, "total_count": 0, "page": page, "total_pages": 0})
        query = RiskEventRecord.query.filter_by(portfolio_id=portfolio.id)
    else:
        query = RiskEventRecord.query.join(
            PaperPortfolio, RiskEventRecord.portfolio_id == PaperPortfolio.id
        ).filter(PaperPortfolio.user_id == uid)

    if symbol:
        try:
            clean_sym = validate_symbol(symbol)
            query = query.filter_by(symbol=clean_sym)
        except Exception:
            pass

    query = query.order_by(RiskEventRecord.id.desc())
    total_count = query.count()
    total_pages = (total_count + limit - 1) // limit if total_count > 0 else 0
    events = query.offset((page - 1) * limit).limit(limit).all()

    return api_response(
        data=[e.to_dict() for e in events],
        meta={"count": len(events), "total_count": total_count, "page": page, "total_pages": total_pages},
    )


# =============================================================================
# Phase 13: Automated Paper Trading Engine Endpoints
# =============================================================================

def get_paper_service():
    """Helper to retrieve PaperTradingService singleton."""
    from ...services.paper_trading_service import PaperTradingService
    return PaperTradingService.get_instance()


@api_bp.route("/trading/portfolios/<name_or_id>/start", methods=["POST"])
def start_portfolio_paper_trading(name_or_id: str):
    """Enable automated paper trading for a user-owned portfolio."""
    uid = get_effective_user_id()
    service = get_paper_service()
    success = service.enable_paper_trading(name_or_id, user_id=uid)
    if not success:
        return api_error(message=f"Portfolio '{name_or_id}' not found.", code="NOT_FOUND", status_code=404)
    return api_response(
        data={"portfolio": name_or_id, "is_active": True},
        meta={"message": f"Automated paper trading started for portfolio '{name_or_id}'."},
    )


@api_bp.route("/trading/portfolios/<name_or_id>/stop", methods=["POST"])
def stop_portfolio_paper_trading(name_or_id: str):
    """Pause automated paper trading for a user-owned portfolio."""
    uid = get_effective_user_id()
    service = get_paper_service()
    success = service.disable_paper_trading(name_or_id, user_id=uid)
    if not success:
        return api_error(message=f"Portfolio '{name_or_id}' not found.", code="NOT_FOUND", status_code=404)
    return api_response(
        data={"portfolio": name_or_id, "is_active": False},
        meta={"message": f"Automated paper trading paused for portfolio '{name_or_id}'."},
    )


@api_bp.route("/trading/portfolios/<name_or_id>/status", methods=["GET"])
def get_portfolio_paper_status(name_or_id: str):
    """Retrieve paper-trading status, active state, cash, exposure, and performance."""
    uid = get_effective_user_id()
    service = get_paper_service()
    status = service.get_portfolio_status(name_or_id, user_id=uid)
    if not status:
        return api_error(message=f"Portfolio '{name_or_id}' not found.", code="NOT_FOUND", status_code=404)
    return api_response(data=status)


@api_bp.route("/trading/portfolios/<name_or_id>/positions", methods=["GET"])
def get_portfolio_positions(name_or_id: str):
    """Retrieve active open positions and market values for a user-owned portfolio."""
    uid = get_effective_user_id()
    service = get_paper_service()
    positions = service.get_positions(name_or_id, user_id=uid)
    return api_response(data=positions, meta={"count": len(positions)})


@api_bp.route("/trading/portfolios/<name_or_id>/trades", methods=["GET"])
def get_portfolio_trades(name_or_id: str):
    """Retrieve paginated trade execution history for a user-owned portfolio."""
    uid = get_effective_user_id()
    service = get_paper_service()
    try:
        page = max(1, int(request.args.get("page", 1)))
        limit = min(500, max(1, int(request.args.get("limit", 100))))
    except ValueError:
        return api_error(message="page and limit must be positive integers.", status_code=400)

    trades_data = service.get_trades(name_or_id, page=page, limit=limit, user_id=uid)
    return api_response(
        data=trades_data["trades"],
        meta={
            "count": len(trades_data["trades"]),
            "total_count": trades_data["total"],
            "page": trades_data["page"],
            "total_pages": trades_data["total_pages"],
        },
    )


@api_bp.route("/trading/signals/<signal_id>/trade", methods=["GET"])
def get_signal_trade_lineage(signal_id: str):
    """Retrieve executed simulated trade associated with a specific PPO signal_id."""
    uid = get_effective_user_id()
    service = get_paper_service()
    trade = service.get_trade_by_signal_id(signal_id, user_id=uid)
    if not trade:
        return api_error(
            message=f"No executed paper trade found for signal '{signal_id}'.",
            code="NOT_FOUND",
            status_code=404,
        )
    return api_response(data=trade)


@api_bp.route("/trading/execute-signal", methods=["POST"])
def execute_signal_manually():
    """Explicitly execute a validated signal against a user-owned portfolio."""
    payload = request.get_json(silent=True) or {}
    signal_ref = payload.get("signal_id") or payload.get("signal")
    if not signal_ref:
        return api_error(message="Field 'signal_id' or 'signal' is required.", code="MISSING_PARAM", status_code=400)

    uid = get_effective_user_id()
    portfolio_ref = payload.get("portfolio") or payload.get("portfolio_id")
    service = get_paper_service()

    result = service.process_signal(signal=signal_ref, portfolio_name_or_id=portfolio_ref, user_id=uid)
    return api_response(data=result)


@api_bp.route("/trading/engine/health", methods=["GET"])
def get_trading_engine_health():
    """Retrieve paper-trading execution engine health, transaction costs, and telemetry."""
    service = get_paper_service()
    health = service.get_engine_health()
    return api_response(data=health)


@api_bp.route("/trading/workspace", methods=["GET"])
def get_user_workspace():
    """Retrieve the active user's isolated wallet balance, buckets, and active portfolio ID."""
    uid = get_effective_user_id()
    workspace = get_or_create_user_workspace(uid)
    return api_response(data=workspace.to_dict(), status_code=200)


@api_bp.route("/trading/workspace", methods=["PUT"])
def update_user_workspace():
    """Persist the active user's isolated wallet balance, buckets, or active portfolio ID."""
    uid = get_effective_user_id()
    payload = request.get_json(silent=True) or {}
    workspace = get_or_create_user_workspace(uid)

    if "buckets" in payload and isinstance(payload["buckets"], list):
        workspace.set_buckets(payload["buckets"])

    if "active_portfolio_id" in payload and payload["active_portfolio_id"] is not None:
        workspace.active_portfolio_id = str(payload["active_portfolio_id"])[:64]

    if "wallet_balance" in payload and payload["wallet_balance"] is not None:
        try:
            bal = _parse_finite_float(
                payload["wallet_balance"], field_name="wallet_balance", non_negative=True
            )
            workspace.wallet_balance = round(bal, 2)
        except (TypeError, ValueError) as exc:
            return api_error(message=str(exc), status_code=400)

    db.session.commit()
    return api_response(data=workspace.to_dict(), status_code=200)


@api_bp.route("/trading/wallet/deposit", methods=["POST"])
def deposit_wallet_funds():
    """Add funds to the caller's isolated trading wallet (or directly into a target portfolio)."""
    uid = get_effective_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        amount = _parse_finite_float(payload.get("amount"), field_name="Deposit amount", positive=True)
    except (TypeError, ValueError) as exc:
        return api_error(message=str(exc), code="INVALID_INPUT", status_code=400)

    workspace = get_or_create_user_workspace(uid)
    target_portfolio_id = payload.get("target_portfolio_id")
    updated_portfolio = None
    if target_portfolio_id:
        service = TradingPipelineService()
        try:
            updated_portfolio = service.deposit_cash(target_portfolio_id, amount, user_id=uid).to_dict()
        except ValueError:
            return api_error(message=f"Portfolio '{target_portfolio_id}' not found.", code="NOT_FOUND", status_code=404)
    else:
        workspace.wallet_balance = round(float(workspace.wallet_balance) + amount, 2)
        db.session.commit()

    return api_response(
        data={
            "wallet_balance": workspace.wallet_balance,
            "portfolio": updated_portfolio,
        },
        status_code=200,
    )


@api_bp.route("/trading/wallet/transfer", methods=["POST"])
def transfer_wallet_funds_to_portfolio():
    """Move funds from the caller's isolated trading wallet into one of their portfolios."""
    uid = get_effective_user_id()
    payload = request.get_json(silent=True) or {}
    target_portfolio_id = payload.get("target_portfolio_id") or payload.get("portfolio_id")
    if not target_portfolio_id:
        return api_error(message="target_portfolio_id is required.", code="INVALID_INPUT", status_code=400)

    try:
        amount = _parse_finite_float(payload.get("amount"), field_name="Transfer amount", positive=True)
    except (TypeError, ValueError) as exc:
        return api_error(message=str(exc), code="INVALID_INPUT", status_code=400)

    workspace = get_or_create_user_workspace(uid)
    if float(workspace.wallet_balance) < amount:
        return api_error(
            message="Insufficient funds in trading wallet.",
            code="INSUFFICIENT_FUNDS",
            status_code=400,
        )

    service = TradingPipelineService()
    portfolio = service.get_portfolio(target_portfolio_id, user_id=uid)
    if not portfolio:
        return api_error(message=f"Portfolio '{target_portfolio_id}' not found.", code="NOT_FOUND", status_code=404)

    try:
        workspace.wallet_balance = round(float(workspace.wallet_balance) - amount, 2)
        portfolio = service.deposit_cash(target_portfolio_id, amount, user_id=uid)
    except ValueError as exc:
        db.session.rollback()
        return api_error(message=str(exc), code="NOT_FOUND", status_code=404)
    return api_response(
        data={
            "wallet_balance": workspace.wallet_balance,
            "portfolio": portfolio.to_dict(include_positions=True, include_bucket=True),
        },
        status_code=200,
    )
