"""FastAPI application: assembles all routes and configures CORS."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from trademind.db.database import init_db
from trademind.utils.logging import get_logger

logger = get_logger(__name__)

app = FastAPI(
    title="TradeMind API",
    description="Autonomous quantitative trading platform using Deep RL (PPO, SAC). "
    "Research, backtesting, and paper-trading only — no live capital.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "trademind"}


# ---------------------------------------------------------------------------
# Register routers — each imported individually so one failure doesn't
# prevent the others from loading.
# ---------------------------------------------------------------------------

def _include(module_path: str, attr: str = "router") -> None:
    """Import a router module and register it, logging any failure."""
    try:
        import importlib
        mod = importlib.import_module(module_path)
        router = getattr(mod, attr)
        app.include_router(router)
        logger.info("Router registered: %s (prefix=%s)", module_path, getattr(router, "prefix", "/"))
    except Exception as exc:
        logger.error("Failed to register router %s: %s", module_path, exc, exc_info=True)


_include("trademind.api.routes.data")
_include("trademind.api.routes.agents")
_include("trademind.api.routes.backtest")
_include("trademind.api.routes.paper")
_include("trademind.api.routes.frontend")
_include("trademind.api.routes.training")
_include("trademind.api.routes.regime")
