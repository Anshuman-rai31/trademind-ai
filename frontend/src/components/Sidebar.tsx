import React, { useEffect, useState } from 'react';
import {
  LayoutGrid,
  Search,
  FolderKanban,
  WalletCards,
  ArrowLeftRight,
  Zap,
  LogOut,
  Menu,
  X,
  ChevronRight,
} from 'lucide-react';
import { useTrading } from '../TradingContext';
import { useAuth } from '../hooks/useAuth';

interface HoverBadgeProps {
  label: string;
  accent?: 'default' | 'emerald' | 'rose';
}

const HoverNamePopup: React.FC<HoverBadgeProps> = ({ label, accent = 'default' }) => (
  <span
    role="tooltip"
    className={`absolute left-full ml-3 top-1/2 -translate-y-1/2 px-3 py-1.5 rounded-xl text-xs font-bold whitespace-nowrap pointer-events-none z-[80] shadow-xl border flex items-center gap-2 opacity-0 scale-90 -translate-x-1.5 group-hover:opacity-100 group-hover:scale-100 group-hover:translate-x-0 transition-all duration-150 ease-out ${
      accent === 'rose'
        ? 'bg-rose-950 text-rose-100 border-rose-500/40'
        : 'bg-[#0B1120] text-white border-white/15'
    }`}
  >
    <span
      className={`absolute -left-1 top-1/2 -translate-y-1/2 w-2 h-2 rotate-45 border-l border-b ${
        accent === 'rose' ? 'bg-rose-950 border-rose-500/40' : 'bg-[#0B1120] border-white/15'
      }`}
    />
    {accent === 'emerald' && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />}
    <span>{label}</span>
  </span>
);

export const Sidebar: React.FC = () => {
  const { activeTab, setActiveTab, setPageMode } = useTrading();
  const { user, logout } = useAuth();
  const [isOpen, setIsOpen] = useState<boolean>(false);

  const userInitial = (user?.displayName || user?.email || 'U').trim().charAt(0).toUpperCase();
  const userLabel = user?.displayName
    ? `${user.displayName}`
    : user?.email || 'Account Profile';

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const navItems = [
    { id: 'overview', icon: LayoutGrid, label: 'Overview' },
    { id: 'explore', icon: Search, label: 'Explore Stocks' },
    { id: 'buckets', icon: FolderKanban, label: 'Stock Buckets' },
    { id: 'portfolios', icon: WalletCards, label: 'Portfolios' },
    { id: 'paper', icon: ArrowLeftRight, label: 'Paper Trading' },
    { id: 'signals', icon: Zap, label: 'Market Signals' },
  ];

  return (
    <aside
      className={`sticky top-0 h-screen bg-[#EEF2F6] flex flex-col justify-between py-4 sm:py-6 md:py-7 pl-2 sm:pl-3 transition-all duration-300 ease-out shrink-0 select-none z-50 ${
        isOpen ? 'w-60 sm:w-64 pr-1' : 'w-16 sm:w-[74px] items-center'
      }`}
    >
      <div className={`flex flex-col gap-4 w-full ${isOpen ? 'items-stretch' : 'items-center'}`}>
        {/* Top Hamburger Toggle Header */}
        <div className={`flex items-center ${isOpen ? 'justify-between gap-2' : 'justify-center'}`}>
          <button
            type="button"
            onClick={() => setIsOpen((prev) => !prev)}
            aria-expanded={isOpen}
            aria-label={isOpen ? 'Close Menu' : 'Open Menu'}
            className={`h-[52px] rounded-2xl flex items-center transition-all duration-200 relative group cursor-pointer border ${
              isOpen
                ? 'w-full px-3.5 justify-between bg-slate-950 text-white border-slate-950 shadow-md'
                : 'w-[52px] justify-center bg-white hover:bg-slate-50 text-slate-900 border-[#CBD5E1] shadow-xs hover:shadow-sm'
            }`}
          >
            <div className="flex items-center gap-2.5">
              {isOpen ? <X className="w-5 h-5 shrink-0" /> : <Menu className="w-5 h-5 shrink-0" />}
              {isOpen && (
                <span className="text-xs font-extrabold tracking-wider uppercase whitespace-nowrap">
                  TradeMind Menu
                </span>
              )}
            </div>
            {isOpen && <ChevronRight className="w-4 h-4 text-slate-400 rotate-180 shrink-0" />}
            <HoverNamePopup label={isOpen ? 'Collapse Sidebar' : 'Open Menu'} />
          </button>
        </div>

        {/* Extended Sidebar With Named Feature Rows */}
        <div
          className={`flex flex-col gap-2 w-full transition-all duration-300 ease-out origin-top-left ${
            isOpen
              ? 'opacity-100 scale-100 translate-x-0 pointer-events-auto'
              : 'opacity-0 scale-95 -translate-x-3 pointer-events-none h-0 overflow-hidden'
          }`}
        >
          <nav className="flex flex-col gap-1.5 bg-white border border-[#CBD5E1] rounded-3xl p-2 shadow-sm">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setPageMode('app');
                    setActiveTab(item.id);
                  }}
                  aria-label={item.label}
                  className={`w-full px-3 py-2.5 rounded-2xl flex items-center justify-between gap-3 transition-all duration-150 relative group cursor-pointer ${
                    isActive
                      ? 'bg-slate-950 text-white shadow-md'
                      : 'text-slate-700 hover:text-slate-950 hover:bg-slate-100'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <Icon className="w-4.5 h-4.5 shrink-0" />
                    <span className="text-xs font-bold truncate">{item.label}</span>
                  </div>
                  {isActive && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />}
                  <HoverNamePopup
                    label={item.label}
                    accent={isActive ? 'emerald' : 'default'}
                  />
                </button>
              );
            })}
          </nav>
        </div>
      </div>

      {/* Bottom User Account & Sign Out (shown when Sidebar extends) */}
      <div
        className={`flex flex-col gap-2 w-full transition-all duration-300 ease-out origin-bottom-left ${
          isOpen
            ? 'opacity-100 scale-100 translate-x-0 pointer-events-auto'
            : 'opacity-0 scale-95 -translate-x-3 pointer-events-none h-0 overflow-hidden'
        }`}
      >
        {user && (
          <div
            tabIndex={0}
            aria-label={userLabel}
            className="w-full px-3 py-2.5 rounded-2xl bg-white border border-[#CBD5E1] flex items-center gap-3 relative group cursor-pointer shadow-xs hover:border-slate-400 transition"
          >
            <div className="w-8 h-8 rounded-xl bg-slate-900 text-white font-bold text-xs flex items-center justify-center shrink-0 overflow-hidden">
              {user.photoURL ? (
                <img
                  src={user.photoURL}
                  alt={userInitial}
                  className="w-full h-full object-cover"
                />
              ) : (
                <span>{userInitial}</span>
              )}
            </div>
            <div className="min-w-0 text-left">
              <div className="text-xs font-bold text-slate-900 truncate">{userLabel}</div>
              {user.email && (
                <div className="text-[10px] text-slate-500 truncate">{user.email}</div>
              )}
            </div>
            <HoverNamePopup label={userLabel} accent="emerald" />
          </div>
        )}

        <button
          type="button"
          onClick={() => logout()}
          aria-label="Sign Out"
          className="w-full px-3 py-2.5 rounded-2xl bg-white border border-[#CBD5E1] flex items-center gap-3 text-slate-700 hover:text-white hover:bg-rose-600 hover:border-rose-600 transition-all duration-150 relative group cursor-pointer shadow-xs"
        >
          <LogOut className="w-4.5 h-4.5 shrink-0" />
          <span className="text-xs font-bold">Sign Out</span>
          <HoverNamePopup label="Sign Out" accent="rose" />
        </button>
      </div>
    </aside>
  );
};
