import React, { useState } from 'react';
import {
  ArrowDownLeft,
  ArrowUpRight,
  Plus,
  MoreHorizontal,
  Cpu,
  Layers,
  Zap,
  PieChart,
  Activity,
  ArrowRight,
  RefreshCw,
} from 'lucide-react';
import { useTrading } from '../TradingContext';
import { LiveStockChartDashboard } from './LiveStockChartDashboard';
import { AnalystPredictionCard } from './AnalystPredictionCard';
import { CreateBucketModal } from './CreateBucketModal';

export const OverviewView: React.FC = () => {
  const {
    portfolios,
    buckets,
    activePortfolio,
    setActivePortfolioId,
    executePolicyRebalance,
    deleteBucket,
    stocks,
    setSelectedStock,
    setActiveTab,
  } = useTrading();
  const [chartSymbol, setChartSymbol] = useState<string>('RELIANCE.NS');
  const [isRebalancing, setIsRebalancing] = useState(false);
  const [rebalanceFeedback, setRebalanceFeedback] = useState<string | null>(null);
  const [showCreateBucketModal, setShowCreateBucketModal] = useState(false);

  const handleQuickRebalance = async () => {
    if (!activePortfolio || isRebalancing) return;
    setIsRebalancing(true);
    setRebalanceFeedback(null);
    try {
      const res = await executePolicyRebalance(activePortfolio.id, 'TARGET');
      setRebalanceFeedback(res.message);
      setTimeout(() => setRebalanceFeedback(null), 5000);
    } finally {
      setIsRebalancing(false);
    }
  };

  const renderSparkline = (points: string, isUp: boolean) => (
    <svg className="w-16 h-6 overflow-visible" viewBox="0 0 80 28" fill="none">
      <path
        d={points}
        stroke={isUp ? '#117A37' : '#C81E1E'}
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );

  const buildSparklinePath = (stock?: { history?: { close: number }[] }) => {
    const closes = (stock?.history || []).slice(-12).map((h) => h.close).filter((v) => v > 0);
    if (closes.length < 2) return 'M2,14 L78,14';
    const min = Math.min(...closes);
    const max = Math.max(...closes);
    const span = max - min || 1;
    return closes
      .map((c, i) => {
        const x = 2 + (i / (closes.length - 1)) * 76;
        const y = 24 - ((c - min) / span) * 20;
        return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');
  };

  // Top 4 liquid benchmark stocks for watchlist
  const watchlistItems = [
    {
      stock: stocks.find((s) => s.symbol === 'RELIANCE.NS' || s.symbol === 'RELIANCE') || stocks[0],
      name: 'Reliance Industries',
      sub: 'RELIANCE • Energy',
      icon: Cpu,
      color: 'bg-[#F7931A] text-white',
    },
    {
      stock: stocks.find((s) => s.symbol === 'TCS.NS' || s.symbol === 'TCS') || stocks[1],
      name: 'Tata Consultancy',
      sub: 'TCS • Technology',
      icon: Layers,
      color: 'bg-[#627EEA] text-white',
    },
    {
      stock: stocks.find((s) => s.symbol === 'INFY.NS' || s.symbol === 'INFY') || stocks[2],
      name: 'Infosys Limited',
      sub: 'INFY • Software',
      icon: Zap,
      color: 'bg-[#345D9D] text-white',
    },
    {
      stock: stocks.find((s) => s.symbol === 'ICICIBANK.NS' || s.symbol === 'ICICIBANK') || stocks[3],
      name: 'ICICI Bank',
      sub: 'ICICIBANK • Banking',
      icon: Cpu,
      color: 'bg-[#1A1C19] text-white',
    },
  ].map((item) => ({ ...item, points: buildSparklinePath(item.stock) }));

  const investedValue = activePortfolio ? Math.max(0, activePortfolio.totalValue - activePortfolio.cash) : 0;
  const cashPercent = activePortfolio && activePortfolio.totalValue > 0 ? Math.round((activePortfolio.cash / activePortfolio.totalValue) * 100) : (activePortfolio ? 100 : 0);
  const investedPercent = activePortfolio ? 100 - cashPercent : 0;

  return (
    <div className="flex flex-col gap-6">
      {/* Top Row: 3 High-Value Institutional Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Card 1: Total Portfolio NAV & PnL */}
        <div className="hero-card-gradient rounded-[26px] p-5 sm:p-6 flex flex-col justify-between border border-[#CBD5E1] relative overflow-hidden shadow-sm min-h-[230px]">
          {activePortfolio ? (
            <>
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className="text-xs font-semibold text-slate-500 tracking-wide uppercase shrink-0">
                      Portfolio Valuation
                    </span>
                    <select
                      value={activePortfolio.id}
                      onChange={(e) => setActivePortfolioId(e.target.value)}
                      aria-label="Select portfolio for valuation"
                      className="text-[11px] font-bold uppercase tracking-wide bg-white/80 hover:bg-white border border-slate-200 rounded-lg px-2 py-0.5 text-slate-800 cursor-pointer max-w-[140px] truncate outline-none"
                    >
                      {portfolios.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  {activePortfolio.holdings.length > 0 ? (
                    <span className="text-[10px] font-mono bg-emerald-50 text-emerald-800 px-2 py-0.5 rounded-full font-bold border border-emerald-200 inline-flex items-center gap-1 shrink-0">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                      Live NAV
                    </span>
                  ) : (
                    <span className="text-[10px] font-mono bg-amber-50 text-amber-800 px-2 py-0.5 rounded-full font-bold border border-amber-200 shrink-0">
                      Uninvested Cash
                    </span>
                  )}
                </div>
                <div className="text-3xl sm:text-4xl font-extrabold text-slate-900 mt-2 font-mono tracking-tight">
                  ₹{activePortfolio.totalValue.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
                <div className="text-xs font-medium text-slate-600 mt-1.5 flex flex-wrap items-center gap-1.5">
                  <span className={activePortfolio.totalPnL >= 0 ? 'text-emerald-600 font-bold' : 'text-rose-600 font-bold'}>
                    {activePortfolio.totalPnL >= 0 ? '+' : ''}₹{activePortfolio.totalPnL.toLocaleString('en-IN', { maximumFractionDigits: 2 })} ({activePortfolio.totalPnLPercent > 0 ? '+' : ''}
                    {activePortfolio.totalPnLPercent}%)
                  </span>
                  <span>vs ₹{activePortfolio.initialCapital.toLocaleString('en-IN')} Seed</span>
                  {activePortfolio.holdings.length === 0 && (
                    <span className="text-[11px] text-slate-500 block w-full mt-0.5">
                      100% idle cash — click Rebalance or Orders to invest and track live P&amp;L.
                    </span>
                  )}
                </div>
                {rebalanceFeedback && (
                  <div className="mt-2 text-[11px] font-medium text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg px-2.5 py-1">
                    {rebalanceFeedback}
                  </div>
                )}
              </div>

              <div className="mt-4 flex items-center gap-2.5">
                <button
                  onClick={handleQuickRebalance}
                  disabled={isRebalancing}
                  title="Deploy cash or rebalance portfolio to live target weights"
                  className="flex-1 py-2 px-3 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-800 text-xs font-bold transition flex items-center justify-center gap-1.5 shadow-xs cursor-pointer disabled:opacity-60"
                >
                  {isRebalancing ? (
                    <RefreshCw className="w-3.5 h-3.5 text-emerald-600 animate-spin" />
                  ) : (
                    <ArrowDownLeft className="w-3.5 h-3.5 text-emerald-600" />
                  )}
                  <span>{isRebalancing ? 'Deploying...' : activePortfolio.holdings.length === 0 ? 'Deploy & Rebalance' : 'Rebalance'}</span>
                </button>
                <button
                  onClick={() => setActiveTab('paper')}
                  title="Open Paper Trading Console"
                  className="flex-1 py-2 px-3 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-800 text-xs font-bold transition flex items-center justify-center gap-1.5 shadow-xs cursor-pointer"
                >
                  <ArrowUpRight className="w-3.5 h-3.5 text-sky-600" />
                  <span>Orders</span>
                </button>
                <button
                  onClick={() => setActiveTab('portfolios')}
                  title="Create or Manage Portfolios"
                  className="w-9 h-9 rounded-xl bg-black text-white flex items-center justify-center shadow-md hover:scale-105 transition cursor-pointer shrink-0"
                >
                  <Plus className="w-4 h-4" />
                </button>
              </div>
            </>
          ) : (
            <div className="flex flex-col justify-between h-full">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-500 tracking-wide uppercase">
                    Portfolio Valuation
                  </span>
                  <span className="text-[10px] font-mono bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full font-bold border border-slate-200">
                    Empty
                  </span>
                </div>
                <div className="text-xl font-extrabold text-slate-900 mt-3">
                  No Portfolio Created Yet
                </div>
                <p className="text-xs text-slate-500 mt-1.5 leading-relaxed">
                  Create your own custom portfolio to allocate virtual capital, rebalance target weights, and track live NAV.
                </p>
              </div>
              <div className="mt-4">
                <button
                  type="button"
                  onClick={() => setActiveTab('portfolios')}
                  className="w-full py-2.5 px-4 rounded-xl bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md transition flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <Plus className="w-4 h-4" />
                  <span>Create Your First Portfolio</span>
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Card 2: Real Capital Allocation & Holdings */}
        <div className="bg-white rounded-[26px] p-5 sm:p-6 border border-[#CBD5E1] shadow-sm flex flex-col justify-between min-h-[230px]">
          <div>
            <div className="flex items-center justify-between pb-1">
              <h3 className="text-xs font-bold text-slate-800 tracking-wide uppercase flex items-center gap-1.5">
                <PieChart className="w-3.5 h-3.5 text-indigo-500" />
                <span>Capital Deployment</span>
              </h3>
              <span className="text-[11px] font-mono text-slate-500 font-semibold">
                {activePortfolio ? `${activePortfolio.holdings.length} Active ${activePortfolio.holdings.length === 1 ? 'Holding' : 'Holdings'}` : '0 Portfolios'}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 mt-3 font-mono">
              <div className="bg-[#F8FAFC] p-2.5 rounded-xl border border-slate-100">
                <span className="text-[10px] text-slate-400 block font-sans">Cash Reserve</span>
                <span className="text-sm font-extrabold text-slate-900">
                  ₹{(activePortfolio?.cash ?? 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                </span>
                <span className="text-[10px] text-slate-500 block font-sans">{cashPercent}% of NAV</span>
              </div>
              <div className="bg-[#F8FAFC] p-2.5 rounded-xl border border-slate-100">
                <span className="text-[10px] text-slate-400 block font-sans">Invested Assets</span>
                <span className="text-sm font-extrabold text-emerald-600">
                  ₹{investedValue.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                </span>
                <span className="text-[10px] text-slate-500 block font-sans">{investedPercent}% of NAV</span>
              </div>
            </div>

            {/* Visual Allocation Bar */}
            <div className="mt-3">
              <div className="h-2 w-full bg-[#E2E3DD] rounded-full overflow-hidden flex">
                <div style={{ width: `${investedPercent}%` }} className="bg-[#42643F] transition-all duration-300" />
                <div style={{ width: `${cashPercent}%` }} className="bg-[#C2C8BD] transition-all duration-300" />
              </div>
              <div className="flex justify-between text-[10px] font-aurelia-mono text-[#424840] mt-1">
                <span className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#42643F]"></span> Invested ({investedPercent}%)
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#73796F]"></span> Cash ({cashPercent}%)
                </span>
              </div>
            </div>
          </div>

          <div className="pt-2 border-t border-slate-100 flex items-center justify-between">
            <button
              onClick={() => setActiveTab('portfolios')}
              className="text-xs font-bold text-slate-700 hover:text-black flex items-center gap-1 cursor-pointer"
            >
              <span>{activePortfolio ? 'Manage Allocations' : 'Create Portfolio'}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
            <span className="text-[10px] font-mono text-slate-400">NSE Bluechip Model</span>
          </div>
        </div>

        {/* Card 3: Live Market Watchlist */}
        <div className="bg-white rounded-[26px] p-5 border border-[#CBD5E1] flex flex-col justify-between shadow-sm min-h-[230px]">
          <div className="flex items-center justify-between pb-1">
            <h3 className="text-xs font-bold text-slate-800 tracking-wide uppercase flex items-center gap-1.5">
              <Activity className="w-3.5 h-3.5 text-emerald-600" />
              <span>NSE Top Liquid Universe</span>
            </h3>
            <button
              onClick={() => setActiveTab('explore')}
              className="text-slate-400 hover:text-slate-600 cursor-pointer text-xs font-medium"
              title="View All Stocks"
            >
              <MoreHorizontal className="w-4 h-4" />
            </button>
          </div>

          <div className="space-y-1.5 mt-1">
            {watchlistItems.map((item, idx) => {
              const st = item.stock;
              const priceStr = st ? `₹${st.price.toLocaleString('en-IN', { maximumFractionDigits: 2 })}` : '—';
              const isPositive = (st?.changePercent ?? 0) >= 0;
              const changeStr = st ? `${isPositive ? '+' : ''}${st.changePercent}%` : '0.0%';

              return (
                <div
                  key={idx}
                  onClick={() => st && setSelectedStock(st)}
                  className="flex items-center justify-between hover:bg-slate-50 p-1.5 rounded-xl transition cursor-pointer"
                  title="Click to view interactive chart"
                >
                  <div className="flex items-center gap-2">
                    <div className={`w-6 h-6 rounded-lg flex items-center justify-center font-bold text-xs ${item.color}`}>
                      <item.icon className="w-3 h-3" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-slate-800 leading-tight">{item.name}</div>
                      <div className="text-[10px] text-slate-400 font-medium">{item.sub}</div>
                    </div>
                  </div>

                  {renderSparkline(item.points, isPositive)}

                  <div className="text-right">
                    <div className="text-xs font-bold text-slate-800 font-mono">{priceStr}</div>
                    <div
                      className={`text-[10px] font-semibold flex items-center justify-end ${
                        isPositive ? 'text-emerald-600' : 'text-rose-600'
                      }`}
                    >
                      {changeStr}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Live Market Candlestick & AI/Analyst Prediction Row */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-stretch">
        <div className="xl:col-span-8 min-w-0">
          <LiveStockChartDashboard onSymbolChange={setChartSymbol} />
        </div>
        <div className="xl:col-span-4 min-w-0 flex flex-col">
          <AnalystPredictionCard symbol={chartSymbol} />
        </div>
      </div>

      {/* User-Created Stock Buckets Section (No Default Starter Buckets) */}
      <div className="bg-white rounded-[26px] p-5 sm:p-6 border border-[#CBD5E1] shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-[#42643F] text-white flex items-center justify-center shrink-0">
              <Layers className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900 leading-tight">
                Your Stock Buckets
              </h3>
              <p className="text-xs text-slate-500">
                {buckets.length > 0
                  ? `${buckets.length} custom ${buckets.length === 1 ? 'bucket' : 'buckets'} created by your account`
                  : 'Create custom stock baskets to group symbols and launch portfolios'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {buckets.length > 0 && (
              <button
                type="button"
                onClick={() => setActiveTab('buckets')}
                className="px-3.5 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition flex items-center gap-1 cursor-pointer"
              >
                <span>Manage All</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            )}
            <button
              type="button"
              onClick={() => setShowCreateBucketModal(true)}
              className="px-4 py-2 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-sm transition flex items-center gap-1.5 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Create Bucket</span>
            </button>
          </div>
        </div>

        {buckets.length === 0 ? (
          <div className="py-10 text-center flex flex-col items-center justify-center">
            <div className="w-12 h-12 rounded-2xl bg-slate-100 border border-slate-200 flex items-center justify-center text-slate-500 mb-3">
              <Layers className="w-6 h-6" />
            </div>
            <h4 className="text-sm font-bold text-slate-800">No Buckets Created Yet</h4>
            <p className="text-xs text-slate-500 mt-1 max-w-md">
              Default buckets have been removed. Create your first custom stock bucket to see it here on your dashboard.
            </p>
            <button
              type="button"
              onClick={() => setShowCreateBucketModal(true)}
              className="mt-4 px-5 py-2.5 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md transition flex items-center gap-1.5 cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              <span>Create Your First Bucket</span>
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mt-4">
            {buckets.map((bucket) => (
              <div
                key={bucket.id}
                className="rounded-2xl border border-slate-200 bg-[#F8FAFC] p-4 flex flex-col justify-between gap-3 hover:border-slate-300 transition"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div
                        className="w-8 h-8 rounded-xl flex items-center justify-center text-white shrink-0"
                        style={{ backgroundColor: bucket.color || '#00C087' }}
                      >
                        <Layers className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <h4 className="text-xs font-bold text-slate-900 truncate">{bucket.name}</h4>
                        <span className="text-[11px] font-mono text-slate-500">
                          {bucket.symbols.length} {bucket.symbols.length === 1 ? 'Stock' : 'Stocks'}
                        </span>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => deleteBucket(bucket.id)}
                      className="text-xs text-slate-400 hover:text-rose-600 px-1.5 py-0.5 rounded cursor-pointer"
                      title="Delete bucket"
                    >
                      Remove
                    </button>
                  </div>

                  {bucket.description && (
                    <p className="text-[11px] text-slate-600 mt-2 line-clamp-2">{bucket.description}</p>
                  )}

                  <div className="flex flex-wrap gap-1.5 mt-3">
                    {bucket.symbols.map((sym) => {
                      const st = stocks.find((s) => s.symbol === sym);
                      return (
                        <button
                          key={sym}
                          type="button"
                          onClick={() => st && setSelectedStock(st)}
                          className="px-2 py-1 rounded-lg bg-white border border-slate-200 hover:border-slate-400 text-[11px] font-mono font-semibold text-slate-800 flex items-center gap-1 cursor-pointer"
                        >
                          <span>{sym}</span>
                          {st && (
                            <span className={st.isUp ? 'text-emerald-600' : 'text-rose-600'}>
                              ₹{st.price.toFixed(0)}
                            </span>
                          )}
                        </button>
                      );
                    })}
                    {bucket.symbols.length === 0 && (
                      <span className="text-[11px] text-slate-400 italic">No symbols added</span>
                    )}
                  </div>
                </div>

                <div className="pt-2 border-t border-slate-200/80 flex items-center justify-between">
                  <button
                    type="button"
                    onClick={() => setActiveTab('buckets')}
                    className="text-[11px] font-bold text-slate-700 hover:text-black flex items-center gap-1 cursor-pointer"
                  >
                    <span>Open in Buckets</span>
                    <ArrowRight className="w-3 h-3" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <CreateBucketModal
        isOpen={showCreateBucketModal}
        onClose={() => setShowCreateBucketModal(false)}
      />
    </div>
  );
};
