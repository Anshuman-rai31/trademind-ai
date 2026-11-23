import EquityChartPanel from "../components/dashboard/EquityChartPanel";
import StatTiles from "../components/dashboard/StatTiles";
import RegimePanel from "../components/dashboard/RegimePanel";
import RiskPanel from "../components/dashboard/RiskPanel";
import AgentCard from "../components/dashboard/AgentCard";
import TradeTable from "../components/dashboard/TradeTable";

export default function Dashboard() {
  return (
    <div className="mx-auto max-w-7xl px-6 py-8">
      {/* Top: equity curve + portfolio value */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <EquityChartPanel />
        </div>
        <div>
          <AgentCard />
        </div>
      </div>

      {/* Stat tiles */}
      <div className="mt-4">
        <StatTiles />
      </div>

      {/* Regime + Risk panels */}
      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <RegimePanel />
        <RiskPanel />
      </div>

      {/* Trade history */}
      <div className="mt-4">
        <TradeTable />
      </div>
    </div>
  );
}
