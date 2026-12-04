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
        <div className="flex-1 min-w-0 bg-[#1A1C19] rounded-[20px] border border-[#424840]/60 shadow-md flex items-center overflow-hidden h-[52px]">
          {/* Left: NSE Live Pulse Tag */}
          <div className="bg-[#242722] border-r border-[#424840]/50 px-3.5 h-full flex items-center gap-2 shrink-0 z-10 shadow-sm">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#AAD1A3] opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-[#5A7D56]"></span>
            </span>
            <span className="text-[11px] font-bold text-[#D4E4CE] tracking-wider uppercase font-aurelia-mono">
              NSE LIVE
            </span>
          </div>

          {/* Center: Moving Stock Ticker Track */}
          <div className="flex-1 overflow-hidden relative h-full flex items-center">
            {/* Subtle gradient edge fades */}
            <div className="absolute left-0 top-0 bottom-0 w-8 bg-gradient-to-r from-[#1A1C19] to-transparent z-10 pointer-events-none" />
            <div className="absolute right-0 top-0 bottom-0 w-8 bg-gradient-to-l from-[#1A1C19] to-transparent z-10 pointer-events-none" />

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
                    <span className="font-aurelia-mono font-bold text-xs text-[#F1F1EB] group-hover:text-[#AAD1A3] transition">
                      {cleanSym}
                    </span>
                    <span className="font-aurelia-mono font-semibold text-xs text-[#E2E3DD]">
                      ₹{stock.price.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </span>
                    <span
                      className={`font-aurelia-mono text-[11px] font-semibold flex items-center gap-0.5 px-1.5 py-0.5 rounded ${
                        isPositive ? 'text-[#AAD1A3] bg-[#42643F]/35' : 'text-[#FFB4AB] bg-[#93000A]/45'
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
          <div className="bg-[#242722] border-l border-[#424840]/50 px-2.5 h-full flex items-center gap-2 shrink-0 z-10">
            <div className="flex items-center bg-[#2F312D] px-2.5 py-1 rounded-xl border border-[#424840]/70 text-xs">
              <Layers className="w-3.5 h-3.5 text-[#AAD1A3] mr-1.5 hidden md:inline" />
              <select
                value={activePortfolioId}
                onChange={(e) => setActivePortfolioId(e.target.value)}
                disabled={portfolios.length === 0}
                className="bg-transparent font-aurelia-mono font-semibold text-[#F1F1EB] pr-1 focus:outline-none cursor-pointer text-xs disabled:opacity-60"
                title="Select Active Portfolio"
              >
                {portfolios.length === 0 ? (
                  <option value="" className="bg-[#1A1C19] text-[#C2C8BD]">
                    No Portfolio Yet
                  </option>
                ) : (
                  portfolios.map((p) => (
                    <option key={p.id} value={p.id} className="bg-[#1A1C19] text-white">
                      {p.name} (₹{p.totalValue.toLocaleString('en-IN', { maximumFractionDigits: 0 })})
                    </option>
                  ))
                )}
              </select>
            </div>

            <button
              onClick={() => refreshBackendData()}
              className="w-7 h-7 rounded-xl bg-[#2F312D] hover:bg-[#42643F] text-[#C2C8BD] hover:text-white flex items-center justify-center transition border border-[#424840]/70 cursor-pointer"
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
            className="w-[52px] h-[52px] rounded-2xl bg-white/95 hover:bg-white border border-[#C2C8BD] hover:border-[#42643F] flex items-center justify-center shadow-sm hover:shadow-md transition-all duration-200 cursor-pointer"
            title="Trading Wallet — Click to Add Funds & Manage Balance"
            aria-label="Trading Wallet"
          >
            {/* Custom Wallet App Icon */}
            <CustomWalletIcon size={40} className="group-hover:scale-110 transition-transform duration-200" />
          </button>

          {/* Smooth Hover Popover Card */}
          <div className="absolute right-0 top-[58px] z-50 w-52 p-3 bg-[#1A1C19]/95 backdrop-blur-md text-white rounded-2xl shadow-2xl border border-[#424840]/70 opacity-0 invisible group-hover:opacity-100 group-hover:visible translate-y-1 group-hover:translate-y-0 transition-all duration-200 pointer-events-none select-none">
            {/* Upward caret pointer */}
            <div className="absolute -top-1.5 right-5 w-3 h-3 bg-[#1A1C19] border-t border-l border-[#424840]/70 rotate-45" />

            <div className="flex items-center justify-between pb-1.5 border-b border-[#424840]/50">
              <div className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#AAD1A3] animate-pulse"></span>
                <span className="text-[10px] font-bold text-[#C2C8BD] uppercase tracking-wider font-aurelia-mono">
                  Trading Wallet
                </span>
              </div>
              <span className="text-[9px] font-aurelia-mono text-[#D4E4CE] font-bold bg-[#42643F]/45 px-1.5 py-0.5 rounded border border-[#5A7D56]/40">
                INR (₹)
              </span>
            </div>

            <div className="mt-2">
              <span className="text-[10px] text-[#C2C8BD] block">Available Cash</span>
              <div className="text-xl font-bold font-aurelia-mono text-white tracking-tight mt-0.5">
                ₹{walletBalance.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>

            <div className="mt-2.5 pt-2 border-t border-[#424840]/50 flex items-center justify-between text-[11px] text-[#D4E4CE] font-medium">
              <span>Click icon to Deposit</span>
              <span className="px-1.5 py-0.5 rounded bg-[#42643F]/55 text-[#F6FFEF] font-bold text-[10px]">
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
