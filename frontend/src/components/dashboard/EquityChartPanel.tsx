import { useState } from "react";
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
  ReferenceLine,
} from "recharts";
import { useApiData } from "../../hooks/useApiData";
import { getEquityCurve } from "../../api/client";
import type { Range } from "../../api/types";
import { ChartSkeleton } from "../shared/Skeleton";
import { ErrorState } from "../shared/ErrorState";
import { EmptyState } from "../shared/EmptyState";

const RANGES: Range[] = ["1d", "1w", "1m", "all"];

export default function EquityChartPanel() {
  const [range, setRange] = useState<Range>("1m");
  const { data, status, error, refetch } = useApiData(() => getEquityCurve(range), [range]);

  return (
    <div className="panel p-5">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="eyebrow">Equity Curve</h3>
        <div className="flex gap-1">
          {RANGES.map((r) => (
            <button
              key={r}
              onClick={() => setRange(r)}
              className={`rounded px-2.5 py-1 font-mono text-xs transition-colors ${
                range === r ? "bg-gold/20 text-gold" : "text-bone-faint hover:text-bone"
              }`}
            >
              {r.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      {status === "loading" && <ChartSkeleton />}
      {status === "error" && <ErrorState message={error ?? undefined} onRetry={refetch} />}
      {status === "success" && data && data.points && data.points.length === 0 && <EmptyState />}
      {status === "success" && data && data.points && data.points.length > 0 && (
        <div className="space-y-2">
          {/* Equity + benchmarks */}
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={data.points} margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1A1A1A" />
              <XAxis
                dataKey="t"
                tick={{ fill: "#5A5854", fontSize: 10 }}
                tickFormatter={(v: string) => new Date(v).toLocaleDateString("en-US", { month: "short", day: "numeric" })}
                axisLine={{ stroke: "#222" }}
              />
              <YAxis tick={{ fill: "#5A5854", fontSize: 10 }} axisLine={{ stroke: "#222" }} />
              <Tooltip
                contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: "#9A968E" }}
                itemStyle={{ color: "#EDEAE2" }}
              />
              <Line type="monotone" dataKey="equity" stroke="#D9B45A" strokeWidth={2} dot={false} name="Strategy" />
              <Line type="monotone" dataKey="buyHold" stroke="#6B9E6B" strokeWidth={1.5} dot={false} strokeDasharray="4 4" name="Buy & Hold" />
              <Line type="monotone" dataKey="maCross" stroke="#9A968E" strokeWidth={1.5} dot={false} strokeDasharray="2 2" name="MA Crossover" />
            </LineChart>
          </ResponsiveContainer>

          {/* Drawdown shaded */}
          <div>
            <p className="eyebrow mb-1">Drawdown</p>
            <ResponsiveContainer width="100%" height={60}>
              <AreaChart data={data.points} margin={{ top: 0, right: 8, left: 8, bottom: 0 }}>
                <defs>
                  <linearGradient id="ddGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#B06B6B" stopOpacity={0.3} />
                    <stop offset="100%" stopColor="#B06B6B" stopOpacity={0.05} />
                  </linearGradient>
                </defs>
                <XAxis dataKey="t" hide />
                <YAxis tick={{ fill: "#5A5854", fontSize: 9 }} domain={["auto", 0]} />
                <Area type="monotone" dataKey="drawdown" stroke="#B06B6B" strokeWidth={1} fill="url(#ddGrad)" name="Drawdown" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
}
