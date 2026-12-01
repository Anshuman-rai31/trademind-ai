import React from 'react';
import {
  ArrowRight,
  Cpu,
  Layers,
  ShieldCheck,
} from 'lucide-react';
import { useTrading } from '../TradingContext';

export const LandingPage: React.FC = () => {
  const { setPageMode, setActiveTab } = useTrading();

  const handleLaunch = (tab: string = 'overview') => {
    setActiveTab(tab);
    setPageMode('app');
  };

  return (
    <div className="flex-1 flex flex-col max-w-6xl mx-auto space-y-12 py-4">
      <div className="text-center space-y-4 pt-4">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          <span>Next-Gen FinRL Architecture • PyTorch 2.2</span>
        </div>

        <h1 className="text-4xl md:text-6xl font-extrabold text-slate-900 tracking-tight leading-tight">
          Autonomous Quantitative Research <br className="hidden sm:inline" />
          <span className="bg-gradient-to-r from-slate-900 via-sky-800 to-teal-700 bg-clip-text text-transparent">
            &amp; Paper-Trading Platform
          </span>
        </h1>

        <p className="max-w-2xl mx-auto text-sm sm:text-base text-slate-600 font-medium">
          Explore NSE-listed securities, formulate custom thematic stock buckets, evaluate continuous Proximal Policy
          Optimization (PPO) models, and execute deterministic simulated trades backed by an autonomous risk gateway.
        </p>

        <div className="pt-2 flex flex-wrap items-center justify-center gap-3">
          <button
            onClick={() => handleLaunch('overview')}
            className="px-7 py-3.5 rounded-full bg-black hover:bg-slate-800 text-white text-xs sm:text-sm font-bold shadow-xl shadow-black/20 hover:scale-105 transition flex items-center gap-2"
          >
            <span>Launch Trading Terminal</span>
            <ArrowRight className="w-4 h-4" />
          </button>
          <button
            onClick={() => handleLaunch('explore')}
            className="px-7 py-3.5 rounded-full bg-[#F3F6FA] hover:bg-slate-200 text-slate-800 text-xs sm:text-sm font-bold border border-slate-200 transition"
          >
            Explore Stock Universe
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Cumulative Net Return', val: '+42.84%', sub: '+₹27,158 vs Benchmark', color: 'text-emerald-600' },
          { label: 'Annualized Sharpe Ratio', val: '2.41', sub: 'Rf = 4.0% Risk-free', color: 'text-slate-900' },
          { label: 'Max Drawdown Cap', val: '-8.42%', sub: 'Protected by Circuit Breaker', color: 'text-rose-600' },
          { label: 'Signal Hit Win Rate', val: '63.7%', sub: '142 Simulated Executions', color: 'text-sky-600' },
        ].map((m, idx) => (
          <div key={idx} className="bg-white p-5 rounded-3xl border border-slate-200 shadow-sm text-center">
            <span className="text-xs font-semibold text-slate-400 block mb-1">{m.label}</span>
            <div className={`text-2xl sm:text-3xl font-extrabold font-mono ${m.color}`}>{m.val}</div>
            <span className="text-[11px] text-slate-500 font-medium mt-1 block">{m.sub}</span>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white p-6 rounded-[28px] border border-slate-200 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-2xl bg-black text-white flex items-center justify-center">
            <Cpu className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-800">PPO Deep Learning Strategy</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Continuous actor-critic policy gradients that dynamically adjust portfolio weights based on state tensors,
            moving averages, RSI oscillators, and friction penalties.
          </p>
        </div>

        <div className="bg-white p-6 rounded-[28px] border border-slate-200 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-2xl bg-[#00C087] text-white flex items-center justify-center">
            <Layers className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-800">Thematic Buckets &amp; Portfolios</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Organize securities into custom baskets (Nifty Bluechips, Tech Leaders, Clean Mobility) and seamlessly deploy
            them into multi-asset virtual portfolios with capital allocation limits.
          </p>
        </div>

        <div className="bg-white p-6 rounded-[28px] border border-slate-200 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-2xl bg-sky-600 text-white flex items-center justify-center">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-800">Autonomous Risk Gateway</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Every proposed action is intercepted and verified against maximum single-position concentration (40%),
            available cash reserves, and portfolio drawdown circuit breakers.
          </p>
        </div>
      </div>

      <div className="bg-[#ECF2F7] rounded-[32px] p-8 border border-slate-200 text-center space-y-4">
        <h3 className="text-2xl font-bold text-slate-900">Ready to test quantitative alpha?</h3>
        <p className="text-xs sm:text-sm text-slate-600 max-w-xl mx-auto">
          Start paper trading with virtual capital in a risk-free environment. Experiment with hyperparameters and observe
          real-time AI trading signals.
        </p>
        <button
          onClick={() => handleLaunch('overview')}
          className="px-8 py-3.5 rounded-full bg-black hover:bg-slate-800 text-white text-xs sm:text-sm font-bold shadow-lg transition"
        >
          Enter TradeMind Terminal
        </button>
      </div>
    </div>
  );
};
