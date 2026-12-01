// ==========================================
// 1. TYPE DEFINITIONS
// ==========================================

export type Exchange = 'NSE' | 'BSE' | 'GLOBAL';

export interface PriceCandle {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface Stock {
  symbol: string;
  name: string;
  exchange: Exchange;
  sector: string;
  price: number;
  change24h: number;
  changePercent: number;
  marketCap: string;
  peRatio: number;
  high52w: number;
  low52w: number;
  volume: string;
  description: string;
  sparkline: string;
  isUp: boolean;
  history: PriceCandle[];
  indicators: {
    rsi14: number;
    macd: number;
    signal: number;
    bollingerUpper: number;
    bollingerLower: number;
  };
}

export interface StockBucket {
  id: string;
  name: string;
  description: string;
  symbols: string[];
  createdAt: string;
  updatedAt: string;
  color?: string;
}

export interface PortfolioHolding {
  symbol: string;
  name: string;
  shares: number;
  averagePrice: number;
  currentPrice: number;
  investedValue: number;
  currentValue: number;
  unrealizedPnL: number;
  unrealizedPnLPercent: number;
  weightPercent: number;
}

export interface Portfolio {
  id: string;
  name: string;
  initialCapital: number;
  cash: number;
  totalValue: number;
  investedValue: number;
  totalPnL: number;
  totalPnLPercent: number;
  status: 'Active' | 'Paused';
  paperTradingActive: boolean;
  holdings: PortfolioHolding[];
  targetAllocations: Record<string, number>;
  createdAt: string;
  updatedAt: string;
}

export type SignalAction = 'BUY' | 'SELL' | 'HOLD';

export interface AISignal {
  id: string;
  symbol: string;
  name: string;
  action: SignalAction;
  effectiveAction: SignalAction;
  confidence: number;
  price: number;
  targetPrice: number;
  stopLoss: number;
  timeframe: string;
  timestamp: string;
  model: string;
  riskStatus: 'APPROVED' | 'CONVERTED' | 'REJECTED';
  riskReason: string;
  rationale: string;
}

export interface SignalAuditItem {
  id: string;
  signal_id: string;
  symbol: string;
  timeframe: string;
  proposed_action: string;
  effective_action: string;
  close_price: number;
  status: string;
  model_id: string;
  timestamp: string;
  rejection_reason?: string;
  confidence?: number;
}

export interface OrderTrade {
  id: string;
  portfolioId: string;
  timestamp: string;
  symbol: string;
  action: 'BUY' | 'SELL' | 'HOLD';
  quantity: number;
  price: number;
  slippage: number;
  slippageBps: number;
  fee: number;
  totalValue: number;
  netPnL: number;
  status: 'FILLED' | 'POLICY_HOLD' | 'REJECTED';
  rationale?: string;
}

export interface MarketRegime {
  current: {
    state: string;
    confidence: number;
    volatilityIndex: string;
    trendSlope: string;
    lastShift: string;
  };
  distribution: {
    trending: string;
    rangeBound: string;
    highVolatility: string;
  };
}

export interface RiskAlert {
  id: number;
  type: 'info' | 'warning' | 'success';
  time: string;
  msg: string;
  code: string;
}

export interface RiskStatus {
  maxPositionUsage: { current: number; limit: number };
  grossLeverage: { current: number; limit: number };
  currentDrawdown: string;
  drawdownLimit: string;
  valueAtRisk95: string;
  alerts: RiskAlert[];
}

export interface BacktestConfig {
  assets: string;
  startDate: string;
  endDate: string;
  capital: number;
  feeRate: number;
  slippage: number;
  benchmark: string;
  strategyType?: 'buy_and_hold' | 'ma_crossover' | 'ppo' | string;
}

export interface BacktestResult {
  totalReturn: string;
  annReturn: string;
  sharpe: number;
  sortino: number;
  maxDd: string;
  winRate: string;
  turnover: string;
  tradesCount: number;
  totalFees: string;
  equityCurve: {
    period: string;
    agentEquity: number;
    benchmarkEquity: number;
    dualMaEquity: number;
  }[];
}

export interface OrderExecutionParams {
  symbol: string;
  action: 'BUY' | 'SELL';
  quantity: number;
  price: number;
  slippageBps?: number;
  feeRatePercent?: number;
}

export interface OrderExecutionResult {
  success: boolean;
  error?: string;
  updatedPortfolio?: Portfolio;
  executedPrice: number;
  slippageCost: number;
  feeCost: number;
  totalCost: number;
  realizedPnL: number;
}

export interface HorizonPrediction {
  label: string;
  price: number;
  value: number;
  change_pct: number;
  projected_pnl: number;
  gain_vs_current: number;
}

export interface StockForecast {
  symbol: string;
  full_symbol: string;
  shares: number;
  current_price: number;
  current_value: number;
  cost_basis: number;
  current_pnl: number;
  action: 'HOLD' | 'HOLD & ACCUMULATE' | 'SELL';
  rl_action: string;
  action_color: 'emerald' | 'rose' | 'slate';
  confidence: number;
  rationale: string;
  horizons: {
    '1_day': HorizonPrediction;
    '2_day': HorizonPrediction;
    '1_month': HorizonPrediction;
  };
}

export interface PortfolioForecastData {
  portfolio_id: string;
  portfolio_name: string;
  is_hypothetical?: boolean;
  cash_balance: number;
  current_valuation: number;
  summary_horizons: {
    current: { label: string; value: number; holdings_val: number };
    '1_day': { label: string; value: number; change_amount: number; change_pct: number };
    '2_day': { label: string; value: number; change_amount: number; change_pct: number };
    '1_month': { label: string; value: number; change_amount: number; change_pct: number };
  };
  stock_forecasts: StockForecast[];
  generated_at: string;
}

export interface SectorAllocation {
  sector: string;
  value: number;
  weight_pct: number;
}

export interface PortfolioRiskMetrics {
  portfolio_beta: number;
  annualized_volatility_pct: number;
  sharpe_ratio: number;
  max_drawdown_pct: number;
  var_95_daily_pct: number;
  var_95_daily_amount: number;
}

export interface PortfolioAnalyticsData {
  portfolio: string;
  total_value: number;
  cash: number;
  holdings_value: number;
  metrics: PortfolioRiskMetrics;
  sectors: SectorAllocation[];
}

export interface RiskProtectionResult {
  success: boolean;
  portfolio: string;
  stop_loss_pct: number;
  take_profit_pct: number;
  triggered_count: number;
  triggered_actions: Array<{
    symbol: string;
    action: string;
    reason: string;
    pnl_pct: number;
    quantity: number;
    price: number;
    realized_pnl: number;
  }>;
  current_portfolio_value: number;
  current_cash: number;
  holdings_count: number;
}

export interface WalletTransaction {
  id: string;
  amount: number;
  type: 'DEPOSIT' | 'ALLOCATE_PORTFOLIO';
  method: string;
  timestamp: string;
  portfolioName?: string;
}
