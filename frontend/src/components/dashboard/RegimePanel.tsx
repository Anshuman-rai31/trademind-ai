import { useApiData } from "../../hooks/useApiData";
import { getRegime } from "../../api/client";
import { PanelSkeleton } from "../shared/Skeleton";
import { ErrorState } from "../shared/ErrorState";
import { EmptyState } from "../shared/EmptyState";

const REGIME_COLORS: Record<string, string> = {
  trending: "bg-gold/30",
  range_bound: "bg-gain/20",
  high_volatility: "bg-loss/30",
  unknown: "bg-ink-600",
};

export default function RegimePanel() {
  const { data, status, error, refetch } = useApiData(getRegime);

  return (
    <div className="panel p-5">
      <h3 className="eyebrow mb-4">Regime Detection</h3>
      {status === "loading" && <PanelSkeleton lines={3} />}
      {status === "error" && <ErrorState message={error ?? undefined} onRetry={refetch} />}
      {status === "success" && data && (
        <div className="space-y-4">
          {/* Current regime */}
          <div className="flex items-center gap-3">
            <span className={`inline-block h-3 w-3 rounded-full ${REGIME_COLORS[data.current] ?? REGIME_COLORS[data.label as string] ?? "bg-ink-600"}`} />
            <span className="font-mono text-sm capitalize text-bone">
              {(data.current ?? data.label ?? "unknown").replace(/_/g, " ")}
            </span>
          </div>

          {/* Timeline strip */}
          {data.timeline && data.timeline.length > 0 && (
          <div>
            <p className="eyebrow mb-2">30-Bar Timeline</p>
            <div className="flex gap-px">
              {data.timeline.map((pt, i) => (
                <div
                  key={i}
                  className={`h-8 flex-1 rounded-sm ${REGIME_COLORS[pt.regime] ?? "bg-ink-600"}`}
                  title={`${new Date(pt.t).toLocaleDateString()}: ${pt.regime}`}
                />
              ))}
            </div>
          </div>
          )}

          {/* Allocations */}
          {data.allocations && data.allocations.length > 0 && (
          <div>
            <p className="eyebrow mb-2">Agent Allocations</p>
            <div className="space-y-1.5">
              {data.allocations.map((a) => (
                <div key={a.asset} className="flex items-center justify-between text-sm">
                  <span className="font-mono text-bone-dim">{a.asset}</span>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-bone">{(a.weight * 100).toFixed(0)}%</span>
                    <span className={`font-mono text-xs ${a.action === "buy" ? "text-gain" : a.action === "sell" ? "text-loss" : "text-bone-faint"}`}>
                      {a.action.toUpperCase()}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
          )}

          {/* Flat backend fields */}
          {data.trend && (
            <div className="text-sm text-bone-dim">
              Trend: <span className="capitalize text-bone">{data.trend}</span>
              {data.confidence !== undefined && <span className="ml-2 text-bone-faint">({(data.confidence * 100).toFixed(0)}% conf)</span>}
            </div>
          )}
        </div>
      )}
      {status === "success" && !data && <EmptyState />}
    </div>
  );
}
