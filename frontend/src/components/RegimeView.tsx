import React from 'react';
import { useTrading } from '../TradingContext';

export const RegimeView: React.FC = () => {
  const { marketRegime } = useTrading();

  return (
    <div className="space-y-5 flex flex-col">
      {/* 3 Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white p-5 rounded-[24px] border border-[#CBD5E1] shadow-sm">
          <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
            Classified Market Regime
          </span>
          <div className="mt-2 flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-emerald-500 animate-ping"></span>
            <span className="text-lg sm:text-xl font-bold text-slate-900">{marketRegime.current.state}</span>
          </div>
          <p className="text-xs text-slate-500 mt-2 font-mono">
            Confidence: {(marketRegime.current.confidence * 100).toFixed(0)}% (HMM Posterior Prob)
          </p>
        </div>

        <div className="bg-white p-5 rounded-[24px] border border-[#CBD5E1] shadow-sm">
          <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
            Volatility Index &amp; Drift
          </span>
          <div className="mt-2 text-xl font-bold font-mono text-slate-900">
            {marketRegime.current.volatilityIndex}
          </div>
          <p className="text-xs text-slate-500 mt-2 font-mono">
            Trend Slope: {marketRegime.current.trendSlope} • Shifted {marketRegime.current.lastShift}
          </p>
        </div>

        <div className="bg-white p-5 rounded-[24px] border border-[#CBD5E1] shadow-sm">
          <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
            Historic Regime Distribution
          </span>
          <div className="mt-3 flex h-3.5 w-full rounded-full overflow-hidden bg-slate-100">
            <div style={{ width: marketRegime.distribution.trending }} className="bg-sky-500" title="Trending" />
            <div style={{ width: marketRegime.distribution.rangeBound }} className="bg-emerald-500" title="Range-bound" />
            <div style={{ width: marketRegime.distribution.highVolatility }} className="bg-amber-400" title="High-Volatility" />
          </div>
          <div className="flex justify-between text-[11px] font-mono mt-2 text-slate-500">
            <span className="text-sky-600 font-semibold">Trend {marketRegime.distribution.trending}</span>
            <span className="text-emerald-600 font-semibold">Range {marketRegime.distribution.rangeBound}</span>
            <span className="text-amber-600 font-semibold">Vol {marketRegime.distribution.highVolatility}</span>
          </div>
        </div>
      </div>

      {/* HMM Sequence Band Card */}
      <div className="bg-white p-5 sm:p-6 rounded-[24px] border border-[#CBD5E1] shadow-sm">
        <h4 className="text-sm font-bold text-slate-900 mb-0.5">Hidden Markov Model (HMM) Sequence Band</h4>
        <p className="text-xs text-slate-500 mb-4">
          Continuous hidden-state outputs fed directly into the quantitative strategy model's observation state tensor to regulate trade sizing.
        </p>

        <div className="w-full flex h-10 rounded-2xl overflow-hidden border border-slate-200 mb-4 text-xs font-semibold text-white text-center leading-10 font-mono shadow-xs">
          <div className="w-1/4 bg-sky-500 flex items-center justify-center">Trending Bull (44%)</div>
          <div className="w-1/3 bg-amber-500 flex items-center justify-center">Vol Shock (18%)</div>
          <div className="w-1/4 bg-emerald-500 flex items-center justify-center">Range Accumulation (38%)</div>
          <div className="w-1/6 bg-sky-600 flex items-center justify-center">Breakout</div>
        </div>

        <div className="p-3.5 bg-[#F8FAFC] border border-slate-100 rounded-xl flex flex-col sm:flex-row justify-between items-start sm:items-center text-xs text-slate-600 font-mono gap-2">
          <span>Markov Hidden States Evaluated: <strong>4,820 timesteps</strong></span>
          <span>Regime Switch Cost Regularizer: <strong>0.15% friction penalty</strong></span>
        </div>
      </div>
    </div>
  );
};
