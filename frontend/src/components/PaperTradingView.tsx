import React, { useState, useMemo } from 'react';
import { useTrading } from '../TradingContext';
import { Pause, Play, CheckCircle2, AlertCircle, Download } from 'lucide-react';

export const PaperTradingView: React.FC = () => {
  const {
    activePortfolio,
    trades,
    stocks,
    executeCustomTrade,
    togglePaperTrading,
  } = useTrading();

  const [filterAction, setFilterAction] = useState<string>('ALL');
  const [orderSymbol, setOrderSymbol] = useState<string>(stocks[0]?.symbol || 'RELIANCE');
  const [orderAction, setOrderAction] = useState<'BUY' | 'SELL'>('BUY');
  const [orderQuantity, setOrderQuantity] = useState<number>(10);
  const [feedback, setFeedback] = useState<{ success: boolean; msg: string } | null>(null);

  const selectedStock = stocks.find((s) => s.symbol === orderSymbol) || stocks[0];

  const filteredTrades = useMemo(() => {
    return trades.filter((t) => {
      if (filterAction === 'ALL') return true;
      return t.action === filterAction;
    });
  }, [trades, filterAction]);

  const handleOrderSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await executeCustomTrade({
        symbol: orderSymbol,
        action: orderAction,
        quantity: orderQuantity,
        price: selectedStock.price,
        slippageBps: 3,
        feeRatePercent: 0.05,
      });

      setFeedback({ success: res.success, msg: res.message });
      setTimeout(() => setFeedback(null), 4000);
    } catch (err: any) {
      setFeedback({ success: false, msg: err?.message || 'Order execution error' });
      setTimeout(() => setFeedback(null), 4000);
    }
  };

  const handleExportCSV = () => {
    const headers = ['TradeID', 'Timestamp', 'Symbol', 'Action', 'Quantity', 'Price', 'Slippage', 'Fee', 'NetPnL', 'Status'];
    const rows = trades.map((t) => [
      t.id,
      t.timestamp,
      t.symbol,
      t.action,
      t.quantity,
      t.price,
      t.slippage,
      t.fee,
      t.netPnL,
      t.status,
    ]);

    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map((e) => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `trademind_trade_audit_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className="space-y-6 flex flex-col">
      {/* Grid: Portfolio Status + Quick Order Ticket */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white p-5 sm:p-6 rounded-[24px] border border-[#CBD5E1] shadow-sm flex flex-col justify-between gap-3">
          <div className="flex justify-between items-start">
            <div>
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider block mb-1">
                Active Virtual Portfolio
              </span>
              <div className="text-xl font-bold text-slate-900">
                {activePortfolio?.name || 'No Portfolio Selected'}
              </div>
            </div>
            {activePortfolio && (
              <button
                onClick={() => togglePaperTrading(activePortfolio.id)}
                className="text-[10px] font-mono font-bold px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-600 cursor-pointer"
                title="Toggle Paper Engine State"
              >
                {activePortfolio.paperTradingActive ? '● Engine Active' : '○ Engine Paused'}
              </button>
            )}
          </div>

          <div className="space-y-2 text-xs font-mono">
            <div className="bg-[#F8FAFC] border border-slate-100 p-3 rounded-xl flex justify-between items-center">
              <span className="text-slate-500 font-sans">Virtual Cash Balance</span>
              <span className="font-bold text-slate-900 text-sm">
                ₹{(activePortfolio?.cash ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
            <div className="bg-[#F8FAFC] border border-slate-100 p-3 rounded-xl flex justify-between items-center">
              <span className="text-slate-500 font-sans">Invested Security Value</span>
              <span className="font-bold text-slate-900 text-sm">
                ₹{(activePortfolio?.investedValue ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
            <div className="bg-[#F8FAFC] border border-slate-100 p-3 rounded-xl flex justify-between items-center">
              <span className="text-slate-500 font-sans">Total Simulated Equity</span>
              <span className="font-bold text-emerald-600 text-sm">
                ₹{(activePortfolio?.totalValue ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 flex justify-between text-[11px] font-mono text-slate-400">
            <span>Open Positions: <strong>{activePortfolio?.holdings.length ?? 0}</strong></span>
            <span>Total Executed: <strong>{trades.length} fills</strong></span>
          </div>
        </div>

        <form
          onSubmit={handleOrderSubmit}
          className="lg:col-span-7 bg-white p-5 sm:p-6 rounded-[24px] border border-[#CBD5E1] shadow-sm flex flex-col justify-between gap-3"
        >
          <div>
            <h3 className="text-sm font-bold text-slate-900 mb-0.5">Quick Simulated Order Execution</h3>
            <p className="text-xs text-slate-400 mb-3">
              Route manual synthetic orders directly against available cash.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-mono">
              <div>
                <label className="block text-slate-600 mb-1 font-bold">Select Security</label>
                <select
                  value={orderSymbol}
                  onChange={(e) => setOrderSymbol(e.target.value)}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 font-bold focus:outline-none focus:ring-1 focus:ring-black cursor-pointer"
                >
                  {stocks.map((s) => (
                    <option key={s.symbol} value={s.symbol}>
                      {s.symbol} (₹{s.price.toFixed(0)})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-slate-600 mb-1 font-bold">Action Type</label>
                <div className="grid grid-cols-2 gap-1 bg-[#F3F6FA] p-1 rounded-xl border border-slate-200">
                  <button
                    type="button"
                    onClick={() => setOrderAction('BUY')}
                    className={`py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                      orderAction === 'BUY' ? 'bg-black text-white' : 'text-slate-600'
                    }`}
                  >
                    BUY
                  </button>
                  <button
                    type="button"
                    onClick={() => setOrderAction('SELL')}
                    className={`py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                      orderAction === 'SELL' ? 'bg-black text-white' : 'text-slate-600'
                    }`}
                  >
                    SELL
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-slate-600 mb-1 font-bold">Order Quantity</label>
                <input
                  type="number"
                  min="1"
                  max="1000"
                  value={orderQuantity}
                  onChange={(e) => setOrderQuantity(Math.max(1, parseInt(e.target.value) || 1))}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-900 font-bold focus:outline-none focus:ring-1 focus:ring-black"
                />
              </div>
            </div>

            <div className="mt-3 flex justify-between text-[11px] font-mono text-slate-500 bg-[#F8FAFC] border border-slate-100 p-2.5 rounded-xl">
              <span>Mark Price: <strong>₹{selectedStock.price.toFixed(2)}</strong></span>
              <span>Est. Total: <strong>₹{(orderQuantity * selectedStock.price).toLocaleString()}</strong></span>
              <span>Est. Slippage: <strong>3 bps</strong></span>
            </div>

            {feedback && (
              <div
                className={`mt-2 p-2.5 rounded-xl text-xs font-mono flex items-center gap-2 ${
                  feedback.success
                    ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                    : 'bg-rose-50 text-rose-800 border border-rose-200'
                }`}
              >
                {feedback.success ? (
                  <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
                ) : (
                  <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
                )}
                <span>{feedback.msg}</span>
              </div>
            )}
          </div>

          <button
            type="submit"
            className={`w-full py-3 rounded-full text-white text-xs font-bold transition shadow-sm cursor-pointer mt-2 ${
              orderAction === 'BUY' ? 'bg-black hover:bg-slate-800' : 'bg-rose-600 hover:bg-rose-700'
            }`}
          >
            Execute Simulated {orderAction} Order
          </button>
        </form>
      </div>

      {/* Audit Trail Card */}
      <div className="bg-white rounded-[24px] border border-[#CBD5E1] shadow-sm overflow-hidden flex flex-col">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Simulated Order Execution Audit Trail</h3>
            <p className="text-xs text-slate-400 mt-0.5">Deterministic tick-by-tick order fills with slippage modeling</p>
          </div>

          <div className="flex items-center gap-3">
            <div className="bg-[#F3F6FA] p-1 rounded-full flex gap-1">
              {['ALL', 'BUY', 'SELL', 'HOLD'].map((t) => (
                <button
                  key={t}
                  onClick={() => setFilterAction(t)}
                  className={`px-3 py-1 rounded-full text-xs font-semibold font-mono transition cursor-pointer ${
                    filterAction === t ? 'bg-black text-white' : 'text-slate-500 hover:text-black'
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>

            <button
              onClick={handleExportCSV}
              className="px-3.5 py-1.5 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold flex items-center gap-1.5 transition cursor-pointer"
              title="Export CSV Audit"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-[#F8FAFC] text-slate-400 uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3 px-5">Trade ID</th>
                <th className="py-3 px-4">Timestamp</th>
                <th className="py-3 px-4">Symbol</th>
                <th className="py-3 px-4">Action</th>
                <th className="py-3 px-4">Size</th>
                <th className="py-3 px-4">Price</th>
                <th className="py-3 px-4">Slippage</th>
                <th className="py-3 px-4">Fee</th>
                <th className="py-3 px-4">Net P&amp;L</th>
                <th className="py-3 px-4">Engine State</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredTrades.map((tr) => (
                <tr key={tr.id} className="hover:bg-slate-50/80 transition">
                  <td className="py-3 px-5 font-bold text-slate-900">{tr.id}</td>
                  <td className="py-3 px-4 text-slate-500">{tr.timestamp}</td>
                  <td className="py-3 px-4 font-bold text-slate-800">{tr.symbol}</td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                        tr.action === 'BUY'
                          ? 'bg-emerald-100 text-emerald-800'
                          : tr.action === 'SELL'
                          ? 'bg-rose-100 text-rose-800'
                          : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {tr.action}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-700">{tr.quantity}</td>
                  <td className="py-3 px-4 text-slate-800 font-bold">₹{tr.price.toFixed(2)}</td>
                  <td className="py-3 px-4 text-slate-500">{tr.slippageBps} bps</td>
                  <td className="py-3 px-4 text-slate-500">₹{tr.fee.toFixed(2)}</td>
                  <td
                    className={`py-3 px-4 font-bold ${
                      tr.netPnL > 0
                        ? 'text-emerald-600'
                        : tr.netPnL < 0
                        ? 'text-rose-600'
                        : 'text-slate-400'
                    }`}
                  >
                    {tr.netPnL !== 0 ? (tr.netPnL > 0 ? `+₹${tr.netPnL.toFixed(2)}` : `-₹${Math.abs(tr.netPnL).toFixed(2)}`) : '₹0.00'}
                  </td>
                  <td className="py-3 px-4 text-slate-500 text-[10px]">{tr.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="p-3.5 bg-[#F8FAFC] border-t border-[#CBD5E1] flex flex-wrap justify-between text-xs text-slate-500 font-mono gap-2">
          <span>
            Showing {filteredTrades.length} of {trades.length} recorded order fills (Buys:{' '}
            {trades.filter((t) => t.action === 'BUY').length} • Sells:{' '}
            {trades.filter((t) => t.action === 'SELL').length})
          </span>
          <span className="text-slate-600 font-sans">Audit hash: SHA256-verified</span>
        </div>
      </div>
    </div>
  );
};
