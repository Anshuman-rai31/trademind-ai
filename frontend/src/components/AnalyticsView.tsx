import React from 'react';

export const AnalyticsView: React.FC = () => {
  const comparisonData = [
    {
      name: 'TradeMind Alpha Strategy (PPO)',
      totalReturn: '+42.84%',
      annReturn: '28.15%',
      sharpe: 2.41,
      sortino: 3.18,
      maxDd: '-8.42%',
      winRate: '63.7%',
      turnover: '1.45x',
      costs: '₹3,420',
      color: '#000000',
    },
    {
      name: 'Buy & Hold (Nifty Benchmark)',
      totalReturn: '+18.90%',
      annReturn: '12.40%',
      sharpe: 1.12,
      sortino: 1.34,
      maxDd: '-22.10%',
      winRate: '51.0%',
      turnover: '0.02x',
      costs: '₹120',
      color: '#00C087',
    },
    {
      name: 'Dual MA Crossover (20/50)',
      totalReturn: '+9.40%',
      annReturn: '6.10%',
      sharpe: 0.74,
      sortino: 0.82,
      maxDd: '-16.80%',
      winRate: '44.2%',
      turnover: '3.20x',
      costs: '₹5,190',
      color: '#F59E0B',
    },
  ];

  const ppoPoints = "M30,190 L75,185 L120,175 L165,178 L210,162 L255,150 L300,154 L345,140 L390,126 L435,132 L480,108 L525,94 L570,91 L615,86 L660,80 L705,74";
  const bmPoints = "M30,190 L75,188 L120,170 L165,195 L210,182 L255,172 L300,185 L345,178 L390,165 L435,175 L480,155 L525,145 L570,150 L615,152 L660,147 L705,143";
  const maPoints = "M30,190 L75,190 L120,186 L165,192 L210,198 L255,188 L300,182 L345,188 L390,180 L435,185 L480,172 L525,175 L570,170 L615,172 L660,170 L705,167";

  return (
    <div className="space-y-5 flex flex-col">
      {/* Chart Card */}
      <div className="bg-white p-5 sm:p-6 rounded-[24px] border border-[#CBD5E1] shadow-sm">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-4 gap-2">
          <div>
            <h3 className="text-base font-bold text-slate-900">Strategy Normalization Benchmark (Base = 100)</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Overlaid performance against classical quantitative benchmarks under identical friction parameters.
            </p>
          </div>
          <span className="text-xs font-mono bg-[#F3F6FA] px-3.5 py-1.5 rounded-full border border-slate-200 text-slate-600">
            Slippage: 3 bps • Broker Taker: 5 bps
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-5 text-xs font-mono mb-3">
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-black"></span>
            <span className="font-bold text-slate-900">TradeMind Alpha Strategy (Active)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-emerald-500"></span>
            <span className="text-slate-700">Buy-and-Hold Benchmark</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-amber-500"></span>
            <span className="text-slate-700">Moving Average Crossover (20/50)</span>
          </div>
        </div>

        <div className="w-full h-64 relative bg-[#F8FAFC] rounded-2xl p-4 border border-slate-200/80">
          <svg className="w-full h-full overflow-visible" viewBox="0 0 740 220" preserveAspectRatio="none">
            <line x1="30" y1="40" x2="710" y2="40" stroke="#E2E8F0" strokeDasharray="3 3" />
            <text x="5" y="44" fill="#94A3B8" fontSize="10" fontFamily="monospace">150</text>

            <line x1="30" y1="90" x2="710" y2="90" stroke="#E2E8F0" strokeDasharray="3 3" />
            <text x="5" y="94" fill="#94A3B8" fontSize="10" fontFamily="monospace">130</text>

            <line x1="30" y1="140" x2="710" y2="140" stroke="#E2E8F0" strokeDasharray="3 3" />
            <text x="5" y="144" fill="#94A3B8" fontSize="10" fontFamily="monospace">115</text>

            <line x1="30" y1="190" x2="710" y2="190" stroke="#CBD5E1" strokeWidth="1.5" />
            <text x="5" y="194" fill="#94A3B8" fontSize="10" fontFamily="monospace">100</text>

            <path d={maPoints} fill="none" stroke="#F59E0B" strokeWidth="2" strokeDasharray="4 4" />
            <path d={bmPoints} fill="none" stroke="#00C087" strokeWidth="2.2" />
            <path d={ppoPoints} fill="none" stroke="#000000" strokeWidth="3" strokeLinecap="round" />

            <circle cx="705" cy="74" r="4.5" fill="#000000" />
            <circle cx="705" cy="143" r="4" fill="#00C087" />
            <circle cx="705" cy="167" r="4" fill="#F59E0B" />
          </svg>

          <div className="flex justify-between text-[10px] font-mono text-slate-400 pt-1 border-t border-slate-200 mt-2 px-6">
            <span>W1</span>
            <span>W3</span>
            <span>W5</span>
            <span>W7</span>
            <span>W9</span>
            <span>W11</span>
            <span>W13</span>
            <span>W15</span>
            <span>W16</span>
          </div>
        </div>
      </div>

      {/* Performance Matrix Table */}
      <div className="bg-white rounded-[24px] border border-[#CBD5E1] shadow-sm overflow-hidden flex flex-col">
        <div className="p-4 bg-[#F8FAFC] border-b border-[#CBD5E1] flex justify-between items-center">
          <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider font-mono">
            Performance Matrix
          </h4>
          <span className="text-xs text-slate-500 font-mono">Annualized evaluation horizon</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-[#F8FAFC] text-slate-400 uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3 px-5">Strategy Model</th>
                <th className="py-3 px-4">Total Net Return</th>
                <th className="py-3 px-4">CAGR</th>
                <th className="py-3 px-4">Sharpe Ratio</th>
                <th className="py-3 px-4">Sortino</th>
                <th className="py-3 px-4">Max Drawdown</th>
                <th className="py-3 px-4">Win Rate</th>
                <th className="py-3 px-4">Turnover</th>
                <th className="py-3 px-4">Fees Incurred</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {comparisonData.map((strat, i) => (
                <tr key={i} className={i === 0 ? 'bg-[#EFF6FA]/60 font-semibold' : 'hover:bg-slate-50'}>
                  <td className="py-3.5 px-5 flex items-center gap-2 text-slate-900">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: strat.color }}></span>
                    <span className="font-sans">{strat.name}</span>
                    {i === 0 && (
                      <span className="ml-1 bg-black text-white text-[9px] px-1.5 py-0.5 rounded-full font-sans font-bold">
                        ACTIVE STRATEGY
                      </span>
                    )}
                  </td>
                  <td className="py-3.5 px-4 font-bold text-emerald-600">{strat.totalReturn}</td>
                  <td className="py-3.5 px-4 text-slate-700">{strat.annReturn}</td>
                  <td className="py-3.5 px-4 font-bold text-slate-900">{strat.sharpe}</td>
                  <td className="py-3.5 px-4 text-slate-700">{strat.sortino}</td>
                  <td className="py-3.5 px-4 font-bold text-rose-600">{strat.maxDd}</td>
                  <td className="py-3.5 px-4 text-slate-700">{strat.winRate}</td>
                  <td className="py-3.5 px-4 text-slate-500">{strat.turnover}</td>
                  <td className="py-3.5 px-4 text-slate-500">{strat.costs}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
