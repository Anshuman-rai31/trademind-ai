/**
 * Unified API client.
 *
 * Components import from this module ONLY — never call fetch directly.
 * When VITE_USE_MOCK is true (default), all functions delegate to the mock
 * layer. When false, they call the real FastAPI backend via fetch.
 *
 * Both implementations share the same function signatures and return types
 * defined in types.ts, so switching from mock to real is a one-flag change.
 */

import type {
  Agent,
  AgentType,
  BacktestRequest,
  BacktestResult,
  EquityCurve,
  Metrics,
  PaperToggleRequest,
  PaperToggleResponse,
  Portfolio,
  Range,
  Regime,
  Risk,
  TrainRequest,
  TrainResponse,
  Trade,
} from "./types";

import * as mock from "./mock";

const USE_MOCK = import.meta.env.VITE_USE_MOCK !== "false";
const API_BASE = "/api";

// ── Real fetch helpers ────────────────────────────────────────────────────────
async function getJSON<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json() as Promise<T>;
}

async function postJSON<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json() as Promise<T>;
}

// ── Public API ────────────────────────────────────────────────────────────────

export async function getPortfolio(): Promise<Portfolio> {
  if (USE_MOCK) return mock.mockGetPortfolio();
  const raw = await getJSON<any>("/portfolio");
  // Adapt backend PortfolioOut → frontend Portfolio shape
  return {
    ...raw,
    value: raw.portfolio_value ?? raw.value ?? 0,
    change1d: raw.daily_pnl ?? raw.change1d ?? 0,
    cash: raw.cash ?? 0,
    positions: (raw.positions ?? []).map((p: any) => ({
      asset: p.symbol ?? p.asset ?? "",
      symbol: p.symbol ?? p.asset ?? "",
      shares: p.shares ?? 0,
      avgCost: p.avg_cost ?? p.avgCost ?? 0,
      marketValue: p.market_value ?? p.marketValue ?? 0,
      weight: p.weight ?? 0,
    })),
  };
}

export async function getEquityCurve(range: Range): Promise<EquityCurve> {
  if (USE_MOCK) return mock.mockGetEquityCurve(range);
  const raw = await getJSON<any>(`/equity-curve?range=${range}`);
  // Adapt backend EquityCurveOut → frontend EquityCurve shape
  const points = (raw.points ?? []).map((p: any) => ({
    t: p.timestamp ?? p.t ?? "",
    timestamp: p.timestamp ?? p.t ?? "",
    equity: p.value ?? p.equity ?? 0,
    value: p.value ?? p.equity ?? 0,
    buyHold: p.buyHold ?? 0,
    maCross: p.maCross ?? 0,
    drawdown: p.drawdown ?? 0,
  }));
  return { points, session_id: raw.session_id, range: raw.range ?? range };
}

export async function getMetrics(): Promise<Metrics> {
  if (USE_MOCK) return mock.mockGetMetrics();
  const raw = await getJSON<any>("/metrics");
  return {
    sharpe: raw.sharpe ?? 0,
    sortino: raw.sortino ?? 0,
    maxDrawdown: raw.max_drawdown ?? raw.maxDrawdown ?? 0,
    winRate: raw.win_rate ?? raw.winRate ?? 0,
    avgWin: raw.avg_win ?? raw.avgWin ?? 0,
    avgLoss: raw.avg_loss ?? raw.avgLoss ?? 0,
    turnover: raw.turnover ?? 0,
    // pass through all raw fields so tiles can access total_cost, n_trades etc.
    ...raw,
  };
}

export async function getRegime(): Promise<Regime> {
  if (USE_MOCK) return mock.mockGetRegime();
  const raw = await getJSON<any>("/regime?symbol=TCS.NS");
  // Backend returns a flat {symbol, label, trend, ...} — adapt to Regime shape
  const label = raw.label ?? raw.current ?? "unknown";
  return {
    current: label,
    label,
    timeline: raw.timeline ?? [],
    allocations: raw.allocations ?? [],
    symbol: raw.symbol,
    trend: raw.trend,
    confidence: raw.confidence,
    sma_200: raw.sma_200,
    realised_vol: raw.realised_vol,
  };
}

export async function getRisk(): Promise<Risk> {
  if (USE_MOCK) return mock.mockGetRisk();
  try {
    const raw = await getJSON<any>("/risk");
    return {
      maxPosition: raw.max_position ?? raw.maxPosition ?? 0.95,
      exposure: raw.exposure ?? 0.75,
      leverage: raw.leverage ?? 0,
      circuitBreaker: raw.circuit_breaker ?? raw.circuitBreaker ?? "OK",
    };
  } catch {
    // /api/risk not yet implemented — return safe defaults
    return { maxPosition: 0.95, exposure: 0.75, leverage: 0, circuitBreaker: "OK" };
  }
}

export async function getAgent(): Promise<Agent> {
  if (USE_MOCK) return mock.mockGetAgent();
  const raw = await getJSON<any>("/agent");
  return {
    type: (raw.agent_type?.toUpperCase() ?? raw.type ?? "PPO") as any,
    agent_type: raw.agent_type,
    status: raw.status ?? "idle",
    rewardCurve: raw.rewardCurve ?? raw.reward_curve ?? [],
    paperTrading: raw.paperTrading ?? raw.paper_trading ?? false,
    model_name: raw.model_name,
    symbol: raw.symbol,
    total_timesteps: raw.total_timesteps,
    best_mean_reward: raw.best_mean_reward,
  };
}

export async function getTrades(): Promise<{ trades: Trade[] }> {
  if (USE_MOCK) return mock.mockGetTrades();
  const raw = await getJSON<any>("/trades");
  const list = Array.isArray(raw) ? raw : raw.trades ?? raw;
  const trades = (Array.isArray(list) ? list : []).map((t: any, i: number) => ({
    id: t.id ?? i,
    t: t.t ?? t.timestamp ?? "",
    asset: t.asset ?? t.symbol ?? "",
    side: t.side ?? (t.direction > 0 ? "buy" : "sell"),
    qty: t.qty ?? t.quantity ?? Math.abs(t.shares_traded ?? 0),
    price: t.price ?? t.execution_price ?? 0,
    fee: t.fee ?? 0,
    slippage: t.slippage ?? 0,
    pnl: t.pnl ?? 0,
    simulated: t.simulated ?? true,
  }));
  return { trades };
}

export async function trainAgent(req: TrainRequest): Promise<TrainResponse> {
  if (USE_MOCK) return mock.mockTrainAgent(req);
  const raw = await postJSON<any>("/agent/train", {
    agent_type: req.agentType.toLowerCase(),
    symbol: req.symbol,
    total_timesteps: req.totalTimesteps,
    model_name: `${req.agentType.toLowerCase()}_model`,
    train_ratio: 0.6,
    validation_ratio: 0.2,
    test_ratio: 0.2,
  });
  return { jobId: raw.jobId ?? raw.job_id ?? raw.model_name ?? "job-1" };
}

export async function paperToggle(req: PaperToggleRequest): Promise<PaperToggleResponse> {
  if (USE_MOCK) return mock.mockPaperToggle();
  const raw = await postJSON<any>("/paper/toggle", req);
  return {
    paperTrading: raw.paperTrading ?? raw.paper_trading ?? false,
    simulated: raw.simulated ?? true,
    session_id: raw.session_id,
  };
}

export async function runBacktest(req: BacktestRequest): Promise<{ id: string }> {
  if (USE_MOCK) return mock.mockRunBacktest();
  const raw = await postJSON<any>("/backtest", {
    agent_type: req.agentType.toLowerCase(),
    symbol: req.symbol,
    total_timesteps: 50000,
    model_name: "backtest_model",
    fee_rate: req.feeRate,
    slippage_rate: req.slippageRate,
  });
  return { id: raw.id ?? raw.session_id ?? "bt-1" };
}

export async function getBacktest(id: string): Promise<BacktestResult> {
  if (USE_MOCK) return mock.mockGetBacktest(id);
  const raw = await getJSON<any>(`/backtest/${id}`);
  return {
    id: raw.id ?? raw.session_id ?? id,
    status: raw.status ?? "completed",
    progress: raw.progress ?? 100,
    metrics: {
      sharpe: raw.metrics?.sharpe ?? 0,
      sortino: raw.metrics?.sortino ?? 0,
      maxDrawdown: raw.metrics?.max_drawdown ?? 0,
      winRate: raw.metrics?.win_rate ?? 0,
      avgWin: raw.metrics?.avg_win ?? 0,
      avgLoss: raw.metrics?.avg_loss ?? 0,
      turnover: raw.metrics?.turnover ?? 0,
    },
    equity: (raw.equity_curve ?? raw.equity ?? []).map((v: any, i: number) =>
      typeof v === "number"
        ? { t: String(i), equity: v, value: v, buyHold: v, maCross: v, drawdown: 0 }
        : v
    ),
    trades: raw.trades ?? [],
    totalCosts: raw.metrics?.total_cost ?? 0,
  };
}

export const isMockMode = USE_MOCK;
