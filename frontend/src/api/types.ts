/**
 * TypeScript types matching the FastAPI backend responses exactly.
 */

// ── Portfolio ──────────────────────────────────────────────────────────────
export interface Position {
  symbol: string;
  shares: number;
  avgCost: number;
  marketValue: number;
  weight: number;
  unrealised_pnl?: number;
}

export interface Portfolio {
  // Backend fields (PortfolioOut schema)
  session_id?: string;
  status?: string;
  initial_capital?: number;
  portfolio_value?: number;   // backend name
  cash: number;
  total_return?: number;
  daily_pnl?: number;
  positions: Position[];
  // Derived helpers used by the UI
  value: number;              // = portfolio_value
  change1d: number;           // = daily_pnl * 100 (%)
}

// ── Equity Curve ────────────────────────────────────────────────────────────
export type Range = "1d" | "1w" | "1m" | "all";

export interface EquityPoint {
  // Backend returns {timestamp, value} or {t, equity, buyHold, maCross, drawdown}
  t?: string;
  timestamp?: string;
  equity?: number;
  value?: number;
  buyHold?: number;
  maCross?: number;
  drawdown?: number;
}

export interface EquityCurve {
  points?: EquityPoint[];
  session_id?: string;
  range?: string;
}

// ── Metrics ──────────────────────────────────────────────────────────────────
export interface Metrics {
  sharpe: number;
  sortino: number;
  maxDrawdown: number;
  winRate: number;
  avgWin: number;
  avgLoss: number;
  turnover: number;
  // Extra fields the backend may include
  session_id?: string;
  total_return?: number;
  annual_return?: number;
  volatility?: number;
  calmar?: number;
  n_trades?: number;
  total_fees?: number;
  total_slippage?: number;
  win_rate?: number;
  profit_factor?: number;
  max_drawdown?: number;
  avg_win?: number;
  avg_loss?: number;
}

// ── Regime ───────────────────────────────────────────────────────────────────
export type RegimeLabel = "trending" | "range_bound" | "high_volatility" | "unknown"
  | "bull_low_vol" | "bull_high_vol" | "bear_low_vol" | "bear_high_vol";

export interface RegimeTimelinePoint {
  t: string;
  regime: RegimeLabel;
}

export interface Allocation {
  asset: string;
  weight: number;
  action: string;
}

export interface Regime {
  current: RegimeLabel;
  timeline: RegimeTimelinePoint[];
  allocations: Allocation[];
  // Backend may return flat fields
  symbol?: string;
  label?: string;
  trend?: string;
  confidence?: number;
  sma_200?: number;
  realised_vol?: number;
}

// ── Risk ──────────────────────────────────────────────────────────────────────
export interface Risk {
  maxPosition: number;
  exposure: number;
  leverage: number;
  circuitBreaker: "OK" | "TRIGGERED";
}

// ── Agent ────────────────────────────────────────────────────────────────────
export type AgentType = "PPO" | "SAC" | "ppo" | "sac";
export type AgentStatus = "idle" | "running" | "done" | "error";

export interface RewardPoint {
  t: number;
  reward: number;
}

export interface Agent {
  type?: AgentType;
  agent_type?: string;
  status: AgentStatus;
  rewardCurve?: RewardPoint[];
  paperTrading?: boolean;
  // Backend fields
  model_name?: string;
  symbol?: string;
  total_timesteps?: number;
  best_mean_reward?: number;
}

// ── Trades ──────────────────────────────────────────────────────────────────────
export interface Trade {
  id: number;
  t: string;
  asset: string;
  side: "buy" | "sell";
  qty: number;
  price: number;
  fee: number;
  slippage: number;
  pnl: number;
  simulated: boolean;
}

export interface TradesResponse {
  trades: Trade[];
}

// ── Backtest ────────────────────────────────────────────────────────────────────
export interface BacktestRequest {
  agentType: AgentType;
  symbol: string;
  startDate: string;
  endDate: string;
  feeRate: number;
  slippageRate: number;
}

export interface BacktestResult {
  id: string;
  status: "pending" | "running" | "completed" | "failed";
  progress: number;
  metrics: Metrics;
  equity: EquityPoint[];
  trades: Trade[];
  totalCosts: number;
}

// ── Train ────────────────────────────────────────────────────────────────────────
export interface TrainRequest {
  agentType: AgentType;
  symbol: string;
  totalTimesteps: number;
}

export interface TrainResponse {
  jobId: string;
}

// ── Paper Toggle ────────────────────────────────────────────────────────────────
export interface PaperToggleRequest {
  model_name: string;
  symbol: string;
}

export interface PaperToggleResponse {
  paperTrading: boolean;
  simulated: boolean;
  session_id?: string;
}
