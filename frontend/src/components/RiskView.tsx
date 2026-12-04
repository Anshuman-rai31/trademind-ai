import React from 'react';
import { useTrading } from '../TradingContext';

export const RiskView: React.FC = () => {
  const { riskStatus } = useTrading();

  const maxPositionUsage = riskStatus.maxPositionUsage;
  const currentRatio = (maxPositionUsage.current / maxPositionUsage.limit) * 100;

  return (
    <div className="space-y-5 flex flex-col">
      {/* Risk Metrics Row */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-white p-5 sm:p-6 rounded-[24px] border border-[#CBD5E1] shadow-sm">
          <div className="flex justify-between items-start mb-2">
            <div>
              <h4 className="text-sm font-bold text-slate-900">Max Single Position Concentration</h4>
              <p className="text-xs text-slate-400 mt-0.5">Prevents catastrophic single asset concentration</p>
            </div>
            <span className="text-xs font-mono font-bold text-slate-900">
              {maxPositionUsage.current.toFixed(1)}% / {maxPositionUsage.limit.toFixed(1)}%
            </span>
          </div>

          <div className="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden mt-4">
            <div
              className="bg-black h-full rounded-full transition-all duration-500"
              style={{ width: `${Math.min(currentRatio, 100)}%` }}
            />
          </div>
          <p className="text-[11px] text-slate-500 mt-2.5 font-mono">
            Active Peak: RELIANCE at 37.8% NAV (Soft Safety Limit 40.0%)
          </p>
        </div>

        <div className="bg-white p-5 sm:p-6 rounded-[24px] border border-[#CBD5E1] shadow-sm">
          <div className="flex justify-between items-start mb-2">
            <div>
              <h4 className="text-sm font-bold text-slate-900">Drawdown Circuit Breaker</h4>
              <p className="text-xs text-slate-400 mt-0.5">Emergency auto-flattening trigger upon threshold breach</p>
            </div>
            <span className="text-xs font-bold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
              ACTIVE &amp; SAFE
            </span>
          </div>

          <div className="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden mt-4">
            <div className="bg-emerald-500 h-full rounded-full" style={{ width: '31.2%' }} />
          </div>

          <div className="flex justify-between text-[11px] text-slate-500 mt-2.5 font-mono">
            <span>Current Max DD: <strong className="text-slate-800">{riskStatus.currentDrawdown}</strong></span>
            <span>Circuit Breaker Limit: <strong className="text-rose-600">{riskStatus.drawdownLimit}</strong></span>
          </div>
        </div>
      </div>

      {/* Autonomous Risk Daemon Event Log */}
      <div className="bg-white rounded-[24px] border border-[#CBD5E1] shadow-sm p-5 sm:p-6 flex flex-col gap-4">
        <div className="flex justify-between items-center pb-2 border-b border-slate-100">
          <div>
            <h4 className="text-sm font-bold text-slate-900">Autonomous Risk Daemon Event Log</h4>
            <p className="text-xs text-slate-400 mt-0.5">
              Real-time intercept log for risk-adjusted trade modifications and circuit breaker audits.
            </p>
          </div>
          <span className="text-xs font-mono bg-[#F3F6FA] px-3 py-1 rounded-full text-slate-600 border border-slate-200">
            Gateway SLA: 100% Up
          </span>
        </div>

        <div className="space-y-2.5">
          {riskStatus.alerts.map((a) => (
            <div
              key={a.id}
              className="p-3.5 rounded-2xl bg-[#F8FAFC] border border-slate-100 flex items-start gap-3"
            >
              <div
                className={`w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${
                  a.type === 'warning'
                    ? 'bg-amber-500'
                    : a.type === 'success'
                    ? 'bg-emerald-500'
                    : 'bg-black'
                }`}
              />
              <div className="flex-1">
                <div className="flex justify-between text-xs font-mono">
                  <span className="font-bold text-slate-900">{a.code}</span>
                  <span className="text-slate-400">{a.time} UTC</span>
                </div>
                <p className="text-xs text-slate-600 mt-0.5 leading-relaxed">{a.msg}</p>
              </div>
            </div>
          ))}
        </div>

        <div className="pt-3 border-t border-slate-100 flex justify-between text-xs font-mono text-slate-400 mt-2">
          <span>Value-at-Risk (95% Daily): <strong>{riskStatus.valueAtRisk95}</strong></span>
          <span>Gross Leverage Limit: <strong>1.00x (No margin borrowings)</strong></span>
        </div>
      </div>
    </div>
  );
};
