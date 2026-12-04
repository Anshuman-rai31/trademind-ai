import React, { useState } from 'react';
import { useTrading } from '../TradingContext';
import { BacktestConfig, BacktestResult } from '../types';
import { SlidersHorizontal, RotateCw, Play } from 'lucide-react';

export const BacktestView: React.FC = () => {
  const { runBacktest } = useTrading();

  const [config, setConfig] = useState<BacktestConfig>({
    assets: 'RELIANCE, TCS, ICICIBANK, TATAMOTORS',
    startDate: '2024-01-01',
    endDate: '2025-12-31',
    capital: 100000,
    feeRate: 0.05,
    slippage: 0.03,
    benchmark: 'NIFTY50',
    strategyType: 'buy_and_hold',
  });

  const [isRunning, setIsRunning] = useState(false);
  const [result, setResult] = useState<BacktestResult | null>(null);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsRunning(true);
    try {
      const res = await runBacktest(config);
      setResult(res);
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="space-y-5 flex flex-col">
      {/* Parameter Configuration Card */}
      <div className="bg-white rounded-[24px] border border-[#CBD5E1] shadow-sm p-5 sm:p-6 space-y-5">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center pb-3 border-b border-slate-100 gap-2">
          <div>
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="w-5 h-5 text-slate-800" />
              <h3 className="text-base font-bold text-slate-900">Backtest Parameter Pipeline</h3>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Configure symbols, capital, and dates for historical strategy simulation.
            </p>
          </div>
          <span className="px-3.5 py-1 bg-[#F3F6FA] rounded-full text-xs font-mono text-slate-600 border border-slate-200">
            Engine: Historical Strategy Simulator
          </span>
        </div>

        <form onSubmit={handleRun} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs font-mono">
            <div>
              <label className="block text-slate-600 mb-1 font-bold">Asset Universe (Symbols)</label>
              <input
                type="text"
                value={config.assets}
                onChange={(e) => setConfig({ ...config, assets: e.target.value })}
                className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1 font-bold">Initial Seed Capital ($)</label>
              <input
                type="number"
                value={config.capital}
                onChange={(e) => setConfig({ ...config, capital: parseInt(e.target.value) || 0 })}
                className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1 font-bold">Execution Strategy</label>
              <select
                value={config.strategyType || 'buy_and_hold'}
                onChange={(e) => setConfig({ ...config, strategyType: e.target.value })}
                className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black font-sans cursor-pointer"
              >
                <option value="buy_and_hold">Buy &amp; Hold Baseline</option>
                <option value="ma_crossover">Dual MA Crossover</option>
                <option value="ppo">TradeMind Quantitative Policy</option>
              </select>
            </div>

            <div>
              <label className="block text-slate-600 mb-1 font-bold">Benchmark Index</label>
              <select
                value={config.benchmark}
                onChange={(e) => setConfig({ ...config, benchmark: e.target.value })}
                className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black font-sans cursor-pointer"
              >
                <option value="NIFTY50">NSE Nifty 50 Index</option>
                <option value="BANKNIFTY">Nifty Bank Index</option>
                <option value="SP500">S&amp;P 500 ETF</option>
              </select>
            </div>

            <div>
              <label className="block text-slate-600 mb-1 font-bold">Start Window Date</label>
              <input
                type="date"
                value={config.startDate}
                onChange={(e) => setConfig({ ...config, startDate: e.target.value })}
                className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1 font-bold">End Window Date</label>
              <input
                type="date"
                value={config.endDate}
                onChange={(e) => setConfig({ ...config, endDate: e.target.value })}
                className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-slate-600 mb-1 font-bold">Taker Fee (%)</label>
                <input
                  type="number"
                  step="0.01"
                  value={config.feeRate}
                  onChange={(e) => setConfig({ ...config, feeRate: parseFloat(e.target.value) || 0 })}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black"
                />
              </div>
              <div>
                <label className="block text-slate-600 mb-1 font-bold">Slippage (%)</label>
                <input
                  type="number"
                  step="0.01"
                  value={config.slippage}
                  onChange={(e) => setConfig({ ...config, slippage: parseFloat(e.target.value) || 0 })}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 focus:outline-none focus:ring-2 focus:ring-black"
                />
              </div>
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between gap-3">
            <span className="text-xs text-slate-400 font-mono">
              Vectorized environment: 504 trading days historical bar resolution
            </span>

            <button
              type="submit"
              disabled={isRunning}
              className="px-7 py-3 rounded-full bg-black hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-bold shadow-md hover:scale-105 transition flex items-center gap-2 cursor-pointer"
            >
              {isRunning ? (
                <>
                  <RotateCw className="w-4 h-4 animate-spin text-white" />
                  <span>Computing Multi-Episode Backtest...</span>
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-white" />
                  <span>Run Simulated Pipeline</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Results Card */}
      {result && (
        <div className="bg-white rounded-[24px] border border-[#CBD5E1] shadow-sm p-5 sm:p-6 space-y-4 animate-in fade-in">
          <div className="flex justify-between items-center pb-2 border-b border-slate-100">
            <div>
              <h4 className="text-sm font-bold text-slate-900">Backtest Simulation Results</h4>
              <p className="text-xs text-slate-400 mt-0.5">
                Evaluation across historical window with friction and slippage modeled
              </p>
            </div>
            <span className="px-3 py-1 bg-emerald-50 text-emerald-800 rounded-full text-xs font-mono font-bold border border-emerald-200">
              Completed
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center font-mono">
            <div className="bg-[#F8FAFC] border border-slate-100 p-3 rounded-xl">
              <span className="text-[10px] text-slate-400 block font-sans">Total Net Return</span>
              <span className="text-xl font-extrabold text-emerald-600">{result.totalReturn}</span>
            </div>
            <div className="bg-[#F8FAFC] border border-slate-100 p-3 rounded-xl">
              <span className="text-[10px] text-slate-400 block font-sans">Sharpe Ratio</span>
              <span className="text-xl font-extrabold text-slate-900">{result.sharpe}</span>
            </div>
            <div className="bg-[#F8FAFC] border border-slate-100 p-3 rounded-xl">
              <span className="text-[10px] text-slate-400 block font-sans">Max Drawdown</span>
              <span className="text-xl font-extrabold text-rose-600">{result.maxDd}</span>
            </div>
            <div className="bg-[#F8FAFC] border border-slate-100 p-3 rounded-xl">
              <span className="text-[10px] text-slate-400 block font-sans">Win Rate</span>
              <span className="text-xl font-extrabold text-sky-600">{result.winRate}</span>
            </div>
          </div>

          <div className="p-4 bg-[#F8FAFC] rounded-xl border border-slate-200/80 text-xs font-mono">
            <span className="font-bold text-slate-800 block mb-2 font-sans">Simulated Equity Progression</span>
            <div className="flex justify-between items-end h-20 gap-2 pt-2">
              {result.equityCurve.map((pt, idx) => (
                <div key={idx} className="flex-1 flex flex-col items-center gap-1">
                  <div
                    className="w-full bg-black rounded-t-sm transition-all"
                    style={{ height: `${((pt.agentEquity - 95) / 50) * 100}%` }}
                    title={`${pt.period}: ${pt.agentEquity}`}
                  />
                  <span className="text-[9px] text-slate-400 truncate w-full text-center">
                    {pt.period.split(' ')[0]}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
