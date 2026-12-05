# Avarice — Equity Portfolio, Market Analytics & Paper Trading Platform

**Avarice** is a full-stack National Stock Exchange (NSE) equity research, custom basket, portfolio rebalancing, and risk-free paper-trading simulation platform. It pairs a **React + TypeScript + Vite** frontend with a **Flask + SQLAlchemy** REST API backend, live market quotes via Yahoo Finance, and isolated multi-user authentication powered by Firebase.

> **Simulation Boundary:** Avarice runs strictly in research and paper-trading simulation mode with virtual INR (`₹`) capital. It does **not** connect to live brokerage order routing or execute real-money trades.

---

## Core Features & User Workflow

1. **Landing Page & Interactive Planner (`LandingPage.tsx`)**
   - Floating glass pill navbar, expandable live 4-stock NSE stack (`RELIANCE`, `TCS`, `INFY`, `ICICIBANK`), interactive portfolio vs. NIFTY 50 spline showcase, searchable NSE watchlist (`All` / `Gainers` / `Losers`), and an interactive monthly SIP compounding calculator.
2. **Authentication & Multi-User Isolation (`AuthPage.tsx`, `AuthContext.tsx`, `routes/api/auth.py`)**
   - Supports Email/Password signup & login, Password Reset, and Google Sign-In via Firebase Web SDK.
   - Every authenticated request carries a verified Firebase Bearer ID token (`POST /api/v1/auth/sync`), provisioning a private `UserWorkspace` with **₹1,00,000** virtual wallet capital and zero forced starter buckets or portfolios.
   - Portfolios, buckets, trades, wallet balances, backtests, and portfolio-linked signals are strictly scoped per user UID.
3. **Dashboard Overview & Live NSE Charts (`OverviewView.tsx`, `LiveStockChartDashboard.tsx`, `AnalystPredictionCard.tsx`)**
   - Real-time mark-to-market **Portfolio Valuation (NAV)**, unrealized/realized P&L vs. seed capital, and **Capital Deployment** breakdown.
   - Live NSE ticker bar (`Header.tsx`) with portfolio selector and standalone **Trading Wallet** popover.
   - Interactive **Candles / Area** OHLCV charts (`1M`, `5M`, `15M`, `1H`, `1D`, `1W`) with RSI(14), MACD, SMA, EMA, and 12-month Analyst Outlook gauge.
4. **Explore Securities & Stock Inspector (`ExploreStocksView.tsx`, `StockDetailsModal.tsx`)**
   - Filterable NSE table with live prices, 24h returns, market cap, P/E ratio, and RSI(14) indicators.
   - Inspect any symbol for 30-day history, technicals, strategy signals, bucket assignment, or instant simulated BUY/SELL tickets.
5. **Custom Stock Buckets (`StockBucketsView.tsx`, `CreateBucketModal.tsx`)**
   - Create custom thematic stock baskets, evaluate batch `BUY` / `HOLD` / `SELL` market signals, and launch any bucket directly into a virtual trading portfolio.
6. **Portfolios, Multi-Horizon Outlook & Two-Pass Rebalancing (`PortfoliosView.tsx`, `PortfolioForecastSection.tsx`)**
   - Manage multiple portfolios, inspect **1-Day / 2-Day / 1-Month** valuation projections, scrub the **Strategy Validation Curve** (`RLTrainingCurveCard.tsx`), and review Sharpe, Beta vs. Nifty 50, VaR, and sector allocations.
   - Rebalance automatically in **Target Bucket**, **Momentum Conviction**, or **Risk-Parity** modes (selling overweight positions first, then buying underweight targets with **3 bps slippage** and **0.05% brokerage fee** modeling).
   - Automated **Risk Guard** checks against stop-loss and take-profit limits.
7. **Paper Trading & Order Execution Audit Trail (`PaperTradingView.tsx`, `WalletModal.tsx`)**
   - Deposit virtual funds into your Trading Wallet and transfer capital into individual portfolios.
   - Execute manual `BUY` / `SELL` / `HOLD` orders and inspect or export the full order ledger (`ALL` / `BUY` / `SELL` / `HOLD`, CSV download).
8. **Market Signals & Historical Backtesting (`SignalsView.tsx`, `BacktestView.tsx`)**
   - Run on-demand symbol/timeframe signal evaluations, execute approved signals in one click, and run historical strategy backtests (`Buy & Hold`, `Dual MA Crossover`, `Avarice Quantitative Policy`).

---

## Repository Structure

```text
trademind-ai/
├── frontend/                       # React 18 + TypeScript + Vite + Tailwind CSS SPA
│   ├── src/
│   │   ├── api/client.ts           # Authenticated fetch wrapper + VITE_API_BASE_URL resolver
│   │   ├── contexts/AuthContext.tsx# Firebase session state & /api/v1/auth/sync
│   │   ├── components/             # LandingPage, AuthPage, Overview, Buckets, Portfolios, PaperTrading, Signals
│   │   ├── TradingContext.tsx      # User-scoped market, wallet, bucket, portfolio & order state
│   │   └── firebase.ts             # Firebase Web SDK initialization
│   ├── vite.config.ts              # Outputs to dist/ on Vercel or ../static/dist locally
│   └── vercel.json                 # Vercel config when Root Directory = frontend
├── backend/
│   └── app/
│       ├── __init__.py             # Flask factory (CORS, ProxyFix, security headers, error handlers)
│       ├── config.py               # Development, Testing, Production configs (SQLite / PostgreSQL)
│       ├── db.py                   # SQLAlchemy setup, SQLite pragmas & safe migrations
│       ├── auth/                   # Firebase Admin SDK + Google RS256 ID token verification
│       ├── models/                 # SQLAlchemy models (UserWorkspace, PaperPortfolio, PaperTrade, etc.)
│       ├── routes/                 # Main SPA routes, /health, and /api/v1/* endpoints
│       ├── services/               # YahooFinanceService, TradingPipelineService, PaperTradingService, RiskService
│       ├── signals/                # Real-time signal evaluation & portfolio-scoped history service
│       ├── simulation/             # Backtesting & portfolio simulation engine
│       ├── rl/                     # Gymnasium trading environment & PPO evaluation pipeline
│       ├── regime/                 # Market-regime detection engine
│       └── risk/                   # Pre-trade risk gateway rules
├── config/market_data_nse.json     # Central NSE symbol & pipeline config
├── scripts/backup_restore.py       # SQLite & artifact backup/restore utility
├── tests/                          # Pytest backend & security test suites
├── app.py / run.py                 # Local development Flask launcher
├── wsgi.py                         # Production WSGI entrypoint for Gunicorn / Waitress
├── render.yaml                     # Render backend Blueprint configuration
├── vercel.json                     # Root Vercel SPA configuration
├── Dockerfile & Procfile           # Container / PaaS production deployment manifests
├── .env.example                    # Backend environment variable template
└── frontend/.env.example           # Frontend environment variable template
```

---

## Local Development Setup

### 1. Backend (Flask API)
```powershell
cd d:\tradeMindAi\trademind-ai
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with your SECRET_KEY and Firebase project settings
.\.venv\Scripts\python.exe run.py
```
The Flask API runs on `http://127.0.0.1:5000` (health probe: `http://127.0.0.1:5000/health`).

### 2. Frontend (React + Vite)
```powershell
cd d:\tradeMindAi\trademind-ai\frontend
npm install
Copy-Item .env.example .env
# Paste your Firebase Web SDK keys into frontend/.env (leave VITE_API_BASE_URL empty for local Vite proxy)
npm run dev
```
The Vite dev server runs on `http://localhost:5173` and proxies `/api/*` requests to `http://127.0.0.1:5000`.

---

## Production Deployment (Render Backend + Vercel Frontend)

1. **Backend on Render ([render.yaml](file:///d:/tradeMindAi/trademind-ai/render.yaml), [wsgi.py](file:///d:/tradeMindAi/trademind-ai/wsgi.py))**
   - Provision a **PostgreSQL** database on Render and attach its **Internal Database URL** as `DATABASE_URL`.
   - Deploy a Python Web Service from this repository:
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
     - **Health Check Path:** `/health`
   - Configure env vars: `FLASK_ENV=production`, `PYTHON_VERSION=3.11.9`, `SECRET_KEY`, `DATABASE_URL`, `FIREBASE_PROJECT_ID`, `FIREBASE_CREDENTIALS_JSON`, `FIREBASE_CHECK_REVOKED=true`, `API_AUTH_REQUIRED=true`, and `CORS_ORIGINS=https://<your-vercel-domain>`.

2. **Frontend on Vercel ([frontend/vercel.json](file:///d:/tradeMindAi/trademind-ai/frontend/vercel.json))**
   - Import the repository on Vercel with **Root Directory** set to `frontend`.
   - Configure **Config** (non-Secret) environment variables from `frontend/.env.example`, setting `VITE_API_BASE_URL` to your Render backend URL (no trailing slash).
   - Deploy, then add your live Vercel domain to **Firebase Console → Authentication → Settings → Authorized domains** and to Render's `CORS_ORIGINS`.

---

## Testing & Verification

### Backend Tests (`pytest`)
```powershell
cd d:\tradeMindAi\trademind-ai
.\.venv\Scripts\python.exe -m pytest -q
```

### Frontend Type Check & Production Build
```powershell
cd d:\tradeMindAi\trademind-ai\frontend
npx tsc --noEmit
npm run build
```

---

## Security & Data Notes
- **Authentication:** Protected `/api/v1/*` routes verify Firebase Bearer ID tokens and enforce strict per-UID database ownership across portfolios, buckets, wallets, trades, backtests, and portfolio-linked signals.
- **Validation & Headers:** Monetary/order inputs validate finiteness (`NaN`/`Infinity`/bounds rejection), asset endpoints enforce canonical path containment, and responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Strict-Transport-Security` (HTTPS), and `Cache-Control: no-store` on `/api/*`.
- **Market Feed:** Live stock quotes and historical charts use Yahoo Finance (`yfinance`) for research and paper simulation only.
