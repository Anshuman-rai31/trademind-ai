import React, { useState } from 'react';
import { useTrading } from '../TradingContext';
import {
  Plus,
  Trash2,
  Layers,
  X,
  ArrowRight,
  Sparkles,
  Rocket,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
  TrendingUp,
  TrendingDown,
  Minus,
} from 'lucide-react';

export const StockBucketsView: React.FC = () => {
  const {
    buckets,
    stocks,
    createBucket,
    deleteBucket,
    addStockToBucket,
    removeStockFromBucket,
    setActiveTab,
    setSelectedStock,
    createPortfolioFromBucket,
    predictBucketSignals,
  } = useTrading();

  // Create Bucket Modal State
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [bucketName, setBucketName] = useState('');
  const [bucketDesc, setBucketDesc] = useState('');
  const [selectedSymbols, setSelectedSymbols] = useState<string[]>([]);
  const [colorPick, setColorPick] = useState('#00C087');

  // Launch Portfolio Modal State
  const [showLaunchModal, setShowLaunchModal] = useState(false);
  const [launchBucketId, setLaunchBucketId] = useState<string | null>(null);
  const [launchPortName, setLaunchPortName] = useState('');
  const [launchCapital, setLaunchCapital] = useState<number>(100000);
  const [isLaunching, setIsLaunching] = useState(false);

  // Predictions State: bucketId -> symbol -> { action, confidence, price, rationale }
  const [predictions, setPredictions] = useState<
    Record<string, Record<string, { action: 'BUY' | 'SELL' | 'HOLD'; confidence: number; price: number; rationale: string }>>
  >({});
  const [predictingBucketId, setPredictingBucketId] = useState<string | null>(null);

  // Add stock to existing bucket modal / inline state
  const [activeAddStockBucketId, setActiveAddStockBucketId] = useState<string | null>(null);
  const [addStockSymbol, setAddStockSymbol] = useState<string>('');

  const [toastMsg, setToastMsg] = useState<{ type: 'success' | 'info'; text: string } | null>(null);

  const showToast = (text: string, type: 'success' | 'info' = 'success') => {
    setToastMsg({ type, text });
    setTimeout(() => setToastMsg(null), 4000);
  };

  const handleToggleSymbol = (sym: string) => {
    setSelectedSymbols((prev) =>
      prev.includes(sym) ? prev.filter((s) => s !== sym) : [...prev, sym]
    );
  };

  const handleSaveBucket = (e: React.FormEvent) => {
    e.preventDefault();
    if (!bucketName.trim()) return;
    createBucket(bucketName, bucketDesc, selectedSymbols, colorPick);
    setShowCreateModal(false);
    setBucketName('');
    setBucketDesc('');
    setSelectedSymbols([]);
    showToast(`Created stock bucket "${bucketName}" with ${selectedSymbols.length} constituents.`);
  };

  const openLaunchModal = (bucketId: string) => {
    const bucket = buckets.find((b) => b.id === bucketId);
    if (!bucket) return;
    setLaunchBucketId(bucketId);
    setLaunchPortName(`${bucket.name} Alpha Fund`);
    setLaunchCapital(100000);
    setShowLaunchModal(true);
  };

  const handleConfirmLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!launchBucketId || !launchPortName.trim()) return;
    setIsLaunching(true);
    try {
      const res = await createPortfolioFromBucket(launchBucketId, launchPortName, launchCapital);
      setShowLaunchModal(false);
      showToast(res.message);
      // Automatically switch to Portfolios tab to view the live created portfolio
      setTimeout(() => {
        setActiveTab('portfolios');
      }, 1000);
    } catch (err: any) {
      showToast(err.message || 'Failed to deploy portfolio', 'info');
    } finally {
      setIsLaunching(false);
    }
  };

  const handlePredictBucket = async (bucketId: string) => {
    const bucket = buckets.find((b) => b.id === bucketId);
    if (!bucket || bucket.symbols.length === 0) return;

    setPredictingBucketId(bucketId);
    try {
      const res = await predictBucketSignals(bucket.symbols);
      setPredictions((prev) => ({
        ...prev,
        [bucketId]: res,
      }));
      showToast(`Evaluated AI PPO policy across ${bucket.symbols.length} stocks in ${bucket.name}.`);
    } catch (err: any) {
      showToast('Signal evaluation encountered an error.', 'info');
    } finally {
      setPredictingBucketId(null);
    }
  };

  const handleAddStock = (bucketId: string) => {
    if (!addStockSymbol) return;
    addStockToBucket(bucketId, addStockSymbol);
    setActiveAddStockBucketId(null);
    setAddStockSymbol('');
    showToast(`Added ${addStockSymbol} to bucket.`);
  };

  return (
    <div className="space-y-5 flex flex-col">
      {/* Header Card */}
      <div className="bg-white p-5 rounded-[24px] border border-[#CBD5E1] shadow-sm flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base font-bold text-slate-900">Thematic Stock Buckets &amp; Baskets</h2>
            <span className="text-[10px] font-mono bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full font-bold">
              RL Policy Enabled
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Group securities into custom quantitative research baskets, predict BUY/HOLD/SELL signals with PPO AI, and deploy instantly to live virtual portfolios.
          </p>
        </div>

        <button
          onClick={() => setShowCreateModal(true)}
          className="px-5 py-2.5 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md hover:scale-105 transition flex items-center gap-2 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>Create New Bucket</span>
        </button>
      </div>

      {toastMsg && (
        <div
          className={`p-3.5 rounded-2xl text-xs font-mono flex items-center gap-2 animate-in fade-in ${
            toastMsg.type === 'success'
              ? 'bg-emerald-50 border border-emerald-200 text-emerald-900'
              : 'bg-sky-50 border border-sky-200 text-sky-900'
          }`}
        >
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{toastMsg.text}</span>
        </div>
      )}

      {/* Buckets Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {buckets.map((bucket) => {
          const bucketPredictions = predictions[bucket.id] || {};
          const isPredicting = predictingBucketId === bucket.id;
          const availableStocksToAdd = stocks.filter((s) => !bucket.symbols.includes(s.symbol));

          return (
            <div
              key={bucket.id}
              className="bg-white rounded-[24px] p-5 sm:p-6 border border-[#CBD5E1] shadow-sm flex flex-col justify-between gap-4 transition hover:border-slate-300"
            >
              <div>
                {/* Bucket Header */}
                <div className="flex justify-between items-start pb-3 border-b border-slate-100">
                  <div className="flex items-center gap-3">
                    <div
                      className="w-10 h-10 rounded-2xl flex items-center justify-center text-white font-bold shrink-0 shadow-sm"
                      style={{ backgroundColor: bucket.color || '#00C087' }}
                    >
                      <Layers className="w-5 h-5" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-slate-900 leading-tight">{bucket.name}</h3>
                      <span className="text-[11px] font-mono text-slate-400 mt-0.5 block">
                        {bucket.symbols.length} Constituents • Updated {new Date(bucket.updatedAt).toLocaleDateString()}
                      </span>
                    </div>
                  </div>

                  <button
                    onClick={() => deleteBucket(bucket.id)}
                    className="w-8 h-8 rounded-full text-slate-400 hover:text-rose-600 hover:bg-rose-50 flex items-center justify-center transition cursor-pointer"
                    title="Delete Bucket"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                <p className="text-xs text-slate-600 mt-3 leading-relaxed">
                  {bucket.description || 'Custom user-curated stock basket.'}
                </p>

                {/* Constituents with Prediction Badges */}
                <div className="mt-4">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-mono uppercase text-slate-400 tracking-wider font-bold">
                      Basket Constituents &amp; AI Status
                    </span>
                    <button
                      onClick={() => setActiveAddStockBucketId(activeAddStockBucketId === bucket.id ? null : bucket.id)}
                      className="text-[11px] text-emerald-600 hover:text-emerald-700 font-bold flex items-center gap-1 cursor-pointer"
                    >
                      <Plus className="w-3 h-3" />
                      <span>Add Stock</span>
                    </button>
                  </div>

                  {/* Inline Add Stock Dropdown */}
                  {activeAddStockBucketId === bucket.id && (
                    <div className="p-2.5 bg-slate-50 border border-slate-200 rounded-xl mb-3 flex items-center gap-2 text-xs font-mono">
                      <select
                        value={addStockSymbol}
                        onChange={(e) => setAddStockSymbol(e.target.value)}
                        className="flex-1 bg-white border border-slate-200 rounded-lg p-1.5 text-slate-800"
                      >
                        <option value="">-- Choose Stock to Add --</option>
                        {availableStocksToAdd.map((st) => (
                          <option key={st.symbol} value={st.symbol}>
                            {st.symbol} ({st.name}) - ₹{st.price.toFixed(0)}
                          </option>
                        ))}
                      </select>
                      <button
                        onClick={() => handleAddStock(bucket.id)}
                        disabled={!addStockSymbol}
                        className="px-3 py-1.5 rounded-lg bg-black text-white font-bold disabled:opacity-40 cursor-pointer text-xs"
                      >
                        Add
                      </button>
                      <button
                        onClick={() => setActiveAddStockBucketId(null)}
                        className="p-1.5 text-slate-400 hover:text-slate-600 cursor-pointer"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2">
                    {bucket.symbols.map((sym) => {
                      const st = stocks.find((s) => s.symbol === sym);
                      const pred = bucketPredictions[sym];

                      return (
                        <div
                          key={sym}
                          className="inline-flex items-center gap-2 bg-[#F3F6FA] border border-slate-200/90 px-3 py-1.5 rounded-xl text-xs font-mono font-medium text-slate-800 hover:border-black transition"
                        >
                          <span
                            onClick={() => st && setSelectedStock(st)}
                            className="cursor-pointer hover:underline font-bold text-slate-900"
                            title="View Stock Details"
                          >
                            {sym}
                          </span>
                          <span className="text-[11px] text-slate-500">
                            ₹{st ? st.price.toFixed(0) : '—'}
                          </span>

                          {/* AI Prediction Badge if available */}
                          {pred ? (
                            <span
                              className={`px-2 py-0.5 rounded-md text-[10px] font-bold ${
                                pred.action === 'BUY'
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : pred.action === 'SELL'
                                  ? 'bg-rose-100 text-rose-800'
                                  : 'bg-slate-200 text-slate-700'
                              }`}
                              title={pred.rationale}
                            >
                              {pred.action} ({Math.round(pred.confidence * 100)}%)
                            </span>
                          ) : (
                            <span className="text-[10px] text-slate-400 font-mono italic">
                              AI: unread
                            </span>
                          )}

                          <button
                            onClick={() => removeStockFromBucket(bucket.id, sym)}
                            className="text-slate-400 hover:text-rose-600 ml-0.5 cursor-pointer"
                            title={`Remove ${sym} from bucket`}
                          >
                            <X className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      );
                    })}

                    {bucket.symbols.length === 0 && (
                      <span className="text-xs text-slate-400 italic">No stocks in bucket. Click "+ Add Stock" to begin.</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Action Buttons: Predict AI Signals & Launch Portfolio */}
              <div className="pt-3.5 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2.5 mt-2">
                <button
                  onClick={() => handlePredictBucket(bucket.id)}
                  disabled={isPredicting || bucket.symbols.length === 0}
                  className="px-3.5 py-2 rounded-full bg-sky-50 hover:bg-sky-100 text-sky-800 border border-sky-200 text-xs font-bold transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                  title="Predict BUY / HOLD / SELL recommendations across all stocks using PPO model"
                >
                  <Sparkles className={`w-3.5 h-3.5 text-sky-600 ${isPredicting ? 'animate-spin' : ''}`} />
                  <span>{isPredicting ? 'Predicting AI Signals...' : 'Predict Buy/Sell/Hold'}</span>
                </button>

                <button
                  onClick={() => openLaunchModal(bucket.id)}
                  disabled={bucket.symbols.length === 0}
                  className="px-4 py-2 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold transition flex items-center gap-1.5 shadow-sm cursor-pointer disabled:opacity-50"
                  title="Deploy this thematic basket into a virtual trading portfolio"
                >
                  <Rocket className="w-3.5 h-3.5 text-emerald-400" />
                  <span>Launch Portfolio</span>
                  <ArrowRight className="w-3.5 h-3.5 ml-0.5" />
                </button>
              </div>
            </div>
          );
        })}

        {buckets.length === 0 && (
          <div className="col-span-2 bg-white rounded-[24px] p-10 text-center border border-dashed border-slate-300">
            <h4 className="text-base font-bold text-slate-700">No Stock Buckets Created</h4>
            <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
              Organize stocks into thematic groupings to quickly test, evaluate PPO buy/sell/hold predictions, and allocate capital in your portfolios.
            </p>
            <button
              onClick={() => setShowCreateModal(true)}
              className="mt-4 px-6 py-2.5 rounded-full bg-black text-white text-xs font-bold cursor-pointer"
            >
              Create Your First Bucket
            </button>
          </div>
        )}
      </div>

      {/* Launch Portfolio from Bucket Modal */}
      {showLaunchModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] w-full max-w-md p-6 sm:p-7 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95">
            <div className="flex justify-between items-center pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Rocket className="w-5 h-5 text-emerald-600" />
                <h3 className="text-base font-bold text-slate-900">Launch Portfolio from Bucket</h3>
              </div>
              <button
                onClick={() => setShowLaunchModal(false)}
                className="w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleConfirmLaunch} className="space-y-4 text-xs font-mono">
              <p className="text-slate-600 font-sans text-xs">
                This will create a new virtual trading portfolio with equal-weighted target allocations across the constituents of the bucket, persisted in the backend database.
              </p>

              <div>
                <label className="block text-slate-700 font-bold mb-1">Portfolio Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Energy Transition Fund"
                  value={launchPortName}
                  onChange={(e) => setLaunchPortName(e.target.value)}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-800 font-sans focus:outline-none focus:ring-2 focus:ring-black"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-bold mb-1">Starting Virtual Capital (₹) *</label>
                <input
                  type="number"
                  min="1000"
                  max="10000000"
                  step="5000"
                  required
                  value={launchCapital}
                  onChange={(e) => setLaunchCapital(Number(e.target.value))}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-800 font-sans focus:outline-none focus:ring-2 focus:ring-black"
                />
              </div>

              <div className="pt-3 border-t border-slate-100 flex justify-end gap-2 font-sans">
                <button
                  type="button"
                  onClick={() => setShowLaunchModal(false)}
                  className="px-4 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isLaunching}
                  className="px-5 py-2 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md cursor-pointer disabled:opacity-50"
                >
                  {isLaunching ? 'Deploying...' : 'Deploy Portfolio'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Create Bucket Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] w-full max-w-xl p-6 sm:p-7 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95">
            <div className="flex justify-between items-center pb-3 border-b border-slate-100">
              <h3 className="text-base font-bold text-slate-900">Create New Stock Bucket</h3>
              <button
                onClick={() => setShowCreateModal(false)}
                className="w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveBucket} className="space-y-4 text-xs font-mono">
              <div>
                <label className="block text-slate-700 font-bold mb-1">Bucket Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Infrastructure Supercycle"
                  value={bucketName}
                  onChange={(e) => setBucketName(e.target.value)}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-800 font-sans focus:outline-none focus:ring-2 focus:ring-black"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-bold mb-1">Description</label>
                <textarea
                  rows={2}
                  placeholder="Thematic investment hypothesis or trading rules..."
                  value={bucketDesc}
                  onChange={(e) => setBucketDesc(e.target.value)}
                  className="w-full bg-[#F3F6FA] border border-slate-200 rounded-xl p-2.5 text-slate-800 font-sans focus:outline-none focus:ring-2 focus:ring-black"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-bold mb-1.5">
                  Select Constituents ({selectedSymbols.length} selected)
                </label>
                <div className="max-h-44 overflow-y-auto space-y-1.5 p-2 bg-[#F3F6FA] rounded-xl border border-slate-200">
                  {stocks.map((stock) => {
                    const isSelected = selectedSymbols.includes(stock.symbol);
                    return (
                      <div
                        key={stock.symbol}
                        onClick={() => handleToggleSymbol(stock.symbol)}
                        className={`p-2 rounded-lg flex items-center justify-between cursor-pointer transition ${
                          isSelected ? 'bg-black text-white' : 'bg-white hover:bg-slate-100 text-slate-800'
                        }`}
                      >
                        <div>
                          <span className="font-bold">{stock.symbol}</span>
                          <span className="text-[11px] opacity-70 ml-2">{stock.name}</span>
                        </div>
                        <span className="font-bold">₹{stock.price.toFixed(0)}</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="block text-slate-700 font-bold mb-1.5">Color Tag</label>
                <div className="flex gap-2">
                  {['#00C087', '#0284C7', '#F7931A', '#8B5CF6', '#F43F5E', '#0B1320'].map((c) => (
                    <button
                      key={c}
                      type="button"
                      onClick={() => setColorPick(c)}
                      className={`w-7 h-7 rounded-full border-2 transition cursor-pointer ${
                        colorPick === c ? 'border-black scale-110' : 'border-transparent'
                      }`}
                      style={{ backgroundColor: c }}
                    />
                  ))}
                </div>
              </div>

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
                  className="px-5 py-2 rounded-full bg-black hover:bg-slate-800 text-white text-xs font-bold shadow-md cursor-pointer"
                >
                  Create Bucket
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
