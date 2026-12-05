import React, { createContext, useContext, useState, useEffect, useMemo, useCallback, useRef } from 'react';
import { apiFetch } from './api/client';
import {
  Stock,
  StockBucket,
  Portfolio,
  PortfolioHolding,
  AISignal,
  OrderTrade,
  MarketRegime,
  RiskStatus,
  BacktestConfig,
  BacktestResult,
  OrderExecutionParams,
  SignalAuditItem,
  PortfolioForecastData,
  PortfolioAnalyticsData,
  RiskProtectionResult,
  WalletTransaction,
} from './types';
import {
  INITIAL_STOCKS,
  INITIAL_REGIME,
  INITIAL_RISK,
} from './seedData';
import {
  evaluateRiskGateway,
  executeSimulatedTrade,
} from './financeLogic';

interface TradingContextType {
  stocks: Stock[];
  buckets: StockBucket[];
  portfolios: Portfolio[];
  activePortfolio: Portfolio | null;
  activePortfolioId: string;
  signals: AISignal[];
  signalHistory: SignalAuditItem[];
  trades: OrderTrade[];
  marketRegime: MarketRegime;
  riskStatus: RiskStatus;
  activeTab: string;
  tradingMode: 'paper' | 'backtest';
  pageMode: 'landing' | 'app';
  selectedStock: Stock | null;
  searchQuery: string;
  backendConnected: boolean;
  feedConnected: boolean;
  setSearchQuery: (q: string) => void;
  setActiveTab: (tab: string) => void;
  setTradingMode: (mode: 'paper' | 'backtest') => void;
  setPageMode: (mode: 'landing' | 'app') => void;
  setSelectedStock: (stock: Stock | null) => void;
  setActivePortfolioId: (id: string) => void;
  createBucket: (name: string, description: string, symbols: string[], color?: string) => void;
  deleteBucket: (id: string) => void;
  addStockToBucket: (bucketId: string, symbol: string) => void;
  removeStockFromBucket: (bucketId: string, symbol: string) => void;
  createPortfolio: (name: string, capital: number, allocations: Record<string, number>) => Promise<{ success: boolean; message: string }>;
  deletePortfolio: (portfolioIdOrName: string) => Promise<{ success: boolean; message: string }>;
  createPortfolioFromBucket: (bucketId: string, portfolioName: string, initialCash?: number) => Promise<{ success: boolean; message: string }>;
  updateAllocations: (portfolioId: string, allocations: Record<string, number>) => Promise<void>;
  updatePortfolioBucketBackend: (portfolioIdOrName: string, allocations: Record<string, number>) => Promise<{ success: boolean; message: string }>;
  togglePaperTrading: (portfolioId: string) => Promise<void>;
  executeSignalTrade: (signalId: string) => Promise<{ success: boolean; message: string }>;
  executeCustomTrade: (params: OrderExecutionParams) => Promise<{ success: boolean; message: string }>;
  executePolicyRebalance: (targetPortfolioIdOrName?: string, mode?: 'TARGET' | 'RISK_PARITY' | 'AI_CONVICTION') => Promise<{ success: boolean; message: string; mode?: string }>;
  executeRiskProtectionCheck: (portfolioIdOrName: string, stopLossPct?: number, takeProfitPct?: number) => Promise<{ success: boolean; message: string; data?: RiskProtectionResult }>;
  getPortfolioAnalytics: (portfolioIdOrName: string) => Promise<{ success: boolean; data?: PortfolioAnalyticsData; message?: string }>;
  runBacktest: (config: BacktestConfig) => Promise<BacktestResult>;
  evaluateSignalBackend: (symbol: string, interval?: string) => Promise<{ success: boolean; message: string; action?: 'BUY' | 'SELL' | 'HOLD'; price?: number }>;
  predictBucketSignals: (symbols: string[]) => Promise<Record<string, { action: 'BUY' | 'SELL' | 'HOLD'; confidence: number; price: number; rationale: string }>>;
  getPortfolioForecast: (portfolioIdOrName: string, forceRefresh?: boolean) => Promise<{ success: boolean; data?: PortfolioForecastData; message?: string }>;
  toggleFeedConnect: () => Promise<void>;
  refreshBackendData: () => Promise<void>;
  walletBalance: number;
  depositFunds: (amount: number, method: string, targetPortfolioId?: string) => Promise<{ success: boolean; message: string }>;
  transferWalletToPortfolio: (amount: number, targetPortfolioId: string) => Promise<{ success: boolean; message: string }>;
}

const TradingContext = createContext<TradingContextType | undefined>(undefined);

const createFreshDefaultPortfolio = (): Portfolio => {
  const nowIso = new Date().toISOString();
  return {
    id: 'default',
    name: 'default',
    initialCapital: 100000,
    cash: 100000,
    totalValue: 100000,
    investedValue: 0,
    totalPnL: 0,
    totalPnLPercent: 0,
    status: 'Active',
    paperTradingActive: true,
    holdings: [],
    targetAllocations: {},
    createdAt: nowIso,
    updatedAt: nowIso,
  };
};

export const TradingProvider: React.FC<{ children: React.ReactNode; userUid?: string }> = ({
  children,
  userUid = 'guest',
}) => {
  const storageKeys = useMemo(
    () => ({
      buckets: `trademind_${userUid}_buckets`,
      portfolios: `trademind_${userUid}_portfolios`,
      activePortfolioId: `trademind_${userUid}_active_portfolio_id`,
      trades: `trademind_${userUid}_trades`,
      walletBalance: `trademind_${userUid}_wallet_balance`,
    }),
    [userUid]
  );

  const [stocks, setStocks] = useState<Stock[]>(() => {
    const cached = localStorage.getItem('trademind_stocks');
    return cached ? JSON.parse(cached) : INITIAL_STOCKS;
  });

  const [buckets, setBuckets] = useState<StockBucket[]>(() => {
    const cached = localStorage.getItem(storageKeys.buckets);
    return cached ? JSON.parse(cached) : [];
  });

  const [portfolios, setPortfolios] = useState<Portfolio[]>(() => {
    const cached = localStorage.getItem(storageKeys.portfolios);
    return cached ? JSON.parse(cached) : [];
  });

  const [activePortfolioId, setActivePortfolioId] = useState<string>(() => {
    return localStorage.getItem(storageKeys.activePortfolioId) || '';
  });

  const [signals, setSignals] = useState<AISignal[]>(() => {
    const cached = localStorage.getItem('trademind_signals');
    return cached ? JSON.parse(cached) : [];
  });

  const universeLoadedRef = useRef<number>(0);

  const [signalHistory, setSignalHistory] = useState<SignalAuditItem[]>([]);

  const [trades, setTrades] = useState<OrderTrade[]>(() => {
    const cached = localStorage.getItem(storageKeys.trades);
    return cached ? JSON.parse(cached) : [];
  });

  const [marketRegime, setMarketRegime] = useState<MarketRegime>(INITIAL_REGIME);
  const [riskStatus, setRiskStatus] = useState<RiskStatus>(INITIAL_RISK);
  const [backendConnected, setBackendConnected] = useState<boolean>(false);
  const [feedConnected, setFeedConnected] = useState<boolean>(false);
  const autoConnectedFeedRef = useRef<boolean>(false);

  const [activeTab, setActiveTab] = useState<string>('overview');
  const [tradingMode, setTradingMode] = useState<'paper' | 'backtest'>('paper');
  const [pageMode, setPageMode] = useState<'landing' | 'app'>('app');
  const [selectedStock, setSelectedStock] = useState<Stock | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [walletBalance, setWalletBalance] = useState<number>(() => {
    const cached = localStorage.getItem(storageKeys.walletBalance);
    return cached ? parseFloat(cached) : 100000;
  });
  const forecastCacheRef = useRef<Record<string, { data: PortfolioForecastData; timestamp: number }>>({});

  useEffect(() => {
    localStorage.setItem(storageKeys.walletBalance, walletBalance.toString());
  }, [storageKeys.walletBalance, walletBalance]);

  useEffect(() => {
    localStorage.setItem(storageKeys.buckets, JSON.stringify(buckets));
  }, [storageKeys.buckets, buckets]);

  useEffect(() => {
    localStorage.setItem(storageKeys.portfolios, JSON.stringify(portfolios));
  }, [storageKeys.portfolios, portfolios]);

  useEffect(() => {
    localStorage.setItem(storageKeys.activePortfolioId, activePortfolioId);
  }, [storageKeys.activePortfolioId, activePortfolioId]);

  useEffect(() => {
    localStorage.setItem(storageKeys.trades, JSON.stringify(trades));
  }, [storageKeys.trades, trades]);

  const persistWorkspaceBuckets = useCallback((nextBuckets: StockBucket[]) => {
    apiFetch('/api/v1/trading/workspace', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ buckets: nextBuckets }),
    }).catch(() => {
      // Scoped localStorage remains updated offline
    });
  }, []);

  // =========================================================================
  // BACKEND API INTEGRATIONS (Synchronizes with Flask /api/v1 endpoints)
  // =========================================================================
  const syncWithBackend = useCallback(async () => {
    try {
      // 1. Probe Health Endpoint
      const healthRes = await apiFetch('/api/health');
      if (healthRes.ok) {
        setBackendConnected(true);
      }

      // 2. Fetch Assets Universe from /api/v1/assets
      const assetsRes = await apiFetch('/api/v1/assets');
      if (assetsRes.ok) {
        const assetsPayload = await assetsRes.json();
        const assetList = assetsPayload?.data?.assets || (Array.isArray(assetsPayload?.data) ? assetsPayload.data : []);
        if (Array.isArray(assetList) && assetList.length > 0) {
          setStocks((prev) => {
            const updated = [...prev];
            assetList.forEach((backendAsset: any) => {
              const cleanSym = (backendAsset.symbol || '').replace('.NS', '');
              const existingIdx = updated.findIndex((s) => s.symbol === cleanSym || s.symbol === backendAsset.symbol);
              if (existingIdx >= 0) {
                updated[existingIdx] = {
                  ...updated[existingIdx],
                  name: backendAsset.name || updated[existingIdx].name,
                  sector: backendAsset.sector || updated[existingIdx].sector,
                };
              }
            });
            return updated;
          });
        }
      }

      // 3. Fetch Live Quotes for all tracked stocks from /api/v1/realtime/live-quotes
      let quotesObj: any = null;
      try {
        const liveRes = await apiFetch(
          '/api/v1/realtime/live-quotes?symbols=RELIANCE.NS,TCS.NS,INFY.NS,ICICIBANK.NS,SBIN.NS,HDFCBANK.NS,TATAMOTORS.NS,BHARTIARTL.NS,ITC.NS,SUNPHARMA.NS,LT.NS'
        );
        if (liveRes.ok) {
          const livePayload = await liveRes.json();
          quotesObj = livePayload?.data?.quotes;
        }
      } catch (e) {
        // Fallback to internal quote cache
      }

      if (!quotesObj) {
        const quotesRes = await apiFetch('/api/v1/realtime/quotes');
        if (quotesRes.ok) {
          const quotesPayload = await quotesRes.json();
          quotesObj = quotesPayload?.data?.quotes;
        }
      }

      if (quotesObj && typeof quotesObj === 'object') {
        setStocks((prev) =>
          prev.map((s) => {
            const q = quotesObj[`${s.symbol}.NS`] || quotesObj[s.symbol];
            if (q && (q.last_price || q.price)) {
              const newPrice = Number(q.last_price || q.price);
              const change = q.change !== undefined ? Number(q.change) : Number((newPrice - s.price).toFixed(2));
              const changePercent = q.change_percent !== undefined
                ? Number(q.change_percent)
                : (s.price > 0 ? Number(((change / s.price) * 100).toFixed(2)) : 0);
              return {
                ...s,
                name: q.name || s.name,
                price: newPrice,
                change24h: change,
                changePercent: changePercent,
                isUp: change >= 0,
              };
            }
            return s;
          })
        );
      }

      // 3b. Periodically enrich universe with real 30-day history, RSI(14), MACD, Bollinger, PE, 52W High/Low
      const nowMs = Date.now();
      if (nowMs - universeLoadedRef.current > 180000) {
        universeLoadedRef.current = nowMs;
        apiFetch('/api/v1/realtime/universe')
          .then((r) => (r.ok ? r.json() : null))
          .then((uPayload) => {
            const uList = uPayload?.data?.stocks;
            if (!Array.isArray(uList) || uList.length === 0) return;
            setStocks((prev) =>
              prev.map((s) => {
                const liveProf = uList.find((u: any) => u.symbol === s.symbol || u.full_symbol === `${s.symbol}.NS`);
                if (!liveProf) return s;
                return {
                  ...s,
                  name: liveProf.name || s.name,
                  sector: liveProf.sector || s.sector,
                  price: Number(liveProf.price || s.price),
                  change24h: liveProf.change24h !== undefined ? Number(liveProf.change24h) : s.change24h,
                  changePercent: liveProf.changePercent !== undefined ? Number(liveProf.changePercent) : s.changePercent,
                  isUp: liveProf.isUp !== undefined ? Boolean(liveProf.isUp) : s.isUp,
                  marketCap: liveProf.marketCap || s.marketCap,
                  peRatio: liveProf.peRatio !== null && liveProf.peRatio !== undefined ? Number(liveProf.peRatio) : s.peRatio,
                  high52w: liveProf.high52w !== null && liveProf.high52w !== undefined ? Number(liveProf.high52w) : s.high52w,
                  low52w: liveProf.low52w !== null && liveProf.low52w !== undefined ? Number(liveProf.low52w) : s.low52w,
                  description: liveProf.description || s.description,
                  history: Array.isArray(liveProf.history) && liveProf.history.length > 0 ? liveProf.history : s.history,
                  indicators: liveProf.indicators ? { ...s.indicators, ...liveProf.indicators } : s.indicators,
                };
              })
            );
          })
          .catch(() => {
            // Reset timestamp on transient error so next cycle retries
            universeLoadedRef.current = 0;
          });
      }

      // 4. Fetch Latest PPO Policy Signals from /api/v1/signals/latest
      const signalsRes = await apiFetch('/api/v1/signals/latest');
      if (signalsRes.ok) {
        const signalsPayload = await signalsRes.json();
        const rawSignalsData = signalsPayload?.data;
        const signalArray: any[] = Array.isArray(rawSignalsData)
          ? rawSignalsData
          : rawSignalsData && typeof rawSignalsData === 'object'
          ? Object.values(rawSignalsData)
          : [];

        const actionMap: Record<string, 'BUY' | 'SELL' | 'HOLD'> = {
          BUY: 'BUY',
          SELL: 'SELL',
          HOLD: 'HOLD',
          1: 'BUY',
          2: 'SELL',
          0: 'HOLD',
        };

        const mapped: AISignal[] = signalArray.map((sig: any, idx: number) => {
          const cleanSym = (sig.symbol || 'RELIANCE').replace('.NS', '');
          const act = actionMap[sig.action] || 'HOLD';
          const effAct = actionMap[sig.effective_action] || act;
          const closePr = Number(sig.close_price || 0);
          return {
            id: sig.signal_id || `sig-${idx}-${cleanSym}`,
            symbol: cleanSym,
            name: `${cleanSym} Equities`,
            action: act,
            effectiveAction: effAct,
            confidence: typeof sig.confidence === 'number' ? Number(sig.confidence.toFixed(2)) : 0.85,
            price: closePr,
            targetPrice: Number((closePr * 1.05).toFixed(2)),
            stopLoss: Number((closePr * 0.96).toFixed(2)),
            timeframe: sig.interval === '1m' ? '1m Intraday' : sig.interval === '5m' ? '5m Intraday' : 'Daily (24h horizon)',
            timestamp: sig.timestamp ? new Date(sig.timestamp).toLocaleTimeString() : 'Just now',
            model: sig.model_id || 'PPO-FinRL-v4.2',
            riskStatus: sig.status === 'TIMEFRAME_MISMATCH' ? 'CONVERTED' : (sig.risk_evaluation?.status || 'APPROVED'),
            riskReason: sig.rejection_reason || sig.risk_evaluation?.reason || 'Approved by autonomous risk gateway',
            rationale: sig.rejection_reason
              ? sig.rejection_reason
              : `Policy evaluated on completed bars with regime-aware feature state tensor.`,
          };
        });
        setSignals(mapped);
        localStorage.setItem('trademind_signals', JSON.stringify(mapped));
      }

      // 5. Fetch Isolated User Workspace (Wallet & Stock Buckets)
      const wsRes = await apiFetch('/api/v1/trading/workspace');
      if (wsRes.ok) {
        const wsPayload = await wsRes.json();
        const wsData = wsPayload?.data;
        if (wsData) {
          if (typeof wsData.wallet_balance === 'number') {
            setWalletBalance(wsData.wallet_balance);
          }
          if (Array.isArray(wsData.buckets)) {
            setBuckets(wsData.buckets);
          }
        }
      }

      // 6. Fetch User-Scoped Portfolios from /api/v1/trading/portfolios
      const portRes = await apiFetch('/api/v1/trading/portfolios');
      if (portRes.ok) {
        const portPayload = await portRes.json();
        const rawPorts = portPayload?.data;
        if (Array.isArray(rawPorts)) {
          const backendPorts: Portfolio[] = rawPorts.map((p: any) => {
            const holdings: PortfolioHolding[] = Array.isArray(p.positions)
              ? p.positions.map((pos: any) => {
                  const sym = (pos.symbol || '').replace('.NS', '');
                  const qty = Number(pos.quantity || 0);
                  const avgP = Number(pos.average_entry_price || pos.average_price || 0);
                  const currP = Number(pos.current_price || pos.price || avgP);
                  const investedVal = qty * avgP;
                  const currentVal = qty * currP;
                  const pnl = Number(pos.unrealized_pnl ?? (currentVal - investedVal));
                  const pnlPct = investedVal > 0 ? (pnl / investedVal) * 100 : 0;
                  return {
                    symbol: sym,
                    name: `${sym} Industries`,
                    shares: qty,
                    averagePrice: avgP,
                    currentPrice: currP,
                    investedValue: Number(investedVal.toFixed(2)),
                    currentValue: Number(currentVal.toFixed(2)),
                    unrealizedPnL: Number(pnl.toFixed(2)),
                    unrealizedPnLPercent: Number(pnlPct.toFixed(2)),
                    weightPercent: 0,
                  };
                })
              : [];

            const totalVal = Number(p.portfolio_value || p.total_value || p.initial_cash || 100000);
            const cash = Number(p.cash || 0);
            const initialCap = Number(p.initial_cash || 100000);
            const totalPnL = Number(p.total_pnl ?? (totalVal - initialCap));
            const totalPnLPct = initialCap > 0 ? (totalPnL / initialCap) * 100 : 0;

            const targets: Record<string, number> = {};
            if (Array.isArray(p.bucket)) {
              p.bucket.forEach((b: any) => {
                const s = (b.symbol || '').replace('.NS', '');
                targets[s] = Number(b.target_pct || (b.target_weight ? b.target_weight * 100 : 0));
              });
            }

            return {
              id: String(p.id || p.name),
              name: p.name || 'Backend Portfolio',
              initialCapital: initialCap,
              cash: Number(cash.toFixed(2)),
              totalValue: Number(totalVal.toFixed(2)),
              investedValue: Number((totalVal - cash).toFixed(2)),
              totalPnL: Number(totalPnL.toFixed(2)),
              totalPnLPercent: Number(totalPnLPct.toFixed(2)),
              status: p.is_active !== false ? 'Active' : 'Paused',
              paperTradingActive: p.is_active !== false,
              holdings: holdings.map((h) => ({
                ...h,
                weightPercent: totalVal > 0 ? Number(((h.currentValue / totalVal) * 100).toFixed(1)) : 0,
              })),
              targetAllocations: targets,
              createdAt: p.created_at || new Date().toISOString(),
              updatedAt: p.updated_at || new Date().toISOString(),
            };
          });

          setPortfolios((prev) => {
            if (
              prev.length === backendPorts.length &&
              prev.every((p, i) => {
                const bp = backendPorts[i];
                return (
                  p.id === bp.id &&
                  p.totalValue === bp.totalValue &&
                  p.cash === bp.cash &&
                  p.holdings.length === bp.holdings.length &&
                  p.paperTradingActive === bp.paperTradingActive
                );
              })
            ) {
              return prev;
            }
            return backendPorts;
          });
          if (backendPorts.length > 0 && !backendPorts.some((bp) => bp.id === activePortfolioId)) {
            setActivePortfolioId(backendPorts[0].id);
          } else if (backendPorts.length === 0 && activePortfolioId) {
            setActivePortfolioId('');
          }
        }
      }

      // 7. Fetch User-Scoped Trades History from /api/v1/trading/trades (all fills up to 500)
      const tradesRes = await apiFetch('/api/v1/trading/trades?limit=500');
      if (tradesRes.ok) {
        const tradesPayload = await tradesRes.json();
        const rawTrades = tradesPayload?.data;
        if (Array.isArray(rawTrades)) {
          const backendTrades: OrderTrade[] = rawTrades.map((t: any) => ({
            id: String(t.id ? `TRD-${t.id}` : t.trade_id || `TRD-${Math.floor(1000 + Math.random() * 9000)}`),
            portfolioId: String(t.portfolio_id || '1'),
            timestamp: t.created_at ? new Date(t.created_at).toLocaleTimeString() : 'Recent',
            symbol: (t.symbol || 'RELIANCE').replace('.NS', ''),
            action: t.action || 'BUY',
            quantity: Number(t.quantity || 0),
            price: Number(t.price || 0),
            slippage: Number(t.slippage || 0),
            slippageBps: Number(t.metadata?.slippage_bps ?? 3),
            fee: Number(t.fee || 0),
            totalValue: Number(t.gross_value || (Number(t.quantity || 0) * Number(t.price || 0)).toFixed(2)),
            netPnL: Number(t.realized_pnl || 0),
            status: t.risk_status || 'FILLED',
            rationale: t.metadata?.rationale || `PPO Model execution (${t.metadata?.model_id || 'v1.0'})`,
          }));
          setTrades((prev) => {
            if (
              prev.length === backendTrades.length &&
              (backendTrades.length === 0 ||
                (prev[0]?.id === backendTrades[0]?.id &&
                  prev[prev.length - 1]?.id === backendTrades[backendTrades.length - 1]?.id))
            ) {
              return prev;
            }
            return backendTrades;
          });
        }
      }

      // 7. Fetch Quantitative Risk Status from /api/v1/risk/status
      const riskRes = await apiFetch('/api/v1/risk/status');
      if (riskRes.ok) {
        const riskPayload = await riskRes.json();
        const rData = riskPayload?.data;
        if (rData && rData.configuration) {
          setRiskStatus((prev) => ({
            ...prev,
            drawdownLimit: `-${(rData.configuration.max_drawdown_limit * 100).toFixed(1)}%`,
            maxPositionUsage: {
              current: prev.maxPositionUsage.current,
              limit: (rData.configuration.max_position_exposure * 100) || 40.0,
            },
          }));
        }
      }

      // 8. Real-time Feed Status & Auto-connect on startup
      const rtStatusRes = await apiFetch('/api/v1/realtime/status');
      if (rtStatusRes.ok) {
        const rtPayload = await rtStatusRes.json();
        const isConn = rtPayload?.data?.status === 'CONNECTED';
        setFeedConnected(isConn);
        if (!isConn && !autoConnectedFeedRef.current) {
          autoConnectedFeedRef.current = true;
          await apiFetch('/api/v1/realtime/connect', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ symbols: ['RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'ICICIBANK.NS', 'SBIN.NS'] }),
          });
          setFeedConnected(true);
        }
      }

      // 9. Fetch Recent Policy Signals Audit Feed from /api/v1/signals/history
      const sigHistoryRes = await apiFetch('/api/v1/signals/history?page=1&page_size=25');
      if (sigHistoryRes.ok) {
        const sigHistPayload = await sigHistoryRes.json();
        const rawHistory = sigHistPayload?.data;
        if (Array.isArray(rawHistory)) {
          setSignalHistory(
            rawHistory.map((sh: any) => ({
              id: String(sh.id || sh.signal_id),
              signal_id: sh.signal_id || `sig-${sh.id}`,
              symbol: (sh.symbol || 'RELIANCE.NS').replace('.NS', ''),
              timeframe: sh.interval || '1d',
              proposed_action: sh.proposed_action || sh.action || 'HOLD',
              effective_action: sh.effective_action || sh.action || 'HOLD',
              close_price: Number(sh.close_price || 0),
              status: sh.status || 'PROCESSED',
              model_id: sh.model_id || 'ppo_daily_policy',
              timestamp: sh.timestamp ? new Date(sh.timestamp).toLocaleTimeString() : 'Recent',
              rejection_reason: sh.rejection_reason,
              confidence: sh.confidence,
            }))
          );
        }
      }
    } catch {
      // Backend not yet running or network timeout
      setBackendConnected(false);
    }
  }, [activePortfolioId]);

  useEffect(() => {
    syncWithBackend();
    const interval = setInterval(syncWithBackend, 7000);
    return () => clearInterval(interval);
  }, [syncWithBackend]);

  const livePortfolios = useMemo(() => {
    const stockPriceMap = new Map<string, number>();
    stocks.forEach((s) => {
      if (s.price > 0) {
        const clean = s.symbol.replace('.NS', '').toUpperCase();
        stockPriceMap.set(clean, s.price);
        stockPriceMap.set(s.symbol.toUpperCase(), s.price);
      }
    });

    return portfolios.map((p) => {
      if (!p.holdings || p.holdings.length === 0) {
        return p;
      }

      const prelimHoldings = p.holdings.map((h) => {
        const clean = h.symbol.replace('.NS', '').toUpperCase();
        const livePrice = stockPriceMap.get(clean) ?? stockPriceMap.get(h.symbol.toUpperCase()) ?? h.currentPrice;
        const currentVal = Number((h.shares * livePrice).toFixed(2));
        const investedCost = h.shares * h.averagePrice;
        const pnl = Number((currentVal - investedCost).toFixed(2));
        const pnlPct = investedCost > 0 ? Number(((pnl / investedCost) * 100).toFixed(2)) : 0;
        return {
          ...h,
          currentPrice: livePrice,
          currentValue: currentVal,
          unrealizedPnL: pnl,
          unrealizedPnLPercent: pnlPct,
        };
      });

      const holdingsMarketVal = prelimHoldings.reduce((acc, h) => acc + h.currentValue, 0);
      const totalVal = Number((p.cash + holdingsMarketVal).toFixed(2));
      const totalPnL = Number((totalVal - p.initialCapital).toFixed(2));
      const totalPnLPct = p.initialCapital > 0 ? Number(((totalPnL / p.initialCapital) * 100).toFixed(2)) : 0;

      const updatedHoldings = prelimHoldings.map((h) => ({
        ...h,
        weightPercent: totalVal > 0 ? Number(((h.currentValue / totalVal) * 100).toFixed(1)) : 0,
      }));

      return {
        ...p,
        investedValue: Number(holdingsMarketVal.toFixed(2)),
        totalValue: totalVal,
        totalPnL,
        totalPnLPercent: totalPnLPct,
        holdings: updatedHoldings,
      };
    });
  }, [portfolios, stocks]);

  const activePortfolio = useMemo(() => {
    if (livePortfolios.length === 0) return null;
    return (
      livePortfolios.find((p) => p.id === activePortfolioId || p.name === activePortfolioId) ||
      livePortfolios[0]
    );
  }, [livePortfolios, activePortfolioId]);

  const createBucket = (name: string, description: string, symbols: string[], color?: string) => {
    const newBucket: StockBucket = {
      id: `b-${Date.now()}`,
      name: name.trim(),
      description: description.trim(),
      symbols,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      color: color || '#00C087',
    };
    setBuckets((prev) => {
      const next = [newBucket, ...prev];
      persistWorkspaceBuckets(next);
      return next;
    });
  };

  const deleteBucket = (id: string) => {
    setBuckets((prev) => {
      const next = prev.filter((b) => b.id !== id);
      persistWorkspaceBuckets(next);
      return next;
    });
  };

  const addStockToBucket = (bucketId: string, symbol: string) => {
    setBuckets((prev) => {
      const next = prev.map((b) => {
        if (b.id !== bucketId) return b;
        if (b.symbols.includes(symbol)) return b;
        return {
          ...b,
          symbols: [...b.symbols, symbol],
          updatedAt: new Date().toISOString(),
        };
      });
      persistWorkspaceBuckets(next);
      return next;
    });
  };

  const removeStockFromBucket = (bucketId: string, symbol: string) => {
    setBuckets((prev) => {
      const next = prev.map((b) => {
        if (b.id !== bucketId) return b;
        return {
          ...b,
          symbols: b.symbols.filter((s) => s !== symbol),
          updatedAt: new Date().toISOString(),
        };
      });
      persistWorkspaceBuckets(next);
      return next;
    });
  };

  const createPortfolio = async (
    name: string,
    capital: number,
    allocations: Record<string, number>
  ): Promise<{ success: boolean; message: string }> => {
    const cleanName = name.trim();
    if (!cleanName) {
      return { success: false, message: 'Portfolio name cannot be empty.' };
    }

    // Filter allocations with weight > 0
    const nonZeroAllocations = Object.entries(allocations).filter(([_, pct]) => Number(pct) > 0);

    // If no stock is allocated, default to equal-weight across liquid core bluechips
    let bucketPayload: { symbol: string; target_pct: number; target_weight: number }[] = [];

    if (nonZeroAllocations.length === 0) {
      const defaultSyms = ['RELIANCE', 'TCS', 'INFY', 'ICICIBANK', 'SBIN'];
      const eqPct = 20.0;
      bucketPayload = defaultSyms.map((sym) => ({
        symbol: `${sym}.NS`,
        target_pct: eqPct,
        target_weight: 0.2,
      }));
    } else {
      bucketPayload = nonZeroAllocations.map(([sym, pct]) => ({
        symbol: sym.includes('.') ? sym : `${sym}.NS`,
        target_pct: Number(pct),
        target_weight: Number(pct) / 100,
      }));
    }

    const newPortfolio: Portfolio = {
      id: `p-${Date.now()}`,
      name: cleanName,
      initialCapital: capital,
      cash: capital,
      totalValue: capital,
      investedValue: 0,
      totalPnL: 0,
      totalPnLPercent: 0,
      status: 'Active',
      paperTradingActive: true,
      holdings: [],
      targetAllocations: Object.fromEntries(
        bucketPayload.map((b) => [b.symbol.replace('.NS', ''), b.target_pct])
      ),
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };

    // Immediately persist locally
    setPortfolios((prev) => {
      const filtered = prev.filter((p) => p.name.toLowerCase() !== cleanName.toLowerCase());
      return [...filtered, newPortfolio];
    });
    setActivePortfolioId(newPortfolio.id);

    // Persist to Flask backend
    try {
      const res = await apiFetch('/api/v1/trading/portfolios', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: cleanName,
          initial_cash: capital,
          bucket: bucketPayload,
          allocation_method: nonZeroAllocations.length === 0 ? 'EQUAL_WEIGHT' : 'CUSTOM',
          strategy_type: 'PPO_AGENT',
        }),
      });

      const data = await res.json();
      if (res.ok && data.success) {
        await syncWithBackend();
        return {
          success: true,
          message: `Portfolio "${cleanName}" created and synced with backend database.`,
        };
      } else {
        const errorMsg = data?.error?.message || 'Backend rejected portfolio creation.';
        // If portfolio already exists in backend, sync latest list
        await syncWithBackend();
        return {
          success: false,
          message: errorMsg,
        };
      }
    } catch {
      // Offline fallback succeeded locally
      return {
        success: true,
        message: `Portfolio "${cleanName}" created locally in paper trading mode.`,
      };
    }
  };

  const deletePortfolio = async (
    portfolioIdOrName: string
  ): Promise<{ success: boolean; message: string }> => {
    const targetPort = portfolios.find(
      (p) => p.id === portfolioIdOrName || p.name === portfolioIdOrName
    );

    if (!targetPort) {
      return { success: false, message: 'Portfolio not found.' };
    }

    // Try deleting on backend
    try {
      const res = await apiFetch(`/api/v1/trading/portfolios/${encodeURIComponent(targetPort.id || targetPort.name)}`, {
        method: 'DELETE',
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        // Fallback handled locally
      }
    } catch {
      // Fallback handled locally
    }

    // Update local state
    setPortfolios((prev) => {
      const remaining = prev.filter((p) => p.id !== targetPort.id && p.name !== targetPort.name);
      if (activePortfolioId === targetPort.id || activePortfolioId === targetPort.name) {
        setActivePortfolioId(remaining.length > 0 ? remaining[0].id : '');
      }
      return remaining;
    });

    await syncWithBackend();
    return {
      success: true,
      message: `Portfolio "${targetPort.name}" deleted successfully.`,
    };
  };

  const createPortfolioFromBucket = async (
    bucketId: string,
    portfolioName: string,
    initialCash: number = 100000
  ): Promise<{ success: boolean; message: string }> => {
    const bucket = buckets.find((b) => b.id === bucketId);
    if (!bucket || bucket.symbols.length === 0) {
      return { success: false, message: 'Bucket not found or has no constituent stocks.' };
    }

    const equalWeight = Number((100 / bucket.symbols.length).toFixed(2));
    const allocations: Record<string, number> = {};
    bucket.symbols.forEach((sym) => {
      allocations[sym] = equalWeight;
    });

    const bucketPayload = bucket.symbols.map((sym) => ({
      symbol: sym.includes('.') ? sym : `${sym}.NS`,
      target_pct: equalWeight,
      target_weight: equalWeight / 100,
    }));

    try {
      const res = await apiFetch('/api/v1/trading/portfolios', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: portfolioName.trim() || `${bucket.name} Portfolio`,
          initial_cash: initialCash,
          bucket: bucketPayload,
          allocation_method: 'EQUAL_WEIGHT',
          strategy_type: 'PPO_AGENT',
          description: `Spawned from thematic bucket: ${bucket.name}`,
        }),
      });
      const data = await res.json();
      await syncWithBackend();
      if (res.ok && data.success) {
        return {
          success: true,
          message: `Portfolio "${data.data?.name || portfolioName}" deployed to paper trading engine.`,
        };
      }
    } catch {
      // Local fallback
    }

    await createPortfolio(portfolioName || `${bucket.name} Portfolio`, initialCash, allocations);
    return {
      success: true,
      message: `Created portfolio "${portfolioName || bucket.name}" with ${bucket.symbols.length} constituents.`,
    };
  };

  const updatePortfolioBucketBackend = async (
    portfolioIdOrName: string,
    allocations: Record<string, number>
  ): Promise<{ success: boolean; message: string }> => {
    const bucketPayload = Object.entries(allocations).map(([sym, pct]) => ({
      symbol: sym.includes('.') ? sym : `${sym}.NS`,
      target_pct: pct,
      target_weight: pct / 100,
    }));

    try {
      const res = await apiFetch(`/api/v1/trading/portfolios/${portfolioIdOrName}/bucket`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          bucket: bucketPayload,
          allocation_method: 'CUSTOM',
        }),
      });
      const data = await res.json();
      await syncWithBackend();
      if (res.ok && data.success) {
        return { success: true, message: 'Target internal bucket weights updated in backend.' };
      }
    } catch {
      // Local fallback
    }

    updateAllocations(portfolioIdOrName, allocations);
    return { success: true, message: 'Internal bucket weights updated.' };
  };

  const updateAllocations = async (
    portfolioId: string,
    allocations: Record<string, number>
  ) => {
    setPortfolios((prev) =>
      prev.map((p) => {
        if (p.id !== portfolioId && p.name !== portfolioId) return p;
        return {
          ...p,
          targetAllocations: allocations,
          updatedAt: new Date().toISOString(),
        };
      })
    );
  };

  const togglePaperTrading = async (portfolioId: string) => {
    const targetPort = portfolios.find((p) => p.id === portfolioId);
    const nextState = !targetPort?.paperTradingActive;

    setPortfolios((prev) =>
      prev.map((p) => {
        if (p.id !== portfolioId) return p;
        return {
          ...p,
          paperTradingActive: nextState,
          status: nextState ? 'Active' : 'Paused',
          updatedAt: new Date().toISOString(),
        };
      })
    );

    try {
      const endpoint = nextState
        ? `/api/v1/trading/portfolios/${targetPort?.name || portfolioId}/start`
        : `/api/v1/trading/portfolios/${targetPort?.name || portfolioId}/stop`;
      await apiFetch(endpoint, { method: 'POST' });
      syncWithBackend();
    } catch {
      // Local state maintains toggle
    }
  };

  const executeCustomTrade = async (params: OrderExecutionParams): Promise<{ success: boolean; message: string }> => {
    if (!activePortfolio) {
      return { success: false, message: 'Create a portfolio first before placing simulated orders.' };
    }

    const fullSymbol = params.symbol.includes('.') ? params.symbol : `${params.symbol}.NS`;

    // Persist authoritative BUY/SELL order in backend SQLite ledger
    try {
      const res = await apiFetch('/api/v1/trading/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          portfolio: activePortfolio.id || activePortfolio.name,
          symbol: fullSymbol,
          action: params.action,
          quantity: params.quantity,
          price: params.price,
          slippage_bps: params.slippageBps ?? 3,
          fee_rate_percent: params.feeRatePercent ?? 0.05,
          rationale: `Simulated ${params.action} order on ${activePortfolio.name}`,
        }),
      });
      const payload = await res.json().catch(() => null);
      if (res.ok && payload?.success && payload?.data?.trade) {
        const t = payload.data.trade;
        const recordedTrade: OrderTrade = {
          id: `TRD-${t.id}`,
          portfolioId: String(t.portfolio_id || activePortfolio.id),
          timestamp: t.created_at ? new Date(t.created_at).toLocaleTimeString() : 'Just now',
          symbol: (t.symbol || params.symbol).replace('.NS', ''),
          action: t.action || params.action,
          quantity: Number(t.quantity || params.quantity),
          price: Number(t.price || params.price),
          slippage: Number(t.slippage || 0),
          slippageBps: params.slippageBps ?? 3,
          fee: Number(t.fee || 0),
          totalValue: Number((Number(t.quantity || 0) * Number(t.price || 0)).toFixed(2)),
          netPnL: Number(t.realized_pnl || 0),
          status: t.risk_status || 'APPROVED',
          rationale: t.metadata?.rationale || `Simulated order fill on ${activePortfolio.name}`,
        };
        setTrades((prev) => [recordedTrade, ...prev]);
        await syncWithBackend();
        return {
          success: true,
          message: `Executed ${recordedTrade.action} ${recordedTrade.quantity} ${recordedTrade.symbol} at ₹${recordedTrade.price.toFixed(2)} (Slippage: ₹${recordedTrade.slippage.toFixed(2)}, Fee: ₹${recordedTrade.fee.toFixed(2)})`,
        };
      }
      return {
        success: false,
        message: payload?.error?.message || 'Order rejected by backend execution engine.',
      };
    } catch {
      // Offline network fallback: local simulated execution
    }

    const stock = stocks.find((s) => s.symbol === params.symbol);
    const companyName = stock?.name || params.symbol;

    const result = executeSimulatedTrade(activePortfolio, params, companyName);
    if (!result.success || !result.updatedPortfolio) {
      return { success: false, message: result.error || 'Execution rejected by risk manager.' };
    }

    const newTrade: OrderTrade = {
      id: `TRD-${Math.floor(1000 + Math.random() * 9000)}`,
      portfolioId: activePortfolio.id,
      timestamp: 'Just now',
      symbol: params.symbol,
      action: params.action,
      quantity: params.quantity,
      price: result.executedPrice,
      slippage: result.slippageCost,
      slippageBps: params.slippageBps || 3,
      fee: result.feeCost,
      totalValue: result.totalCost,
      netPnL: result.realizedPnL,
      status: 'FILLED',
      rationale: `Simulated order fill on ${activePortfolio.name}`,
    };

    setTrades((prev) => [newTrade, ...prev]);
    setPortfolios((prev) =>
      prev.map((p) => (p.id === activePortfolio.id ? result.updatedPortfolio! : p))
    );

    return {
      success: true,
      message: `Executed ${params.action} ${params.quantity} ${params.symbol} at ₹${result.executedPrice.toFixed(2)} (Slippage: ₹${result.slippageCost.toFixed(2)}, Fee: ₹${result.feeCost.toFixed(2)})`,
    };
  };

  const executeSignalTrade = async (signalId: string): Promise<{ success: boolean; message: string }> => {
    if (!activePortfolio) {
      return { success: false, message: 'Create a portfolio first before executing signals.' };
    }
    const signal = signals.find((s) => s.id === signalId);
    if (!signal) return { success: false, message: 'Signal not found' };

    const check = evaluateRiskGateway(
      signal.action,
      signal.symbol,
      activePortfolio,
      signal.price
    );

    if (check.effectiveAction === 'HOLD') {
      try {
        await apiFetch('/api/v1/trading/orders', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            portfolio: activePortfolio.id || activePortfolio.name,
            symbol: signal.symbol.includes('.') ? signal.symbol : `${signal.symbol}.NS`,
            action: 'HOLD',
            quantity: 0,
            price: signal.price,
            slippage_bps: 0,
            fee_rate_percent: 0,
            rationale: check.reason,
          }),
        });
        await syncWithBackend();
      } catch {
        const holdAudit: OrderTrade = {
          id: `TRD-${Math.floor(1000 + Math.random() * 9000)}`,
          portfolioId: activePortfolio.id,
          timestamp: 'Just now',
          symbol: signal.symbol,
          action: 'HOLD',
          quantity: 0,
          price: signal.price,
          slippage: 0,
          slippageBps: 0,
          fee: 0,
          totalValue: 0,
          netPnL: 0,
          status: 'POLICY_HOLD',
          rationale: check.reason,
        };
        setTrades((prev) => [holdAudit, ...prev]);
      }
      return { success: false, message: check.reason };
    }

    const targetOutlay = Math.min(activePortfolio.cash * 0.25, 25000);
    const calculatedQty = Math.max(1, Math.floor(targetOutlay / signal.price));

    return executeCustomTrade({
      symbol: signal.symbol,
      action: check.effectiveAction,
      quantity: calculatedQty,
      price: signal.price,
      slippageBps: 3,
      feeRatePercent: 0.05,
    });
  };

  const executePolicyRebalance = async (
    targetPortfolioIdOrName?: string,
    mode: 'TARGET' | 'RISK_PARITY' | 'AI_CONVICTION' = 'TARGET'
  ): Promise<{ success: boolean; message: string; mode?: string }> => {
    let rebalancedCount = 0;
    const targetPort = targetPortfolioIdOrName
      ? portfolios.find((p) => p.id === targetPortfolioIdOrName || p.name === targetPortfolioIdOrName) || activePortfolio
      : activePortfolio;
    if (!targetPort) {
      return { success: false, message: 'Create a portfolio first before rebalancing.' };
    }

    // 1. Call backend rebalance endpoint with chosen mode
    try {
      const res = await apiFetch(`/api/v1/trading/portfolios/${encodeURIComponent(targetPort.name || targetPort.id)}/rebalance`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d.success) {
          await syncWithBackend();
          const tradesCount = d.data?.trades_count ?? 1;
          const returnedMode = d.data?.rebalance_mode || mode;
          return {
            success: true,
            mode: returnedMode,
            message: `Rebalanced ${targetPort.name} via ${returnedMode}: ${tradesCount} order(s) filled in backend.`,
          };
        } else if (d.error?.message) {
          // Fallback to client execution engine
        }
      }
    } catch {
      // Fallback to client execution engine
    }

    // 2. Client-side rebalance simulation engine fallback
    let updated = { ...targetPort };
    const executedTradesList: OrderTrade[] = [];

    // First handle SELL orders if any holdings exceed target
    Object.entries(updated.targetAllocations).forEach(([sym, targetPct]) => {
      const stock = stocks.find((s) => s.symbol === sym);
      if (!stock) return;

      const targetValue = (updated.totalValue * targetPct) / 100;
      const existingHolding = updated.holdings.find((h) => h.symbol === sym);
      const currentValue = existingHolding?.currentValue || 0;
      const deltaValue = targetValue - currentValue;

      if (deltaValue < -50 && existingHolding && existingHolding.shares > 0) {
        const sellQty = Math.min(existingHolding.shares, Math.ceil(Math.abs(deltaValue) / stock.price));
        if (sellQty > 0) {
          const res = executeSimulatedTrade(updated, {
            symbol: sym,
            action: 'SELL',
            quantity: sellQty,
            price: stock.price,
          }, stock.name);
          if (res.success && res.updatedPortfolio) {
            updated = res.updatedPortfolio;
            rebalancedCount++;
            executedTradesList.push({
              id: `TRD-${Date.now()}-${sym}`,
              portfolioId: updated.id,
              timestamp: 'Just now',
              symbol: sym,
              action: 'SELL',
              quantity: sellQty,
              price: res.executedPrice,
              slippage: res.slippageCost,
              slippageBps: 3,
              fee: res.feeCost,
              totalValue: res.totalCost,
              netPnL: res.realizedPnL,
              status: 'FILLED',
              rationale: `Target rebalance trim to ${targetPct}% NAV`,
            });
          }
        }
      }
    });

    // Then handle BUY orders to fund underweighted positions
    Object.entries(updated.targetAllocations).forEach(([sym, targetPct]) => {
      const stock = stocks.find((s) => s.symbol === sym);
      if (!stock) return;

      const targetValue = (updated.totalValue * targetPct) / 100;
      const existingHolding = updated.holdings.find((h) => h.symbol === sym);
      const currentValue = existingHolding?.currentValue || 0;
      const deltaValue = targetValue - currentValue;

      if (deltaValue > 50 && updated.cash > stock.price) {
        const buyQty = Math.max(1, Math.floor(Math.min(deltaValue, updated.cash * 0.98) / stock.price));
        if (buyQty > 0 && updated.cash >= buyQty * stock.price) {
          const res = executeSimulatedTrade(updated, {
            symbol: sym,
            action: 'BUY',
            quantity: buyQty,
            price: stock.price,
          }, stock.name);
          if (res.success && res.updatedPortfolio) {
            updated = res.updatedPortfolio;
            rebalancedCount++;
            executedTradesList.push({
              id: `TRD-${Date.now()}-${sym}`,
              portfolioId: updated.id,
              timestamp: 'Just now',
              symbol: sym,
              action: 'BUY',
              quantity: buyQty,
              price: res.executedPrice,
              slippage: res.slippageCost,
              slippageBps: 3,
              fee: res.feeCost,
              totalValue: res.totalCost,
              netPnL: 0,
              status: 'FILLED',
              rationale: `Target rebalance buy to ${targetPct}% NAV`,
            });
          }
        }
      }
    });

    if (executedTradesList.length > 0) {
      setTrades((prev) => [...executedTradesList, ...prev]);
    }

    setPortfolios((prev) =>
      prev.map((p) => (p.id === targetPort.id || p.name === targetPort.name ? updated : p))
    );

    return {
      success: true,
      message: `Rebalance executed on ${targetPort.name}: ${rebalancedCount} orders filled.`,
    };
  };

  const executeRiskProtectionCheck = async (
    portfolioIdOrName: string,
    stopLossPct: number = 5.0,
    takeProfitPct: number = 12.0
  ): Promise<{ success: boolean; message: string; data?: RiskProtectionResult }> => {
    try {
      const res = await apiFetch(`/api/v1/trading/portfolios/${encodeURIComponent(portfolioIdOrName)}/risk-check`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stop_loss_pct: stopLossPct, take_profit_pct: takeProfitPct }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d.success) {
          await syncWithBackend();
          const triggered = d.data?.triggered_count ?? 0;
          return {
            success: true,
            message: triggered > 0
              ? `Shield triggered: ${triggered} position(s) automatically liquidated to lock profits or prevent loss.`
              : 'All positions within safe risk boundaries (no stop-loss or take-profit triggered).',
            data: d.data,
          };
        }
      }
    } catch {
      // Ignore network failure and return error status
    }
    return { success: false, message: 'Failed to communicate with risk protection engine.' };
  };

  const getPortfolioAnalytics = async (
    portfolioIdOrName: string
  ): Promise<{ success: boolean; data?: PortfolioAnalyticsData; message?: string }> => {
    try {
      const res = await apiFetch(`/api/v1/trading/portfolios/${encodeURIComponent(portfolioIdOrName)}/analytics`);
      if (res.ok) {
        const d = await res.json();
        if (d.success && d.data) {
          return { success: true, data: d.data };
        }
      }
    } catch {
      // Ignore network failure and return error status
    }
    return { success: false, message: 'Failed to compute portfolio analytics.' };
  };

  const depositFunds = async (
    amount: number,
    method: string,
    targetPortfolioId?: string
  ): Promise<{ success: boolean; message: string }> => {
    if (amount <= 0 || isNaN(amount)) {
      return { success: false, message: 'Please enter a valid amount.' };
    }

    try {
      const res = await apiFetch('/api/v1/trading/wallet/deposit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          amount,
          target_portfolio_id: targetPortfolioId || undefined,
        }),
      });
      if (res.ok) {
        const payload = await res.json();
        if (typeof payload?.data?.wallet_balance === 'number') {
          setWalletBalance(payload.data.wallet_balance);
        } else {
          setWalletBalance((prev) => prev + amount);
        }
        await syncWithBackend();
        return {
          success: true,
          message: `₹${amount.toLocaleString('en-IN')} deposited successfully via ${method}!`,
        };
      }
    } catch {
      // Offline fallback updates scoped local state
    }

    setWalletBalance((prev) => prev + amount);

    if (targetPortfolioId) {
      setPortfolios((prev) =>
        prev.map((p) => {
          if (p.id === targetPortfolioId || p.name === targetPortfolioId) {
            return {
              ...p,
              cash: Number(p.cash) + amount,
              totalValue: Number(p.totalValue) + amount,
              initialCapital: Number(p.initialCapital) + amount,
            };
          }
          return p;
        })
      );
    }

    return {
      success: true,
      message: `₹${amount.toLocaleString('en-IN')} deposited successfully via ${method}!`,
    };
  };

  const transferWalletToPortfolio = async (
    amount: number,
    targetPortfolioId: string
  ): Promise<{ success: boolean; message: string }> => {
    if (amount <= 0 || isNaN(amount)) {
      return { success: false, message: 'Please enter a valid amount.' };
    }
    if (walletBalance < amount) {
      return { success: false, message: 'Insufficient funds in trading wallet. Add money first.' };
    }

    try {
      const res = await apiFetch('/api/v1/trading/wallet/transfer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          amount,
          target_portfolio_id: targetPortfolioId,
        }),
      });
      if (res.ok) {
        const payload = await res.json();
        if (typeof payload?.data?.wallet_balance === 'number') {
          setWalletBalance(payload.data.wallet_balance);
        } else {
          setWalletBalance((prev) => prev - amount);
        }
        await syncWithBackend();
        return {
          success: true,
          message: `₹${amount.toLocaleString('en-IN')} allocated to portfolio cash!`,
        };
      } else {
        const err = await res.json().catch(() => null);
        return {
          success: false,
          message: err?.error?.message || 'Transfer rejected by backend wallet service.',
        };
      }
    } catch {
      // Offline fallback updates scoped local state
    }

    setWalletBalance((prev) => prev - amount);
    setPortfolios((prev) =>
      prev.map((p) => {
        if (p.id === targetPortfolioId || p.name === targetPortfolioId) {
          return {
            ...p,
            cash: Number(p.cash) + amount,
            totalValue: Number(p.totalValue) + amount,
            initialCapital: Number(p.initialCapital) + amount,
          };
        }
        return p;
      })
    );

    return {
      success: true,
      message: `₹${amount.toLocaleString('en-IN')} allocated to portfolio cash!`,
    };
  };

  const predictBucketSignals = async (
    symbols: string[]
  ): Promise<Record<string, { action: 'BUY' | 'SELL' | 'HOLD'; confidence: number; price: number; rationale: string }>> => {
    const results: Record<string, { action: 'BUY' | 'SELL' | 'HOLD'; confidence: number; price: number; rationale: string }> = {};

    await Promise.all(
      symbols.map(async (sym) => {
        const cleanSym = sym.replace('.NS', '');
        const stockObj = stocks.find((s) => s.symbol === cleanSym);
        const currentP = stockObj ? stockObj.price : 0;

        const res = await evaluateSignalBackend(cleanSym);
        if (res.success && res.action) {
          results[cleanSym] = {
            action: res.action,
            confidence: 0.85,
            price: res.price || currentP,
            rationale: res.message,
          };
          return;
        }

        // Deterministic live-indicator fallback only if backend policy cannot evaluate symbol
        const rsi = stockObj?.indicators?.rsi14 ?? 50;
        const macd = stockObj?.indicators?.macd ?? 0;
        const chg = stockObj?.changePercent ?? 0;
        const action: 'BUY' | 'SELL' | 'HOLD' =
          rsi < 40 || (chg > 0.75 && macd > 0) ? 'BUY' : rsi > 70 || chg < -1.25 ? 'SELL' : 'HOLD';

        results[cleanSym] = {
          action,
          confidence: Number(Math.min(0.9, 0.65 + Math.abs(chg) * 0.05).toFixed(2)),
          price: currentP,
          rationale: `${action} derived from live market indicators (24h: ${chg.toFixed(2)}%, RSI14: ${rsi.toFixed(1)}, MACD: ${macd.toFixed(2)}).`,
        };
      })
    );

    return results;
  };

  const runBacktest = async (config: BacktestConfig): Promise<BacktestResult> => {
    const firstAsset = (config.assets.split(',')[0] || 'RELIANCE').trim().toUpperCase();
    const symbol = firstAsset.includes('.') ? firstAsset : `${firstAsset}.NS`;
    const strategyType = (config.strategyType || 'buy_and_hold').toLowerCase();

    const res = await apiFetch('/api/v1/backtests?sync=true', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: `Sim_${strategyType}_${Date.now()}`,
        symbol: symbol || 'RELIANCE.NS',
        strategy_type: strategyType,
        initial_capital: config.capital || 100000,
        start_date: config.startDate || undefined,
        end_date: config.endDate || undefined,
      }),
    });
    const bData = await res.json();
    if (!res.ok || !bData.success || !bData.data) {
      throw new Error(bData?.error?.message || 'Backtest execution failed on backend.');
    }

    const run = bData.data.run || bData.data;
    const metrics = run.metrics || run;
    const retVal = Number(metrics.total_return_pct ?? 0);
    const annVal = Number(metrics.annualized_return_pct ?? 0);
    const maxDdVal = Number(metrics.max_drawdown_pct ?? 0);

    let equityCurve: { period: string; agentEquity: number; benchmarkEquity: number; dualMaEquity: number }[] = [];
    if (run.id) {
      const eqRes = await apiFetch(`/api/v1/backtests/${run.id}/equity-curve`);
      if (eqRes.ok) {
        const eqJson = await eqRes.json();
        const pts = eqJson?.data || [];
        const baseCap = Number(run.initial_capital || config.capital || 100000);
        const step = Math.max(1, Math.floor(pts.length / 20));
        equityCurve = pts
          .filter((_: any, i: number) => i % step === 0 || i === pts.length - 1)
          .map((pt: any) => {
            const normVal = baseCap > 0 ? Number(((Number(pt.portfolio_value) / baseCap) * 100).toFixed(2)) : 100;
            return {
              period: String(pt.timestamp || '').slice(0, 10),
              agentEquity: normVal,
              benchmarkEquity: 100,
              dualMaEquity: normVal,
            };
          });
      }
    }

    return {
      totalReturn: `${retVal >= 0 ? '+' : ''}${retVal.toFixed(2)}%`,
      annReturn: `${annVal.toFixed(2)}%`,
      sharpe: Number(Number(metrics.sharpe_ratio ?? 0).toFixed(2)),
      sortino: Number(Number(metrics.sortino_ratio ?? 0).toFixed(2)),
      maxDd: `-${Math.abs(maxDdVal).toFixed(2)}%`,
      winRate: `${Number(metrics.win_rate_pct ?? 0).toFixed(1)}%`,
      turnover: `${Number(metrics.turnover ?? 0).toFixed(2)}x`,
      tradesCount: Number(metrics.total_trades ?? run.total_trades ?? 0),
      totalFees: `₹${Number(metrics.total_fees ?? 0).toFixed(2)}`,
      equityCurve,
    };
  };

  const evaluateSignalBackend = async (
    symbol: string,
    interval: string = '1d'
  ): Promise<{ success: boolean; message: string; action?: 'BUY' | 'SELL' | 'HOLD'; price?: number }> => {
    try {
      const fullSym = symbol.includes('.NS') ? symbol : `${symbol}.NS`;
      const res = await apiFetch(`/api/v1/signals/generate?symbol=${fullSym}&interval=${interval}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await res.json().catch(() => null);
      await syncWithBackend();
      if (res.ok && data?.success) {
        const sig = data.data;
        const act: 'BUY' | 'SELL' | 'HOLD' = (sig.effective_action || sig.action || 'HOLD') as any;
        const pr = Number(sig.close_price || 0);
        return {
          success: true,
          message: `Policy Evaluation for ${fullSym}: ${act} (Status: ${sig.status || 'OK'}, Close: ₹${pr.toFixed(2)})`,
          action: act,
          price: pr,
        };
      }
      return {
        success: false,
        message: data?.error?.message || `Signal evaluation failed on backend (HTTP ${res.status})`,
      };
    } catch (err: any) {
      return {
        success: false,
        message: err.message || 'Signal evaluation request error',
      };
    }
  };

  const getPortfolioForecast = useCallback(
    async (
      portfolioIdOrName: string,
      forceRefresh = false
    ): Promise<{ success: boolean; data?: PortfolioForecastData; message?: string }> => {
      const key = portfolioIdOrName.trim();
      const now = Date.now();
      if (!forceRefresh && forecastCacheRef.current[key]) {
        const cached = forecastCacheRef.current[key];
        if (now - cached.timestamp < 30000) {
          return { success: true, data: cached.data };
        }
      }

      try {
        const res = await apiFetch(`/api/v1/trading/portfolios/${encodeURIComponent(key)}/forecast`);
        const payload = await res.json();
        if (res.ok && payload.success && payload.data) {
          forecastCacheRef.current[key] = {
            data: payload.data,
            timestamp: now,
          };
          return { success: true, data: payload.data };
        }
        return { success: false, message: payload?.error?.message || 'Failed to generate AI portfolio forecast' };
      } catch (err: any) {
        return { success: false, message: err?.message || 'Network error fetching portfolio forecast' };
      }
    },
    []
  );

  const toggleFeedConnect = async () => {
    try {
      if (feedConnected) {
        await apiFetch('/api/v1/realtime/disconnect', { method: 'POST' });
        setFeedConnected(false);
      } else {
        await apiFetch('/api/v1/realtime/connect', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ symbols: ['RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'ICICIBANK.NS', 'SBIN.NS'] }),
        });
        setFeedConnected(true);
      }
      await syncWithBackend();
    } catch {
      // fallback
    }
  };

  const contextValue = useMemo(
    () => ({
      stocks,
      buckets,
      portfolios: livePortfolios,
      activePortfolio,
      activePortfolioId,
      signals,
      signalHistory,
      trades,
      marketRegime,
      riskStatus,
      activeTab,
      tradingMode,
      pageMode,
      selectedStock,
      searchQuery,
      backendConnected,
      feedConnected,
      setSearchQuery,
      setActiveTab,
      setTradingMode,
      setPageMode,
      setSelectedStock,
      setActivePortfolioId,
      createBucket,
      deleteBucket,
      addStockToBucket,
      removeStockFromBucket,
      createPortfolio,
      deletePortfolio,
      createPortfolioFromBucket,
      updateAllocations,
      updatePortfolioBucketBackend,
      togglePaperTrading,
      executeSignalTrade,
      executeCustomTrade,
      executePolicyRebalance,
      executeRiskProtectionCheck,
      getPortfolioAnalytics,
      runBacktest,
      evaluateSignalBackend,
      predictBucketSignals,
      getPortfolioForecast,
      toggleFeedConnect,
      refreshBackendData: syncWithBackend,
      walletBalance,
      depositFunds,
      transferWalletToPortfolio,
    }),
    [
      stocks,
      buckets,
      livePortfolios,
      activePortfolio,
      activePortfolioId,
      signals,
      signalHistory,
      trades,
      marketRegime,
      riskStatus,
      activeTab,
      tradingMode,
      pageMode,
      selectedStock,
      searchQuery,
      backendConnected,
      feedConnected,
      getPortfolioForecast,
      syncWithBackend,
      walletBalance,
      depositFunds,
      transferWalletToPortfolio,
    ]
  );

  return (
    <TradingContext.Provider value={contextValue}>
      {children}
    </TradingContext.Provider>
  );
};

export const useTrading = () => {
  const context = useContext(TradingContext);
  if (!context) {
    throw new Error('useTrading must be used within a TradingProvider');
  }
  return context;
};
