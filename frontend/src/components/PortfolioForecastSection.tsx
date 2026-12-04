import React, { useState, useEffect, useCallback, useRef, memo } from 'react';
import { useTrading } from '../TradingContext';
import { PortfolioForecastData, StockForecast } from '../types';
import {
  BrainCircuit,
  TrendingUp,
  TrendingDown,
  RefreshCw,
  Clock,
  Sparkles,
  ShieldAlert,
  ChevronRight,
  Info,
  DollarSign,
  Calendar,
  AlertTriangle,
  Layers,
  Activity,
  LineChart,
} from 'lucide-react';
import { RLTrainingCurveCard } from './RLTrainingCurveCard';

interface PortfolioForecastSectionProps {
  portfolioNameOrId: string;
  portfolioDisplayName: string;
}

export const PortfolioForecastSection: React.FC<PortfolioForecastSectionProps> = memo(({
  portfolioNameOrId,
  portfolioDisplayName,
}) => {
  const { getPortfolioForecast, setSelectedStock, stocks } = useTrading();

  const [forecastsMap, setForecastsMap] = useState<Record<string, PortfolioForecastData>>({});
  const [loading, setLoading] = useState<boolean>(false);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [activeHorizonTab, setActiveHorizonTab] = useState<'all' | '1_day' | '2_day' | '1_month'>('all');
  const [showTrainingCurve, setShowTrainingCurve] = useState<boolean>(false);

  const currentForecast = forecastsMap[portfolioNameOrId] || null;

  const handleRecalculate = useCallback(async () => {
    if (!portfolioNameOrId) return;
    setIsRefreshing(true);
    setError(null);
    try {
      const res = await getPortfolioForecast(portfolioNameOrId, true);
      if (res.success && res.data) {
        setForecastsMap((prev) => ({
          ...prev,
          [portfolioNameOrId]: res.data!,
        }));
      } else if (!currentForecast) {
        setError(res.message || 'Failed to generate AI predictions for this portfolio.');
      }
    } catch (err: any) {
      if (!currentForecast) {
        setError(err?.message || 'Error communicating with AI forecasting engine.');
      }
    } finally {
      setIsRefreshing(false);
    }
  }, [portfolioNameOrId, getPortfolioForecast, currentForecast]);

  useEffect(() => {
    if (!portfolioNameOrId) return;
    let isCancelled = false;

    // If not in cache, show loading
    if (!forecastsMap[portfolioNameOrId]) {
      setLoading(true);
    } else {
      setIsRefreshing(true);
    }
    setError(null);

    getPortfolioForecast(portfolioNameOrId, false).then((res) => {
      if (isCancelled) return;
      if (res.success && res.data) {
        setForecastsMap((prev) => ({
          ...prev,
          [portfolioNameOrId]: res.data!,
        }));
      } else if (!forecastsMap[portfolioNameOrId]) {
        setError(res.message || 'Failed to generate AI predictions.');
      }
      setLoading(false);
      setIsRefreshing(false);
    });

    return () => {
      isCancelled = true;
    };
  }, [portfolioNameOrId, getPortfolioForecast]);

  if (loading && !currentForecast) {
    return (
      <div className="bg-white rounded-[24px] border border-[#CBD5E1] p-8 shadow-sm text-center">
        <div className="inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-black/5 text-slate-800 animate-spin mb-3">
          <RefreshCw className="w-6 h-6" />
        </div>
        <h4 className="text-sm font-bold text-slate-900">Evaluating RL Policy Horizons...</h4>
        <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
          Evaluating quantitative PPO model against real-time NSE market indicators for portfolio{' '}
          <strong>{portfolioDisplayName}</strong>.
        </p>
      </div>
    );
  }

  if (error || !currentForecast) {
    return (
      <div className="bg-white rounded-[24px] border border-rose-200 p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-slate-900">Forecast Unavailable</h4>
              <p className="text-xs text-rose-600 mt-0.5">{error || 'Could not load predictions.'}</p>
            </div>
          </div>
          <button
            onClick={handleRecalculate}
            className="px-4 py-2 rounded-full bg-slate-900 text-white text-xs font-bold hover:bg-slate-800 transition flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Retry Forecast</span>
          </button>
        </div>
      </div>
    );
  }

  const forecast = currentForecast;
  const horizons = forecast.summary_horizons;
  const currVal = horizons.current.value;
  const d1 = horizons['1_day'];
  const d2 = horizons['2_day'];
  const m1 = horizons['1_month'];

  return (
    <div className="bg-white rounded-[28px] border border-[#CBD5E1] shadow-sm overflow-hidden flex flex-col space-y-6 p-6 sm:p-7">
      {/* Top Banner / Model Details */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <div className="w-8 h-8 rounded-xl bg-black text-white flex items-center justify-center shadow-sm">
              <BrainCircuit className="w-4 h-4 text-emerald-400" />
            </div>
            <h3 className="text-base font-bold text-slate-900">
              AI Multi-Horizon Forecast: <span className="text-emerald-600 font-mono">{forecast.portfolio_name}</span>
            </h3>
            <span className="text-[10px] font-mono bg-emerald-50 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200 font-bold flex items-center gap-1">
              <Sparkles className="w-3 h-3 text-emerald-600" />
              Quantitative Alpha Model (PPO)
            </span>
            {forecast.is_hypothetical && (
              <span className="text-[10px] font-mono bg-amber-50 text-amber-800 px-2.5 py-0.5 rounded-full border border-amber-200 font-bold flex items-center gap-1">
                <Info className="w-3 h-3 text-amber-600" />
                Target Bucket Simulation (Cash Deployed)
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {forecast.is_hypothetical
              ? `Currently 100% Cash (₹${currVal.toLocaleString('en-IN')}). Showing projected outcome if cash is deployed into target bucket (Holdings: ₹${horizons.current.holdings_val.toLocaleString('en-IN')} + Cash Reserve: ₹${forecast.cash_balance.toLocaleString('en-IN')}).`
              : 'Valuation projections denominated in Indian Rupees (₹) for 1 Day, 2 Days, and 1 Month, with institutional HOLD vs SELL recommendations.'}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowTrainingCurve((prev) => !prev)}
            className={`px-4 py-2 rounded-full text-xs font-bold transition flex items-center gap-1.5 cursor-pointer ${
              showTrainingCurve
                ? 'bg-slate-900 text-white'
                : 'bg-slate-100 hover:bg-slate-200 text-slate-800'
            }`}
            title="Inspect RL policy validation return, Sharpe ratio, and reward curves"
          >
            <Activity className="w-3.5 h-3.5 text-emerald-500" />
            <span>{showTrainingCurve ? 'Hide Reward Curve' : '📈 Model Reward Curve'}</span>
          </button>

          <button
            onClick={handleRecalculate}
            disabled={loading || isRefreshing}
            className="px-4 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            title="Refresh RL predictions with latest real-time prices"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
            <span>{isRefreshing ? 'Recalculating...' : 'Recalculate Horizons'}</span>
          </button>
        </div>
      </div>

      {/* Expandable RL Training & Reward Curve Visualizer */}
      {showTrainingCurve && (
        <RLTrainingCurveCard symbol="RELIANCE.NS" />
      )}

      {/* 4 Multi-Horizon Valuation Cards in INR (₹) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Card 1: Current Portfolio NAV */}
        <div className="p-4 rounded-2xl bg-[#F8FAFC] border border-slate-200/80 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
              <span className="flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-slate-400" />
                Current NAV
              </span>
              <span className="text-[10px] font-mono bg-slate-200/70 text-slate-700 px-2 py-0.5 rounded-full">Base</span>
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 mt-2">
              ₹{currVal.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="mt-3 pt-2.5 border-t border-slate-200/60 text-[11px] font-mono text-slate-500 flex justify-between">
            <span>Holdings: ₹{horizons.current.holdings_val.toLocaleString('en-IN')}</span>
            <span>Cash: ₹{forecast.cash_balance.toLocaleString('en-IN')}</span>
          </div>
        </div>

        {/* Card 2: 1 Day Prediction */}
        <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs flex flex-col justify-between hover:border-emerald-300 transition">
          <div>
            <div className="flex items-center justify-between text-slate-600 text-xs font-semibold">
              <span className="flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-emerald-600" />
                After 1 Day
              </span>
              <span
                className={`text-[10px] font-mono px-2 py-0.5 rounded-full font-bold ${
                  d1.change_amount >= 0 ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
                }`}
              >
                {d1.change_amount >= 0 ? '+' : ''}
                {d1.change_pct}%
              </span>
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 mt-2">
              ₹{d1.value.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="mt-3 pt-2.5 border-t border-slate-100 text-[11px] font-mono flex items-center justify-between">
            <span className="text-slate-500">Projected Change:</span>
            <span className={`font-bold ${d1.change_amount >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
              {d1.change_amount >= 0 ? '+' : ''}₹{d1.change_amount.toLocaleString('en-IN')}
            </span>
          </div>
        </div>

        {/* Card 3: 2 Days Prediction */}
        <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs flex flex-col justify-between hover:border-emerald-300 transition">
          <div>
            <div className="flex items-center justify-between text-slate-600 text-xs font-semibold">
              <span className="flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-emerald-600" />
                After 2 Days
              </span>
              <span
                className={`text-[10px] font-mono px-2 py-0.5 rounded-full font-bold ${
                  d2.change_amount >= 0 ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
                }`}
              >
                {d2.change_amount >= 0 ? '+' : ''}
                {d2.change_pct}%
              </span>
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 mt-2">
              ₹{d2.value.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="mt-3 pt-2.5 border-t border-slate-100 text-[11px] font-mono flex items-center justify-between">
            <span className="text-slate-500">Projected Change:</span>
            <span className={`font-bold ${d2.change_amount >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
              {d2.change_amount >= 0 ? '+' : ''}₹{d2.change_amount.toLocaleString('en-IN')}
            </span>
          </div>
        </div>

        {/* Card 4: 1 Month Prediction */}
        <div className="p-4 rounded-2xl bg-linear-to-br from-emerald-50/50 to-emerald-100/30 border border-emerald-300/80 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-emerald-950 text-xs font-bold">
              <span className="flex items-center gap-1.5">
                <TrendingUp className="w-3.5 h-3.5 text-emerald-700" />
                After 1 Month
              </span>
              <span
                className={`text-[10px] font-mono px-2 py-0.5 rounded-full font-bold ${
                  m1.change_amount >= 0 ? 'bg-emerald-600 text-white' : 'bg-rose-600 text-white'
                }`}
              >
                {m1.change_amount >= 0 ? '+' : ''}
                {m1.change_pct}%
              </span>
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 mt-2">
              ₹{m1.value.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="mt-3 pt-2.5 border-t border-emerald-200/60 text-[11px] font-mono flex items-center justify-between">
            <span className="text-emerald-800 font-sans">1-Month Net Outcome:</span>
            <span className={`font-bold ${m1.change_amount >= 0 ? 'text-emerald-700' : 'text-rose-600'}`}>
              {m1.change_amount >= 0 ? '+' : ''}₹{m1.change_amount.toLocaleString('en-IN')}
            </span>
          </div>
        </div>
      </div>

      {/* Stock-by-Stock Prediction Table */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
          <div>
            <h4 className="text-sm font-bold text-slate-900">Stock HOLD vs SELL Decisions &amp; Horizon Valuations</h4>
            <p className="text-xs text-slate-500">
              Deterministic inference from trained PPO actor policy on technical indicators (RSI, Returns, MACD, Volatility).
            </p>
          </div>

          <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl text-xs font-mono">
            <button
              onClick={() => setActiveHorizonTab('all')}
              className={`px-2.5 py-1 rounded-lg transition cursor-pointer ${
                activeHorizonTab === 'all' ? 'bg-white font-bold text-slate-900 shadow-xs' : 'text-slate-600'
              }`}
            >
              All Horizons
            </button>
            <button
              onClick={() => setActiveHorizonTab('1_day')}
              className={`px-2.5 py-1 rounded-lg transition cursor-pointer ${
                activeHorizonTab === '1_day' ? 'bg-white font-bold text-slate-900 shadow-xs' : 'text-slate-600'
              }`}
            >
              1 Day
            </button>
            <button
              onClick={() => setActiveHorizonTab('2_day')}
              className={`px-2.5 py-1 rounded-lg transition cursor-pointer ${
                activeHorizonTab === '2_day' ? 'bg-white font-bold text-slate-900 shadow-xs' : 'text-slate-600'
              }`}
            >
              2 Days
            </button>
            <button
              onClick={() => setActiveHorizonTab('1_month')}
              className={`px-2.5 py-1 rounded-lg transition cursor-pointer ${
                activeHorizonTab === '1_month' ? 'bg-white font-bold text-slate-900 shadow-xs' : 'text-slate-600'
              }`}
            >
              1 Month
            </button>
          </div>
        </div>

        <div className="overflow-x-auto rounded-2xl border border-slate-200">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-[#F8FAFC] text-slate-500 uppercase text-[10px] tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4">Constituent</th>
                <th className="py-3 px-3">Shares</th>
                <th className="py-3 px-3">Current Price</th>
                <th className="py-3 px-3">Current Value</th>
                <th className="py-3 px-4">RL Decision</th>
                {(activeHorizonTab === 'all' || activeHorizonTab === '1_day') && (
                  <th className="py-3 px-4">1-Day Forecast</th>
                )}
                {(activeHorizonTab === 'all' || activeHorizonTab === '2_day') && (
                  <th className="py-3 px-4">2-Day Forecast</th>
                )}
                {(activeHorizonTab === 'all' || activeHorizonTab === '1_month') && (
                  <th className="py-3 px-4">1-Month Forecast</th>
                )}
                <th className="py-3 px-4">Hold vs Sell Analysis</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {forecast.stock_forecasts.map((item) => {
                const stockObj = stocks.find((s) => s.symbol === item.symbol || s.symbol === item.full_symbol);
                const isSell = item.action === 'SELL';
                const isAccumulate = item.action === 'HOLD & ACCUMULATE';

                return (
                  <tr key={item.symbol} className="hover:bg-slate-50/80 transition">
                    {/* Security */}
                    <td className="py-3.5 px-4">
                      <div className="font-bold text-slate-900 font-sans">{item.symbol}</div>
                      <div className="text-[10px] text-slate-400 font-mono">{item.full_symbol}</div>
                    </td>

                    {/* Shares */}
                    <td className="py-3.5 px-3 font-bold text-slate-800">{item.shares}</td>

                    {/* Current Price */}
                    <td className="py-3.5 px-3 font-bold text-slate-900">₹{item.current_price.toFixed(2)}</td>

                    {/* Current Value */}
                    <td className="py-3.5 px-3 text-slate-800 font-bold">
                      ₹{item.current_value.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                    </td>

                    {/* Decision Badge */}
                    <td className="py-3.5 px-4">
                      <div className="flex flex-col gap-1 items-start">
                        <span
                          className={`px-2.5 py-1 rounded-full text-[10px] font-bold font-mono tracking-tight flex items-center gap-1 ${
                            isSell
                              ? 'bg-rose-100 text-rose-800 border border-rose-300'
                              : isAccumulate
                              ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                              : 'bg-slate-100 text-slate-800 border border-slate-300'
                          }`}
                        >
                          {isSell ? (
                            <TrendingDown className="w-3 h-3 text-rose-600" />
                          ) : (
                            <TrendingUp className="w-3 h-3 text-emerald-600" />
                          )}
                          <span>{item.action}</span>
                        </span>
                        <span className="text-[10px] text-slate-400 font-sans">
                          Confidence: <strong>{item.confidence}%</strong>
                        </span>
                      </div>
                    </td>

                    {/* 1 Day Forecast */}
                    {(activeHorizonTab === 'all' || activeHorizonTab === '1_day') && (
                      <td className="py-3.5 px-4">
                        <div className="font-bold text-slate-900">₹{item.horizons['1_day'].price.toFixed(2)}</div>
                        <div
                          className={`text-[11px] font-bold ${
                            item.horizons['1_day'].gain_vs_current >= 0 ? 'text-emerald-600' : 'text-rose-600'
                          }`}
                        >
                          {item.horizons['1_day'].gain_vs_current >= 0 ? '+' : ''}₹
                          {item.horizons['1_day'].gain_vs_current.toFixed(2)} (
                          {item.horizons['1_day'].change_pct > 0 ? '+' : ''}
                          {item.horizons['1_day'].change_pct}%)
                        </div>
                        <div className="text-[10px] text-slate-400">
                          Val: ₹{item.horizons['1_day'].value.toLocaleString('en-IN')}
                        </div>
                      </td>
                    )}

                    {/* 2 Day Forecast */}
                    {(activeHorizonTab === 'all' || activeHorizonTab === '2_day') && (
                      <td className="py-3.5 px-4">
                        <div className="font-bold text-slate-900">₹{item.horizons['2_day'].price.toFixed(2)}</div>
                        <div
                          className={`text-[11px] font-bold ${
                            item.horizons['2_day'].gain_vs_current >= 0 ? 'text-emerald-600' : 'text-rose-600'
                          }`}
                        >
                          {item.horizons['2_day'].gain_vs_current >= 0 ? '+' : ''}₹
                          {item.horizons['2_day'].gain_vs_current.toFixed(2)} (
                          {item.horizons['2_day'].change_pct > 0 ? '+' : ''}
                          {item.horizons['2_day'].change_pct}%)
                        </div>
                        <div className="text-[10px] text-slate-400">
                          Val: ₹{item.horizons['2_day'].value.toLocaleString('en-IN')}
                        </div>
                      </td>
                    )}

                    {/* 1 Month Forecast */}
                    {(activeHorizonTab === 'all' || activeHorizonTab === '1_month') && (
                      <td className="py-3.5 px-4">
                        <div className="font-bold text-slate-900">₹{item.horizons['1_month'].price.toFixed(2)}</div>
                        <div
                          className={`text-[11px] font-bold ${
                            item.horizons['1_month'].gain_vs_current >= 0 ? 'text-emerald-600' : 'text-rose-600'
                          }`}
                        >
                          {item.horizons['1_month'].gain_vs_current >= 0 ? '+' : ''}₹
                          {item.horizons['1_month'].gain_vs_current.toFixed(2)} (
                          {item.horizons['1_month'].change_pct > 0 ? '+' : ''}
                          {item.horizons['1_month'].change_pct}%)
                        </div>
                        <div className="text-[10px] text-slate-400">
                          Val: ₹{item.horizons['1_month'].value.toLocaleString('en-IN')}
                        </div>
                      </td>
                    )}

                    {/* Hold vs Sell Rationale */}
                    <td className="py-3.5 px-4 max-w-xs font-sans">
                      <p className="text-xs text-slate-700 leading-snug">{item.rationale}</p>
                      <div className="mt-1.5 flex items-center gap-2">
                        {stockObj && (
                          <button
                            onClick={() => setSelectedStock(stockObj)}
                            className="text-[10px] font-bold text-emerald-700 hover:text-emerald-900 underline cursor-pointer"
                          >
                            Inspect Chart
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}

              {forecast.stock_forecasts.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-6 text-center text-slate-400 font-sans">
                    No constituent holdings or bucket allocations found to forecast.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
});

PortfolioForecastSection.displayName = 'PortfolioForecastSection';
