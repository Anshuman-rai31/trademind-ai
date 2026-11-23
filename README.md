# TradeMind

Autonomous Deep-RL quantitative trading platform. PPO/SAC agents, multi-asset portfolio, research / backtesting / paper-trading only — **no live capital**.

## Quick Start

### Option 1: Docker Compose (backend + frontend)

```bash
docker-compose up --build
```

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API docs: http://localhost:8000/docs

Docker mode runs the frontend against the **real** FastAPI backend (`VITE_USE_MOCK=false`).

### Option 2: Frontend only with mock data

```bash
cd frontend
cp .env.example .env      # VITE_USE_MOCK=true by default
npm install
npm run dev
```

The frontend runs standalone with built-in mock data — no backend required.

### Option 3: Backend only

```bash
cd backend
pip install -e ".[dev]"
uvicorn trademind.api.main:app --reload
```

## Mock vs Real Mode

The frontend has a single-flag toggle between mock and real API data:

| Flag | Value | Behaviour |
|------|-------|-----------|
| `VITE_USE_MOCK` | `true` (default) | All API calls return built-in mock data with 300–800ms simulated latency |
| `VITE_USE_MOCK` | `false` | All API calls proxy to the FastAPI backend at `VITE_API_URL` |

Set this in `frontend/.env`:

```bash
VITE_USE_MOCK=false
VITE_API_URL=http://localhost:8000
```

When `VITE_USE_MOCK=false`, Vite proxies all `/api/*` requests to the backend.

## Architecture

```
TradeMind/
├── backend/              # FastAPI + Python 3.11
│   ├── trademind/
│   │   ├── data/         # Data ingestion, features, Parquet cache, validator
│   │   ├── env/          # Gymnasium trading envs (single + multi-asset)
│   │   ├── agents/       # PPO/SAC trainer, walk-forward, baselines
│   │   ├── backtest/     # Replay engine, metrics, reports
│   │   ├── paper/        # Paper-trading loop, simulated broker
│   │   ├── risk/         # Risk overlay (position limits, drawdown breaker)
│   │   ├── regimes/      # K-Means + Gaussian HMM regime detection
│   │   └── api/          # FastAPI routes + Pydantic schemas
│   └── tests/            # Pytest unit tests for every module
├── frontend/             # React + TypeScript + Vite
│   ├── src/
│   │   ├── api/          # client.ts (unified), types.ts, mock.ts
│   │   ├── components/   # Landing, dashboard, backtest components
│   │   ├── hooks/        # useApiData, usePolling
│   │   └── pages/        # Landing, Dashboard, Backtest
│   └── docker-compose.yml
└── docker-compose.yml    # Full-stack orchestration
```

## Key Design Decisions

- **No look-ahead leakage**: all indicators use backward-only rolling windows; splits are chronological.
- **All results net of fees and slippage**: every backtest, paper trade, and metric includes transaction costs.
- **Risk layer separate from policy**: the `RiskOverlay` sits between the agent's action and execution, enforcing position limits and drawdown circuit-breakers.
- **Every paper-trade record marked `simulated`**: no UI anywhere implies live trading.

## Stack

- **Backend**: Python 3.11, FastAPI, Gymnasium, Stable-Baselines3, PyTorch, scikit-learn, pandas, SQLite
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, three.js, Recharts
