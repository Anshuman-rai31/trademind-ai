import React, { useState } from 'react';
import { useTrading } from '../TradingContext';
import { ShieldCheck, ArrowRight, Sparkles, RefreshCw, AlertCircle, CheckCircle2, ChevronRight } from 'lucide-react';

export const SignalsView: React.FC = () => {
  const {
    signals,
    signalHistory,
    executeSignalTrade,
    evaluateSignalBackend,
    activePortfolio,
    setSelectedStock,
    stocks,
  } = useTrading();

  const [feedback, setFeedback] = useState<{ id: string; msg: string; success: boolean } | null>(null);
  const [evalSymbol, setEvalSymbol] = useState<string>('RELIANCE');
  const [evalInterval, setEvalInterval] = useState<string>('1d');
  const [isEvaluating, setIsEvaluating] = useState<boolean>(false);
  const [evalResultMsg, setEvalResultMsg] = useState<{ success: boolean; msg: string } | null>(null);

  const handleExecute = async (sigId: string) => {
    try {
      const res = await executeSignalTrade(sigId);
      setFeedback({ id: sigId, msg: res.message, success: res.success });
      setTimeout(() => setFeedback(null), 4500);
    } catch (err: any) {
      setFeedback({ id: sigId, msg: err.message || 'Trade execution failed', success: false });
      setTimeout(() => setFeedback(null), 4500);
    }
  };

  const handleRunEvaluation = async () => {
    setIsEvaluating(true);
    setEvalResultMsg(null);
    try {
      const res = await evaluateSignalBackend(evalSymbol, evalInterval);
      setEvalResultMsg({ success: res.success, msg: res.message });
      setTimeout(() => setEvalResultMsg(null), 5000);
    } catch (err: any) {
      setEvalResultMsg({ success: false, msg: err.message || 'Evaluation failed' });
      setTimeout(() => setEvalResultMsg(null), 5000);
    } finally {
      setIsEvaluating(false);
    }
  };

  const handleEvaluateAllCore = async () => {
    setIsEvaluating(true);
    setEvalResultMsg(null);
    try {
      const coreSymbols = ['RELIANCE', 'TCS', 'INFY', 'ICICIBANK', 'SBIN'];
      const results = [];
      for (const sym of coreSymbols) {
        results.push(await evaluateSignalBackend(sym, '1d'));
      }
      const failed = results.find((r) => !r.success);
      if (failed) {
        setEvalResultMsg({
          success: false,
          msg: failed.message || 'Signal evaluation failed for one or more NSE symbols.',
        });
      } else {
        setEvalResultMsg({
          success: true,
          msg: 'Updated live BUY, HOLD, and SELL market signals across top 5 NSE stocks.',
        });
      }
      setTimeout(() => setEvalResultMsg(null), 5000);
    } catch (err: any) {
      setEvalResultMsg({ success: false, msg: err?.message || 'Batch signal evaluation failed' });
    } finally {
      setIsEvaluating(false);
    }
  };

  return (
    <div className="space-y-6 flex flex-col">
      {/* Header Card */}
      <div className="bg-white p-6 rounded-[26px] border border-[#CBD5E1] shadow-sm flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-base font-bold text-slate-900">Quantitative Market Signals</h2>
            <span className="text-[10px] font-mono bg-sky-100 text-sky-800 px-2.5 py-0.5 rounded-full font-bold">
              Live Indicator Engine
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Trend and momentum signals across NSE equities, checked against drawdown and exposure limits before simulated execution.
          </p>
        </div>

        <div className="bg-[#F3F6FA] px-4 py-2 rounded-2xl border border-slate-200/80 text-xs font-mono text-slate-600">
          Target Portfolio: <strong className="text-slate-900">{activePortfolio?.name || 'None (Create a portfolio)'}</strong>
        </div>
      </div>

      {evalResultMsg && (
        <div
          className={`p-3.5 rounded-2xl text-xs font-mono flex items-center gap-2.5 ${
            evalResultMsg.success
              ? 'bg-emerald-50 text-emerald-900 border border-emerald-200'
              : 'bg-rose-50 text-rose-900 border border-rose-200'
          }`}
        >
          {evalResultMsg.success ? (
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
          )}
          <span>{evalResultMsg.msg}</span>
        </div>
      )}

      {/* Signals Grid */}
      {signals.length === 0 ? (
        <div className="bg-white rounded-[26px] p-10 text-center border border-dashed border-slate-300 shadow-sm">
          <Sparkles className="w-10 h-10 text-slate-400 mx-auto mb-3" />
          <h3 className="text-base font-bold text-slate-800">No Market Signals Generated Yet</h3>
          <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
            Evaluate current NSE price bars to generate live BUY, SELL, or HOLD recommendations.
          </p>
          <button
            type="button"
            onClick={handleEvaluateAllCore}
            disabled={isEvaluating}
            className="mt-4 px-5 py-2.5 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md cursor-pointer inline-flex items-center gap-2 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${isEvaluating ? 'animate-spin' : ''}`} />
            <span>{isEvaluating ? 'Evaluating Signals...' : 'Evaluate Top NSE Signals'}</span>
          </button>
        </div>
      ) : (
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {signals.map((sig) => {
          const isBuy = sig.action === 'BUY';
          const isSell = sig.action === 'SELL';
          const isConverted = sig.riskStatus === 'CONVERTED';
          const stockObj = stocks.find((s) => s.symbol === sig.symbol);

          return (
            <div
              key={sig.id}
              className="bg-white rounded-[26px] p-6 border border-[#CBD5E1] shadow-sm flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex justify-between items-start pb-3.5 border-b border-slate-100">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-2xl bg-black text-white flex items-center justify-center font-bold text-xs tracking-wider shrink-0">
                      {sig.symbol.slice(0, 3)}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span
                          onClick={() => stockObj && setSelectedStock(stockObj)}
                          className="font-bold text-slate-900 text-sm hover:underline cursor-pointer"
                        >
                          {sig.symbol}
                        </span>
                        <span className="text-[10px] font-mono text-slate-400">{sig.timeframe}</span>
                      </div>
                      <span className="text-xs text-slate-500 leading-tight block mt-0.5">{sig.name}</span>
                    </div>
                  </div>

                  <div className="text-right">
                    <span
                      className={`px-3 py-1 rounded-full text-xs font-bold font-mono inline-block ${
                        isBuy
                          ? 'bg-emerald-100 text-emerald-800'
                          : isSell
                          ? 'bg-rose-100 text-rose-800'
                          : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {sig.action}
                    </span>
                    <span className="block text-[10px] font-mono text-slate-400 mt-1">
                      {(sig.confidence * 100).toFixed(0)}% confidence
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2.5 py-3.5 border-b border-slate-100 text-xs font-mono">
                  <div className="bg-[#F8FAFC] border border-slate-100 p-2.5 rounded-xl text-center">
                    <span className="text-slate-400 block text-[10px]">Signal Price</span>
                    <span className="font-bold text-slate-900">₹{sig.price.toFixed(2)}</span>
                  </div>
                  <div className="bg-[#F8FAFC] border border-slate-100 p-2.5 rounded-xl text-center">
                    <span className="text-slate-400 block text-[10px]">Target (TP)</span>
                    <span className="font-bold text-emerald-600">₹{sig.targetPrice.toFixed(2)}</span>
                  </div>
                  <div className="bg-[#F8FAFC] border border-slate-100 p-2.5 rounded-xl text-center">
                    <span className="text-slate-400 block text-[10px]">Stop Loss (SL)</span>
                    <span className="font-bold text-rose-600">₹{sig.stopLoss.toFixed(2)}</span>
                  </div>
                </div>

                <div className="mt-3.5">
                  <span className="text-[10px] font-mono uppercase text-slate-400 tracking-wider font-bold block mb-1">
                    Actor-Critic Rationale
                  </span>
                  <p className="text-xs text-slate-600 leading-relaxed">{sig.rationale}</p>
                </div>

                <div
                  className={`mt-3.5 p-3 rounded-2xl text-xs font-mono flex items-start gap-2.5 ${
                    isConverted
                      ? 'bg-amber-50 text-amber-900 border border-amber-200'
                      : sig.riskStatus === 'APPROVED'
                      ? 'bg-emerald-50 text-emerald-900 border border-emerald-200'
                      : 'bg-rose-50 text-rose-900 border border-rose-200'
                  }`}
                >
                  <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5 text-emerald-700" />
                  <div>
                    <div className="font-bold text-[11px]">
                      {isConverted
                        ? 'Converted to HOLD by Autonomous Risk Gateway'
                        : `Risk Gateway: ${sig.riskStatus}`}
                    </div>
                    <div className="text-[11px] opacity-80 mt-0.5">{sig.riskReason}</div>
                  </div>
                </div>

                {feedback && feedback.id === sig.id && (
                  <div
                    className={`mt-2.5 p-2.5 rounded-xl text-xs font-mono ${
                      feedback.success
                        ? 'bg-emerald-100 text-emerald-900'
                        : 'bg-rose-100 text-rose-900'
                    }`}
                  >
                    {feedback.msg}
                  </div>
                )}
              </div>

              <div className="pt-3.5 border-t border-slate-100 flex items-center justify-between mt-1">
                <span className="text-[11px] font-mono text-slate-400">Gen: {sig.timestamp}</span>

                <button
                  onClick={() => handleExecute(sig.id)}
                  disabled={sig.effectiveAction === 'HOLD'}
                  className={`px-5 py-2.5 rounded-full text-xs font-bold transition flex items-center gap-1.5 shadow-xs ${
                    sig.effectiveAction === 'HOLD'
                      ? 'bg-slate-100 text-slate-400 cursor-not-allowed'
                      : 'bg-black hover:bg-slate-800 text-white hover:scale-105 cursor-pointer'
                  }`}
                >
                  <span>
                    {sig.effectiveAction === 'HOLD' ? 'Policy Inactive' : `Execute ${sig.effectiveAction}`}
                  </span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          );
        })}
      </div>
      )}

      {/* On-Demand Signal Evaluation Toolbar */}
      <div className="bg-white p-5 rounded-[26px] border border-[#CBD5E1] shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-2xl bg-black text-white flex items-center justify-center shrink-0">
            <Sparkles className="w-4 h-4 text-emerald-400" />
          </div>
          <div>
            <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wide">On-Demand Signal Check</h3>
            <p className="text-[11px] text-slate-500">Evaluate latest NSE OHLCV market data for any symbol</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
          <div className="flex items-center gap-2 bg-[#F3F6FA] px-3 py-1.5 rounded-full border border-slate-200 text-xs">
            <span className="text-slate-400 font-medium">Asset:</span>
            <select
              value={evalSymbol}
              onChange={(e) => setEvalSymbol(e.target.value)}
              className="bg-transparent font-bold text-slate-900 focus:outline-none cursor-pointer"
            >
              {stocks.map((s) => (
                <option key={s.symbol} value={s.symbol}>
                  {s.symbol}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2 bg-[#F3F6FA] px-3 py-1.5 rounded-full border border-slate-200 text-xs">
            <span className="text-slate-400 font-medium">Timeframe:</span>
            <select
              value={evalInterval}
              onChange={(e) => setEvalInterval(e.target.value)}
              className="bg-transparent font-bold text-slate-900 focus:outline-none cursor-pointer"
            >
              <option value="1d">1 Day (Swing)</option>
              <option value="5m">5 Min (Intraday)</option>
              <option value="1m">1 Min (Scalp)</option>
            </select>
          </div>

          <button
            onClick={handleRunEvaluation}
            disabled={isEvaluating}
            className="px-5 py-2 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold transition flex items-center gap-2 shadow-xs cursor-pointer disabled:opacity-50"
          >
            {isEvaluating ? (
              <>
                <RefreshCw className="w-3.5 h-3.5 animate-spin text-emerald-400" />
                <span>Evaluating...</span>
              </>
            ) : (
              <>
                <span>Evaluate Signal</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </>
            )}
          </button>
        </div>
      </div>

      {/* Recent Policy Signals Audit Feed Table */}
      {signalHistory && signalHistory.length > 0 && (
        <div className="bg-white rounded-[26px] border border-[#CBD5E1] shadow-sm overflow-hidden flex flex-col">
          <div className="p-5 border-b border-slate-100 flex justify-between items-center">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Recent Signal Evaluation Log</h3>
              <p className="text-xs text-slate-400 mt-0.5">History of evaluated BUY, HOLD, and SELL signal checks</p>
            </div>
            <span className="text-xs font-mono bg-[#F3F6FA] px-3 py-1 rounded-full border border-slate-200 text-slate-600">
              Total Checks: {signalHistory.length}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="bg-[#F8FAFC] text-slate-400 uppercase text-[10px] tracking-wider border-b border-slate-100">
                <tr>
                  <th className="py-3 px-5">Timestamp</th>
                  <th className="py-3 px-4">Symbol</th>
                  <th className="py-3 px-4">Timeframe</th>
                  <th className="py-3 px-4">Proposed</th>
                  <th className="py-3 px-4">Effective Action</th>
                  <th className="py-3 px-4">Close Price</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Model &amp; Version</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {signalHistory.map((sh) => (
                  <tr key={sh.id} className="hover:bg-slate-50/80 transition">
                    <td className="py-3 px-5 text-slate-500">{sh.timestamp}</td>
                    <td className="py-3 px-4 font-bold text-slate-900">{sh.symbol}</td>
                    <td className="py-3 px-4 text-slate-500">{sh.timeframe}</td>
                    <td className="py-3 px-4">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          sh.proposed_action === 'BUY'
                            ? 'bg-emerald-100 text-emerald-800'
                            : sh.proposed_action === 'SELL'
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {sh.proposed_action}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                          sh.effective_action === 'BUY'
                            ? 'bg-emerald-500 text-white'
                            : sh.effective_action === 'SELL'
                            ? 'bg-rose-500 text-white'
                            : 'bg-slate-200 text-slate-800'
                        }`}
                      >
                        {sh.effective_action}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-800 font-bold">₹{sh.close_price.toFixed(2)}</td>
                    <td className="py-3 px-4">
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-bold ${
                          sh.status === 'APPROVED' || sh.status === 'PROCESSED'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-amber-50 text-amber-700 border border-amber-200'
                        }`}
                      >
                        {sh.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-400 text-[11px]">{sh.model_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
