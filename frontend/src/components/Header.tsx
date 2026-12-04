import React, { useMemo, useState } from 'react';
import { TrendingUp, TrendingDown, RefreshCw, Layers } from 'lucide-react';
import { useTrading } from '../TradingContext';
import { WalletModal } from './WalletModal';
import { CustomWalletIcon } from './CustomWalletIcon';

export const Header: React.FC = () => {
  const {
    stocks,
    setSelectedStock,
    portfolios,
    activePortfolioId,
    setActivePortfolioId,
    refreshBackendData,
    walletBalance,
  } = useTrading();

  const [showWalletModal, setShowWalletModal] = useState<boolean>(false);

  // Duplicate stocks to create a continuous, seamless infinite loop
  const tickerStocks = useMemo(() => {
    if (!stocks || stocks.length === 0) return [];
    return [...stocks, ...stocks];
  }, [stocks]);

  return (
    <>
      <header className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pb-3.5 select-none w-full">
        {/* 1. SEPARATE Real-Time Moving Stock Exchange Ticker Tape Bar */}
        <div className="flex-1 min-w-0 bg-[#0B1120] rounded-2xl border border-slate-800 shadow-lg flex items-center overflow-hidden h-[52px]">
          {/* Left: NSE Live Pulse Tag */}
          <div className="bg-slate-900/90 border-r border-slate-800 px-3.5 h-full flex items-center gap-2 shrink-0 z-10 shadow-sm">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
            </span>
            <span className="text-[11px] font-black text-emerald-400 tracking-wider uppercase font-mono">
              NSE LIVE
            </span>
          </div>

          {/* Center: Moving Stock Ticker Track */}
          <div className="flex-1 overflow-hidden relative h-full flex items-center">
            {/* Subtle gradient edge fades */}
            <div className="absolute left-0 top-0 bottom-0 w-8 bg-gradient-to-r from-[#0B1120] to-transparent z-10 pointer-events-none" />
            <div className="absolute right-0 top-0 bottom-0 w-8 bg-gradient-to-l from-[#0B1120] to-transparent z-10 pointer-events-none" />

            <div className="animate-ticker-tape flex items-center gap-6 whitespace-nowrap cursor-pointer">
              {tickerStocks.map((stock, idx) => {
                const isPositive = stock.changePercent >= 0;
                const cleanSym = stock.symbol.replace('.NS', '').replace('.BO', '');
                return (
                  <button
                    key={`${stock.symbol}-${idx}`}
                    type="button"
                    onClick={() => setSelectedStock(stock)}
                    className="flex items-center gap-2.5 py-1 px-2.5 rounded-xl hover:bg-white/10 transition group shrink-0"
                    title={`Click to inspect ${stock.name} (${stock.symbol})`}
                  >
                    <span className="font-mono font-bold text-xs text-white group-hover:text-emerald-400 transition">
                      {cleanSym}
                    </span>
                    <span className="font-mono font-bold text-xs text-slate-200">
                      ₹{stock.price.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </span>
                    <span
                      className={`font-mono text-[11px] font-bold flex items-center gap-0.5 px-1.5 py-0.5 rounded ${
                        isPositive ? 'text-emerald-400 bg-emerald-950/60' : 'text-rose-400 bg-rose-950/60'
                      }`}
                    >
                      {isPositive ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                      {isPositive ? `+${stock.changePercent}%` : `${stock.changePercent}%`}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right: Compact Portfolio Selector & Refresh Controls inside the bar */}
          <div className="bg-slate-900/90 border-l border-slate-800 px-2.5 h-full flex items-center gap-2 shrink-0 z-10">
            <div className="flex items-center bg-slate-800/80 px-2 py-1 rounded-xl border border-slate-700/80 text-xs">
              <Layers className="w-3.5 h-3.5 text-slate-400 mr-1.5 hidden md:inline" />
              <select
                value={activePortfolioId}
                onChange={(e) => setActivePortfolioId(e.target.value)}
                disabled={portfolios.length === 0}
                className="bg-transparent font-mono font-bold text-slate-200 pr-1 focus:outline-none cursor-pointer text-xs disabled:opacity-60"
                title="Select Active Portfolio"
              >
                {portfolios.length === 0 ? (
                  <option value="" className="bg-slate-900 text-slate-300">
                    No Portfolio Yet
                  </option>
                ) : (
                  portfolios.map((p) => (
                    <option key={p.id} value={p.id} className="bg-slate-900 text-white">
                      {p.name} (₹{p.totalValue.toLocaleString('en-IN', { maximumFractionDigits: 0 })})
                    </option>
                  ))
                )}
              </select>
            </div>

            <button
              onClick={() => refreshBackendData()}
              className="w-7 h-7 rounded-xl bg-slate-800/80 hover:bg-slate-700 text-slate-400 hover:text-white flex items-center justify-center transition border border-slate-700/80 cursor-pointer"
              title="Refresh Live Quotes & Holdings"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* 2. SEPARATE STANDALONE WALLET ICON ONLY ON THE TOP RIGHT-MOST CORNER */}
        <div className="shrink-0 relative group">
          <button
            type="button"
            onClick={() => setShowWalletModal(true)}
            className="w-[52px] h-[52px] rounded-2xl bg-white hover:bg-slate-50 border border-[#CBD5E1] hover:border-emerald-500 flex items-center justify-center shadow-sm hover:shadow-md transition-all duration-200 cursor-pointer"
            title="Trading Wallet — Click to Add Funds & Manage Balance"
            aria-label="Trading Wallet"
          >
            {/* Custom Dribbble Wallet App Icon Only */}
            <CustomWalletIcon size={40} className="group-hover:scale-110 transition-transform duration-200" />
          </button>

          {/* Smooth Hover Popover Card */}
          <div className="absolute right-0 top-[58px] z-50 w-52 p-3 bg-slate-950/95 backdrop-blur-md text-white rounded-2xl shadow-2xl border border-slate-800 opacity-0 invisible group-hover:opacity-100 group-hover:visible translate-y-1 group-hover:translate-y-0 transition-all duration-200 pointer-events-none select-none">
            {/* Upward caret pointer */}
            <div className="absolute -top-1.5 right-5 w-3 h-3 bg-slate-950 border-t border-l border-slate-800 rotate-45" />

            <div className="flex items-center justify-between pb-1.5 border-b border-slate-800/80">
              <div className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider font-mono">
                  Trading Wallet
                </span>
              </div>
              <span className="text-[9px] font-mono text-emerald-400 font-bold bg-emerald-950/80 px-1.5 py-0.5 rounded border border-emerald-500/30">
                INR (₹)
              </span>
            </div>

            <div className="mt-2">
              <span className="text-[10px] text-slate-400 block font-sans">Available Cash</span>
              <div className="text-xl font-extrabold font-mono text-white tracking-tight mt-0.5">
                ₹{walletBalance.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>

            <div className="mt-2.5 pt-2 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-emerald-400 font-medium font-sans">
              <span>Click icon to Deposit</span>
              <span className="px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-bold text-[10px]">
                + Add
              </span>
            </div>
          </div>
        </div>
      </header>

      {/* Wallet Deposit & Portfolio Funding Modal */}
      <WalletModal isOpen={showWalletModal} onClose={() => setShowWalletModal(false)} />
    </>
  );
};
