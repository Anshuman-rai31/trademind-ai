import { useApiData } from "../../hooks/useApiData";
import { getRisk } from "../../api/client";
import { PanelSkeleton } from "../shared/Skeleton";
import { ErrorState } from "../shared/ErrorState";

export default function RiskPanel() {
  const { data, status, error, refetch } = useApiData(getRisk);

  return (
    <div className="panel p-5">
      <h3 className="eyebrow mb-4">Risk Layer</h3>
      {status === "loading" && <PanelSkeleton lines={4} />}
      {status === "error" && <ErrorState message={error ?? undefined} onRetry={refetch} />}
      {status === "success" && data && (
        <div className="space-y-3">
          <RiskRow label="Max Position" value={`${((data.maxPosition ?? 0.95) * 100).toFixed(0)}%`} />
          <RiskRow label="Exposure" value={`${((data.exposure ?? 0.75) * 100).toFixed(0)}%`} />
          <RiskRow label="Leverage" value={`${data.leverage ?? 0}x`} />
          <div className="flex items-center justify-between border-t border-ink-600 pt-3">
            <span className="eyebrow">Circuit Breaker</span>
            <span
              className={`rounded-full px-2.5 py-0.5 font-mono text-xs ${
                (data.circuitBreaker ?? "OK") === "OK"
                  ? "bg-gain/15 text-gain"
                  : "bg-loss/15 text-loss"
              }`}
            >
              {data.circuitBreaker ?? "OK"}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}

function RiskRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm text-bone-dim">{label}</span>
      <span className="font-mono text-sm text-bone">{value}</span>
    </div>
  );
}
