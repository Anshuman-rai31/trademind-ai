import { useState, useCallback, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { runBacktest, getBacktest } from "../api/client";
import type { BacktestRequest, BacktestResult, AgentType } from "../api/types";
import { PanelSkeleton } from "../components/shared/Skeleton";
import { ErrorState } from "../components/shared/ErrorState";
import { EmptyState } from "../components/shared/EmptyState";

export default function Backtest() {
  const [form, setForm] = useState<BacktestRequest>({
    agentType: "PPO",
    symbol: "BTC-USD",
    startDate: "2022-01-01",
    endDate: "2024-01-01",
    feeRate: 0.001,
    slippageRate: 0.0005,
  });

  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const handleRun = useCallback(async () => {
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      const { id } = await runBacktest(form);
      // Poll until complete.
      pollRef.current = setInterval(async () => {
        try {
          const r = await getBacktest(id);
          setResult(r);
          if (r.status === "completed" || r.status === "failed") {
            if (pollRef.current) clearInterval(pollRef.current);
            setRunning(false);
          }
        } catch {
          if (pollRef.current) clearInterval(pollRef.current);
          setRunning(false);
          setError("Polling failed");
        }
      }, 1000);
    } catch (e) {
      setRunning(false);
      setError(e instanceof Error ? e.message : "Backtest failed");
    }
  }, [form]);

  // Cleanup on unmount.
  if (pollRef.current && !running) {
    clearInterval(pollRef.current);
    pollRef.current = null;
  }

  const isComplete = result?.status === "completed";

  return (
    <div className="mx-auto max-w-7xl px-6 py-8">
      <h1 className="mb-6 text-2xl font-light text-bone">Backtest Runner</h1>

      {/* Runner form */}
      <div className="panel mb-6 p-5">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* Agent type */}
          <div>
            <label className="eyebrow mb-2 block">Agent Type</label>
            <div className="flex gap-1">
              {(["PPO", "SAC"] as AgentType[]).map((t) => (
                <button
                  key={t}
                  onClick={() => setForm({ ...form, agentType: t })}
                  className={`rounded px-2.5 py-1.5 font-mono text-xs transition-colors ${
                    form.agentType === t ? "bg-gold/20 text-gold" : "border border-ink-500 text-bone-faint hover:text-bone"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>
          {/* Symbol */}
          <div>
            <label className="eyebrow mb-2 block">Asset</label>
            <select
              value={form.symbol}
              onChange={(e) => setForm({ ...form, symbol: e.target.value })}
              className="w-full rounded border border-ink-500 bg-ink-800 px-3 py-2 font-mono text-sm text-bone"
            >
              <option value="BTC-USD">BTC-USD</option>
              <option value="ETH-USD">ETH-USD</option>
              <option value="SOL-USD">SOL-USD</option>
            </select>
          </div>
          {/* Fee rate */}
          <div>
            <label className="eyebrow mb-2 block">Fee Rate (bps)</label>
            <input
              type="number"
              value={form.feeRate * 10000}
              onChange={(e) => setForm({ ...form, feeRate: Number(e.target.value) / 10000 })}
              className="w-full rounded border border-ink-500 bg-ink-800 px-3 py-2 font-mono text-sm text-bone"
            />
          </div>
          {/* Slippage rate */}
          <div>
            <label className="eyebrow mb-2 block">Slippage (bps)</label>
            <input
              type="number"
              value={form.slippageRate * 10000}
              onChange={(e) => setForm({ ...form, slippageRate: Number(e.target.value) / 10000 })}
              className="w-full rounded border border-ink-500 bg-ink-800 px-3 py-2 font-mono text-sm text-bone"
            />
          </div>
        </div>
        <button
          onClick={handleRun}
          disabled={running}
          className="pill-btn-primary mt-4 text-xs disabled:opacity-50"
        >
          {running ? "Running…" : "Run Backtest"}
        </button>
      </div>

      {/* Progress indicator */}
      <AnimatePresence>
        {running && result && result.progress < 100 && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="mb-4 panel p-4"
          >
            <div className="mb-2 flex items-center justify-between">
              <span className="eyebrow">Progress</span>
              <span className="font-mono text-sm text-gold">{result.progress.toFixed(0)}%</span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-ink-700">
              <motion.div
                className="h-full rounded-full bg-gold"
                animate={{ width: `${result.progress}%` }}
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Error */}
      {error && <ErrorState message={error} onRetry={() => setError(null)} />}

      {/* Results */}
      {isComplete && result && (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
          {/* Note */}
          <div className="rounded-lg border border-ink-600 bg-ink-900/80 px-4 py-2 text-sm text-bone-dim">
            Results are <span className="text-bone">net of fees and slippage</span> and out-of-sample.
            <span className="ml-2 rounded-full border border-ink-600 px-1.5 py-0.5 font-mono text-eyebrow text-bone-faint">SIMULATED</span>
          </div>

          {/* Metrics */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
            {[
              { label: "Sharpe", value: result.metrics.sharpe.toFixed(2) },
              { label: "Sortino", value: result.metrics.sortino.toFixed(2) },
              { label: "Max DD", value: `${(result.metrics.maxDrawdown * 100).toFixed(1)}%` },
              { label: "Win Rate", value: `${(result.metrics.winRate * 100).toFixed(0)}%` },
              { label: "Avg Win", value: result.metrics.avgWin.toFixed(0) },
              { label: "Avg Loss", value: result.metrics.avgLoss.toFixed(0) },
              { label: "Total Costs", value: result.totalCosts.toFixed(2), accent: true },
            ].map((m) => (
              <div key={m.label} className="panel p-3">
                <p className="eyebrow mb-1">{m.label}</p>
                <p className={`font-mono text-sm ${m.accent ? "text-gold" : "text-bone"}`}>{m.value}</p>
              </div>
            ))}
          </div>

          {/* Equity curve vs baselines */}
          {result.equity.length > 0 && (
            <div className="panel p-5">
              <h3 className="eyebrow mb-3">Equity vs Baselines</h3>
              <ResponsiveContainer width="100%" height={260}>
                <LineChart data={result.equity} margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1A1A1A" />
                  <XAxis dataKey="t" tick={{ fill: "#5A5854", fontSize: 10 }} axisLine={{ stroke: "#222" }} />
                  <YAxis tick={{ fill: "#5A5854", fontSize: 10 }} axisLine={{ stroke: "#222" }} />
                  <Tooltip contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 12 }} />
                  <Line type="monotone" dataKey="equity" stroke="#D9B45A" strokeWidth={2} dot={false} name="Strategy" />
                  <Line type="monotone" dataKey="buyHold" stroke="#6B9E6B" strokeWidth={1.5} dot={false} strokeDasharray="4 4" name="Buy & Hold" />
                  <Line type="monotone" dataKey="maCross" stroke="#9A968E" strokeWidth={1.5} dot={false} strokeDasharray="2 2" name="MA Cross" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Per-trade table */}
          {result.trades.length > 0 && (
            <div className="panel p-5">
              <h3 className="eyebrow mb-3">Per-Trade Table</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-ink-600">
                      {["Time", "Asset", "Side", "Qty", "Price", "Fee", "Slip", "P&L"].map((h) => (
                        <th key={h} className="px-3 py-2 text-left font-mono text-xs text-bone-faint">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {result.trades.map((t) => (
                      <tr key={t.id} className="border-b border-ink-700/50 hover:bg-ink-800/50">
                        <td className="px-3 py-1.5 font-mono text-xs text-bone-dim">{new Date(t.t).toLocaleDateString()}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-bone">{t.asset}</td>
                        <td className={`px-3 py-1.5 font-mono text-xs ${t.side === "buy" ? "text-gain" : "text-loss"}`}>{t.side.toUpperCase()}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-bone-dim">{t.qty.toFixed(4)}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-bone-dim">{t.price.toFixed(2)}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-bone-faint">{t.fee.toFixed(2)}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-bone-faint">{t.slippage.toFixed(2)}</td>
                        <td className={`px-3 py-1.5 font-mono text-xs ${t.pnl > 0 ? "text-gain" : "text-loss"}`}>{t.pnl > 0 ? "+" : ""}{t.pnl.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </motion.div>
      )}

      {!running && !result && !error && <EmptyState message="Configure and run a backtest to see results." />}
    </div>
  );
}
