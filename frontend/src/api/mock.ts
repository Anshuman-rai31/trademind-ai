/**
 * Mock data layer — generates realistic data with simulated latency.
 *
 * Every function returns a Promise that resolves after 300–800ms.
 * When VITE_DEBUG_ERRORS=true, ~10% of calls reject.
 */

import type {
  Agent,
  AgentType,
  Allocation,
  BacktestResult,
  EquityCurve,
  EquityPoint,
  Metrics,
  Portfolio,
  Range,
  Regime,
  RegimeLabel,
  RegimeTimelinePoint,
  RewardPoint,
  Risk,
  Trade,
  TrainResponse,
  PaperToggleResponse,
} from "./types";

// ── Config ──────────────────────────────────────────────────────────────────────
const DEBUG_ERRORS = import.meta.env.VITE_DEBUG_ERRORS === "true";
const ASSETS = ["BTC-USD", "ETH-USD", "SOL-USD"];

function latency(): Promise<void> {
  const ms = 300 + Math.random() * 500;
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function maybeThrow(): void {
  if (DEBUG_ERRORS && Math.random() < 0.1) {
    throw new Error("Simulated network error (debug mode)");
  }
}

async function mockCall<T>(data: T): Promise<T> {
  await latency();
  maybeThrow();
  return data;
}

// ── Deterministic pseudo-random ─────────────────────────────────────────────────
function seededRandom(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1103515245 + 12345) & 0x7fffffff;
    return s / 0x7fffffff;
  };
}

// ── Equity curve generator ──────────────────────────────────────────────────────
function genEquityCurve(range: Range): EquityPoint[] {
  const n: Record<Range, number> = { "1d": 24, "1w": 7, "1m": 30, "all": 250 };
  const count = n[range];
  const rng = seededRandom(42);
  let equity = 100_000;
  let buyHold = 100_000;
  let maCross = 100_000;
  let peak = equity;
  const points: EquityPoint[] = [];

  const now = new Date();
  const stepMs: Record<Range, number> = {
    "1d": 3600_000, // hourly
    "1w": 86400_000, // daily
    "1m": 86400_000,
    "all": 86400_000,
  };
  const ms = stepMs[range];

  for (let i = 0; i < count; i++) {
    const t = new Date(now.getTime() - (count - 1 - i) * ms);
    const ret = (rng() - 0.48) * 0.012;
    const bhRet = (rng() - 0.49) * 0.008;
    const maRet = (rng() - 0.495) * 0.006;
    equity *= 1 + ret;
    buyHold *= 1 + bhRet;
    maCross *= 1 + maRet;
    peak = Math.max(peak, equity);
    const drawdown = (peak - equity) / peak;
    points.push({
      t: t.toISOString(),
      equity: Math.round(equity * 100) / 100,
      buyHold: Math.round(buyHold * 100) / 100,
      maCross: Math.round(maCross * 100) / 100,
      drawdown: Math.round(drawdown * 10000) / 10000,
    });
  }
  return points;
}

// ── Mock state (mutable) ─────────────────────────────────────────────────────────
let _paperTrading = false;
let _agentStatus: Agent["status"] = "idle";
let _rewardCurve: RewardPoint[] = [];
let _trainJobId: string | null = null;
let _backtestJobs: Map<string, BacktestResult> = new Map();

// ── Public mock functions ────────────────────────────────────────────────────────

export async function mockGetPortfolio(): Promise<Portfolio> {
  const rng = seededRandom(Date.now() % 1000);
  const positions = ASSETS.map((asset, i) => {
    const weight = [0.35, 0.25, 0.15][i];
    const price = 30000 - i * 5000 + rng() * 2000;
    const shares = (100_000 * weight) / price;
    return {
      asset,
      shares: Math.round(shares * 1000) / 1000,
      avgCost: Math.round(price * 0.95 * 100) / 100,
      marketValue: Math.round(shares * price * 100) / 100,
      weight,
    };
  });
  const invested = positions.reduce((s, p) => s + p.marketValue, 0);
  return mockCall({
    value: Math.round((invested + 25_000) * 100) / 100,
    change1d: Math.round((rng() - 0.4) * 400) / 100,
    cash: 25_000,
    positions,
  });
}

export async function mockGetEquityCurve(range: Range): Promise<EquityCurve> {
  return mockCall({ points: genEquityCurve(range) });
}

export async function mockGetMetrics(): Promise<Metrics> {
  const rng = seededRandom(99);
  return mockCall({
    sharpe: Math.round((1.2 + rng() * 0.8) * 100) / 100,
    sortino: Math.round((1.5 + rng() * 0.7) * 100) / 100,
    maxDrawdown: Math.round((0.08 + rng() * 0.07) * 10000) / 10000,
    winRate: Math.round((0.52 + rng() * 0.1) * 100) / 100,
    avgWin: Math.round((120 + rng() * 80) * 100) / 100,
    avgLoss: Math.round(-(60 + rng() * 40) * 100) / 100,
    turnover: Math.round((0.3 + rng() * 0.4) * 100) / 100,
  });
}

export async function mockGetRegime(): Promise<Regime> {
  const rng = seededRandom(77);
  const regimes: RegimeLabel[] = ["trending", "range_bound", "high_volatility"];
  const current = regimes[Math.floor(rng() * regimes.length)];
  const timeline: RegimeTimelinePoint[] = [];
  const now = new Date();
  for (let i = 0; i < 30; i++) {
    const t = new Date(now.getTime() - (29 - i) * 86400_000);
    timeline.push({
      t: t.toISOString(),
      regime: regimes[Math.floor(rng() * 3)],
    });
  }
  const allocations: Allocation[] = ASSETS.map((asset, i) => ({
    asset,
    weight: [0.35, 0.25, 0.15][i],
    action: ["buy", "hold", "hold"][i],
  }));
  return mockCall({ current, timeline, allocations });
}

export async function mockGetRisk(): Promise<Risk> {
  return mockCall({
    maxPosition: 0.95,
    exposure: 0.75,
    leverage: 0,
    circuitBreaker: "OK",
  });
}

export async function mockGetAgent(): Promise<Agent> {
  return mockCall({
    type: "PPO",
    status: _agentStatus,
    rewardCurve: [..._rewardCurve],
    paperTrading: _paperTrading,
  });
}

export async function mockGetTrades(): Promise<{ trades: Trade[] }> {
  const rng = seededRandom(55);
  const trades: Trade[] = [];
  const now = new Date();
  for (let i = 0; i < 40; i++) {
    const t = new Date(now.getTime() - i * 3600_000);
    const asset = ASSETS[Math.floor(rng() * 3)];
    const side = rng() > 0.5 ? "buy" : "sell";
    const qty = Math.round((0.1 + rng() * 0.9) * 1000) / 1000;
    const price = Math.round((30000 - ASSETS.indexOf(asset) * 5000 + rng() * 2000) * 100) / 100;
    const fee = Math.round(price * qty * 0.001 * 100) / 100;
    const slippage = Math.round(price * qty * 0.0005 * 100) / 100;
    const pnl = Math.round((rng() - 0.45) * 500 * 100) / 100;
    trades.push({
      id: i,
      t: t.toISOString(),
      asset,
      side: side as "buy" | "sell",
      qty,
      price,
      fee,
      slippage,
      pnl,
      simulated: true,
    });
  }
  return mockCall({ trades });
}

export async function mockTrainAgent(req: {
  agentType: AgentType;
  symbol: string;
  totalTimesteps: number;
}): Promise<TrainResponse> {
  const jobId = `job-${Date.now().toString(36)}`;
  _trainJobId = jobId;
  _agentStatus = "running";
  _rewardCurve = [];
  // Simulate progressive reward curve.
  const rng = seededRandom(123);
  const nPoints = 20;
  for (let i = 0; i < nPoints; i++) {
    setTimeout(() => {
      _rewardCurve.push({
        t: i * (req.totalTimesteps / nPoints),
        reward: -0.5 + (i / nPoints) * 1.5 + (rng() - 0.5) * 0.3,
      });
      if (i === nPoints - 1) {
        _agentStatus = "done";
        setTimeout(() => {
          _agentStatus = "idle";
        }, 3000);
      }
    }, i * 300);
  }
  return mockCall({ jobId });
}

export async function mockPaperToggle(): Promise<PaperToggleResponse> {
  _paperTrading = !_paperTrading;
  return mockCall({
    paperTrading: _paperTrading,
    simulated: true,
    session_id: _paperTrading ? `paper-${Date.now().toString(36)}` : undefined,
  });
}

export async function mockRunBacktest(): Promise<{ id: string }> {
  const id = `bt-${Date.now().toString(36)}`;
  const job: BacktestResult = {
    id,
    status: "running",
    progress: 0,
    metrics: { sharpe: 0, sortino: 0, maxDrawdown: 0, winRate: 0, avgWin: 0, avgLoss: 0, turnover: 0 },
    equity: [],
    trades: [],
    totalCosts: 0,
  };
  _backtestJobs.set(id, job);

  // Simulate progress over ~5 seconds.
  const rng = seededRandom(456);
  const totalSteps = 20;
  for (let i = 1; i <= totalSteps; i++) {
    setTimeout(() => {
      const j = _backtestJobs.get(id);
      if (!j) return;
      j.progress = (i / totalSteps) * 100;
      if (i === totalSteps) {
        j.status = "completed";
        j.metrics = {
          sharpe: 1.42,
          sortino: 1.78,
          maxDrawdown: 0.092,
          winRate: 0.56,
          avgWin: 145.3,
          avgLoss: -62.7,
          turnover: 0.38,
        };
        j.equity = genEquityCurve("all");
        j.totalCosts = 1283.45;
        j.trades = Array.from({ length: 15 }, (_, k) => ({
          id: k,
          t: new Date(Date.now() - k * 3600_000).toISOString(),
          asset: ASSETS[k % 3],
          side: (k % 2 === 0 ? "buy" : "sell") as "buy" | "sell",
          qty: Math.round((0.1 + rng() * 0.9) * 1000) / 1000,
          price: Math.round((30000 + rng() * 5000) * 100) / 100,
          fee: Math.round(rng() * 50 * 100) / 100,
          slippage: Math.round(rng() * 25 * 100) / 100,
          pnl: Math.round((rng() - 0.4) * 300 * 100) / 100,
          simulated: true,
        }));
      }
    }, i * 250);
  }
  return mockCall({ id });
}

export async function mockGetBacktest(id: string): Promise<BacktestResult> {
  await latency();
  maybeThrow();
  const job = _backtestJobs.get(id);
  if (!job) throw new Error(`Backtest ${id} not found`);
  return { ...job, equity: [...job.equity], trades: [...job.trades] };
}
