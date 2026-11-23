import { useState, useCallback } from "react";
import { motion } from "framer-motion";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApiData } from "../../hooks/useApiData";
import { usePolling } from "../../hooks/usePolling";
import { getAgent, trainAgent, paperToggle } from "../../api/client";
import type { AgentType } from "../../api/types";
import { PanelSkeleton } from "../shared/Skeleton";
import { ErrorState } from "../shared/ErrorState";
import { Toggle } from "../shared/Toggle";

export default function AgentCard() {
  const { data, status, error, refetch } = useApiData(getAgent);
  const [agentType, setAgentType] = useState<AgentType>("PPO");
  const [training, setTraining] = useState(false);
  const [paperOn, setPaperOn] = useState(false);
  const [toggleError, setToggleError] = useState(false);

  // Poll agent status every 3s while training is running.
  const { data: polled } = usePolling(getAgent, 3000, training);
  const liveData = polled ?? data;
  const liveRewardCurve = liveData?.rewardCurve ?? [];

  const handleTrain = useCallback(async () => {
    setTraining(true);
    try {
      await trainAgent({ agentType, symbol: "BTC-USD", totalTimesteps: 50_000 });
    } catch {
      setTraining(false);
    }
  }, [agentType]);

  // Stop polling when status transitions to done/idle.
  if (liveData && liveData.status === "done" && training) {
    setTimeout(() => setTraining(false), 100);
  }

  const handlePaperToggle = useCallback(async () => {
    setToggleError(false);
    const prev = paperOn;
    setPaperOn(!prev); // optimistic
    try {
      const res = await paperToggle({ model_name: agentType.toLowerCase() + "_model", symbol: "BTC-USD" });
      setPaperOn(res.paperTrading);
    } catch {
      setPaperOn(prev); // rollback
      setToggleError(true);
    }
  }, [agentType, paperOn]);

  return (
    <div className="panel p-5">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="eyebrow">Agent</h3>
        {/* PPO / SAC selector */}
        <div className="flex gap-1">
          {(["PPO", "SAC"] as AgentType[]).map((t) => (
            <button
              key={t}
              onClick={() => setAgentType(t)}
              className={`rounded px-2.5 py-1 font-mono text-xs transition-colors ${
                agentType === t ? "bg-gold/20 text-gold" : "text-bone-faint hover:text-bone"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      {status === "loading" && <PanelSkeleton lines={4} />}
      {status === "error" && <ErrorState message={error ?? undefined} onRetry={refetch} />}
      {status === "success" && liveData && (
        <div className="space-y-4">
          {/* Status badge */}
          <div className="flex items-center gap-2">
            <span className={`inline-block h-2 w-2 rounded-full ${
              liveData.status === "running" ? "animate-pulse bg-gold" :
              liveData.status === "done" ? "bg-gain" :
              liveData.status === "error" ? "bg-loss" : "bg-bone-faint"
            }`} />
            <span className="font-mono text-sm capitalize text-bone-dim">{liveData.status}</span>
          </div>

          {/* Reward curve */}
          <div>
            <p className="eyebrow mb-2">Reward Curve</p>
            <ResponsiveContainer width="100%" height={100}>
              <LineChart data={liveRewardCurve} margin={{ top: 0, right: 4, left: 4, bottom: 0 }}>
                <XAxis dataKey="t" hide />
                <YAxis tick={{ fill: "#5A5854", fontSize: 9 }} domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 11 }}
                />
                <Line type="monotone" dataKey="reward" stroke="#D9B45A" strokeWidth={1.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {/* Train button */}
          <button
            onClick={handleTrain}
            disabled={training}
            className="pill-btn-primary w-full justify-center text-xs disabled:opacity-50"
          >
            {training ? "Training…" : "Train Agent"}
          </button>

          {/* Paper trading toggle */}
          <div className="flex items-center justify-between border-t border-ink-600 pt-3">
            <div className="flex items-center gap-2">
              <span className="text-sm text-bone-dim">Paper Trading</span>
              <span className="rounded-full border border-ink-600 px-1.5 py-0.5 font-mono text-eyebrow text-bone-faint">
                SIMULATED
              </span>
            </div>
            <div className="flex items-center gap-2">
              {toggleError && <span className="text-xs text-loss">Error</span>}
              <Toggle checked={paperOn} onChange={handlePaperToggle} label="Paper trading" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
