# TradeMind

Autonomous quantitative trading platform using Deep Reinforcement Learning (PPO, SAC).

## Scope

Research, backtesting, and paper-trading only. **No live capital is deployed.**

## Stack

- Python 3.11
- FastAPI (REST + WebSocket API)
- Gymnasium (trading environments)
- Stable-Baselines3 (PPO, SAC agents)
- PyTorch (neural network backend)
- scikit-learn (preprocessing, utilities)
- pandas / numpy (data manipulation)
- SQLite (persistence via SQLAlchemy)

## Rules

- No look-ahead leakage — indicators and splits use only past data.
- Chronological splits only — train/validation/test by date, never shuffled.
- All results are net of fees and slippage.
- Fully typed — strict type hints across every module.
- Unit tests for every module.

## Project Structure

```
backend/
  trademind/
    config.py          # Typed configuration (pydantic-settings)
    data/              # Ingestion, storage, features, splitting
    env/               # Gymnasium trading environment
    agents/            # PPO & SAC training pipelines
    backtest/          # Backtesting engine & metrics
    paper/             # Paper-trading engine
    api/               # FastAPI application & routes
    db/                # SQLite schema & connection
    utils/             # Logging, seeding, helpers
  tests/               # Unit tests for every module
frontend/              # React + TypeScript dashboard (mock data)
```

## Setup

```bash
cd backend
pip install -e ".[dev]"
pytest
uvicorn trademind.api.main:app --reload
```
