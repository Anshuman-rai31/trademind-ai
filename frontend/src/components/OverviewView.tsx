import React, { useState } from 'react';
import {
  ArrowDownLeft,
  ArrowUpRight,
  Plus,
  MoreHorizontal,
  Cpu,
  Layers,
  Zap,
  Wallet,
  PieChart,
  Activity,
  ArrowRight,
} from 'lucide-react';
import { useTrading } from '../TradingContext';
import { LiveStockChartDashboard } from './LiveStockChartDashboard';
import { AnalystPredictionCard } from './AnalystPredictionCard';

export const OverviewView: React.FC = () => {
  const {
    activePortfolio,
    stocks,
    setSelectedStock,
    setActiveTab,
  } = useTrading();
  const [chartSymbol, setChartSymbol] = useState<string>('RELIANCE.NS');

  const renderSparkline = (points: string, isUp: boolean) => (
    <svg className="w-16 h-6 overflow-visible" viewBox="0 0 80 28" fill="none">
      <path
        d={points}
        stroke={isUp ? '#00C087' : '#F43F5E'}
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );

  // Top 4 liquid benchmark stocks for watchlist
  const watchlistItems = [
    {
      stock: stocks.find((s) => s.symbol === 'RELIANCE.NS' || s.symbol === 'RELIANCE') || stocks[0],
      name: 'Reliance Industries',
      sub: 'RELIANCE • Energy',
      icon: Cpu,
      color: 'bg-black text-white',
      points: 'M2,22 C18,18 28,10 42,12 C56,14 66,4 78,2',
    },
    {
      stock: stocks.find((s) => s.symbol === 'TCS.NS' || s.symbol === 'TCS') || stocks[1],
      name: 'Tata Consultancy',
      sub: 'TCS • Technology',
      icon: Layers,
      color: 'bg-[#0284C7] text-white',
      points: 'M2,20 C14,18 30,12 45,14 C58,16 68,6 78,4',
    },
    {
      stock: stocks.find((s) => s.symbol === 'INFY.NS' || s.symbol === 'INFY') || stocks[2],
      name: 'Infosys Limited',
      sub: 'INFY • Software',
      icon: Zap,
      color: 'bg-[#26A17B] text-white',
      points: 'M2,6 C16,10 26,18 40,14 C54,10 64,22 78,20',
    },
    {
      stock: stocks.find((s) => s.symbol === 'ICICIBANK.NS' || s.symbol === 'ICICIBANK') || stocks[3],
      name: 'ICICI Bank',
      sub: 'ICICIBANK • Banking',
      icon: Cpu,
      color: 'bg-[#F7931A] text-white',
      points: 'M2,25 C15,22 28,15 42,12 C56,8 68,5 78,2',
    },
  ];

  const investedValue = Math.max(0, activePortfolio.totalValue - activePortfolio.cash);
  const cashPercent = activePortfolio.totalValue > 0 ? Math.round((activePortfolio.cash / activePortfolio.totalValue) * 100) : 100;
  const investedPercent = 100 - cashPercent;

  return (
    <div className="flex flex-col gap-6">
      {/* Top Row: 3 High-Value Institutional Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Card 1: Total Portfolio NAV & PnL */}
        <div className="hero-card-gradient rounded-[26px] p-5 sm:p-6 flex flex-col justify-between border border-[#CBD5E1] relative overflow-hidden shadow-sm min-h-[230px]">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 tracking-wide uppercase">
                Portfolio Valuation ({activePortfolio.name})
              </span>
              <span className="text-[10px] font-mono bg-emerald-50 text-emerald-800 px-2 py-0.5 rounded-full font-bold border border-emerald-200">
                Live NAV
              </span>
            </div>
            <div className="text-3xl sm:text-4xl font-extrabold text-slate-900 mt-2 font-mono tracking-tight">
              ₹{activePortfolio.totalValue.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="text-xs font-medium text-slate-600 mt-1.5 flex items-center gap-1.5">
              <span className={activePortfolio.totalPnL >= 0 ? 'text-emerald-600 font-bold' : 'text-rose-600 font-bold'}>
                {activePortfolio.totalPnL >= 0 ? '+' : ''}₹{activePortfolio.totalPnL.toLocaleString('en-IN', { maximumFractionDigits: 2 })} ({activePortfolio.totalPnLPercent > 0 ? '+' : ''}
                {activePortfolio.totalPnLPercent}%)
              </span>
              <span>vs ₹{activePortfolio.initialCapital.toLocaleString('en-IN')} Seed</span>
            </div>
          </div>

          <div className="mt-4 flex items-center gap-2.5">
            <button
              onClick={() => setActiveTab('portfolios')}
              title="Configure Basket & Rebalance"
              className="flex-1 py-2 px-3 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-800 text-xs font-bold transition flex items-center justify-center gap-1.5 shadow-xs cursor-pointer"
            >
              <ArrowDownLeft className="w-3.5 h-3.5 text-emerald-600" />
              <span>Rebalance</span>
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
              title="Create New Portfolio"
              className="w-9 h-9 rounded-xl bg-black text-white flex items-center justify-center shadow-md hover:scale-105 transition cursor-pointer shrink-0"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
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
                {activePortfolio.holdings.length} Active {activePortfolio.holdings.length === 1 ? 'Holding' : 'Holdings'}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 mt-3 font-mono">
              <div className="bg-[#F8FAFC] p-2.5 rounded-xl border border-slate-100">
                <span className="text-[10px] text-slate-400 block font-sans">Cash Reserve</span>
                <span className="text-sm font-extrabold text-slate-900">
                  ₹{activePortfolio.cash.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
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
              <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden flex">
                <div style={{ width: `${investedPercent}%` }} className="bg-emerald-500 transition-all duration-300" />
                <div style={{ width: `${cashPercent}%` }} className="bg-slate-300 transition-all duration-300" />
              </div>
              <div className="flex justify-between text-[10px] font-mono text-slate-400 mt-1">
                <span className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> Invested ({investedPercent}%)
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-slate-400"></span> Cash ({cashPercent}%)
                </span>
              </div>
            </div>
          </div>

          <div className="pt-2 border-t border-slate-100 flex items-center justify-between">
            <button
              onClick={() => setActiveTab('portfolios')}
              className="text-xs font-bold text-slate-700 hover:text-black flex items-center gap-1 cursor-pointer"
            >
              <span>Manage Allocations</span>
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
    </div>
  );
};
