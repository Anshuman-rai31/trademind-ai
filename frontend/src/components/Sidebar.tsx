import React from 'react';
import {
  LayoutGrid,
  Search,
  FolderKanban,
  WalletCards,
  ArrowLeftRight,
  Zap,
  LogOut,
} from 'lucide-react';
import { useTrading } from '../TradingContext';
import { useAuth } from '../hooks/useAuth';

export const Sidebar: React.FC = () => {
  const { activeTab, setActiveTab, setPageMode } = useTrading();
  const { user, logout } = useAuth();

  const userInitial = (user?.displayName || user?.email || 'U').trim().charAt(0).toUpperCase();

  // 6 Clean, Essential Navigation Pillars:
  const navItems = [
    { id: 'overview', icon: LayoutGrid, label: 'Overview' },
    { id: 'explore', icon: Search, label: 'Explore Stocks' },
    { id: 'buckets', icon: FolderKanban, label: 'Stock Buckets' },
    { id: 'portfolios', icon: WalletCards, label: 'Portfolios' },
    { id: 'paper', icon: ArrowLeftRight, label: 'Paper Trading' },
    { id: 'signals', icon: Zap, label: 'AI Predictions' },
  ];

  return (
    <aside className="w-12 sm:w-14 sticky top-4 h-[calc(100vh-2rem)] flex flex-col items-center justify-between py-3 shrink-0 select-none z-30">
      <div className="flex flex-col items-center gap-5 w-full">
        {/* Logo / Brand Mark */}
        <button
          onClick={() => {
            setPageMode('app');
            setActiveTab('overview');
          }}
          className="w-10 h-10 flex items-center justify-center rounded-2xl text-slate-950 hover:bg-white/20 transition cursor-pointer"
          title="TradeMind AI Dashboard"
          aria-label="TradeMind AI Dashboard"
        >
          <svg className="w-7 h-7 fill-current text-slate-950" viewBox="0 0 24 24">
            <path d="M18.6 6.62c-1.44 0-2.8.56-3.77 1.58L12 11.08l-2.83-2.88c-.97-1.02-2.33-1.58-3.77-1.58C2.42 6.62 0 9.07 0 12.08s2.42 5.46 5.4 5.46c1.44 0 2.8-.56 3.77-1.58L12 13.08l2.83 2.88c.97 1.02 2.33 1.58 3.77 1.58 2.98 0 5.4-2.45 5.4-5.46s-2.42-5.46-5.4-5.46zm-13.2 8.72c-1.77 0-3.2-1.46-3.2-3.26s1.43-3.26 3.2-3.26c.86 0 1.67.34 2.27.97l2.19 2.29-2.19 2.29c-.6.63-1.41.97-2.27.97zm13.2 0c-.86 0-1.67-.34-2.27-.97l-2.19-2.29 2.19-2.29c.6-.63 1.41-.97 2.27-.97 1.77 0 3.2 1.46 3.2 3.26s-1.43 3.26-3.2 3.26z" />
          </svg>
        </button>

        {/* Navigation Rail */}
        <nav className="flex flex-col items-center gap-2.5 w-full">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setPageMode('app');
                  setActiveTab(item.id);
                }}
                title={item.label}
                aria-label={item.label}
                className={`w-10 h-10 rounded-2xl flex items-center justify-center transition-all duration-200 relative group cursor-pointer ${
                  isActive
                    ? 'bg-black text-white shadow-lg shadow-black/20 ring-1 ring-white/20'
                    : 'text-white/80 hover:text-white hover:bg-white/15'
                }`}
              >
                <Icon className="w-4.5 h-4.5" />
                <span className="absolute left-13 px-2.5 py-1 bg-black text-white text-[11px] font-medium rounded-lg opacity-0 group-hover:opacity-100 pointer-events-none whitespace-nowrap z-50 transition-opacity shadow-md">
                  {item.label}
                </span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* User Avatar & Sign Out */}
      <div className="flex flex-col items-center gap-2.5 w-full">
        {user && (
          <div
            className="w-9 h-9 rounded-2xl bg-white/20 text-white font-bold text-xs flex items-center justify-center border border-white/25 overflow-hidden relative group"
            title={user.displayName ? `${user.displayName} (${user.email})` : user.email || 'Signed in'}
          >
            {user.photoURL ? (
              <img src={user.photoURL} alt={userInitial} className="w-full h-full object-cover" />
            ) : (
              <span>{userInitial}</span>
            )}
          </div>
        )}
        <button
          type="button"
          onClick={() => logout()}
          title="Sign Out"
          aria-label="Sign Out"
          className="w-10 h-10 rounded-2xl flex items-center justify-center text-white/80 hover:text-white hover:bg-rose-500/80 transition-all duration-200 relative group cursor-pointer"
        >
          <LogOut className="w-4.5 h-4.5" />
          <span className="absolute left-13 px-2.5 py-1 bg-black text-white text-[11px] font-medium rounded-lg opacity-0 group-hover:opacity-100 pointer-events-none whitespace-nowrap z-50 transition-opacity shadow-md">
            Sign Out
          </span>
        </button>
      </div>
    </aside>
  );
};
