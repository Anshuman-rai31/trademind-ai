import { useApiData } from "../../hooks/useApiData";
import { getMetrics } from "../../api/client";
import type { Metrics } from "../../api/types";
import { TileSkeleton } from "../shared/Skeleton";
import { ErrorState } from "../shared/ErrorState";

export default function StatTiles() {
  const { data, status, error, refetch } = useApiData(getMetrics);

  if (status === "loading") {
    return (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {Array.from({ length: 6 }).map((_, i) => <TileSkeleton key={i} />)}
      </div>
    );
  }
  if (status === "error") return <ErrorState message={error ?? undefined} onRetry={refetch} />;
  if (!data) return null;

  const raw = data as any;
  const tiles: { label: string; value: string; accent?: boolean }[] = [
    { label: "Sharpe", value: (data.sharpe ?? 0).toFixed(2) },
    { label: "Sortino", value: (data.sortino ?? 0).toFixed(2) },
    { label: "Max Drawdown", value: `${((data.maxDrawdown ?? raw.max_drawdown ?? 0) * 100).toFixed(1)}%` },
    { label: "Win Rate", value: `${((data.winRate ?? raw.win_rate ?? 0) * 100).toFixed(0)}%` },
    {
      label: "Total Costs",
      value: `₹${(raw.total_cost ?? raw.total_fees ?? 0).toFixed(0)}`,
      accent: true,
    },
    { label: "N Trades", value: String(Math.round(raw.n_trades ?? 0)) },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {tiles.map((t) => (
        <div key={t.label} className="panel p-4">
          <p className="eyebrow mb-2">{t.label}</p>
          <p className={`font-mono text-lg ${t.accent ? "text-gold" : "text-bone"}`}>{t.value}</p>
        </div>
      ))}
    </div>
  );
}
