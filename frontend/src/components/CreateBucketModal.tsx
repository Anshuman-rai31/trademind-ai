import React, { useState } from 'react';
import { X } from 'lucide-react';
import { useTrading } from '../TradingContext';

interface CreateBucketModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated?: (bucketName: string, symbolCount: number) => void;
}

const BUCKET_COLORS = ['#00C087', '#0284C7', '#F7931A', '#8B5CF6', '#F43F5E', '#0B1320'];

export const CreateBucketModal: React.FC<CreateBucketModalProps> = ({
  isOpen,
  onClose,
  onCreated,
}) => {
  const { stocks, createBucket } = useTrading();
  const [bucketName, setBucketName] = useState('');
  const [bucketDesc, setBucketDesc] = useState('');
  const [selectedSymbols, setSelectedSymbols] = useState<string[]>([]);
  const [colorPick, setColorPick] = useState('#00C087');

  if (!isOpen) return null;

  const handleToggleSymbol = (sym: string) => {
    setSelectedSymbols((prev) =>
      prev.includes(sym) ? prev.filter((s) => s !== sym) : [...prev, sym]
    );
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = bucketName.trim();
    if (!trimmed) return;
    createBucket(trimmed, bucketDesc, selectedSymbols, colorPick);
    const count = selectedSymbols.length;
    setBucketName('');
    setBucketDesc('');
    setSelectedSymbols([]);
    setColorPick('#00C087');
    onClose();
    onCreated?.(trimmed, count);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-[28px] w-full max-w-xl p-6 sm:p-7 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95">
        <div className="flex justify-between items-center pb-3 border-b border-slate-100">
          <h3 className="text-base font-bold text-slate-900">Create New Stock Bucket</h3>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 text-xs font-mono">
          <div>
            <label className="block text-slate-700 font-bold mb-1">Bucket Name *</label>
            <input
              type="text"
              required
              placeholder="e.g. Infrastructure Supercycle"
              value={bucketName}
              onChange={(e) => setBucketName(e.target.value)}
              className="w-full bg-[#FAFAF4] border border-[#C2C8BD] rounded-xl p-2.5 text-[#1A1C19] font-sans focus:outline-none focus:ring-2 focus:ring-[#42643F]"
            />
          </div>

          <div>
            <label className="block text-slate-700 font-bold mb-1">Description</label>
            <textarea
              rows={2}
              placeholder="Thematic investment hypothesis or trading rules..."
              value={bucketDesc}
              onChange={(e) => setBucketDesc(e.target.value)}
              className="w-full bg-[#FAFAF4] border border-[#C2C8BD] rounded-xl p-2.5 text-[#1A1C19] font-sans focus:outline-none focus:ring-2 focus:ring-[#42643F]"
            />
          </div>

          <div>
            <label className="block text-slate-700 font-bold mb-1.5">
              Select Constituents ({selectedSymbols.length} selected)
            </label>
            <div className="max-h-44 overflow-y-auto space-y-1.5 p-2 bg-[#FAFAF4] rounded-xl border border-[#C2C8BD]">
              {stocks.map((stock) => {
                const isSelected = selectedSymbols.includes(stock.symbol);
                return (
                  <div
                    key={stock.symbol}
                    onClick={() => handleToggleSymbol(stock.symbol)}
                    className={`p-2 rounded-lg flex items-center justify-between cursor-pointer transition ${
                      isSelected ? 'bg-[#42643F] text-white' : 'bg-white hover:bg-[#F4F4EE] text-[#1A1C19]'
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
              {BUCKET_COLORS.map((c) => (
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
              onClick={onClose}
              className="px-4 py-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-5 py-2 rounded-full bg-[#42643F] hover:bg-[#355233] text-white text-xs font-semibold shadow-sm cursor-pointer"
            >
              Create Bucket
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
