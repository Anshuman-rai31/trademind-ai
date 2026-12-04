import React, { useState } from 'react';
import { TradingProvider, useTrading } from './TradingContext';
import { ProtectedRoute } from './components/ProtectedRoute';
import { useAuth } from './hooks/useAuth';
import { Sidebar } from './components/Sidebar';
import { Header } from './components/Header';
import { StockDetailsModal } from './components/StockDetailsModal';
import { OverviewView } from './components/OverviewView';
import { ExploreStocksView } from './components/ExploreStocksView';
import { StockBucketsView } from './components/StockBucketsView';
import { PortfoliosView } from './components/PortfoliosView';
import { PaperTradingView } from './components/PaperTradingView';
import { SignalsView } from './components/SignalsView';
import { Shield, MailCheck, RefreshCw, AlertTriangle, CheckCircle2 } from 'lucide-react';

const DashboardContent: React.FC = () => {
  const { activeTab, selectedStock, setSelectedStock } = useTrading();
  const { user, syncedUser, syncing, backendSyncWarning, emailVerified, resendVerificationEmail, refreshSession } = useAuth();
  const [verifyFeedback, setVerifyFeedback] = useState<string | null>(null);
  const [resending, setResending] = useState(false);

  const handleResendVerification = async () => {
    setResending(true);
    setVerifyFeedback(null);
    try {
      await resendVerificationEmail();
      setVerifyFeedback('Verification email sent. Check your inbox and click Refresh Status.');
    } catch (err: any) {
      setVerifyFeedback(err?.message || 'Unable to resend verification email.');
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="avarice-dashboard min-h-screen w-full bg-[#FAFAF4] flex font-aurelia-body antialiased text-[#1A1C19] selection:bg-[#D4E4CE] selection:text-[#1A1C19]">
      {/* Collapsible vertical sidebar on natural canvas */}
      <Sidebar />

      {/* Full-bleed dashboard workspace on natural canvas */}
      <main className="flex-1 bg-[#FAFAF4] p-4 sm:p-6 md:p-7 flex flex-col min-w-0 relative">
        <Header />

        {backendSyncWarning && (
          <div className="mb-3 px-4 py-2.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>
                <strong>Backend Auth Verification Warning:</strong> {backendSyncWarning}
              </span>
            </div>
            <button
              type="button"
              onClick={() => refreshSession()}
              disabled={syncing}
              className="px-3 py-1 rounded-xl bg-rose-900 text-white font-semibold hover:bg-rose-800 disabled:opacity-50 transition flex items-center gap-1 cursor-pointer"
            >
              <RefreshCw className={`w-3 h-3 ${syncing ? 'animate-spin' : ''}`} />
              <span>Retry Verify</span>
            </button>
          </div>
        )}

        {user && !emailVerified && (
          <div className="mb-3 px-4 py-2.5 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <MailCheck className="w-4 h-4 text-amber-600 shrink-0" />
              <span>
                Please verify your email address (<strong>{user.email}</strong>) to secure your workspace.
                {verifyFeedback ? ` ${verifyFeedback}` : ''}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleResendVerification}
                disabled={resending}
                className="px-3 py-1 rounded-xl bg-amber-900 text-white font-semibold hover:bg-amber-800 disabled:opacity-50 transition cursor-pointer"
              >
                {resending ? 'Sending...' : 'Resend Email'}
              </button>
              <button
                type="button"
                onClick={() => refreshSession()}
                className="px-3 py-1 rounded-xl bg-white border border-amber-300 text-amber-900 font-semibold hover:bg-amber-100 transition flex items-center gap-1 cursor-pointer"
              >
                <RefreshCw className="w-3 h-3" />
                <span>Refresh Status</span>
              </button>
            </div>
          </div>
        )}

        <div className="flex-1 flex flex-col min-w-0 mt-2">
          {activeTab === 'overview' && <OverviewView />}
          {activeTab === 'explore' && <ExploreStocksView />}
          {activeTab === 'buckets' && <StockBucketsView />}
          {activeTab === 'portfolios' && <PortfoliosView />}
          {activeTab === 'paper' && <PaperTradingView />}
          {activeTab === 'signals' && <SignalsView />}
        </div>

        <footer className="mt-8 pt-4 border-t border-[#C2C8BD]/65 flex flex-col sm:flex-row items-center justify-between text-[11px] text-[#424840] gap-2">
          <div className="flex items-center gap-1.5">
            <Shield className="w-3.5 h-3.5 text-[#42643F] shrink-0" />
            <span>
              Avarice market simulation platform. Live NSE quotes, custom stock baskets, and portfolio analytics.
            </span>
          </div>
          <div className="font-aurelia-mono text-[#424840] flex items-center gap-1.5">
            {syncedUser?.synced && (
              <span className="inline-flex items-center gap-1 text-[#117A37] font-semibold">
                <CheckCircle2 className="w-3 h-3" />
                Session Verified
              </span>
            )}
            <span>
              {syncedUser?.synced && user?.email ? '• ' : ''}
              {user?.email ? `${user.email} • ` : ''}NSE Research • Portfolio Tracking • Risk-Free Practice
            </span>
          </div>
        </footer>
      </main>

      {selectedStock && (
        <StockDetailsModal stock={selectedStock} onClose={() => setSelectedStock(null)} />
      )}
    </div>
  );
};

const AuthenticatedTradingShell: React.FC = () => {
  const { user } = useAuth();
  const userScopeKey = user?.uid || 'guest';

  return (
    <TradingProvider key={userScopeKey} userUid={userScopeKey}>
      <DashboardContent />
    </TradingProvider>
  );
};

export default function App() {
  return (
    <ProtectedRoute>
      <AuthenticatedTradingShell />
    </ProtectedRoute>
  );
}
