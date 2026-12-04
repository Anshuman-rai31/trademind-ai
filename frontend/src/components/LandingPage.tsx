import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDownLeft,
  ArrowLeft,
  ArrowUpRight,
  BarChart2,
  CandlestickChart,
  ChevronDown,
  FileText,
  Layers,
  Lock,
  LogIn,
  PieChart,
  Plus,
  QrCode,
  ShieldCheck,
  Star,
  TrendingDown,
  TrendingUp,
  UserPlus,
  Zap,
} from 'lucide-react';

interface LandingPageProps {
  onLoginClick: () => void;
  onRegisterClick: () => void;
}

const TICKER_ITEMS = [
  { symbol: 'RELIANCE', price: 1373.9, change: 1.42 },
  { symbol: 'TCS', price: 2517.3, change: 0.88 },
  { symbol: 'INFY', price: 1138.0, change: -0.45 },
  { symbol: 'ICICIBANK', price: 1262.5, change: 1.94 },
  { symbol: 'HDFCBANK', price: 1685.0, change: 0.62 },
  { symbol: 'SBIN', price: 810.0, change: 1.15 },
  { symbol: 'BHARTIARTL', price: 1560.0, change: 2.08 },
  { symbol: 'ITC', price: 475.2, change: -0.21 },
];

const FAQ_ITEMS = [
  {
    q: 'What makes TRADEMIND different?',
    a: 'TradeMind removes noisy clutter and only surfaces essential market prices, portfolio weights, and clear multi-horizon projections to help you make disciplined decisions without overthinking.',
  },
  {
    q: 'Is TRADEMIND secure?',
    a: 'Yes. Every account signs in through encrypted Firebase authentication with isolated portfolio storage, ensuring your holdings, watchlists, and wallet history stay private.',
  },
  {
    q: 'What should I prepare to get started?',
    a: 'Just an email address or Google account. Once signed in, you can create custom NSE stock baskets and test strategies immediately using your virtual Trading Wallet.',
  },
  {
    q: 'Can I rebalance my stock buckets automatically?',
    a: 'Yes. Switch seamlessly between Target Weights, Conviction Alpha, or Risk-Parity allocation modes and preview exact Rupee orders before execution.',
  },
  {
    q: 'Is real money required to explore the platform?',
    a: 'No. TradeMind runs inside a paper-trading environment denominated in Indian Rupees (₹), so you can simulate deposits, chart analysis, and risk limits safely.',
  },
];

const TESTIMONIALS = [
  {
    quote: 'Cleanest NSE portfolio view I have ever used',
    author: 'Ananya Mehta',
    initials: 'AM',
    bg: 'from-amber-400 to-orange-500',
    offset: 'md:translate-y-4',
  },
  {
    quote: 'Easy 5-stars from me',
    author: 'Rohan Kulkarni',
    initials: 'RK',
    bg: 'from-emerald-400 to-teal-600',
    offset: 'md:-translate-y-6',
  },
  {
    quote: 'Rebalanced my entire Nifty basket in under two minutes',
    author: 'Vikram Nair',
    initials: 'VN',
    bg: 'from-sky-400 to-indigo-600',
    offset: 'md:translate-y-2',
  },
];

// Reusable subtle scroll reveal
const Reveal: React.FC<{ children: React.ReactNode; className?: string; delayMs?: number }> = ({
  children,
  className = '',
  delayMs = 0,
}) => {
  const ref = useRef<HTMLDivElement | null>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { threshold: 0.12 }
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      style={{ transitionDelay: `${delayMs}ms` }}
      className={`transition-all duration-700 ease-out ${
        visible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-8'
      } ${className}`}
    >
      {children}
    </div>
  );
};

// Reusable Treemap Phone Screen for Sections 2 & 3
const AssetAllocationPhone: React.FC<{
  onAction: () => void;
  compact?: boolean;
}> = ({ onAction, compact = false }) => (
  <div className="w-[275px] sm:w-[295px] rounded-[42px] p-[8px] bg-gradient-to-b from-[#45474F] via-[#222328] to-[#111215] border border-white/15 shadow-[0_30px_80px_rgba(0,0,0,0.85)]">
    <div className="rounded-[34px] bg-[#121317] p-4 space-y-3.5 text-white border border-white/5 overflow-hidden">
      {/* Status Bar */}
      <div className="flex items-center justify-between text-[10px] font-semibold text-zinc-300 px-1">
        <span>12:21</span>
        <div className="w-20 h-4.5 bg-black rounded-full flex items-center justify-end px-2">
          <span className="w-1.5 h-1.5 rounded-full bg-zinc-800" />
        </div>
        <span>5G</span>
      </div>

      {/* User Avatar + Elite Member Pill */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-full bg-gradient-to-br from-[#FDE047] to-[#F59E0B] text-black font-black text-xs flex items-center justify-center shadow">
            RS
          </div>
          <div>
            <div className="text-xs font-bold text-white leading-tight">Rohan Sharma</div>
            <span className="inline-block mt-0.5 px-2 py-0.5 rounded-full bg-[#FACC15] text-black text-[9px] font-extrabold">
              Elite member
            </span>
          </div>
        </div>
        <div className="w-7 h-7 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center text-zinc-400">
          <QrCode className="w-3.5 h-3.5" />
        </div>
      </div>

      {/* Position Balance */}
      <div className="flex items-end justify-between">
        <div>
          <span className="text-[9px] font-mono uppercase tracking-wider text-zinc-500 block">
            Position
          </span>
          <div className="text-2xl font-extrabold font-mono text-white tracking-tight mt-0.5">
            ₹1,37,470
          </div>
        </div>
        <div className="text-right font-mono text-[10px] font-bold text-emerald-400">
          <div>+37.47%</div>
          <div>+₹37,470</div>
        </div>
      </div>

      {/* Signature Gold Action Pill Bar */}
      <div className="bg-gradient-to-r from-[#FDE047] via-[#FACC15] to-[#F59E0B] text-black rounded-full py-2 px-3 flex items-center justify-between font-bold text-[11px] shadow-[0_6px_20px_rgba(250,204,21,0.28)]">
        <button
          type="button"
          onClick={onAction}
          className="flex items-center gap-1 px-2 py-0.5 rounded-full hover:bg-black/10 transition cursor-pointer"
        >
          <ArrowUpRight className="w-3.5 h-3.5" />
          <span>Withdraw</span>
        </button>
        <div className="w-6 h-6 rounded-md bg-black/10 flex items-center justify-center">
          <QrCode className="w-3.5 h-3.5" />
        </div>
        <button
          type="button"
          onClick={onAction}
          className="flex items-center gap-1 px-2 py-0.5 rounded-full hover:bg-black/10 transition cursor-pointer"
        >
          <span>Deposit</span>
          <ArrowDownLeft className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Asset Distribution Golden Treemap Grid */}
      <div className="space-y-2 pt-1">
        <span className="text-[9px] font-mono uppercase tracking-wider text-zinc-500 block">
          Asset Distribution
        </span>

        <div className="grid grid-cols-12 gap-1.5">
          {/* Large RELIANCE Tile */}
          <button
            type="button"
            onClick={onAction}
            className="col-span-6 h-24 rounded-xl bg-gradient-to-br from-[#FDE047] to-[#EA580C]/85 p-2.5 text-left flex flex-col justify-between hover:brightness-105 transition cursor-pointer"
          >
            <div className="w-6 h-6 rounded-full bg-black text-[#FACC15] font-black text-[10px] flex items-center justify-center">
              R
            </div>
            <div>
              <div className="text-[10px] font-bold text-black/75">RELIANCE</div>
              <div className="text-xs font-extrabold font-mono text-black">₹51,120</div>
            </div>
          </button>

          {/* Middle Column: TCS + INFY */}
          <div className="col-span-3 flex flex-col gap-1.5">
            <button
              type="button"
              onClick={onAction}
              className="flex-1 rounded-xl bg-gradient-to-br from-[#FEF08A] to-[#FACC15] p-1.5 text-left flex flex-col justify-between hover:brightness-105 transition cursor-pointer"
            >
              <span className="w-4 h-4 rounded-full bg-sky-600 text-white text-[8px] font-bold flex items-center justify-center">
                T
              </span>
              <span className="text-[9px] font-extrabold font-mono text-black">₹23.8k</span>
            </button>
            <button
              type="button"
              onClick={onAction}
              className="flex-1 rounded-xl bg-gradient-to-br from-[#FDE047] to-[#F59E0B] p-1.5 text-left flex flex-col justify-between hover:brightness-105 transition cursor-pointer"
            >
              <span className="w-4 h-4 rounded-full bg-amber-900 text-white text-[8px] font-bold flex items-center justify-center">
                I
              </span>
              <span className="text-[9px] font-extrabold font-mono text-black">₹21.4k</span>
            </button>
          </div>

          {/* Right Tall Tile: HDFC */}
          <button
            type="button"
            onClick={onAction}
            className="col-span-3 h-24 rounded-xl bg-gradient-to-b from-[#FDE047] to-[#D97706] p-1.5 text-left flex flex-col justify-between hover:brightness-105 transition cursor-pointer"
          >
            <span className="w-5 h-5 rounded-full bg-emerald-600 text-white text-[9px] font-bold flex items-center justify-center">
              H
            </span>
            <span className="text-[9px] font-extrabold font-mono text-black">₹18.2k</span>
          </button>
        </div>

        {!compact && (
          <>
            <div className="grid grid-cols-12 gap-1.5">
              <div className="col-span-4 h-12 rounded-xl bg-gradient-to-br from-[#FDE047] to-[#F59E0B] p-1.5 flex flex-col justify-between text-black">
                <span className="text-[8px] font-bold">SBI</span>
                <span className="text-[9px] font-extrabold font-mono">₹9.4k</span>
              </div>
              <div className="col-span-5 h-12 rounded-xl bg-gradient-to-br from-[#FACC15] to-[#D97706] p-1.5 flex flex-col justify-between text-black">
                <span className="text-[8px] font-bold">ICICI</span>
                <span className="text-[9px] font-extrabold font-mono">₹13.5k</span>
              </div>
              <button
                type="button"
                onClick={onAction}
                className="col-span-3 h-12 rounded-xl bg-white/5 border border-white/10 hover:border-[#FACC15]/50 flex flex-col items-center justify-center text-[8px] text-zinc-400 hover:text-white transition cursor-pointer"
              >
                <Plus className="w-3 h-3 mb-0.5" />
                <span>Add</span>
              </button>
            </div>

            {/* Bottom Tab Bar inside phone */}
            <div className="pt-2 border-t border-white/8 flex items-center justify-around text-zinc-500">
              <PieChart className="w-4 h-4 text-[#FACC15]" />
              <BarChart2 className="w-4 h-4" />
              <FileText className="w-4 h-4" />
            </div>
          </>
        )}
      </div>
    </div>
  </div>
);

export const LandingPage: React.FC<LandingPageProps> = ({
  onLoginClick,
  onRegisterClick,
}) => {
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const [tilt, setTilt] = useState<{ rx: number; ry: number; mx: number; my: number }>({
    rx: 0,
    ry: 0,
    mx: 50,
    my: 40,
  });

  const marqueeStocks = useMemo(() => [...TICKER_ITEMS, ...TICKER_ITEMS], []);

  const handleHeroMouseMove = (e: React.MouseEvent<HTMLElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const xPct = ((e.clientX - rect.left) / rect.width) * 100;
    const yPct = ((e.clientY - rect.top) / rect.height) * 100;
    const rx = ((yPct - 50) / 50) * -7;
    const ry = ((xPct - 50) / 50) * 9;
    setTilt({ rx, ry, mx: xPct, my: yPct });
  };

  const resetTilt = () => setTilt((prev) => ({ ...prev, rx: 0, ry: 0 }));

  const scrollTo = (id: string) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div className="min-h-screen w-full bg-[#09090B] text-white font-sans antialiased selection:bg-[#FACC15] selection:text-black overflow-x-hidden relative">
      {/* Top Golden Ambient Header Glow */}
      <div
        className="pointer-events-none absolute top-0 left-1/2 -translate-x-1/2 w-[920px] h-[250px] opacity-40 blur-[110px]"
        style={{
          background:
            'radial-gradient(ellipse at center, rgba(250, 204, 21, 0.45) 0%, rgba(245, 158, 11, 0.14) 45%, transparent 75%)',
        }}
      />

      {/* 1. Floating Top Navbar */}
      <header className="sticky top-0 z-40 backdrop-blur-xl bg-[#09090B]/75 border-b border-white/[0.05]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
            className="flex items-center gap-2.5 cursor-pointer group"
          >
            <div className="w-8 h-8 rounded-xl bg-gradient-to-b from-[#FDE047] to-[#F59E0B] flex items-center justify-center shadow-[0_0_20px_rgba(250,204,21,0.35)] group-hover:scale-105 transition">
              <svg className="w-4.5 h-4.5 fill-black" viewBox="0 0 24 24">
                <path d="M18.6 6.62c-1.44 0-2.8.56-3.77 1.58L12 11.08l-2.83-2.88c-.97-1.02-2.33-1.58-3.77-1.58C2.42 6.62 0 9.07 0 12.08s2.42 5.46 5.4 5.46c1.44 0 2.8-.56 3.77-1.58L12 13.08l2.83 2.88c.97 1.02 2.33 1.58 3.77 1.58 2.98 0 5.4-2.45 5.4-5.46s-2.42-5.46-5.4-5.46zm-13.2 8.72c-1.77 0-3.2-1.46-3.2-3.26s1.43-3.26 3.2-3.26c.86 0 1.67.34 2.27.97l2.19 2.29-2.19 2.29c-.6.63-1.41.97-2.27.97zm13.2 0c-.86 0-1.67-.34-2.27-.97l-2.19-2.29 2.19-2.29c.6-.63 1.41-.97 2.27-.97 1.77 0 3.2 1.46 3.2 3.26s-1.43 3.26-3.2 3.26z" />
              </svg>
            </div>
            <span className="text-sm sm:text-base font-extrabold tracking-[0.14em] uppercase text-white">
              TRADEMIND
            </span>
          </button>

          <nav className="hidden md:flex items-center gap-1 bg-[#141519]/90 border border-white/10 rounded-full px-3 py-1 text-xs font-medium text-zinc-400">
            {[
              { label: 'Overview', id: 'section-bento' },
              { label: 'Allocation', id: 'section-allocation' },
              { label: 'Equities', id: 'section-equities' },
              { label: 'Reviews', id: 'section-reviews' },
              { label: 'FAQ', id: 'section-faq' },
            ].map((item) => (
              <button
                key={item.label}
                type="button"
                onClick={() => scrollTo(item.id)}
                className="px-3.5 py-1.5 rounded-full hover:text-white hover:bg-white/5 transition cursor-pointer"
              >
                {item.label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onLoginClick}
              className="px-4 py-2 rounded-full bg-white/8 hover:bg-white/15 border border-white/12 text-xs font-bold text-white transition flex items-center gap-1.5 cursor-pointer"
            >
              <LogIn className="w-3.5 h-3.5 text-[#FACC15]" />
              <span>Login</span>
            </button>

            <button
              type="button"
              onClick={onRegisterClick}
              className="shimmer-btn px-4 sm:px-5 py-2 rounded-full bg-gradient-to-r from-[#FDE047] to-[#F59E0B] hover:brightness-105 text-black text-xs font-extrabold shadow-[0_0_24px_rgba(250,204,21,0.28)] transition cursor-pointer"
            >
              Get started
            </button>
          </div>
        </div>
      </header>

      {/* 2. Hero Section */}
      <section
        onMouseMove={handleHeroMouseMove}
        onMouseLeave={resetTilt}
        className="relative z-10 max-w-7xl mx-auto px-4 sm:px-8 pt-10 sm:pt-14 pb-20 sm:pb-28"
      >
        <div
          className="pointer-events-none absolute inset-0 transition-opacity duration-300 opacity-60"
          style={{
            background: `radial-gradient(520px circle at ${tilt.mx}% ${tilt.my}%, rgba(250, 204, 21, 0.08), transparent 65%)`,
          }}
        />

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center relative">
          {/* Tilted Floating iPhone */}
          <div className="lg:col-span-6 relative flex items-center justify-center min-h-[440px] sm:min-h-[520px]">
            <div
              className="absolute w-[340px] h-[340px] sm:w-[450px] sm:h-[450px] rounded-full blur-[90px] opacity-45 pointer-events-none"
              style={{
                background:
                  'radial-gradient(circle, rgba(250, 204, 21, 0.65) 0%, rgba(245, 158, 11, 0.2) 55%, transparent 75%)',
              }}
            />

            <svg
              viewBox="0 0 600 480"
              className="absolute inset-0 w-full h-full pointer-events-none animate-ray-pulse"
              fill="none"
            >
              {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => (
                <path
                  key={i}
                  d={`M ${40 + i * 10} ${390 - i * 18} Q ${290} ${120 + i * 24} ${580} ${160 + i * 22}`}
                  stroke="url(#heroRayGrad)"
                  strokeWidth="1.1"
                />
              ))}
              <defs>
                <linearGradient id="heroRayGrad" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor="#FACC15" stopOpacity="0.08" />
                  <stop offset="45%" stopColor="#FACC15" stopOpacity="0.55" />
                  <stop offset="100%" stopColor="#FACC15" stopOpacity="0" />
                </linearGradient>
              </defs>
            </svg>

            <div className="animate-float-slow">
              <div
                style={{
                  transform: `perspective(1100px) rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg) rotateZ(-8deg)`,
                  transition: 'transform 0.22s cubic-bezier(0.22, 1, 0.36, 1)',
                }}
                className="relative w-[265px] sm:w-[295px] rounded-[46px] p-[9px] bg-gradient-to-b from-[#45474F] via-[#222328] to-[#111215] shadow-[0_35px_90px_rgba(0,0,0,0.88)] border border-white/20"
              >
                <div className="absolute -left-[3px] top-24 w-[3px] h-9 bg-zinc-500 rounded-l" />
                <div className="absolute -left-[3px] top-36 w-[3px] h-12 bg-zinc-500 rounded-l" />
                <div className="absolute -right-[3px] top-28 w-[3px] h-14 bg-zinc-500 rounded-r" />

                <div className="relative rounded-[38px] overflow-hidden bg-gradient-to-br from-[#FDE047] via-[#FACC15] to-[#D97706] text-black h-[510px] sm:h-[545px] p-5 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-[10px] font-bold px-1 z-10">
                    <span>12:21</span>
                    <div className="w-20 h-5 bg-black rounded-full flex items-center justify-end px-2">
                      <span className="w-2 h-2 rounded-full bg-zinc-800 border border-zinc-700" />
                    </div>
                    <div className="flex items-center gap-1">
                      <span className="w-2.5 h-2 rounded-xs bg-black/80" />
                      <span className="w-3.5 h-2 rounded-xs border border-black bg-black/80" />
                    </div>
                  </div>

                  <div className="absolute -top-6 -right-8 w-56 h-56 rounded-full bg-gradient-to-br from-[#FEF08A]/85 to-[#F59E0B]/30 blur-[1px]" />
                  <div className="relative z-10 self-end mt-2 mr-1 w-20 h-20 rounded-full bg-gradient-to-br from-[#FB923C] to-[#EA580C] shadow-lg flex items-center justify-center border-2 border-white/30">
                    <span className="text-3xl font-black text-white">₹</span>
                  </div>

                  <div className="relative z-10 space-y-3 my-auto pt-4">
                    <h2 className="text-[28px] sm:text-[31px] font-extrabold leading-[1.06] tracking-tight text-zinc-950">
                      There are
                      <br />
                      two edges.
                      <br />
                      One of them is
                      <br />
                      Discipline.
                    </h2>
                    <p className="text-[11px] leading-snug text-zinc-900/80 font-medium max-w-[190px]">
                      Indian equities are in heat. Trade easy and securely with{' '}
                      <span className="font-extrabold text-black">TRADEMIND&gt;&gt;</span>
                    </p>
                  </div>

                  <div className="relative z-10 flex items-center justify-end pt-2">
                    <button
                      type="button"
                      onClick={onLoginClick}
                      className="w-11 h-11 rounded-full border border-black/40 hover:bg-black hover:text-[#FACC15] flex items-center justify-center transition cursor-pointer"
                      aria-label="Open TradeMind Login"
                    >
                      <ArrowUpRight className="w-5 h-5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Right Editorial Headline */}
          <div className="lg:col-span-6 space-y-6 text-left">
            <h1 className="text-4xl sm:text-5xl xl:text-[58px] font-extrabold tracking-tight leading-[1.08] text-white">
              <span className="italic font-bold text-[#FACC15]">Cleanest</span>{' '}
              <span>equity</span>{' '}
              <span className="inline-flex items-center justify-center w-9 h-9 sm:w-11 sm:h-11 rounded-full bg-gradient-to-br from-[#FB923C] to-[#EA580C] text-white text-xl sm:text-2xl font-black align-middle mx-1 shadow-[0_0_24px_rgba(249,115,22,0.45)]">
                ₹
              </span>
              <br />
              <span className="inline-flex items-center justify-center w-9 h-9 sm:w-11 sm:h-11 rounded-full bg-[#1C1D22] border border-white/15 text-[#FACC15] align-middle mr-2.5">
                <CandlestickChart className="w-5 h-5" />
              </span>
              <span>trading &amp; investing</span>
              <br />
              <span>platform</span>{' '}
              <span className="italic font-semibold text-zinc-200">ever</span>
            </h1>

            <p className="text-sm sm:text-base text-zinc-400 max-w-lg leading-relaxed">
              Removing all unnecessary clutter, <strong className="text-zinc-200">TRADEMIND</strong> only
              provides you the essentials. Quick trading, seamless effects &amp; user experience while
              keeping maximum security.
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <button
                type="button"
                onClick={onLoginClick}
                className="shimmer-btn px-7 py-3.5 rounded-full bg-white hover:bg-[#FACC15] text-black text-xs sm:text-sm font-extrabold shadow-[0_10px_30px_rgba(255,255,255,0.12)] hover:scale-[1.03] transition flex items-center gap-2 cursor-pointer"
              >
                <LogIn className="w-4 h-4" />
                <span>Sign in to TradeMind</span>
              </button>

              <button
                type="button"
                onClick={onRegisterClick}
                className="px-7 py-3.5 rounded-full bg-[#18191E] hover:bg-[#22242C] text-white border border-white/15 text-xs sm:text-sm font-bold hover:scale-[1.03] transition flex items-center gap-2 cursor-pointer"
              >
                <UserPlus className="w-4 h-4 text-[#FACC15]" />
                <span>Create Account</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* 3. Live Moving NSE Ticker Ribbon */}
      <div className="border-y border-white/8 bg-[#0E0F13]">
        <div className="max-w-7xl mx-auto flex items-center overflow-hidden h-11">
          <div className="px-4 h-full flex items-center gap-2 border-r border-white/10 bg-[#121318] shrink-0 z-10">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
            </span>
            <span className="text-[11px] font-mono font-bold text-emerald-400 tracking-wider">NSE LIVE</span>
          </div>
          <div className="flex-1 overflow-hidden relative flex items-center">
            <div className="animate-ticker-tape flex items-center gap-8 whitespace-nowrap">
              {marqueeStocks.map((stock, idx) => {
                const isUp = stock.change >= 0;
                return (
                  <button
                    key={`${stock.symbol}-${idx}`}
                    type="button"
                    onClick={onLoginClick}
                    className="flex items-center gap-2.5 text-xs font-mono hover:opacity-80 transition cursor-pointer"
                  >
                    <span className="font-bold text-white">{stock.symbol}</span>
                    <span className="text-zinc-300">
                      ₹{stock.price.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </span>
                    <span
                      className={`inline-flex items-center gap-0.5 text-[11px] font-bold ${
                        isUp ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {isUp ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                      {isUp ? `+${stock.change}%` : `${stock.change}%`}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* 4. SCREENSHOT 1 MATCH: 3-Card Bento Grid with Upright Phone Breaking Out of Top Card */}
      <section id="section-bento" className="max-w-6xl mx-auto px-4 sm:px-8 pt-20 pb-16 space-y-5">
        <Reveal>
          {/* Top Full-Width Bento Card with Peeking Phone on Right */}
          <div className="relative bg-[#131418] border border-white/10 rounded-[28px] p-7 sm:p-10 min-h-[260px] flex flex-col lg:flex-row items-start lg:items-center justify-between gap-8 overflow-visible">
            {/* Subtle horizontal contour wave pattern inside card */}
            <svg
              viewBox="0 0 800 220"
              className="absolute inset-0 w-full h-full pointer-events-none opacity-15"
              fill="none"
            >
              {[0, 1, 2, 3, 4].map((i) => (
                <path
                  key={i}
                  d={`M0 ${60 + i * 28} Q 400 ${20 + i * 32} 800 ${80 + i * 24}`}
                  stroke="#FACC15"
                  strokeWidth="0.9"
                />
              ))}
            </svg>

            <div className="relative z-10 max-w-md space-y-4">
              <div className="w-9 h-9 rounded-full bg-[#FACC15] text-black flex items-center justify-center shadow-[0_0_20px_rgba(250,204,21,0.35)]">
                <Zap className="w-4.5 h-4.5 fill-black" />
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold italic tracking-tight text-white">
                Quick actions &amp; asset allocation
              </h2>
              <p className="text-xs sm:text-sm text-zinc-400 leading-relaxed">
                Your dashboard only shows important actions and information. No unnecessary, cluttered info.
              </p>
            </div>

            {/* Upright Phone Breaking Above Card Edge with Ambient Yellow Glow */}
            <div className="relative z-20 lg:-mt-20 lg:-mb-8 mx-auto lg:mx-0">
              <div
                className="absolute -inset-6 rounded-full blur-[55px] opacity-35 pointer-events-none"
                style={{ background: 'radial-gradient(circle, #FACC15, transparent 70%)' }}
              />
              <div className="relative hover:-translate-y-1.5 transition-transform duration-500">
                <AssetAllocationPhone onAction={onLoginClick} compact />
              </div>
            </div>
          </div>
        </Reveal>

        {/* Bottom 2 Equal Cards: Maximum Security + Intuitive UX */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <Reveal delayMs={80}>
            <div className="h-full bg-[#131418] border border-white/10 hover:border-white/20 transition rounded-[28px] p-7 sm:p-9 space-y-4">
              <div className="w-9 h-9 rounded-full bg-[#FACC15] text-black flex items-center justify-center shadow-[0_0_20px_rgba(250,204,21,0.3)]">
                <Lock className="w-4 h-4 stroke-[2.5]" />
              </div>
              <h3 className="text-xl sm:text-2xl font-extrabold italic text-white">Maximum security</h3>
              <p className="text-xs sm:text-sm text-zinc-400 leading-relaxed max-w-sm">
                Transact however you want and should. Every session and simulated order stays isolated and
                protected to your account.
              </p>
            </div>
          </Reveal>

          <Reveal delayMs={160}>
            <div className="h-full bg-[#131418] border border-white/10 hover:border-white/20 transition rounded-[28px] p-7 sm:p-9 space-y-4">
              <div className="w-9 h-9 rounded-full bg-[#FACC15] text-black flex items-center justify-center shadow-[0_0_20px_rgba(250,204,21,0.3)]">
                <Layers className="w-4 h-4 stroke-[2.5]" />
              </div>
              <h3 className="text-xl sm:text-2xl font-extrabold italic text-white">Intuitive UX</h3>
              <p className="text-xs sm:text-sm text-zinc-400 leading-relaxed max-w-sm">
                No need to learn again. Our UX and UI cohesively work together so charts, baskets, and orders
                feel natural from day one.
              </p>
            </div>
          </Reveal>
        </div>
      </section>

      {/* 5. SCREENSHOT 2 MATCH: Full Allocation Phone Left + View Button Right, then Uncluttered Details Phone */}
      <section id="section-allocation" className="max-w-5xl mx-auto px-4 sm:px-8 py-16 space-y-24">
        {/* Row 1: Full Glowing Allocation Phone Left + Text & Gold Pill Right */}
        <Reveal>
          <div className="grid grid-cols-1 md:grid-cols-12 gap-10 items-center">
            <div className="md:col-span-6 relative flex justify-center">
              <div
                className="absolute w-72 h-96 rounded-full blur-[75px] opacity-40 pointer-events-none"
                style={{ background: 'radial-gradient(circle, #FACC15, transparent 70%)' }}
              />
              <div className="relative hover:scale-[1.02] transition-transform duration-500">
                <AssetAllocationPhone onAction={onLoginClick} />
              </div>
            </div>

            <div className="md:col-span-6 space-y-4 text-left">
              <h2 className="text-2xl sm:text-4xl font-extrabold italic leading-tight text-white">
                Quick actions &amp; asset allocation
              </h2>
              <p className="text-xs sm:text-sm text-zinc-400 leading-relaxed max-w-md">
                A summary of your equities on the dashboard, sorted by valuation. You can move weights around
                and add stocks quickly, or rebalance and deposit seamlessly.
              </p>
              <div className="pt-2">
                <button
                  type="button"
                  onClick={onLoginClick}
                  className="shimmer-btn px-6 py-2.5 rounded-full bg-gradient-to-r from-[#FDE047] to-[#F59E0B] text-black text-xs font-extrabold shadow-[0_0_24px_rgba(250,204,21,0.3)] hover:brightness-105 transition cursor-pointer"
                >
                  Open live dashboard
                </button>
              </div>
            </div>
          </div>
        </Reveal>

        {/* Row 2: Uncluttered Details Stock Phone Showcase */}
        <Reveal delayMs={80}>
          <div className="grid grid-cols-1 md:grid-cols-12 gap-10 items-center">
            <div className="md:col-span-6 relative flex justify-center">
              <div className="w-[275px] sm:w-[295px] rounded-[42px] p-[8px] bg-gradient-to-b from-[#45474F] via-[#222328] to-[#111215] border border-white/15 shadow-[0_25px_70px_rgba(0,0,0,0.85)] hover:-translate-y-1.5 transition-transform duration-500">
                <div className="rounded-[34px] bg-[#121317] p-4 space-y-4 text-white border border-white/5">
                  <div className="flex items-center justify-between text-[10px] font-semibold text-zinc-300 px-1">
                    <span>12:21</span>
                    <div className="w-20 h-4.5 bg-black rounded-full" />
                    <span>5G</span>
                  </div>

                  {/* Stock Pair Header */}
                  <div className="flex items-center justify-between pt-1">
                    <div className="w-7 h-7 rounded-full bg-white/5 flex items-center justify-center text-zinc-300">
                      <ArrowLeft className="w-3.5 h-3.5" />
                    </div>
                    <span className="text-xs font-mono font-bold text-zinc-200">RELIANCE / NSE</span>
                    <div className="w-7 h-7 rounded-full bg-[#FACC15]/15 flex items-center justify-center text-[#FACC15]">
                      <Star className="w-3.5 h-3.5 fill-[#FACC15]" />
                    </div>
                  </div>

                  {/* Clean Center Price */}
                  <div className="bg-[#18191F] border border-white/5 rounded-2xl p-4 space-y-3 text-center">
                    <div className="flex items-center justify-between text-[11px] font-mono">
                      <span className="text-zinc-400">+19.25</span>
                      <span className="text-2xl font-extrabold text-white">₹1,373</span>
                      <span className="text-emerald-400 font-bold">+1.42%</span>
                    </div>
                    <div className="grid grid-cols-3 gap-2 pt-2 border-t border-white/8 text-[10px] font-mono">
                      <div>
                        <span className="text-zinc-500 block">HIGH</span>
                        <span className="font-bold text-zinc-200">₹1,389</span>
                      </div>
                      <div>
                        <span className="text-zinc-500 block">MKT CAP</span>
                        <span className="font-bold text-zinc-200">18.6 T</span>
                      </div>
                      <div>
                        <span className="text-zinc-500 block">LOW</span>
                        <span className="font-bold text-zinc-200">₹1,354</span>
                      </div>
                    </div>
                  </div>

                  {/* Clean Candlestick Sparkline inside phone */}
                  <div className="bg-[#0D0E12] rounded-2xl p-3 border border-white/5">
                    <svg viewBox="0 0 220 75" className="w-full h-16 overflow-visible">
                      <defs>
                        <linearGradient id="detailPhoneArea" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#FACC15" stopOpacity="0.35" />
                          <stop offset="100%" stopColor="#FACC15" stopOpacity="0" />
                        </linearGradient>
                      </defs>
                      <path
                        d="M0,58 L25,52 L50,56 L75,40 L100,45 L125,30 L150,34 L175,20 L200,14 L220,10 L220,72 L0,72 Z"
                        fill="url(#detailPhoneArea)"
                      />
                      <path
                        d="M0,58 L25,52 L50,56 L75,40 L100,45 L125,30 L150,34 L175,20 L200,14 L220,10"
                        fill="none"
                        stroke="#FACC15"
                        strokeWidth="2.5"
                        strokeLinecap="round"
                      />
                      <circle cx="220" cy="10" r="4" fill="#FACC15" />
                    </svg>
                  </div>
                </div>
              </div>
            </div>

            <div className="md:col-span-6 space-y-3 text-left">
              <h2 className="text-2xl sm:text-4xl font-extrabold italic leading-tight text-white">
                Uncluttered details*
              </h2>
              <p className="text-xs sm:text-sm text-zinc-400 leading-relaxed max-w-md">
                Every stock view keeps price, day range, volume, and trend trajectories crisp and readable —
                never buried under messy terminal clutter.
              </p>
            </div>
          </div>
        </Reveal>
      </section>

      {/* 6. SCREENSHOT 3 MATCH: "Trade all, trade safely" Overlapping Medallions + "This proves it" Reviews */}
      <section id="section-equities" className="max-w-6xl mx-auto px-4 sm:px-8 py-20 text-center space-y-6 relative">
        <Reveal>
          <h2 className="text-2xl sm:text-4xl font-extrabold italic tracking-tight text-white">
            Trade <span className="text-[#FACC15]">all</span>, trade{' '}
            <span className="text-[#FACC15]">safely</span>
          </h2>

          {/* Wave contour backdrop + Overlapping Circular Stock Medallions */}
          <div className="relative py-10 flex items-center justify-center">
            <svg
              viewBox="0 0 900 180"
              className="absolute inset-0 w-full h-full pointer-events-none opacity-25"
              fill="none"
            >
              {[0, 1, 2, 3, 4, 5].map((i) => (
                <path
                  key={i}
                  d={`M0 ${40 + i * 20} Q 450 ${10 + i * 26} 900 ${50 + i * 18}`}
                  stroke="#FACC15"
                  strokeWidth="0.9"
                />
              ))}
            </svg>

            <div className="relative z-10 flex items-center justify-center">
              {/* Outer Left Gold Dot */}
              <div className="w-6 h-6 sm:w-8 sm:h-8 rounded-full bg-[#FACC15] -mr-2 z-0 shadow-md" />

              {/* Left Outer Medallion (INFY) */}
              <button
                type="button"
                onClick={onLoginClick}
                className="w-14 h-14 sm:w-16 sm:h-16 rounded-full bg-gradient-to-br from-sky-400 to-blue-600 text-white font-black text-xs sm:text-sm flex items-center justify-center shadow-xl border-2 border-[#09090B] -mr-3 z-10 hover:scale-110 transition cursor-pointer"
              >
                INFY
              </button>

              {/* Left Inner Medallion (TCS) */}
              <button
                type="button"
                onClick={onLoginClick}
                className="w-20 h-20 sm:w-24 sm:h-24 rounded-full bg-gradient-to-br from-indigo-400 to-violet-600 text-white font-black text-sm sm:text-base flex items-center justify-center shadow-2xl border-2 border-[#09090B] -mr-4 z-20 hover:scale-110 transition cursor-pointer"
              >
                TCS
              </button>

              {/* Center Hero Gold Medallion (₹ / NSE) */}
              <button
                type="button"
                onClick={onLoginClick}
                className="w-28 h-28 sm:w-36 sm:h-36 rounded-full bg-gradient-to-br from-[#FDE047] via-[#FACC15] to-[#EA580C] text-black flex flex-col items-center justify-center shadow-[0_0_50px_rgba(250,204,21,0.4)] border-4 border-[#09090B] z-30 hover:scale-108 transition cursor-pointer"
              >
                <span className="text-4xl sm:text-5xl font-black leading-none">₹</span>
                <span className="text-[10px] font-mono font-extrabold tracking-widest mt-0.5">NSE 50</span>
              </button>

              {/* Right Inner Medallion (HDFC) */}
              <button
                type="button"
                onClick={onLoginClick}
                className="w-20 h-20 sm:w-24 sm:h-24 rounded-full bg-[#0F172A] text-white font-black text-sm sm:text-base flex items-center justify-center shadow-2xl border-2 border-white/15 -ml-4 z-20 hover:scale-110 transition cursor-pointer"
              >
                HDFC
              </button>

              {/* Right Outer Medallion (ICICI) */}
              <button
                type="button"
                onClick={onLoginClick}
                className="w-14 h-14 sm:w-16 sm:h-16 rounded-full bg-gradient-to-br from-blue-600 to-indigo-800 text-white font-black text-[11px] sm:text-xs flex items-center justify-center shadow-xl border-2 border-[#09090B] -ml-3 z-10 hover:scale-110 transition cursor-pointer"
              >
                ICICI
              </button>

              {/* Outer Right Gold Dot */}
              <div className="w-6 h-6 sm:w-8 sm:h-8 rounded-full bg-[#FACC15] -ml-2 z-0 shadow-md" />
            </div>
          </div>

          <p className="text-xs text-zinc-400 max-w-md mx-auto leading-relaxed">
            Only liquid NSE blue-chip equities — screened for volume, stability, and automated risk bounds.
          </p>

          <div className="pt-2">
            <button
              type="button"
              onClick={onLoginClick}
              className="px-6 py-2 rounded-full bg-[#18191E] hover:bg-[#23252C] border border-white/12 text-xs font-bold text-zinc-200 transition cursor-pointer"
            >
              Learn more
            </button>
          </div>
        </Reveal>
      </section>

      {/* "This proves it" Floating Testimonials on Wave Lines */}
      <section id="section-reviews" className="max-w-6xl mx-auto px-4 sm:px-8 py-16 space-y-12 relative">
        <Reveal>
          <h2 className="text-2xl sm:text-4xl font-extrabold italic text-center text-white">
            This proves it
          </h2>

          <div className="relative pt-10 pb-6">
            <svg
              viewBox="0 0 1000 180"
              className="absolute inset-0 w-full h-full pointer-events-none opacity-25"
              fill="none"
            >
              {[0, 1, 2, 3, 4].map((i) => (
                <path
                  key={i}
                  d={`M0 ${40 + i * 24} C 300 ${i * 15}, 700 ${160 - i * 18}, 1000 ${50 + i * 22}`}
                  stroke="#FACC15"
                  strokeWidth="0.9"
                />
              ))}
            </svg>

            <div className="relative z-10 grid grid-cols-1 md:grid-cols-3 gap-8 items-center">
              {TESTIMONIALS.map((t) => (
                <div
                  key={t.author}
                  className={`flex items-center gap-3.5 bg-[#121318]/90 backdrop-blur-md border border-white/10 rounded-2xl p-4 shadow-xl ${t.offset}`}
                >
                  <div
                    className={`w-11 h-11 rounded-full bg-gradient-to-br ${t.bg} text-white font-extrabold text-xs flex items-center justify-center shrink-0 shadow`}
                  >
                    {t.initials}
                  </div>
                  <div className="text-left">
                    <p className="text-xs sm:text-sm font-bold text-white leading-snug">{t.quote}</p>
                    <span className="text-[11px] text-zinc-400 mt-1 block">{t.author}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </Reveal>
      </section>

      {/* 7. SCREENSHOT 4 MATCH: Clean Dark FAQ Accordion */}
      <section id="section-faq" className="max-w-3xl mx-auto px-4 sm:px-8 py-14 space-y-6">
        <Reveal>
          <h2 className="text-2xl sm:text-3xl font-extrabold italic text-center text-white mb-6">
            Frequently asked questions
          </h2>

          <div className="space-y-3">
            {FAQ_ITEMS.map((item, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div
                  key={item.q}
                  className="bg-[#121317] border border-white/10 rounded-2xl overflow-hidden transition"
                >
                  <button
                    type="button"
                    onClick={() => setOpenFaq(isOpen ? null : idx)}
                    className="w-full px-5 py-4 text-left flex items-center justify-between gap-4 cursor-pointer hover:bg-white/3 transition"
                  >
                    <span className="text-xs sm:text-sm font-bold text-zinc-100">{item.q}</span>
                    <ChevronDown
                      className={`w-4 h-4 text-zinc-400 shrink-0 transition-transform duration-200 ${
                        isOpen ? 'rotate-180 text-[#FACC15]' : ''
                      }`}
                    />
                  </button>
                  {isOpen && (
                    <div className="px-5 pb-4 text-xs sm:text-sm text-zinc-400 leading-relaxed pt-1">
                      {item.a}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </Reveal>
      </section>

      {/* 8. SCREENSHOT 4 BOTTOM MATCH: Flanking White Pill CTAs + Peeking Golden Phone */}
      <section className="max-w-6xl mx-auto px-4 sm:px-8 pt-12 overflow-hidden">
        <Reveal>
          <div className="flex flex-col md:flex-row items-center justify-between gap-8 pt-4">
            {/* Left White Pill */}
            <button
              type="button"
              onClick={onLoginClick}
              className="shimmer-btn px-7 py-3.5 rounded-full bg-white hover:bg-[#FACC15] text-black text-xs sm:text-sm font-extrabold shadow-[0_12px_32px_rgba(255,255,255,0.12)] hover:scale-105 transition flex items-center gap-2 cursor-pointer"
            >
              <LogIn className="w-4 h-4" />
              <span>Sign in to Account</span>
            </button>

            {/* Center Upright Golden Phone Peeking From Bottom */}
            <div className="relative w-[245px] sm:w-[270px] rounded-t-[42px] p-[8px] pb-0 bg-gradient-to-b from-[#45474F] to-[#1A1B20] border border-b-0 border-white/20 shadow-[0_-10px_60px_rgba(250,204,21,0.16)] translate-y-2 hover:translate-y-0 transition-transform duration-500">
              <div className="rounded-t-[34px] overflow-hidden bg-gradient-to-br from-[#FDE047] via-[#FACC15] to-[#D97706] text-black h-[220px] p-5 flex flex-col justify-between">
                <div className="flex items-center justify-between text-[10px] font-bold px-1 z-10">
                  <span>12:21</span>
                  <div className="w-18 h-4.5 bg-black rounded-full" />
                  <span>5G</span>
                </div>

                <div className="relative z-10 self-end w-14 h-14 rounded-full bg-gradient-to-br from-[#FB923C] to-[#EA580C] shadow-md flex items-center justify-center border-2 border-white/30">
                  <span className="text-2xl font-black text-white">₹</span>
                </div>

                <div className="relative z-10">
                  <div className="text-2xl font-extrabold leading-tight tracking-tight text-zinc-950">
                    There are
                    <br />
                    two edges.
                  </div>
                </div>
              </div>
            </div>

            {/* Right White Pill */}
            <button
              type="button"
              onClick={onRegisterClick}
              className="shimmer-btn px-7 py-3.5 rounded-full bg-white hover:bg-[#FACC15] text-black text-xs sm:text-sm font-extrabold shadow-[0_12px_32px_rgba(255,255,255,0.12)] hover:scale-105 transition flex items-center gap-2 cursor-pointer"
            >
              <UserPlus className="w-4 h-4" />
              <span>Create Free Account</span>
            </button>
          </div>
        </Reveal>
      </section>

      {/* Minimal Dark Footer */}
      <footer className="border-t border-white/10 bg-[#09090B]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 py-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-zinc-500">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="w-4 h-4 text-[#FACC15]" />
            <span className="font-bold text-zinc-300 tracking-wider uppercase">TRADEMIND</span>
            <span>• NSE Equity Research &amp; Paper Trading</span>
          </div>
          <div className="text-[11px] text-zinc-500">
            © {new Date().getFullYear()} TradeMind. All rights reserved.
          </div>
        </div>
      </footer>
    </div>
  );
};
