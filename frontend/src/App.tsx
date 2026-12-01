import React from 'react';
import { TradingProvider, useTrading } from './TradingContext';
import { Sidebar } from './components/Sidebar';
import { Header } from './components/Header';
import { StockDetailsModal } from './components/StockDetailsModal';
import { OverviewView } from './components/OverviewView';
import { ExploreStocksView } from './components/ExploreStocksView';
import { StockBucketsView } from './components/StockBucketsView';
import { PortfoliosView } from './components/PortfoliosView';
import { PaperTradingView } from './components/PaperTradingView';
import { SignalsView } from './components/SignalsView';
import { Shield } from 'lucide-react';

const DashboardContent: React.FC = () => {
  const { activeTab, selectedStock, setSelectedStock } = useTrading();

  return (
    <div className="min-h-screen w-full bg-[#518f9e] p-3 sm:p-4 md:p-5 flex gap-3 sm:gap-4 md:gap-5 font-sans antialiased text-slate-900">
      {/* Slim vertical sidebar rail */}
      <Sidebar />

      {/* Main content wrapped in large clean card */}
      <main className="flex-1 bg-white rounded-[32px] p-4 sm:p-6 md:p-7 shadow-2xl shadow-slate-950/20 border border-white/60 flex flex-col min-w-0 relative">
        <Header />

        <div className="flex-1 flex flex-col min-w-0 mt-2">
          {activeTab === 'overview' && <OverviewView />}
          {activeTab === 'explore' && <ExploreStocksView />}
          {activeTab === 'buckets' && <StockBucketsView />}
          {activeTab === 'portfolios' && <PortfoliosView />}
          {activeTab === 'paper' && <PaperTradingView />}
          {activeTab === 'signals' && <SignalsView />}
        </div>

        <footer className="mt-8 pt-4 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between text-[11px] text-slate-400 gap-2">
          <div className="flex items-center gap-1.5">
            <Shield className="w-3.5 h-3.5 text-slate-400 shrink-0" />
            <span>
              TradeMind quantitative trading &amp; simulation platform. Real-time NSE data &amp; institutional PPO alpha strategy engine.
            </span>
          </div>
          <div className="font-mono text-slate-500">
            Quantitative Research • Risk Management • Simulated Execution
          </div>
        </footer>
      </main>

      {selectedStock && (
        <StockDetailsModal stock={selectedStock} onClose={() => setSelectedStock(null)} />
      )}
    </div>
  );
};

export default function App() {
  return (
    <TradingProvider>
      <DashboardContent />
    </TradingProvider>
  );
}
