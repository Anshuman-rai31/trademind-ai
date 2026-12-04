import React, { useState, useMemo } from 'react';
import { useTrading } from '../TradingContext';
import { Stock } from '../types';
import { TrendingUp, TrendingDown, Eye, Plus } from 'lucide-react';

export const ExploreStocksView: React.FC = () => {
  const { stocks, setSelectedStock, buckets, addStockToBucket, searchQuery } = useTrading();
  const [selectedSector, setSelectedSector] = useState<string>('ALL');
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const sectors = useMemo(() => {
    const list = Array.from(new Set(stocks.map((s) => s.sector)));
    return ['ALL', ...list];
  }, [stocks]);

  const filteredStocks = useMemo(() => {
    return stocks.filter((s) => {
      const matchesSearch =
        s.symbol.toLowerCase().includes(searchQuery.toLowerCase()) ||
        s.name.toLowerCase().includes(searchQuery.toLowerCase());
      const matchesSector = selectedSector === 'ALL' || s.sector === selectedSector;
      return matchesSearch && matchesSector;
    });
  }, [stocks, searchQuery, selectedSector]);

  const handleQuickAddToBucket = (stock: Stock) => {
    if (buckets.length === 0) {
      setToastMsg('Please create a bucket first in the Stock Buckets tab.');
      setTimeout(() => setToastMsg(null), 3000);
      return;
    }
    const targetBucket = buckets[0];
    addStockToBucket(targetBucket.id, stock.symbol);
    setToastMsg(`Added ${stock.symbol} to "${targetBucket.name}"`);
    setTimeout(() => setToastMsg(null), 3000);
  };

  return (
    <div className="space-y-5 flex flex-col">
      {/* Header & Filter Card */}
      <div className="bg-white p-5 rounded-[24px] border border-[#CBD5E1] shadow-sm flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-base font-bold text-slate-900">Explore Securities Universe</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time simulated market data and technical metrics across leading National Stock Exchange (NSE) equities.
          </p>
        </div>

        {/* Sector Filter Pills */}
        <div className="flex flex-wrap gap-1.5 bg-[#F3F6FA] p-1 rounded-2xl border border-slate-200/80">
          {sectors.map((sec) => (
            <button
              key={sec}
              onClick={() => setSelectedSector(sec)}
              className={`px-3 py-1 rounded-xl text-xs font-semibold transition cursor-pointer ${
                selectedSector === sec
                  ? 'bg-black text-white shadow-sm'
                  : 'text-slate-600 hover:text-black'
              }`}
            >
              {sec}
            </button>
          ))}
        </div>
      </div>

      {toastMsg && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-xl font-mono animate-in fade-in">
          {toastMsg}
        </div>
      )}

      {/* Table Card */}
      <div className="bg-white rounded-[24px] border border-[#CBD5E1] overflow-hidden shadow-sm flex flex-col">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-[#F8FAFC] text-slate-400 uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3.5 px-5">Symbol &amp; Company</th>
                <th className="py-3.5 px-4">Sector</th>
                <th className="py-3.5 px-4">Latest Price</th>
                <th className="py-3.5 px-4">24h Return</th>
                <th className="py-3.5 px-4">Market Cap</th>
                <th className="py-3.5 px-4">P/E Ratio</th>
                <th className="py-3.5 px-4">RSI (14)</th>
                <th className="py-3.5 px-5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredStocks.map((stock) => (
                <tr key={stock.symbol} className="hover:bg-slate-50/80 transition">
                  <td className="py-3 px-5">
                    <div className="flex items-center gap-3">
                      <div className="w-7 h-7 rounded-full bg-slate-900 text-white flex items-center justify-center font-bold text-[10px] shrink-0">
                        {stock.symbol.slice(0, 3)}
                      </div>
                      <div>
                        <div className="font-bold text-slate-900 text-xs font-sans leading-tight">{stock.symbol}</div>
                        <div className="text-[11px] text-slate-400 font-sans leading-tight mt-0.5">{stock.name}</div>
                      </div>
                    </div>
                  </td>
                  <td className="py-3 px-4 text-slate-600 font-sans">{stock.sector}</td>
                  <td className="py-3 px-4 font-bold text-slate-900">
                    ₹{stock.price.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                  <td
                    className={`py-3 px-4 font-bold ${
                      stock.isUp ? 'text-emerald-600' : 'text-rose-600'
                    }`}
                  >
                    <div className="flex items-center gap-1">
                      {stock.isUp ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                      <span>
                        {stock.isUp ? '+' : ''}
                        {stock.changePercent}%
                      </span>
                    </div>
                  </td>
                  <td className="py-3 px-4 text-slate-600">{stock.marketCap}</td>
                  <td className="py-3 px-4 text-slate-600">{stock.peRatio}x</td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        stock.indicators.rsi14 > 65
                          ? 'bg-amber-100 text-amber-800'
                          : stock.indicators.rsi14 < 35
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {stock.indicators.rsi14.toFixed(1)}
                    </span>
                  </td>
                  <td className="py-3 px-5 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={() => setSelectedStock(stock)}
                        className="px-3 py-1 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-semibold flex items-center gap-1 transition cursor-pointer"
                        title="Inspect Stock Details"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Inspect</span>
                      </button>
                      <button
                        onClick={() => handleQuickAddToBucket(stock)}
                        className="px-3 py-1 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-semibold flex items-center gap-1 transition cursor-pointer"
                        title="Add to first Bucket"
                      >
                        <Plus className="w-3.5 h-3.5" />
                        <span>Bucket</span>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}

              {filteredStocks.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-400 font-sans">
                    No securities match your search criteria. Try a different symbol or clear filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="p-3.5 bg-[#F8FAFC] border-t border-[#CBD5E1] flex justify-between items-center text-xs text-slate-500 font-sans">
          <span>Showing {filteredStocks.length} of {stocks.length} equities</span>
          <span className="font-mono text-[11px] text-slate-500">Simulated tick precision: 0.05 INR</span>
        </div>
      </div>
    </div>
  );
};
