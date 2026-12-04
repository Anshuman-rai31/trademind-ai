import React, { useState, useEffect } from 'react';
import { useTrading } from '../TradingContext';
import { validateAllocations } from '../financeLogic';
import { PortfolioForecastSection } from './PortfolioForecastSection';
import {
  WalletCards,
  Plus,
  Trash2,
  X,
  TrendingUp,
  TrendingDown,
  AlertCircle,
  RefreshCw,
  Sliders,
  CheckCircle2,
  PieChart,
  ArrowRight,
  ShieldCheck,
  ShieldAlert,
  BrainCircuit,
  Sparkles,
  Layers,
  BarChart3,
  Activity,
  Gauge,
  Zap,
} from 'lucide-react';

export const PortfoliosView: React.FC = () => {
  const {
    portfolios,
    activePortfolioId,
    setActivePortfolioId,
    activePortfolio,
    stocks,
    buckets,
    createPortfolio,
    deletePortfolio,
    setSelectedStock,
    togglePaperTrading,
    executePolicyRebalance,
    executeRiskProtectionCheck,
    getPortfolioAnalytics,
    updatePortfolioBucketBackend,
  } = useTrading();

  // Create Virtual Portfolio Modal State
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newPortName, setNewPortName] = useState('');
  const [newPortCapital, setNewPortCapital] = useState<number>(100000);
  const [selectedBucketSource, setSelectedBucketSource] = useState<string>('all');
  const [createAllocations, setCreateAllocations] = useState<Record<string, number>>({});
  const [createErrorMsg, setCreateErrorMsg] = useState<string | null>(null);

  // Edit Internal Bucket Modal State
  const [showEditBucketModal, setShowEditBucketModal] = useState(false);
  const [editAllocations, setEditAllocations] = useState<Record<string, number>>({});
  const [isSavingBucket, setIsSavingBucket] = useState(false);

  // Delete Confirmation State
  const [deleteConfirmPort, setDeleteConfirmPort] = useState<{ id: string; name: string } | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [isRebalancing, setIsRebalancing] = useState(false);
  const [rebalanceMode, setRebalanceMode] = useState<'TARGET' | 'RISK_PARITY' | 'AI_CONVICTION'>('TARGET');
  const [isCheckingRisk, setIsCheckingRisk] = useState(false);
  const [analyticsData, setAnalyticsData] = useState<any>(null);
  const [isLoadingAnalytics, setIsLoadingAnalytics] = useState(false);
  const [portfolioSubTab, setPortfolioSubTab] = useState<'forecast' | 'holdings' | 'analytics' | 'both'>('forecast');

  useEffect(() => {
    if (activePortfolio && (portfolioSubTab === 'analytics' || portfolioSubTab === 'both')) {
      setIsLoadingAnalytics(true);
      getPortfolioAnalytics(activePortfolio.name || activePortfolio.id)
        .then((res) => {
          if (res.success && res.data) {
            setAnalyticsData(res.data);
          }
        })
        .finally(() => setIsLoadingAnalytics(false));
    }
  }, [activePortfolio?.id, activePortfolio?.name, portfolioSubTab]);

  const handleDeletePortfolio = async () => {
    if (!deleteConfirmPort) return;
    setIsDeleting(true);
    try {
      const res = await deletePortfolio(deleteConfirmPort.id);
      setDeleteConfirmPort(null);
      showToast(res.message, res.success ? 'success' : 'error');
    } catch (err: any) {
      showToast(err?.message || 'Failed to delete portfolio', 'error');
    } finally {
      setIsDeleting(false);
    }
  };
  const [toastMsg, setToastMsg] = useState<{ text: string; type: 'success' | 'error' | 'info' } | null>(null);

  const showToast = (text: string, type: 'success' | 'error' | 'info' = 'success') => {
    setToastMsg({ text, type });
    setTimeout(() => setToastMsg(null), 4000);
  };

  const handleCreateAllocationChange = (symbol: string, value: number) => {
    setCreateAllocations((prev) => ({
      ...prev,
      [symbol]: value,
    }));
  };

  const [isCreatingPortfolio, setIsCreatingPortfolio] = useState(false);

  const handleSavePortfolio = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPortName.trim()) {
      setCreateErrorMsg('Portfolio name is required.');
      return;
    }

    const validation = validateAllocations(createAllocations);
    if (!validation.isValid) {
      setCreateErrorMsg(validation.message || 'Invalid allocation configuration');
      return;
    }

    setIsCreatingPortfolio(true);
    setCreateErrorMsg(null);

    try {
      const res = await createPortfolio(newPortName, newPortCapital, createAllocations);
      if (res.success) {
        setShowCreateModal(false);
        setNewPortName('');
        setCreateAllocations({});
        showToast(res.message);
      } else {
        setCreateErrorMsg(res.message);
      }
    } catch (err: any) {
      setCreateErrorMsg(err?.message || 'Failed to create portfolio');
    } finally {
      setIsCreatingPortfolio(false);
    }
  };

  const openEditBucketModal = () => {
    if (!activePortfolio) return;
    setEditAllocations({ ...(activePortfolio.targetAllocations || {}) });
    setShowEditBucketModal(true);
  };

  const handleSaveBucketAllocations = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activePortfolio) return;
    const val = validateAllocations(editAllocations);
    if (!val.isValid) {
      showToast(val.message || 'Target weights must be between 0% and 100% and sum <= 100%.', 'error');
      return;
    }

    setIsSavingBucket(true);
    try {
      const res = await updatePortfolioBucketBackend(
        activePortfolio.name || activePortfolio.id,
        editAllocations
      );
      setShowEditBucketModal(false);
      showToast(res.message);
    } catch (err: any) {
      showToast(err.message || 'Failed to update internal bucket', 'error');
    } finally {
      setIsSavingBucket(false);
    }
  };

  const handleRebalance = async () => {
    if (!activePortfolio) return;
    setIsRebalancing(true);
    try {
      const res = await executePolicyRebalance(activePortfolio.name || activePortfolio.id, rebalanceMode);
      showToast(res.message, res.success ? 'success' : 'error');
      getPortfolioAnalytics(activePortfolio.name || activePortfolio.id).then((r) => r.data && setAnalyticsData(r.data));
    } catch (err: any) {
      showToast(err.message || 'Rebalancing failed', 'error');
    } finally {
      setIsRebalancing(false);
    }
  };

  const handleRunRiskProtection = async () => {
    if (!activePortfolio) return;
    setIsCheckingRisk(true);
    try {
      const res = await executeRiskProtectionCheck(activePortfolio.name || activePortfolio.id, 5.0, 12.0);
      showToast(res.message, res.success ? 'success' : 'info');
      getPortfolioAnalytics(activePortfolio.name || activePortfolio.id).then((r) => r.data && setAnalyticsData(r.data));
    } catch (err: any) {
      showToast(err?.message || 'Risk protection check failed', 'error');
    } finally {
      setIsCheckingRisk(false);
    }
  };

  const candidateStocks =
    selectedBucketSource === 'all'
      ? stocks
      : stocks.filter((s) => {
          const bucket = buckets.find((b) => b.id === selectedBucketSource);
          return bucket ? bucket.symbols.includes(s.symbol) : true;
        });

  const createValidation = validateAllocations(createAllocations);
  const editValidation = validateAllocations(editAllocations);

  const targetSymbols = Object.keys(activePortfolio?.targetAllocations || {});

  return (
    <div className="space-y-5 flex flex-col">
      {/* Header Card */}
      <div className="bg-white p-5 rounded-[24px] border border-[#CBD5E1] shadow-sm flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base font-bold text-slate-900">Portfolio &amp; Internal Bucket Management</h2>
            <span className="text-[10px] font-mono bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full font-bold">
              Autonomous Risk Guard
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time multi-portfolio valuation, internal bucket target weight reconfiguration, and one-click Softmax policy rebalancing.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={() => {
              setCreateAllocations({});
              setShowCreateModal(true);
            }}
            className="px-5 py-2.5 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md hover:scale-105 transition flex items-center gap-2 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>New Virtual Portfolio</span>
          </button>
        </div>
      </div>

      {toastMsg && (
        <div
          className={`p-3.5 rounded-2xl text-xs font-mono flex items-center gap-2 animate-in fade-in ${
            toastMsg.type === 'success'
              ? 'bg-emerald-50 border border-emerald-200 text-emerald-900'
              : toastMsg.type === 'error'
              ? 'bg-rose-50 border border-rose-200 text-rose-900'
              : 'bg-sky-50 border border-sky-200 text-sky-900'
          }`}
        >
          {toastMsg.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
          )}
          <span>{toastMsg.text}</span>
        </div>
      )}

      {/* Portfolio Selector Cards */}
      {portfolios.length === 0 ? (
        <div className="bg-white rounded-[24px] p-10 text-center border border-dashed border-slate-300 shadow-sm">
          <WalletCards className="w-10 h-10 text-slate-400 mx-auto mb-3" />
          <h3 className="text-base font-bold text-slate-800">No Portfolios Created Yet</h3>
          <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
            Create your first virtual portfolio to choose NSE stocks, track live valuations, and rebalance holdings.
          </p>
          <button
            type="button"
            onClick={() => {
              setCreateAllocations({});
              setShowCreateModal(true);
            }}
            className="mt-4 px-5 py-2.5 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md cursor-pointer inline-flex items-center gap-2"
          >
            <Plus className="w-4 h-4" />
            <span>Create Your First Portfolio</span>
          </button>
        </div>
      ) : (
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
        {portfolios.map((port) => {
          const isSelected = !!activePortfolio && (port.id === activePortfolioId || port.name === activePortfolio.name);
          return (
            <div
              key={port.id}
              onClick={() => setActivePortfolioId(port.id)}
              className={`p-5 rounded-[24px] border cursor-pointer transition shadow-sm flex flex-col justify-between gap-3 ${
                isSelected
                  ? 'bg-black text-white border-black ring-2 ring-black/10'
                  : 'bg-white hover:bg-slate-50 border-slate-200 text-slate-800'
              }`}
            >
              <div>
                <div className="flex justify-between items-start">
                  <div className="flex items-center gap-2">
                    <WalletCards className={`w-4 h-4 ${isSelected ? 'text-emerald-400' : 'text-slate-500'}`} />
                    <span className="font-bold text-xs truncate max-w-[130px]">{port.name}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`text-[10px] font-mono px-2 py-0.5 rounded-full ${
                        isSelected ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-600'
                      }`}
                    >
                      {port.paperTradingActive ? 'Running' : 'Paused'}
                    </span>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setDeleteConfirmPort({ id: port.id, name: port.name });
                      }}
                      className={`w-6 h-6 rounded-full flex items-center justify-center transition cursor-pointer ${
                        isSelected
                          ? 'text-white/60 hover:text-rose-400 hover:bg-white/10'
                          : 'text-slate-400 hover:text-rose-600 hover:bg-rose-50'
                      }`}
                      title={`Delete portfolio ${port.name}`}
                      aria-label={`Delete portfolio ${port.name}`}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <div className="text-2xl font-bold font-mono tracking-tight mt-3">
                  ₹{port.totalValue.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </div>

                <div className="flex items-center gap-2 text-xs font-medium mt-1">
                  <span
                    className={
                      port.totalPnL >= 0
                        ? isSelected
                          ? 'text-emerald-400 font-semibold'
                          : 'text-emerald-600 font-semibold'
                        : 'text-rose-500 font-semibold'
                    }
                  >
                    {port.totalPnL >= 0 ? '+' : ''}₹{port.totalPnL.toLocaleString('en-IN')} ({port.totalPnLPercent > 0 ? '+' : ''}
                    {port.totalPnLPercent}%)
                  </span>
                  <span className={`text-[11px] ${isSelected ? 'text-white/60' : 'text-slate-400'}`}>vs Seed</span>
                </div>
              </div>

              <div className="pt-3 border-t border-current/10 flex flex-col gap-2">
                <div className="flex justify-between text-[11px] font-mono opacity-80">
                  <span>Cash: ₹{port.cash.toLocaleString('en-IN')}</span>
                  <span>Holdings: {port.holdings.length}</span>
                </div>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    setActivePortfolioId(port.id);
                    setPortfolioSubTab('forecast');
                  }}
                  className={`w-full py-1.5 px-3 rounded-xl text-[11px] font-bold flex items-center justify-center gap-1.5 transition cursor-pointer ${
                    isSelected
                      ? 'bg-emerald-400 hover:bg-emerald-300 text-slate-950 shadow-xs'
                      : 'bg-slate-100 hover:bg-emerald-50 text-slate-700 hover:text-emerald-800'
                  }`}
                >
                  <BrainCircuit className="w-3.5 h-3.5" />
                  <span>Price Outlook (1D, 2D, 1M)</span>
                </button>
              </div>
            </div>
          );
        })}
      </div>
      )}

      {activePortfolio && (
      <>
      {/* Portfolio View Mode Switcher */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 bg-white p-3 rounded-[20px] border border-[#CBD5E1] shadow-xs">
        <div className="flex items-center gap-1.5 bg-[#F3F6FA] p-1 rounded-xl">
          <button
            onClick={() => setPortfolioSubTab('forecast')}
            className={`px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
              portfolioSubTab === 'forecast'
                ? 'bg-black text-white shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <BrainCircuit className="w-3.5 h-3.5 text-emerald-400" />
            <span>Price Outlook &amp; Signals</span>
          </button>
          <button
            onClick={() => setPortfolioSubTab('holdings')}
            className={`px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
              portfolioSubTab === 'holdings'
                ? 'bg-black text-white shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <PieChart className="w-3.5 h-3.5 text-indigo-400" />
            <span>Constituent Holdings & Bucket</span>
          </button>
          <button
            onClick={() => setPortfolioSubTab('analytics')}
            className={`px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
              portfolioSubTab === 'analytics'
                ? 'bg-black text-white shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <BarChart3 className="w-3.5 h-3.5 text-sky-400" />
            <span>Risk Analytics & Sectors</span>
          </button>
          <button
            onClick={() => setPortfolioSubTab('both')}
            className={`px-3 py-2 rounded-lg text-xs font-bold transition flex items-center gap-1.5 cursor-pointer ${
              portfolioSubTab === 'both'
                ? 'bg-black text-white shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Layers className="w-3.5 h-3.5 text-amber-400" />
            <span>View All</span>
          </button>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono text-slate-600 px-2">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          <span>Selected Portfolio: <strong className="text-slate-900">{activePortfolio.name}</strong></span>
        </div>
      </div>

      {/* Render AI Forecast Section */}
      {(portfolioSubTab === 'forecast' || portfolioSubTab === 'both') && (
        <PortfolioForecastSection
          portfolioNameOrId={activePortfolio.name || activePortfolio.id}
          portfolioDisplayName={activePortfolio.name}
        />
      )}

      {/* Render Internal Bucket Banner & Holdings */}
      {(portfolioSubTab === 'holdings' || portfolioSubTab === 'both') && (
        <>
          {/* Internal Bucket Configuration Banner */}
          <div className="bg-white p-5 rounded-[24px] border border-[#CBD5E1] shadow-sm flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Sliders className="w-4 h-4 text-emerald-600" />
            <h3 className="text-sm font-bold text-slate-900">
              Internal Stock Bucket Allocations: <span className="text-emerald-700">{activePortfolio.name}</span>
            </h3>
          </div>
          <div className="flex flex-wrap items-center gap-2 mt-2">
            {targetSymbols.length > 0 ? (
              targetSymbols.map((sym) => {
                const targetW = activePortfolio.targetAllocations[sym] || 0;
                const holding = activePortfolio.holdings.find((h) => h.symbol === sym);
                const actualW = holding ? holding.weightPercent : 0;
                return (
                  <div
                    key={sym}
                    className="inline-flex items-center gap-1.5 bg-[#F3F6FA] border border-slate-200 px-3 py-1 rounded-full text-xs font-mono"
                  >
                    <span className="font-bold text-slate-800">{sym}:</span>
                    <span className="text-emerald-700 font-bold">{targetW}% Target</span>
                    <span className="text-slate-400 text-[10px]">({actualW}% Act.)</span>
                  </div>
                );
              })
            ) : (
              <span className="text-xs font-mono text-slate-400 italic">
                No internal bucket configured yet. Click "Configure Bucket" to assign target weights.
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-full text-xs font-mono">
            <span className="text-slate-400 font-bold">Mode:</span>
            <select
              value={rebalanceMode}
              onChange={(e) => setRebalanceMode(e.target.value as any)}
              className="bg-transparent text-slate-800 font-bold text-xs focus:outline-none cursor-pointer"
              title="Select dynamic allocation logic"
            >
              <option value="TARGET">⚡ Target Bucket</option>
              <option value="AI_CONVICTION">📈 Momentum Conviction</option>
              <option value="RISK_PARITY">🛡️ Risk-Parity (Inverse Vol)</option>
            </select>
          </div>

          <button
            onClick={openEditBucketModal}
            className="px-4 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
          >
            <Sliders className="w-3.5 h-3.5" />
            <span>Configure Weights</span>
          </button>

          <button
            onClick={handleRunRiskProtection}
            disabled={isCheckingRisk}
            className="px-3.5 py-2 rounded-full bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-700 text-xs font-bold transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            title="Scan positions against automated Stop-Loss (-5%) and Take-Profit (+12%) triggers"
          >
            <ShieldAlert className={`w-3.5 h-3.5 text-rose-600 ${isCheckingRisk ? 'animate-pulse' : ''}`} />
            <span>{isCheckingRisk ? 'Checking Shield...' : '🛡️ Risk Shield Check'}</span>
          </button>

          <button
            onClick={handleRebalance}
            disabled={isRebalancing || targetSymbols.length === 0}
            className="px-4 py-2 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold transition flex items-center gap-1.5 shadow-sm cursor-pointer disabled:opacity-50"
            title="Execute simulated rebalance orders towards target allocations with simulated slippage and fees"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRebalancing ? 'animate-spin' : ''}`} />
            <span>{isRebalancing ? 'Rebalancing...' : '⚡ Rebalance Portfolio'}</span>
          </button>
        </div>
      </div>

      {/* Holdings Table Section */}
      <div className="bg-white rounded-[24px] border border-[#CBD5E1] shadow-sm overflow-hidden flex flex-col">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-slate-900">{activePortfolio.name} Holdings</h3>
              <span className="text-[10px] font-mono bg-emerald-50 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200 font-bold">
                Active Selection
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Seed: ₹{activePortfolio.initialCapital.toLocaleString('en-IN')} • Cash Reserve: ₹{activePortfolio.cash.toLocaleString('en-IN')} (
              {((activePortfolio.cash / Math.max(activePortfolio.totalValue, 1)) * 100).toFixed(1)}%)
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => togglePaperTrading(activePortfolio.id)}
              className={`px-4 py-1.5 rounded-full text-xs font-bold transition flex items-center gap-1.5 cursor-pointer ${
                activePortfolio.paperTradingActive
                  ? 'bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100'
                  : 'bg-emerald-600 text-white hover:bg-emerald-700'
              }`}
            >
              <span>{activePortfolio.paperTradingActive ? 'Pause Engine' : 'Resume Paper Trading'}</span>
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-[#F8FAFC] text-slate-400 uppercase text-[10px] tracking-wider border-b border-slate-100">
              <tr>
                <th className="py-3 px-5">Security</th>
                <th className="py-3 px-4">Shares Held</th>
                <th className="py-3 px-4">Avg Entry Price</th>
                <th className="py-3 px-4">Current Price</th>
                <th className="py-3 px-4">Cost Basis</th>
                <th className="py-3 px-4">Market Value</th>
                <th className="py-3 px-4">Unrealized P&amp;L</th>
                <th className="py-3 px-4">Target vs Actual</th>
                <th className="py-3 px-4 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {activePortfolio.holdings.map((h) => {
                const isProfit = h.unrealizedPnL >= 0;
                const stockObj = stocks.find((s) => s.symbol === h.symbol);
                const targetPct = activePortfolio.targetAllocations[h.symbol] || 0;

                return (
                  <tr key={h.symbol} className="hover:bg-slate-50/80 transition">
                    <td className="py-3.5 px-5">
                      <div className="font-bold text-slate-900 font-sans leading-tight">{h.symbol}</div>
                      <div className="text-[10px] text-slate-400 font-sans leading-tight mt-0.5">{h.name}</div>
                    </td>
                    <td className="py-3.5 px-4 font-bold text-slate-800">{h.shares}</td>
                    <td className="py-3.5 px-4 text-slate-600">₹{h.averagePrice.toFixed(2)}</td>
                    <td className="py-3.5 px-4 font-bold text-slate-900">₹{h.currentPrice.toFixed(2)}</td>
                    <td className="py-3.5 px-4 text-slate-600">₹{h.investedValue.toLocaleString()}</td>
                    <td className="py-3.5 px-4 font-bold text-slate-900">₹{h.currentValue.toLocaleString()}</td>
                    <td className={`py-3.5 px-4 font-bold ${isProfit ? 'text-emerald-600' : 'text-rose-600'}`}>
                      <div className="flex items-center gap-1">
                        {isProfit ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                        <span>
                          {isProfit ? '+' : ''}₹{h.unrealizedPnL.toFixed(2)} ({h.unrealizedPnLPercent}%)
                        </span>
                      </div>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-800">{h.weightPercent}%</span>
                        <span className="text-[10px] text-slate-400">/ {targetPct}%</span>
                        <div className="w-14 bg-slate-100 h-1.5 rounded-full overflow-hidden">
                          <div className="bg-black h-full rounded-full" style={{ width: `${Math.min(h.weightPercent, 100)}%` }} />
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button
                        onClick={() => stockObj && setSelectedStock(stockObj)}
                        className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-[11px] font-sans font-semibold cursor-pointer"
                      >
                        Details
                      </button>
                    </td>
                  </tr>
                );
              })}

              {activePortfolio.holdings.length === 0 && (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-slate-400 font-sans">
                    No holdings in this portfolio yet. Click "Rebalance Portfolio" to deploy target weights or place a BUY order in Paper Trading.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="p-3.5 bg-[#F8FAFC] border-t border-[#CBD5E1] flex flex-col sm:flex-row justify-between items-start sm:items-center text-xs text-slate-500 font-mono gap-2">
          <span>Gross Exposure: <strong>{((activePortfolio.investedValue / Math.max(activePortfolio.totalValue, 1)) * 100).toFixed(1)}% NAV</strong></span>
          <span>Cash Reserve: <strong>₹{activePortfolio.cash.toLocaleString('en-IN')} ({((activePortfolio.cash / Math.max(activePortfolio.totalValue, 1)) * 100).toFixed(1)}%)</strong></span>
        </div>
      </div>
      </>
      )}

      {/* Portfolio Risk Analytics & Sector Exposure Section */}
      {(portfolioSubTab === 'analytics' || portfolioSubTab === 'both') && (
        <div className="bg-white rounded-[24px] border border-[#CBD5E1] shadow-sm p-5 space-y-5">
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 pb-4 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-sky-600" />
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Institutional Risk Analytics &amp; Sector Composition
                </h3>
                <p className="text-xs text-slate-500 font-mono mt-0.5">
                  Portfolio: {activePortfolio.name} • Benchmark: NIFTY 50 Index
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-[11px] font-mono bg-sky-50 text-sky-800 px-3 py-1 rounded-full border border-sky-200 font-bold flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-sky-600" />
                Active Risk Model
              </span>
            </div>
          </div>

          {isLoadingAnalytics ? (
            <div className="py-8 text-center text-xs font-mono text-slate-400 animate-pulse">
              Computing covariance matrix, VaR, and sector exposures...
            </div>
          ) : analyticsData ? (
            <>
              {/* Quantitative Metrics Cards */}
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
                <div className="bg-[#F8FAFC] border border-slate-200/80 p-3.5 rounded-2xl">
                  <div className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider">Portfolio Beta</div>
                  <div className="text-lg font-mono font-bold text-slate-900 mt-1">
                    {analyticsData.metrics?.portfolio_beta?.toFixed(2) ?? '0.00'}x
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">vs NIFTY 50 (1.0x)</div>
                </div>

                <div className="bg-[#F8FAFC] border border-slate-200/80 p-3.5 rounded-2xl">
                  <div className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider">Annualized Vol</div>
                  <div className="text-lg font-mono font-bold text-slate-900 mt-1">
                    {analyticsData.metrics?.annualized_volatility_pct?.toFixed(1) ?? '0.0'}%
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">Realized volatility</div>
                </div>

                <div className="bg-[#F8FAFC] border border-slate-200/80 p-3.5 rounded-2xl">
                  <div className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider">Sharpe Ratio</div>
                  <div className={`text-lg font-mono font-bold mt-1 ${(analyticsData.metrics?.sharpe_ratio ?? 0) >= 1 ? 'text-emerald-600' : 'text-slate-900'}`}>
                    {(analyticsData.metrics?.sharpe_ratio ?? 0) >= 0 ? '+' : ''}{(analyticsData.metrics?.sharpe_ratio ?? 0).toFixed(2)}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">Risk-free rf=5%</div>
                </div>

                <div className="bg-[#F8FAFC] border border-slate-200/80 p-3.5 rounded-2xl">
                  <div className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider">Max Drawdown</div>
                  <div className="text-lg font-mono font-bold text-rose-600 mt-1">
                    {analyticsData.metrics?.max_drawdown_pct?.toFixed(2) ?? '0.00'}%
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">Peak-to-trough</div>
                </div>

                <div className="bg-[#F8FAFC] border border-slate-200/80 p-3.5 rounded-2xl">
                  <div className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider">1-Day 95% VaR</div>
                  <div className="text-lg font-mono font-bold text-amber-600 mt-1">
                    ₹{(analyticsData.metrics?.var_95_daily_amount ?? 0).toLocaleString('en-IN')}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">{analyticsData.metrics?.var_95_daily_pct ?? 0}% of NAV</div>
                </div>
              </div>

              {/* Sector Exposure Breakdown */}
              <div className="space-y-3 pt-2">
                <div className="flex justify-between items-center text-xs font-mono font-bold text-slate-700">
                  <span>Sector Allocation Breakdown</span>
                  <span className="text-slate-400">Total Capital: ₹{analyticsData.total_value?.toLocaleString('en-IN')}</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {analyticsData.sectors?.map((sec: any) => (
                    <div key={sec.sector} className="bg-slate-50/80 border border-slate-100 p-3 rounded-xl space-y-1.5">
                      <div className="flex justify-between items-center text-xs font-mono">
                        <span className="font-bold text-slate-800">{sec.sector}</span>
                        <span className="font-bold text-slate-900">{sec.weight_pct}% (₹{sec.value?.toLocaleString('en-IN')})</span>
                      </div>
                      <div className="w-full bg-slate-200 h-2 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            sec.sector.includes('Cash')
                              ? 'bg-slate-400'
                              : sec.sector.includes('Bank')
                              ? 'bg-blue-500'
                              : sec.sector.includes('Tech')
                              ? 'bg-indigo-500'
                              : sec.sector.includes('Energy')
                              ? 'bg-amber-500'
                              : 'bg-emerald-500'
                          }`}
                          style={{ width: `${Math.min(100, Math.max(0, sec.weight_pct))}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="py-6 text-center text-xs font-mono text-slate-400">
              No analytics data available yet. Click Rebalance or add bucket stocks to compute exposure.
            </div>
          )}
        </div>
      )}
      </>
      )}

      {/* Edit Internal Bucket Modal */}
      {showEditBucketModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] w-full max-w-xl p-6 sm:p-7 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95">
            <div className="flex justify-between items-center pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Sliders className="w-5 h-5 text-emerald-600" />
                <h3 className="text-base font-bold text-slate-900">Configure Internal Bucket Weights</h3>
              </div>
              <button
                onClick={() => setShowEditBucketModal(false)}
                className="w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveBucketAllocations} className="space-y-4 text-xs font-mono">
              <div className="flex justify-between items-center">
                <span className="font-bold text-slate-700">Internal Stocks &amp; Target Allocations</span>
                <span className={`font-bold ${editValidation.isValid ? 'text-emerald-600' : 'text-rose-600'}`}>
                  Target: {editValidation.totalAllocated}% • Cash: {editValidation.remainingCashPercent}%
                </span>
              </div>

              <div className="max-h-60 overflow-y-auto space-y-2.5 p-3 bg-[#F3F6FA] rounded-2xl border border-slate-200">
                {stocks.map((st) => {
                  const currentWeight = editAllocations[st.symbol] || 0;
                  return (
                    <div key={st.symbol} className="bg-white p-2.5 rounded-xl border border-slate-200 flex items-center justify-between gap-3">
                      <div className="w-36">
                        <span className="font-bold text-slate-900 block leading-tight">{st.symbol}</span>
                        <span className="text-[10px] text-slate-400 block truncate leading-tight mt-0.5">₹{st.price.toFixed(0)}</span>
                      </div>
                      <input
                        type="range"
                        min="0"
                        max="60"
                        step="5"
                        value={currentWeight}
                        onChange={(e) =>
                          setEditAllocations((prev) => ({
                            ...prev,
                            [st.symbol]: parseFloat(e.target.value),
                          }))
                        }
                        className="flex-1 accent-black cursor-pointer"
                      />
                      <div className="w-14 text-right font-bold text-slate-900">{currentWeight}%</div>
                    </div>
                  );
                })}
              </div>

              <div className="pt-3 border-t border-slate-100 flex justify-end gap-2 font-sans">
                <button
                  type="button"
                  onClick={() => setShowEditBucketModal(false)}
                  className="px-4 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!editValidation.isValid || isSavingBucket}
                  className="px-5 py-2 rounded-full bg-black hover:bg-slate-800 disabled:opacity-40 text-white text-xs font-bold shadow-md cursor-pointer"
                >
                  {isSavingBucket ? 'Saving...' : 'Save Bucket Configuration'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Create Virtual Portfolio Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-[28px] w-full max-w-2xl p-6 sm:p-7 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95">
            <div className="flex justify-between items-center pb-3 border-b border-slate-100">
              <h3 className="text-base font-bold text-slate-900">Create Virtual Portfolio</h3>
              <button
                onClick={() => setShowCreateModal(false)}
                className="w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSavePortfolio} className="space-y-4 text-xs font-mono">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-slate-700 font-bold mb-1">Portfolio Name *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Core NSE Bluechips"
                    value={newPortName}
                    onChange={(e) => setNewPortName(e.target.value)}
                    className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-800 font-sans focus:outline-none focus:ring-2 focus:ring-black"
                  />
                </div>

                <div>
                  <label className="block text-slate-700 font-bold mb-1">Virtual Starting Capital (₹) *</label>
                  <input
                    type="number"
                    min="1000"
                    max="10000000"
                    step="5000"
                    value={newPortCapital}
                    onChange={(e) => setNewPortCapital(parseInt(e.target.value) || 100000)}
                    className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-800 font-sans focus:outline-none focus:ring-2 focus:ring-black"
                  />
                </div>
              </div>

              <div>
                <label className="block text-slate-700 font-bold mb-1">Select Base Bucket Universe</label>
                <select
                  value={selectedBucketSource}
                  onChange={(e) => setSelectedBucketSource(e.target.value)}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-800 font-sans focus:outline-none focus:ring-2 focus:ring-black cursor-pointer"
                >
                  <option value="all">All NSE Equities ({stocks.length} stocks)</option>
                  {buckets.map((b) => (
                    <option key={b.id} value={b.id}>
                      Bucket: {b.name} ({b.symbols.length} stocks)
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <div className="flex justify-between items-center mb-1.5">
                  <span className="font-bold text-slate-700">Target Asset Weights (%)</span>
                  <span
                    className={`font-bold ${
                      createValidation.isValid ? 'text-emerald-600' : 'text-rose-600'
                    }`}
                  >
                    Allocated: {createValidation.totalAllocated}% • Cash: {createValidation.remainingCashPercent}%
                  </span>
                </div>

                <div className="max-h-48 overflow-y-auto space-y-2 p-2 bg-[#F3F6FA] rounded-xl border border-slate-200">
                  {candidateStocks.map((st) => {
                    const currentWeight = createAllocations[st.symbol] || 0;
                    return (
                      <div key={st.symbol} className="bg-white p-2.5 rounded-lg border border-slate-200 flex items-center justify-between gap-3">
                        <div className="w-40">
                          <span className="font-bold text-slate-900 block leading-tight">{st.symbol}</span>
                          <span className="text-[10px] text-slate-400 block truncate leading-tight mt-0.5">{st.name}</span>
                        </div>
                        <input
                          type="range"
                          min="0"
                          max="50"
                          step="1"
                          value={currentWeight}
                          onChange={(e) => handleCreateAllocationChange(st.symbol, parseFloat(e.target.value))}
                          className="flex-1 accent-black cursor-pointer"
                        />
                        <div className="w-16 text-right font-bold text-slate-900">
                          {currentWeight}%
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {createErrorMsg && (
                <div className="p-3 bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-xl flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0" />
                  <span>{createErrorMsg}</span>
                </div>
              )}

              <div className="pt-3 border-t border-slate-100 flex justify-end gap-2 font-sans">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!createValidation.isValid || isCreatingPortfolio}
                  className="px-5 py-2 rounded-full bg-black hover:bg-slate-800 disabled:opacity-40 text-white text-xs font-bold shadow-md cursor-pointer flex items-center gap-1.5"
                >
                  {isCreatingPortfolio ? 'Creating...' : 'Create Portfolio'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Portfolio Confirmation Modal */}
      {deleteConfirmPort && (
        <div className="fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[26px] w-full max-w-sm p-6 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center shrink-0">
                <Trash2 className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900">Delete Portfolio</h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Are you sure you want to remove <strong>"{deleteConfirmPort.name}"</strong>?
                </p>
              </div>
            </div>

            <p className="text-xs text-slate-600 bg-slate-50 p-3 rounded-xl border border-slate-100">
              This will permanently delete this portfolio, its target bucket configuration, and its simulated holdings.
            </p>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setDeleteConfirmPort(null)}
                className="px-4 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleDeletePortfolio}
                disabled={isDeleting}
                className="px-5 py-2 rounded-full bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold shadow-md transition cursor-pointer disabled:opacity-50"
              >
                {isDeleting ? 'Deleting...' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
