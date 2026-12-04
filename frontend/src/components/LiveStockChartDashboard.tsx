import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { apiFetch } from '../api/client';
import {
  TrendingUp,
  TrendingDown,
  RefreshCw,
  BarChart2,
  Calendar,
  Layers,
  Sparkles,
  Search,
  Maximize2,
  Zap,
} from 'lucide-react';
import { useTrading } from '../TradingContext';

interface CandleData {
  timestamp: number;
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

interface ChartResponse {
  symbol: string;
  short_symbol: string;
  name: string;
  price: number;
  previous_close: number | null;
  change: number;
  change_percent: number;
  day_high: number | null;
  day_low: number | null;
  volume: number;
  currency: string;
  exchange: string;
  interval: string;
  range: string;
  candles: CandleData[];
}

const POPULAR_NSE_STOCKS = [
  { symbol: 'RELIANCE.NS', name: 'Reliance Industries Ltd', short: 'RELIANCE', sector: 'Energy & Retail' },
  { symbol: 'TCS.NS', name: 'Tata Consultancy Services', short: 'TCS', sector: 'IT Services' },
  { symbol: 'INFY.NS', name: 'Infosys Limited', short: 'INFY', sector: 'IT Services' },
  { symbol: 'ICICIBANK.NS', name: 'ICICI Bank Ltd', short: 'ICICIBANK', sector: 'Banking' },
  { symbol: 'SBIN.NS', name: 'State Bank of India', short: 'SBIN', sector: 'PSU Banking' },
  { symbol: 'HDFCBANK.NS', name: 'HDFC Bank Ltd', short: 'HDFCBANK', sector: 'Private Banking' },
  { symbol: 'BHARTIARTL.NS', name: 'Bharti Airtel Ltd', short: 'BHARTIARTL', sector: 'Telecom' },
  { symbol: 'ITC.NS', name: 'ITC Limited', short: 'ITC', sector: 'FMCG' },
  { symbol: 'LT.NS', name: 'Larsen & Toubro Ltd', short: 'LT', sector: 'Engineering' },
  { symbol: 'WIPRO.NS', name: 'Wipro Limited', short: 'WIPRO', sector: 'IT Services' },
  { symbol: 'KOTAKBANK.NS', name: 'Kotak Mahindra Bank', short: 'KOTAKBANK', sector: 'Banking' },
  { symbol: 'AXISBANK.NS', name: 'Axis Bank Ltd', short: 'AXISBANK', sector: 'Banking' },
];

const TIMEFRAMES = [
  { label: '1M', interval: '1m', range: '1d' },
  { label: '5M', interval: '5m', range: '1d' },
  { label: '15M', interval: '15m', range: '5d' },
  { label: '1H', interval: '1h', range: '1mo' },
  { label: '1D', interval: '1d', range: '3mo' },
  { label: '1W', interval: '1wk', range: '1y' },
];

interface LiveStockChartDashboardProps {
  onSymbolChange?: (symbol: string) => void;
}

export const LiveStockChartDashboard: React.FC<LiveStockChartDashboardProps> = ({
  onSymbolChange,
}) => {
  const { selectedStock, setSelectedStock, stocks } = useTrading();

  const [activeSymbol, setActiveSymbol] = useState<string>('RELIANCE.NS');
  const [customInput, setCustomInput] = useState<string>('');
  const [activeTf, setActiveTf] = useState<{ label: string; interval: string; range: string }>(TIMEFRAMES[1]);
  const [chartType, setChartType] = useState<'candlestick' | 'area'>('candlestick');
  const [chartData, setChartData] = useState<ChartResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [hoveredCandle, setHoveredCandle] = useState<CandleData | null>(null);
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);
  const [lastRefreshed, setLastRefreshed] = useState<string>('Just now');
  const [feedError, setFeedError] = useState<string | null>(null);

  // Notify parent when active chart symbol changes
  useEffect(() => {
    onSymbolChange?.(activeSymbol);
  }, [activeSymbol, onSymbolChange]);

  // Synchronize when selectedStock in TradingContext changes
  useEffect(() => {
    if (selectedStock?.symbol) {
      const sym = selectedStock.symbol.endsWith('.NS') ? selectedStock.symbol : `${selectedStock.symbol}.NS`;
      if (sym !== activeSymbol) {
        setActiveSymbol(sym);
      }
    }
  }, [selectedStock]);

  const fetchLiveChart = useCallback(async (sym: string, interval: string, range: string) => {
    setIsLoading(true);
    setFeedError(null);
    try {
      const res = await apiFetch(`/api/v1/realtime/chart/${encodeURIComponent(sym)}?interval=${interval}&range=${range}`);
      const payload = await res.json().catch(() => null);
      if (res.ok && payload?.success && payload?.data) {
        setChartData(payload.data);
        setLastRefreshed(new Date().toLocaleTimeString());
      } else {
        setFeedError(payload?.error?.message || 'Unable to load market feed right now.');
      }
    } catch {
      setFeedError('Market feed temporarily unavailable.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Fetch when symbol or timeframe changes
  useEffect(() => {
    fetchLiveChart(activeSymbol, activeTf.interval, activeTf.range);
  }, [activeSymbol, activeTf, fetchLiveChart]);

  // Periodic Auto-refresh
  useEffect(() => {
    if (!autoRefresh) return;
    const intervalId = setInterval(() => {
      fetchLiveChart(activeSymbol, activeTf.interval, activeTf.range);
    }, 6000);
    return () => clearInterval(intervalId);
  }, [autoRefresh, activeSymbol, activeTf, fetchLiveChart]);

  const handleSelectSymbol = (newSym: string) => {
    setActiveSymbol(newSym);
    const stockFound = stocks.find((s) => s.symbol === newSym.replace('.NS', ''));
    if (stockFound) setSelectedStock(stockFound);
  };

  const handleCustomSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    let s = customInput.trim().toUpperCase();
    if (!s) return;
    if (!s.includes('.')) s = `${s}.NS`;
    setActiveSymbol(s);
    setCustomInput('');
  };

  // Metrics computation for chart rendering
  const candles = chartData?.candles || [];
  const { minPrice, maxPrice, priceRange, isPositive } = useMemo(() => {
    if (candles.length === 0) {
      return { minPrice: 0, maxPrice: 100, priceRange: 100, isPositive: true };
    }
    let min = Infinity;
    let max = -Infinity;
    for (const c of candles) {
      if (c.low < min) min = c.low;
      if (c.high > max) max = c.high;
    }
    const pad = (max - min) * 0.08 || 5;
    const finalMin = Math.max(0, min - pad);
    const finalMax = max + pad;
    const firstClose = candles[0].close;
    const lastClose = candles[candles.length - 1].close;
    return {
      minPrice: finalMin,
      maxPrice: finalMax,
      priceRange: finalMax - finalMin || 1,
      isPositive: lastClose >= firstClose,
    };
  }, [candles]);

  const svgWidth = 740;
  const svgHeight = 200;

  // Compute SVG Points for Area chart
  const areaPoints = useMemo(() => {
    if (candles.length < 2) return '';
    const stepX = svgWidth / (candles.length - 1);
    const pts = candles.map((c, i) => {
      const x = i * stepX;
      const y = svgHeight - ((c.close - minPrice) / priceRange) * (svgHeight - 20) - 10;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    return pts.join(' ');
  }, [candles, minPrice, priceRange]);

  const activeCandle = hoveredCandle || (candles.length > 0 ? candles[candles.length - 1] : null);

  return (
    <div className="bg-white rounded-[26px] p-5 sm:p-6 border border-[#CBD5E1] shadow-sm flex flex-col gap-4">
      {/* Top Header Row with Stock Dropdown & Live Badges */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between pb-3.5 border-b border-slate-100 gap-3.5">
        <div className="flex flex-wrap items-center gap-3">
          <div className="w-8 h-8 rounded-full bg-slate-900 text-white flex items-center justify-center font-bold text-xs shadow-xs">
            ★
          </div>

          {/* Fast Stock Selector Dropdown */}
          <div className="relative flex items-center bg-[#F3F6FA] px-3.5 py-1.5 rounded-2xl border border-slate-200">
            <span className="text-slate-400 text-xs font-semibold mr-2">Stock:</span>
            <select
              value={activeSymbol}
              onChange={(e) => handleSelectSymbol(e.target.value)}
              className="bg-transparent font-extrabold text-sm text-slate-900 pr-4 focus:outline-none cursor-pointer"
            >
              {POPULAR_NSE_STOCKS.map((s) => (
                <option key={s.symbol} value={s.symbol}>
                  {s.short} — {s.name} ({s.sector})
                </option>
              ))}
            </select>
          </div>

          {/* Quick Symbol Add Search */}
          <form onSubmit={handleCustomSubmit} className="hidden sm:flex items-center">
            <div className="relative">
              <input
                type="text"
                placeholder="Lookup (e.g. ITC)..."
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                className="bg-[#F8FAFC] border border-slate-200 text-xs rounded-xl pl-7 pr-3 py-1.5 focus:outline-none focus:ring-1 focus:ring-black uppercase font-mono w-32"
              />
              <Search className="w-3 h-3 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            </div>
          </form>

          {/* Live Status Badge */}
          <div className="flex items-center gap-1.5 bg-emerald-50 border border-emerald-200 text-emerald-800 text-[11px] font-bold px-2.5 py-1 rounded-full">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
            </span>
            <span>NSE Market Feed</span>
          </div>
        </div>

        {/* Right Action Group */}
        <div className="flex items-center gap-2">
          {/* Chart Type Toggle */}
          <div className="bg-[#F3F6FA] p-0.5 rounded-xl border border-slate-200 flex items-center text-xs">
            <button
              onClick={() => setChartType('candlestick')}
              className={`px-2.5 py-1 rounded-lg font-semibold transition cursor-pointer ${
                chartType === 'candlestick' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500 hover:text-black'
              }`}
            >
              Candles 🕯️
            </button>
            <button
              onClick={() => setChartType('area')}
              className={`px-2.5 py-1 rounded-lg font-semibold transition cursor-pointer ${
                chartType === 'area' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500 hover:text-black'
              }`}
            >
              Area 📈
            </button>
          </div>

          {/* Auto Refresh & Manual Refresh */}
          <button
            onClick={() => fetchLiveChart(activeSymbol, activeTf.interval, activeTf.range)}
            disabled={isLoading}
            className={`w-8 h-8 rounded-full bg-[#F3F6FA] hover:bg-slate-200 text-slate-600 hover:text-black flex items-center justify-center border border-slate-200 transition cursor-pointer ${
              isLoading ? 'opacity-50' : ''
            }`}
            title="Refresh Live Data"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Live Price & Day Range Strip */}
      <div className="flex flex-wrap items-baseline justify-between gap-4">
        <div>
          <div className="flex items-baseline gap-3">
            <span className="text-3xl font-extrabold text-slate-900 font-mono tracking-tight">
              ₹{(chartData?.price ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
            <span
              className={`text-xs font-bold font-mono px-2 py-0.5 rounded-full flex items-center gap-1 ${
                (chartData?.change ?? 0) >= 0 ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
              }`}
            >
              {(chartData?.change ?? 0) >= 0 ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
              {(chartData?.change ?? 0) >= 0 ? `+${chartData?.change ?? 0}` : (chartData?.change ?? 0)} (
              {(chartData?.change_percent ?? 0) >= 0 ? `+${chartData?.change_percent ?? 0}%` : `${chartData?.change_percent ?? 0}%`})
            </span>
            <span className="text-xs text-slate-400 font-mono hidden md:inline">
              Prev Close: ₹{(chartData?.previous_close ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
          </div>
          <div className="text-xs text-slate-500 font-medium mt-0.5">
            {chartData?.name || activeSymbol} • {chartData?.exchange || 'NSE'} Real-Time Market Feed
          </div>
        </div>

        {/* Day Range Mini Stat Box */}
        <div className="flex items-center gap-4 text-xs font-mono bg-[#F8FAFC] px-3.5 py-2 rounded-2xl border border-slate-200/80">
          <div>
            <span className="text-slate-400 block text-[10px]">DAY RANGE</span>
            <span className="font-bold text-slate-800">
              ₹{(chartData?.day_low || 0).toLocaleString()} — ₹{(chartData?.day_high || 0).toLocaleString()}
            </span>
          </div>
          <div className="w-px h-6 bg-slate-200"></div>
          <div>
            <span className="text-slate-400 block text-[10px]">VOLUME</span>
            <span className="font-bold text-slate-800">
              {chartData?.volume
                ? chartData.volume > 1000000
                  ? `${(chartData.volume / 1000000).toFixed(2)}M`
                  : `${(chartData.volume / 1000).toFixed(1)}K`
                : '--'}
            </span>
          </div>
          <div className="w-px h-6 bg-slate-200"></div>
          <div>
            <span className="text-slate-400 block text-[10px]">UPDATED</span>
            <span className="font-semibold text-slate-600">{lastRefreshed}</span>
          </div>
        </div>
      </div>

      {/* Timeframe Bar */}
      <div className="flex items-center justify-between py-1">
        <div className="flex items-center gap-1.5 bg-[#F3F6FA] p-1 rounded-xl border border-slate-200">
          {TIMEFRAMES.map((tf) => (
            <button
              key={tf.label}
              onClick={() => setActiveTf(tf)}
              className={`px-3 py-1 rounded-lg text-xs font-bold transition cursor-pointer ${
                activeTf.label === tf.label
                  ? 'bg-black text-white shadow-xs'
                  : 'text-slate-600 hover:text-black hover:bg-slate-200/60'
              }`}
            >
              {tf.label}
            </button>
          ))}
        </div>

        {/* Hover Inspector Pill */}
        {activeCandle && (
          <div className="flex items-center gap-3 text-xs font-mono bg-slate-900 text-white px-3.5 py-1.5 rounded-xl shadow-xs">
            <span className="text-slate-400">{activeCandle.time ? new Date(activeCandle.time).toLocaleTimeString() : '--'}</span>
            <span>O: <strong className="text-white">₹{activeCandle.open}</strong></span>
            <span>H: <strong className="text-emerald-400">₹{activeCandle.high}</strong></span>
            <span>L: <strong className="text-rose-400">₹{activeCandle.low}</strong></span>
            <span>C: <strong className="text-white">₹{activeCandle.close}</strong></span>
            <span>Vol: <strong className="text-sky-300">{(activeCandle.volume / 1000).toFixed(0)}k</strong></span>
          </div>
        )}
      </div>

      {/* Interactive SVG Chart Canvas */}
      <div className="w-full relative py-2 bg-gradient-to-b from-[#F8FAFC]/50 to-white rounded-2xl border border-slate-100 p-2">
        {isLoading && candles.length === 0 ? (
          <div className="h-48 flex items-center justify-center gap-2 text-slate-400 text-xs font-mono">
            <RefreshCw className="w-4 h-4 animate-spin text-slate-600" />
            <span>Fetching live real-time chart for {activeSymbol}...</span>
          </div>
        ) : candles.length === 0 ? (
          <div className="h-48 flex items-center justify-center text-slate-500 text-xs font-mono text-center px-4">
            {feedError || 'No intraday bars available. Try another timeframe or stock symbol.'}
          </div>
        ) : (
          <div className="relative">
            <svg
              className="w-full h-48 overflow-visible"
              viewBox={`0 0 ${svgWidth} ${svgHeight}`}
              preserveAspectRatio="none"
              onMouseLeave={() => setHoveredCandle(null)}
            >
              <defs>
                <linearGradient id="areaGradientUp" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#10B981" stopOpacity="0.3" />
                  <stop offset="100%" stopColor="#10B981" stopOpacity="0.0" />
                </linearGradient>
                <linearGradient id="areaGradientDown" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#F43F5E" stopOpacity="0.3" />
                  <stop offset="100%" stopColor="#F43F5E" stopOpacity="0.0" />
                </linearGradient>
              </defs>

              {/* Horizontal Grid lines */}
              <line x1="0" y1="35" x2={svgWidth} y2="35" stroke="#F1F5F9" strokeDasharray="3 3" strokeWidth="1" />
              <line x1="0" y1="95" x2={svgWidth} y2="95" stroke="#E2E8F0" strokeDasharray="3 3" strokeWidth="1" />
              <line x1="0" y1="155" x2={svgWidth} y2="155" stroke="#F1F5F9" strokeDasharray="3 3" strokeWidth="1" />

              {/* Price Labels */}
              <text x="12" y="30" fill="#94A3B8" fontSize="10" fontFamily="monospace">
                ₹{maxPrice.toFixed(1)}
              </text>
              <text x="12" y="90" fill="#94A3B8" fontSize="10" fontFamily="monospace">
                ₹{((maxPrice + minPrice) / 2).toFixed(1)}
              </text>
              <text x="12" y="150" fill="#94A3B8" fontSize="10" fontFamily="monospace">
                ₹{minPrice.toFixed(1)}
              </text>

              {/* AREA CHART MODE */}
              {chartType === 'area' && areaPoints && (
                <>
                  <polygon
                    points={`0,${svgHeight} ${areaPoints} ${svgWidth},${svgHeight}`}
                    fill={isPositive ? 'url(#areaGradientUp)' : 'url(#areaGradientDown)'}
                  />
                  <polyline
                    points={areaPoints}
                    fill="none"
                    stroke={isPositive ? '#10B981' : '#F43F5E'}
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </>
              )}

              {/* CANDLESTICK MODE */}
              {chartType === 'candlestick' &&
                candles.map((c, i) => {
                  const stepX = svgWidth / candles.length;
                  const x = i * stepX + stepX / 2;
                  const candleWidth = Math.max(2, Math.min(stepX * 0.7, 12));

                  const yHigh = svgHeight - ((c.high - minPrice) / priceRange) * (svgHeight - 25) - 12;
                  const yLow = svgHeight - ((c.low - minPrice) / priceRange) * (svgHeight - 25) - 12;
                  const yOpen = svgHeight - ((c.open - minPrice) / priceRange) * (svgHeight - 25) - 12;
                  const yClose = svgHeight - ((c.close - minPrice) / priceRange) * (svgHeight - 25) - 12;

                  const isUp = c.close >= c.open;
                  const bodyTop = Math.min(yOpen, yClose);
                  const bodyHeight = Math.max(2, Math.abs(yClose - yOpen));
                  const color = isUp ? '#10B981' : '#F43F5E';

                  return (
                    <g
                      key={i}
                      onMouseEnter={() => setHoveredCandle(c)}
                      className="cursor-pointer transition-opacity hover:opacity-80"
                    >
                      {/* Wick Line */}
                      <line x1={x} y1={yHigh} x2={x} y2={yLow} stroke={color} strokeWidth="1.2" />
                      {/* Candle Body */}
                      <rect
                        x={x - candleWidth / 2}
                        y={bodyTop}
                        width={candleWidth}
                        height={bodyHeight}
                        rx="1"
                        fill={color}
                      />
                    </g>
                  );
                })}
            </svg>
          </div>
        )}
      </div>

      {/* Technical Summary Bar */}
      <div className="pt-2 border-t border-slate-100 flex flex-col sm:flex-row items-start sm:items-center justify-between text-[11px] font-mono text-slate-500 gap-2">
        <div className="flex items-center gap-3">
          <span className="text-slate-800 font-bold">Total Bars: {candles.length}</span>
          <span>Interval: <strong className="text-slate-700">{activeTf.interval}</strong></span>
          <span>Window: <strong className="text-slate-700">{activeTf.range}</strong></span>
        </div>
        <div className="flex items-center gap-2 text-emerald-600 font-semibold">
          <Zap className="w-3.5 h-3.5" />
          <span>RL Feature Tensor: Active &amp; Ready for Policy Inference</span>
        </div>
      </div>
    </div>
  );
};
