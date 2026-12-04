import React, { useEffect, useState } from 'react';
import {
  X,
  TrendingUp,
  TrendingDown,
  Plus,
  Check,
  AlertCircle,
} from 'lucide-react';
import { Stock } from '../types';
import { useTrading } from '../TradingContext';
import { apiFetch } from '../api/client';
import { AnalystPredictionCard } from './AnalystPredictionCard';

export const StockDetailsModal: React.FC<{ stock: Stock; onClose: () => void }> = ({ stock, onClose }) => {
  const {
    buckets,
    addStockToBucket,
    executeCustomTrade,
    activePortfolio,
    signals,
  } = useTrading();

  const [liveStock, setLiveStock] = useState<Stock>(stock);
  const [loadingProfile, setLoadingProfile] = useState<boolean>(true);
  const [orderAction, setOrderAction] = useState<'BUY' | 'SELL'>('BUY');
  const [orderQty, setOrderQty] = useState<number>(5);
  const [selectedBucketId, setSelectedBucketId] = useState<string>(buckets[0]?.id || '');
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [bucketAdded, setBucketAdded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLiveStock(stock);
    setLoadingProfile(true);
    apiFetch(`/api/v1/realtime/profile/${encodeURIComponent(stock.symbol)}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((payload) => {
        if (cancelled || !payload?.success || !payload?.data) return;
        const p = payload.data;
        setLiveStock((prev) => ({
          ...prev,
          name: p.name || prev.name,
          sector: p.sector || prev.sector,
          price: Number(p.price || prev.price),
          change24h: p.change24h !== undefined ? Number(p.change24h) : prev.change24h,
          changePercent: p.changePercent !== undefined ? Number(p.changePercent) : prev.changePercent,
          isUp: p.isUp !== undefined ? Boolean(p.isUp) : prev.isUp,
          marketCap: p.marketCap || prev.marketCap,
          peRatio: p.peRatio !== null && p.peRatio !== undefined ? Number(p.peRatio) : prev.peRatio,
          high52w: p.high52w !== null && p.high52w !== undefined ? Number(p.high52w) : prev.high52w,
          low52w: p.low52w !== null && p.low52w !== undefined ? Number(p.low52w) : prev.low52w,
          history: Array.isArray(p.history) && p.history.length > 0 ? p.history : prev.history,
          indicators: p.indicators ? { ...prev.indicators, ...p.indicators } : prev.indicators,
        }));
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoadingProfile(false);
      });
    return () => {
      cancelled = true;
    };
  }, [stock]);

  const matchedSignal = signals.find((s) => s.symbol === liveStock.symbol);
  const existingHolding = activePortfolio?.holdings.find((h) => h.symbol === liveStock.symbol);

  const handleExecute = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await executeCustomTrade({
      symbol: liveStock.symbol,
      action: orderAction,
      quantity: orderQty,
      price: liveStock.price,
      slippageBps: 3,
      feeRatePercent: 0.05,
    });

    if (res.success) {
      setFeedback({ type: 'success', message: res.message });
      setTimeout(() => setFeedback(null), 4000);
    } else {
      setFeedback({ type: 'error', message: res.message });
      setTimeout(() => setFeedback(null), 4000);
    }
  };

  const handleAddToBucket = () => {
    if (!selectedBucketId) return;
    addStockToBucket(selectedBucketId, liveStock.symbol);
    setBucketAdded(true);
    setTimeout(() => setBucketAdded(false), 2500);
  };

  const closes = liveStock.history.map((h) => h.close);
  const minClose = (closes.length > 0 ? Math.min(...closes) : liveStock.price) * 0.98;
  const maxClose = (closes.length > 0 ? Math.max(...closes) : liveStock.price) * 1.02;

  const svgPoints = liveStock.history
    .map((h, idx) => {
      const denom = Math.max(1, liveStock.history.length - 1);
      const span = Math.max(0.01, maxClose - minClose);
      const x = 30 + (idx / denom) * 440;
      const y = 140 - ((h.close - minClose) / span) * 110;
      return `${idx === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-white rounded-[32px] w-full max-w-5xl max-h-[90vh] overflow-y-auto p-6 sm:p-7 shadow-2xl border border-[#CBD5E1] relative animate-in fade-in zoom-in-95 duration-150">
        <div className="flex justify-between items-start pb-4 border-b border-slate-100">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-black text-white flex items-center justify-center font-bold text-sm tracking-wider">
              {stock.symbol.slice(0, 3)}
            </div>
              <div>
              <div className="flex items-center gap-2">
                <h3 className="text-xl font-bold text-slate-900">{liveStock.symbol}</h3>
                <span className="text-xs font-mono bg-slate-100 text-slate-600 px-2 py-0.5 rounded-md">
                  {liveStock.exchange} • {liveStock.sector}
                </span>
                {loadingProfile && (
                  <span className="text-[10px] font-mono text-sky-700 bg-sky-50 px-2 py-0.5 rounded-full">
                    Syncing Live...
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500 mt-0.5">{liveStock.name}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right">
              <div className="text-2xl font-bold font-mono text-slate-900">
                ₹{liveStock.price.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </div>
              <div
                className={`text-xs font-semibold flex items-center justify-end gap-1 ${
                  liveStock.isUp ? 'text-emerald-600' : 'text-rose-600'
                }`}
              >
                {liveStock.isUp ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                {liveStock.isUp ? '+' : ''}₹{liveStock.change24h.toFixed(2)} ({liveStock.changePercent > 0 ? '+' : ''}
                {liveStock.changePercent}%)
              </div>
            </div>
            <button
              onClick={onClose}
              className="w-9 h-9 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center transition"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mt-6">
          <div className="lg:col-span-7 space-y-5">
            <div className="bg-[#F8FAFC] rounded-2xl p-4 border border-slate-200/80">
              <div className="flex justify-between items-center mb-2">
                <span className="text-xs font-bold text-slate-700">Historical Price Trend (Last 30 Days)</span>
                <span className="text-[11px] font-mono text-slate-400">Daily Close • Yahoo Finance Live</span>
              </div>
              <svg className="w-full h-36 overflow-visible" viewBox="0 0 500 150">
                <line x1="20" y1="30" x2="480" y2="30" stroke="#E2E8F0" strokeDasharray="3 3" />
                <line x1="20" y1="80" x2="480" y2="80" stroke="#E2E8F0" strokeDasharray="3 3" />
                <line x1="20" y1="130" x2="480" y2="130" stroke="#E2E8F0" strokeDasharray="3 3" />
                <path
                  d={svgPoints}
                  fill="none"
                  stroke={liveStock.isUp ? '#00C087' : '#F43F5E'}
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <div className="flex justify-between text-[10px] font-mono text-slate-400 pt-1 border-t border-slate-200">
                <span>{liveStock.history[0]?.date}</span>
                <span>{liveStock.history[Math.floor(liveStock.history.length / 2)]?.date}</span>
                <span>{liveStock.history[liveStock.history.length - 1]?.date}</span>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
              <div className="bg-[#F3F6FA] p-3 rounded-xl border border-slate-200">
                <span className="text-slate-400 block text-[10px]">Market Cap</span>
                <span className="font-bold text-slate-800">{liveStock.marketCap}</span>
              </div>
              <div className="bg-[#F3F6FA] p-3 rounded-xl border border-slate-200">
                <span className="text-slate-400 block text-[10px]">P/E Ratio</span>
                <span className="font-bold text-slate-800">{liveStock.peRatio}x</span>
              </div>
              <div className="bg-[#F3F6FA] p-3 rounded-xl border border-slate-200">
                <span className="text-slate-400 block text-[10px]">52W High</span>
                <span className="font-bold text-slate-800">₹{liveStock.high52w.toLocaleString()}</span>
              </div>
              <div className="bg-[#F3F6FA] p-3 rounded-xl border border-slate-200">
                <span className="text-slate-400 block text-[10px]">52W Low</span>
                <span className="font-bold text-slate-800">₹{liveStock.low52w.toLocaleString()}</span>
              </div>
            </div>

            <div className="bg-[#F3F6FA] p-4 rounded-2xl border border-slate-200">
              <h4 className="text-xs font-bold text-slate-800 mb-2 font-mono">Technical Oscillators</h4>
              <div className="grid grid-cols-3 gap-3 text-xs font-mono">
                <div>
                  <span className="text-slate-400 block text-[10px]">RSI (14)</span>
                  <span
                    className={`font-bold ${
                      liveStock.indicators.rsi14 > 70
                        ? 'text-amber-600'
                        : liveStock.indicators.rsi14 < 30
                        ? 'text-emerald-600'
                        : 'text-slate-800'
                    }`}
                  >
                    {liveStock.indicators.rsi14.toFixed(1)}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">MACD Line</span>
                  <span className="font-bold text-slate-800">{liveStock.indicators.macd.toFixed(2)}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Bollinger Band</span>
                  <span className="font-bold text-slate-800">
                    ₹{liveStock.indicators.bollingerLower} - ₹{liveStock.indicators.bollingerUpper}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-3 bg-slate-50 p-3 rounded-2xl border border-slate-200">
              <span className="text-xs font-semibold text-slate-700 whitespace-nowrap">Add to Bucket:</span>
              <select
                value={selectedBucketId}
                onChange={(e) => setSelectedBucketId(e.target.value)}
                className="bg-white border border-slate-200 text-xs rounded-xl px-3 py-1.5 font-medium text-slate-800 flex-1 focus:outline-none focus:ring-1 focus:ring-black"
              >
                {buckets.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.symbols.length} stocks)
                  </option>
                ))}
              </select>
              <button
                onClick={handleAddToBucket}
                disabled={bucketAdded}
                className="px-4 py-1.5 rounded-xl bg-black text-white text-xs font-bold hover:bg-slate-800 transition flex items-center gap-1.5"
              >
                {bucketAdded ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Plus className="w-3.5 h-3.5" />}
                <span>{bucketAdded ? 'Added' : 'Save'}</span>
              </button>
            </div>
          </div>

          <div className="lg:col-span-5 flex flex-col justify-between space-y-4">
            {matchedSignal && (
              <div className="p-4 rounded-2xl bg-[#EFF6FA] border border-[#DEECF4]">
                <div className="flex justify-between items-center mb-1">
                  <span className="text-[10px] font-mono font-bold text-sky-800 uppercase tracking-wider">
                    Strategy Signal
                  </span>
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                      matchedSignal.action === 'BUY'
                        ? 'bg-emerald-100 text-emerald-800'
                        : matchedSignal.action === 'SELL'
                        ? 'bg-rose-100 text-rose-800'
                        : 'bg-slate-200 text-slate-700'
                    }`}
                  >
                    {matchedSignal.action} ({(matchedSignal.confidence * 100).toFixed(0)}% conf)
                  </span>
                </div>
                <p className="text-xs text-slate-600 mt-1">{matchedSignal.rationale}</p>
                <div className="mt-2 text-[11px] font-mono text-slate-500">
                  Target: <strong>₹{matchedSignal.targetPrice}</strong> • Stop Loss: <strong>₹{matchedSignal.stopLoss}</strong>
                </div>
              </div>
            )}

            <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-xs font-mono">
              <span className="text-slate-400 block text-[10px]">
                {activePortfolio ? `Current Holding in ${activePortfolio.name}` : 'No Active Portfolio'}
              </span>
              {existingHolding ? (
                <div className="mt-1 flex justify-between items-baseline">
                  <span className="font-bold text-slate-800">
                    {existingHolding.shares} shares @ ₹{existingHolding.averagePrice}
                  </span>
                  <span
                    className={`font-semibold ${
                      existingHolding.unrealizedPnL >= 0 ? 'text-emerald-600' : 'text-rose-600'
                    }`}
                  >
                    {existingHolding.unrealizedPnL >= 0 ? '+' : ''}₹{existingHolding.unrealizedPnL.toFixed(2)}
                  </span>
                </div>
              ) : (
                <span className="text-slate-500 italic mt-1 block">
                  {activePortfolio ? '0 shares held in active portfolio' : 'Create a portfolio first to place simulated trades'}
                </span>
              )}
            </div>

            <form onSubmit={handleExecute} className="p-5 rounded-3xl bg-[#F3F6FA] border border-slate-200 space-y-4">
              <div className="flex justify-between items-center">
                <h4 className="text-xs font-bold text-slate-800">Simulated Order Ticket</h4>
                <span className="text-[10px] font-mono bg-white px-2 py-0.5 rounded text-slate-500">
                  Virtual Cash: ₹{(activePortfolio?.cash ?? 0).toLocaleString('en-IN')}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 bg-slate-200/70 p-1 rounded-2xl">
                <button
                  type="button"
                  onClick={() => setOrderAction('BUY')}
                  className={`py-2 rounded-xl text-xs font-bold transition ${
                    orderAction === 'BUY' ? 'bg-black text-white shadow-sm' : 'text-slate-600'
                  }`}
                >
                  BUY
                </button>
                <button
                  type="button"
                  onClick={() => setOrderAction('SELL')}
                  className={`py-2 rounded-xl text-xs font-bold transition ${
                    orderAction === 'SELL' ? 'bg-black text-white shadow-sm' : 'text-slate-600'
                  }`}
                >
                  SELL
                </button>
              </div>

              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1 font-mono">
                  Order Quantity (Shares)
                </label>
                <input
                  type="number"
                  min="1"
                  max="1000"
                  value={orderQty}
                  onChange={(e) => setOrderQty(Math.max(1, parseInt(e.target.value) || 1))}
                  className="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-xs font-mono font-bold text-slate-800 focus:outline-none focus:ring-1 focus:ring-black"
                />
              </div>

              <div className="space-y-1.5 text-[11px] font-mono text-slate-500 pt-2 border-t border-slate-200">
                <div className="flex justify-between">
                  <span>Est. Notional:</span>
                  <span className="font-semibold text-slate-800">
                    ₹{(orderQty * liveStock.price).toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Slippage (3 bps):</span>
                  <span>~₹{((orderQty * liveStock.price * 3) / 10000).toFixed(2)}</span>
                </div>
                <div className="flex justify-between">
                  <span>Sim Fee (5 bps):</span>
                  <span>~₹{((orderQty * liveStock.price * 0.05) / 100).toFixed(2)}</span>
                </div>
              </div>

              {feedback && (
                <div
                  className={`p-2.5 rounded-xl text-xs font-mono flex items-center gap-2 ${
                    feedback.type === 'success'
                      ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                      : 'bg-rose-50 text-rose-800 border border-rose-200'
                  }`}
                >
                  {feedback.type === 'success' ? (
                    <Check className="w-4 h-4 shrink-0 text-emerald-600" />
                  ) : (
                    <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
                  )}
                  <span>{feedback.message}</span>
                </div>
              )}

              <button
                type="submit"
                disabled={!activePortfolio}
                className={`w-full py-3 rounded-full text-white text-xs font-bold transition shadow-md disabled:opacity-50 disabled:cursor-not-allowed ${
                  orderAction === 'BUY'
                    ? 'bg-black hover:bg-slate-800'
                    : 'bg-rose-600 hover:bg-rose-700'
                }`}
              >
                {activePortfolio ? `Execute Simulated ${orderAction} Order` : 'Create a Portfolio to Trade'}
              </button>
            </form>

            <AnalystPredictionCard symbol={stock.symbol} compact />
          </div>
        </div>
      </div>
    </div>
  );
};
