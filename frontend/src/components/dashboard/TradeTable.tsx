import { useState, useMemo } from "react";
import { useApiData } from "../../hooks/useApiData";
import { getTrades } from "../../api/client";
import type { Trade } from "../../api/types";
import { PanelSkeleton } from "../shared/Skeleton";
import { ErrorState } from "../shared/ErrorState";
import { EmptyState } from "../shared/EmptyState";

type SortKey = keyof Pick<Trade, "t" | "asset" | "side" | "qty" | "price" | "fee" | "slippage" | "pnl">;

export default function TradeTable() {
  const { data, status, error, refetch } = useApiData(getTrades);
  const [sortKey, setSortKey] = useState<SortKey>("t");
  const [sortDesc, setSortDesc] = useState(true);
  const [activeRow, setActiveRow] = useState<number | null>(null);

  const sortedTrades = useMemo(() => {
    if (!data?.trades) return [];
    const sorted = [...data.trades].sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (typeof av === "string" && typeof bv === "string") {
        return sortDesc ? bv.localeCompare(av) : av.localeCompare(bv);
      }
      return sortDesc ? (bv as number) - (av as number) : (av as number) - (bv as number);
    });
    return sorted;
  }, [data, sortKey, sortDesc]);

  const handleSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortDesc(!sortDesc);
    } else {
      setSortKey(key);
      setSortDesc(true);
    }
  };

  const headers: { key: SortKey; label: string }[] = [
    { key: "t", label: "Time" },
    { key: "asset", label: "Asset" },
    { key: "side", label: "Side" },
    { key: "qty", label: "Qty" },
    { key: "price", label: "Price" },
    { key: "fee", label: "Fee" },
    { key: "slippage", label: "Slip" },
    { key: "pnl", label: "P&L" },
  ];

  return (
    <div className="panel p-5">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="eyebrow">Trade History</h3>
        <span className="rounded-full border border-ink-600 px-1.5 py-0.5 font-mono text-eyebrow text-bone-faint">
          SIMULATED
        </span>
      </div>
      {status === "loading" && <PanelSkeleton lines={6} />}
      {status === "error" && <ErrorState message={error ?? undefined} onRetry={refetch} />}
      {status === "success" && data && data.trades.length === 0 && <EmptyState message="No trades yet" />}
      {status === "success" && data && data.trades.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-ink-600">
                {headers.map((h) => (
                  <th
                    key={h.key}
                    onClick={() => handleSort(h.key)}
                    className="cursor-pointer px-3 py-2 text-left font-mono text-xs text-bone-faint transition-colors hover:text-bone"
                  >
                    {h.label}
                    {sortKey === h.key && <span className="ml-1 text-gold">{sortDesc ? "↓" : "↑"}</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sortedTrades.slice(0, 50).map((t) => (
                <tr
                  key={t.id}
                  onClick={() => setActiveRow(t.id === activeRow ? null : t.id)}
                  className={`border-b border-ink-700/50 transition-colors ${
                    t.id === activeRow ? "bg-gold/5" : "hover:bg-ink-800/50"
                  }`}
                >
                  <td className="px-3 py-1.5 font-mono text-xs text-bone-dim">
                    {new Date(t.t).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                  </td>
                  <td className="px-3 py-1.5 font-mono text-xs text-bone">{t.asset}</td>
                  <td className={`px-3 py-1.5 font-mono text-xs ${t.side === "buy" ? "text-gain" : "text-loss"}`}>
                    {t.side.toUpperCase()}
                  </td>
                  <td className="px-3 py-1.5 font-mono text-xs text-bone-dim">{t.qty.toFixed(4)}</td>
                  <td className="px-3 py-1.5 font-mono text-xs text-bone-dim">{t.price.toFixed(2)}</td>
                  <td className="px-3 py-1.5 font-mono text-xs text-bone-faint">{t.fee.toFixed(2)}</td>
                  <td className="px-3 py-1.5 font-mono text-xs text-bone-faint">{t.slippage.toFixed(2)}</td>
                  <td className={`px-3 py-1.5 font-mono text-xs ${t.pnl > 0 ? "text-gain" : t.pnl < 0 ? "text-loss" : "text-bone-faint"}`}>
                    {t.pnl > 0 ? "+" : ""}{t.pnl.toFixed(2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
