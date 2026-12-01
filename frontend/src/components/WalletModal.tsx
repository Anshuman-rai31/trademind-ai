import React, { useState } from 'react';
import {
  X,
  Wallet,
  ArrowRight,
  CheckCircle2,
  QrCode,
  Building2,
  CreditCard,
  Smartphone,
  ShieldCheck,
  RefreshCw,
  Plus,
  ArrowDownLeft,
} from 'lucide-react';
import { useTrading } from '../TradingContext';
import { CustomWalletIcon } from './CustomWalletIcon';

interface WalletModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const WalletModal: React.FC<WalletModalProps> = ({ isOpen, onClose }) => {
  const {
    walletBalance,
    depositFunds,
    transferWalletToPortfolio,
    portfolios,
    activePortfolioId,
  } = useTrading();

  const [activeTab, setActiveTab] = useState<'deposit' | 'transfer'>('deposit');
  const [amountStr, setAmountStr] = useState<string>('50000');
  const [selectedMethod, setSelectedMethod] = useState<'upi' | 'netbanking' | 'card'>('upi');
  const [upiId, setUpiId] = useState<string>('investor@okhdfcbank');
  const [selectedBank, setSelectedBank] = useState<string>('HDFC Bank');
  const [directToPortfolio, setDirectToPortfolio] = useState<boolean>(true);
  const [targetPortId, setTargetPortId] = useState<string>(activePortfolioId);
  const [transferAmountStr, setTransferAmountStr] = useState<string>('25000');
  const [transferTargetPortId, setTransferTargetPortId] = useState<string>(activePortfolioId);

  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<{ success: boolean; message: string } | null>(null);

  if (!isOpen) return null;

  const quickAmounts = [10000, 25000, 50000, 100000, 250000];

  const handleDeposit = async (e: React.FormEvent) => {
    e.preventDefault();
    const amt = parseFloat(amountStr.replace(/,/g, ''));
    if (!amt || amt <= 0) {
      setFeedback({ success: false, message: 'Please enter a valid amount greater than ₹0.' });
      return;
    }

    setIsProcessing(true);
    setFeedback(null);

    // Realistic network simulated delay (800ms)
    await new Promise((r) => setTimeout(r, 800));

    let methodLabel = 'UPI Instant';
    if (selectedMethod === 'netbanking') methodLabel = `Net Banking (${selectedBank})`;
    if (selectedMethod === 'card') methodLabel = 'Debit/Credit Card';

    const res = await depositFunds(amt, methodLabel, directToPortfolio ? targetPortId : undefined);
    setIsProcessing(false);
    setFeedback(res);

    if (res.success) {
      setTimeout(() => {
        setFeedback(null);
        onClose();
      }, 2500);
    }
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    const amt = parseFloat(transferAmountStr.replace(/,/g, ''));
    if (!amt || amt <= 0) {
      setFeedback({ success: false, message: 'Please enter a valid transfer amount.' });
      return;
    }

    setIsProcessing(true);
    setFeedback(null);

    await new Promise((r) => setTimeout(r, 600));

    const res = await transferWalletToPortfolio(amt, transferTargetPortId);
    setIsProcessing(false);
    setFeedback(res);

    if (res.success) {
      setTimeout(() => {
        setFeedback(null);
        onClose();
      }, 2000);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white rounded-[28px] border border-slate-200 shadow-2xl max-w-lg w-full overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="p-5 sm:p-6 bg-slate-950 text-white flex justify-between items-center relative overflow-hidden">
          <div className="flex items-center gap-3.5 z-10">
            <CustomWalletIcon size={46} />
            <div>
              <h3 className="text-base font-bold text-white tracking-tight">TradeMind Trading Wallet</h3>
              <p className="text-xs text-slate-400">Add funds using real-world rails &amp; trade NSE securities</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-white/10 hover:bg-white/20 text-slate-300 hover:text-white flex items-center justify-center transition cursor-pointer z-10"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Balance Card Banner */}
        <div className="p-4 sm:p-5 bg-gradient-to-r from-emerald-950 via-slate-900 to-indigo-950 text-white border-b border-slate-800 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-mono text-emerald-400 uppercase tracking-wider block">
              Available Platform Wallet Balance
            </span>
            <div className="text-3xl font-extrabold font-mono text-white mt-1">
              ₹{walletBalance.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
          </div>
          <div className="text-right hidden sm:block font-mono text-xs text-slate-400">
            <div className="text-emerald-400 font-bold flex items-center gap-1 justify-end">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>100% Capital Protected</span>
            </div>
            <span className="text-[10px] text-slate-500">Virtual Simulation Sandbox</span>
          </div>
        </div>

        {/* Tabs: Add Money vs Transfer */}
        <div className="flex border-b border-slate-200 bg-slate-50/80 px-5 pt-3 gap-3">
          <button
            type="button"
            onClick={() => setActiveTab('deposit')}
            className={`pb-2.5 text-xs font-bold transition border-b-2 cursor-pointer flex items-center gap-1.5 ${
              activeTab === 'deposit'
                ? 'border-emerald-600 text-emerald-700'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Money (Deposit)</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('transfer')}
            className={`pb-2.5 text-xs font-bold transition border-b-2 cursor-pointer flex items-center gap-1.5 ${
              activeTab === 'transfer'
                ? 'border-emerald-600 text-emerald-700'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <ArrowDownLeft className="w-3.5 h-3.5" />
            <span>Fund Portfolio from Wallet</span>
          </button>
        </div>

        {/* Content Body */}
        <div className="p-5 sm:p-6 overflow-y-auto flex-1 space-y-4">
          {feedback && (
            <div
              className={`p-3.5 rounded-2xl text-xs font-mono flex items-center gap-2.5 ${
                feedback.success
                  ? 'bg-emerald-50 text-emerald-900 border border-emerald-200'
                  : 'bg-rose-50 text-rose-900 border border-rose-200'
              }`}
            >
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>{feedback.message}</span>
            </div>
          )}

          {activeTab === 'deposit' && (
            <form onSubmit={handleDeposit} className="space-y-4">
              {/* Amount Input */}
              <div>
                <label className="text-xs font-bold text-slate-700 block mb-1.5">
                  Enter Deposit Amount (INR ₹)
                </label>
                <div className="relative">
                  <span className="absolute left-4 top-1/2 -translate-y-1/2 font-mono font-bold text-lg text-slate-500">
                    ₹
                  </span>
                  <input
                    type="number"
                    min="100"
                    step="500"
                    required
                    value={amountStr}
                    onChange={(e) => setAmountStr(e.target.value)}
                    placeholder="50,000"
                    className="w-full bg-[#F8FAFC] border border-slate-200 rounded-2xl pl-10 pr-4 py-3 text-lg font-mono font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500 transition"
                  />
                </div>

                {/* Quick Amount Chips */}
                <div className="flex flex-wrap gap-2 mt-2.5">
                  {quickAmounts.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => setAmountStr(q.toString())}
                      className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-emerald-50 hover:text-emerald-800 text-slate-700 text-xs font-mono font-semibold transition cursor-pointer border border-slate-200"
                    >
                      +₹{q.toLocaleString('en-IN')}
                    </button>
                  ))}
                </div>
              </div>

              {/* Payment Methods */}
              <div className="space-y-2">
                <label className="text-xs font-bold text-slate-700 block">
                  Select Payment Method
                </label>
                <div className="grid grid-cols-3 gap-2.5">
                  <button
                    type="button"
                    onClick={() => setSelectedMethod('upi')}
                    className={`p-3 rounded-2xl border text-left flex flex-col justify-between gap-2 transition cursor-pointer ${
                      selectedMethod === 'upi'
                        ? 'border-emerald-500 bg-emerald-50/50 text-emerald-900 shadow-xs ring-1 ring-emerald-500'
                        : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <Smartphone className="w-5 h-5 text-emerald-600" />
                    <div>
                      <div className="text-xs font-bold">UPI / QR</div>
                      <div className="text-[10px] text-slate-500">GPay, PhonePe, Paytm</div>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={() => setSelectedMethod('netbanking')}
                    className={`p-3 rounded-2xl border text-left flex flex-col justify-between gap-2 transition cursor-pointer ${
                      selectedMethod === 'netbanking'
                        ? 'border-emerald-500 bg-emerald-50/50 text-emerald-900 shadow-xs ring-1 ring-emerald-500'
                        : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <Building2 className="w-5 h-5 text-indigo-600" />
                    <div>
                      <div className="text-xs font-bold">Net Banking</div>
                      <div className="text-[10px] text-slate-500">HDFC, SBI, ICICI</div>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={() => setSelectedMethod('card')}
                    className={`p-3 rounded-2xl border text-left flex flex-col justify-between gap-2 transition cursor-pointer ${
                      selectedMethod === 'card'
                        ? 'border-emerald-500 bg-emerald-50/50 text-emerald-900 shadow-xs ring-1 ring-emerald-500'
                        : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <CreditCard className="w-5 h-5 text-sky-600" />
                    <div>
                      <div className="text-xs font-bold">Debit / Card</div>
                      <div className="text-[10px] text-slate-500">Visa, Mastercard, RuPay</div>
                    </div>
                  </button>
                </div>
              </div>

              {/* Method Detail Subform */}
              {selectedMethod === 'upi' && (
                <div className="p-3 bg-[#F8FAFC] rounded-2xl border border-slate-200 space-y-2">
                  <label className="text-[11px] font-bold text-slate-600 block">UPI Virtual Payment Address (VPA)</label>
                  <input
                    type="text"
                    value={upiId}
                    onChange={(e) => setUpiId(e.target.value)}
                    placeholder="user@okhdfcbank"
                    className="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-emerald-500"
                  />
                  <span className="text-[10px] text-slate-400 block font-mono">
                    Instant zero-fee simulation settlement enabled
                  </span>
                </div>
              )}

              {selectedMethod === 'netbanking' && (
                <div className="p-3 bg-[#F8FAFC] rounded-2xl border border-slate-200 space-y-2">
                  <label className="text-[11px] font-bold text-slate-600 block">Choose Bank</label>
                  <select
                    value={selectedBank}
                    onChange={(e) => setSelectedBank(e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-emerald-500 cursor-pointer"
                  >
                    <option value="HDFC Bank">HDFC Bank</option>
                    <option value="State Bank of India">State Bank of India (SBI)</option>
                    <option value="ICICI Bank">ICICI Bank</option>
                    <option value="Axis Bank">Axis Bank</option>
                    <option value="Kotak Mahindra Bank">Kotak Mahindra Bank</option>
                  </select>
                </div>
              )}

              {/* Destination Toggle: Direct to Active Portfolio */}
              <div className="p-3.5 bg-emerald-50/60 rounded-2xl border border-emerald-200 space-y-2">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={directToPortfolio}
                    onChange={(e) => setDirectToPortfolio(e.target.checked)}
                    className="w-4 h-4 rounded text-emerald-600 focus:ring-emerald-500 cursor-pointer"
                  />
                  <span className="text-xs font-bold text-emerald-950">
                    Directly fund Active Portfolio Cash (Ready to Trade)
                  </span>
                </label>
                {directToPortfolio && (
                  <div className="pt-2 border-t border-emerald-200 flex items-center justify-between text-xs">
                    <span className="text-emerald-800">Target Portfolio:</span>
                    <select
                      value={targetPortId}
                      onChange={(e) => setTargetPortId(e.target.value)}
                      className="bg-white border border-emerald-300 font-bold text-slate-800 text-xs rounded-xl px-2.5 py-1 focus:outline-none cursor-pointer"
                    >
                      {portfolios.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} (Current Cash: ₹{p.cash.toLocaleString('en-IN')})
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>

              {/* Submit Button */}
              <button
                type="submit"
                disabled={isProcessing}
                className="w-full py-3.5 rounded-full bg-black hover:bg-slate-800 text-white font-bold text-xs shadow-lg shadow-black/20 hover:scale-[1.01] transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              >
                {isProcessing ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin text-emerald-400" />
                    <span>Processing Secure Deposit...</span>
                  </>
                ) : (
                  <>
                    <span>Add ₹{parseFloat(amountStr || '0').toLocaleString('en-IN')} to Trading Wallet</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>
          )}

          {activeTab === 'transfer' && (
            <form onSubmit={handleTransfer} className="space-y-4">
              <div>
                <label className="text-xs font-bold text-slate-700 block mb-1.5">
                  Select Target Portfolio to Fund
                </label>
                <select
                  value={transferTargetPortId}
                  onChange={(e) => setTransferTargetPortId(e.target.value)}
                  className="w-full bg-[#F8FAFC] border border-slate-200 rounded-2xl px-4 py-3 text-xs font-bold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500 cursor-pointer"
                >
                  {portfolios.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} • Available Cash: ₹{p.cash.toLocaleString('en-IN')} (NAV: ₹{p.totalValue.toLocaleString('en-IN')})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-bold text-slate-700 block mb-1.5">
                  Amount to Transfer from Wallet
                </label>
                <div className="relative">
                  <span className="absolute left-4 top-1/2 -translate-y-1/2 font-mono font-bold text-lg text-slate-500">
                    ₹
                  </span>
                  <input
                    type="number"
                    min="100"
                    max={walletBalance}
                    required
                    value={transferAmountStr}
                    onChange={(e) => setTransferAmountStr(e.target.value)}
                    className="w-full bg-[#F8FAFC] border border-slate-200 rounded-2xl pl-10 pr-4 py-3 text-lg font-mono font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500 transition"
                  />
                </div>
                <span className="text-[11px] text-slate-500 mt-1 block">
                  Max available in wallet: ₹{walletBalance.toLocaleString('en-IN')}
                </span>
              </div>

              <button
                type="submit"
                disabled={isProcessing || walletBalance <= 0}
                className="w-full py-3.5 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow-md hover:scale-[1.01] transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              >
                {isProcessing ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Transferring Capital...</span>
                  </>
                ) : (
                  <>
                    <span>Transfer ₹{parseFloat(transferAmountStr || '0').toLocaleString('en-IN')} to Portfolio</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
