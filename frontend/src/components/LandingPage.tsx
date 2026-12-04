import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  ChevronDown,
  Search,
  TrendingDown,
  TrendingUp,
  UserPlus,
  Wallet,
} from 'lucide-react';

import { AlpineValleyBackdrop, MistyBotanicalBackdrop } from './AureliaBackdrops';
import { resolveApiUrl } from '../api/client';

interface LandingPageProps {
  onLoginClick: () => void;
  onRegisterClick: () => void;
}

interface LandingStockItem {
  symbol: string;
  name: string;
  sector: string;
  price: number;
  change: number;
  allocation: number;
  badgeColor: string;
  ringColor: string;
  path: string;
}

const DEFAULT_NSE_SHOWCASE: LandingStockItem[] = [
  {
    symbol: 'RELIANCE',
    name: 'Reliance Industries',
    sector: 'Energy',
    price: 1373.9,
    change: 1.42,
    allocation: 36,
    badgeColor: '#F7931A',
    ringColor: '#F7931A',
    path: 'M2,24 L16,20 L30,22 L44,14 L58,16 L72,8 L86,4',
  },
  {
    symbol: 'TCS',
    name: 'Tata Consultancy',
    sector: 'IT Services',
    price: 2517.3,
    change: 0.88,
    allocation: 26,
    badgeColor: '#627EEA',
    ringColor: '#627EEA',
    path: 'M2,22 L16,19 L30,17 L44,18 L58,12 L72,9 L86,6',
  },
  {
    symbol: 'INFY',
    name: 'Infosys',
    sector: 'IT Services',
    price: 1169.9,
    change: -0.45,
    allocation: 20,
    badgeColor: '#345D9D',
    ringColor: '#117A37',
    path: 'M2,8 L16,12 L30,10 L44,17 L58,15 L72,20 L86,22',
  },
  {
    symbol: 'ICICIBANK',
    name: 'ICICI Bank',
    sector: 'Banking',
    price: 1262.5,
    change: 1.94,
    allocation: 18,
    badgeColor: '#1A1C19',
    ringColor: '#42643F',
    path: 'M2,25 L16,21 L30,18 L44,14 L58,10 L72,7 L86,3',
  },
  {
    symbol: 'HDFCBANK',
    name: 'HDFC Bank',
    sector: 'Banking',
    price: 1685.0,
    change: 0.62,
    allocation: 15,
    badgeColor: '#42643F',
    ringColor: '#42643F',
    path: 'M2,20 L16,21 L30,16 L44,15 L58,11 L72,10 L86,7',
  },
  {
    symbol: 'SBIN',
    name: 'State Bank of India',
    sector: 'Banking',
    price: 810.0,
    change: 1.15,
    allocation: 14,
    badgeColor: '#546251',
    ringColor: '#117A37',
    path: 'M2,23 L16,19 L30,20 L44,14 L58,12 L72,8 L86,5',
  },
  {
    symbol: 'BHARTIARTL',
    name: 'Bharti Airtel',
    sector: 'Telecom',
    price: 1560.0,
    change: 2.08,
    allocation: 22,
    badgeColor: '#7F4C5E',
    ringColor: '#117A37',
    path: 'M2,26 L16,22 L30,17 L44,15 L58,9 L72,6 L86,2',
  },
  {
    symbol: 'ITC',
    name: 'ITC Limited',
    sector: 'FMCG',
    price: 475.2,
    change: -0.21,
    allocation: 12,
    badgeColor: '#5A7D56',
    ringColor: '#C81E1E',
    path: 'M2,12 L16,14 L30,13 L44,16 L58,15 L72,17 L86,18',
  },
];

interface ChartDayPoint {
  day: string;
  x: number;
  y: number;
  pctLeft: string;
  delta: string;
}

const CHART_SERIES_BY_PERIOD: Record<
  'Monthly' | 'Weekly' | 'Yearly',
  {
    navWhole: string;
    navDecimal: string;
    incomePath: string;
    benchmarkPath: string;
    days: ChartDayPoint[];
  }
> = {
  Monthly: {
    navWhole: '₹1,02,642',
    navDecimal: '.25',
    incomePath: 'M 10 126 C 65 82, 105 86, 155 102 C 205 118, 240 124, 285 96 C 320 74, 365 118, 415 88 C 465 58, 500 124, 550 84',
    benchmarkPath: 'M 10 120 C 60 112, 95 72, 145 78 C 195 84, 225 118, 275 102 C 325 86, 360 66, 410 92 C 460 118, 505 88, 550 72',
    days: [
      { day: 'Mon', x: 40, y: 102, pctLeft: '7%', delta: '+₹420 (+0.42%)' },
      { day: 'Tue', x: 120, y: 92, pctLeft: '21%', delta: '+₹1,110 (+1.11%)' },
      { day: 'Wed', x: 210, y: 114, pctLeft: '38%', delta: '-₹310 (-0.31%)' },
      { day: 'Thu', x: 320, y: 84, pctLeft: '57%', delta: '+₹2,642 (+2.64%)' },
      { day: 'Fri', x: 400, y: 94, pctLeft: '71%', delta: '+₹1,890 (+1.89%)' },
      { day: 'Sat', x: 475, y: 88, pctLeft: '85%', delta: '+₹2,120 (+2.12%)' },
      { day: 'Sun', x: 540, y: 88, pctLeft: '93%', delta: '+₹2,950 (+2.95%)' },
    ],
  },
  Weekly: {
    navWhole: '₹1,01,480',
    navDecimal: '.90',
    incomePath: 'M 10 132 C 65 118, 105 94, 155 88 C 205 82, 245 105, 290 92 C 335 79, 375 95, 425 72 C 475 49, 510 80, 550 66',
    benchmarkPath: 'M 10 128 C 60 122, 100 108, 150 100 C 200 92, 240 110, 285 102 C 330 94, 370 88, 420 84 C 470 80, 510 90, 550 82',
    days: [
      { day: 'Mon', x: 40, y: 120, pctLeft: '7%', delta: '+₹210 (+0.21%)' },
      { day: 'Tue', x: 120, y: 95, pctLeft: '21%', delta: '+₹680 (+0.68%)' },
      { day: 'Wed', x: 210, y: 88, pctLeft: '38%', delta: '+₹910 (+0.91%)' },
      { day: 'Thu', x: 320, y: 82, pctLeft: '57%', delta: '+₹1,480 (+1.48%)' },
      { day: 'Fri', x: 400, y: 78, pctLeft: '71%', delta: '+₹1,740 (+1.74%)' },
      { day: 'Sat', x: 475, y: 66, pctLeft: '85%', delta: '+₹2,050 (+2.05%)' },
      { day: 'Sun', x: 540, y: 68, pctLeft: '93%', delta: '+₹1,980 (+1.98%)' },
    ],
  },
  Yearly: {
    navWhole: '₹1,18,920',
    navDecimal: '.40',
    incomePath: 'M 10 144 C 70 132, 115 112, 165 98 C 215 84, 250 96, 300 72 C 350 48, 390 64, 435 46 C 480 28, 515 44, 550 32',
    benchmarkPath: 'M 10 148 C 65 138, 110 125, 160 118 C 210 111, 245 115, 295 102 C 345 89, 385 95, 430 82 C 475 69, 510 74, 550 66',
    days: [
      { day: 'Mon', x: 40, y: 136, pctLeft: '7%', delta: '+₹4,120 (+4.12%)' },
      { day: 'Tue', x: 120, y: 112, pctLeft: '21%', delta: '+₹7,450 (+7.45%)' },
      { day: 'Wed', x: 210, y: 90, pctLeft: '38%', delta: '+₹11,200 (+11.2%)' },
      { day: 'Thu', x: 320, y: 64, pctLeft: '57%', delta: '+₹18,920 (+18.9%)' },
      { day: 'Fri', x: 400, y: 56, pctLeft: '71%', delta: '+₹19,640 (+19.6%)' },
      { day: 'Sat', x: 475, y: 38, pctLeft: '85%', delta: '+₹22,180 (+22.1%)' },
      { day: 'Sun', x: 540, y: 34, pctLeft: '93%', delta: '+₹23,410 (+23.4%)' },
    ],
  },
};

const FAQ_ITEMS = [
  {
    q: 'What can I do on Avarice?',
    a: 'Track live NSE prices, build your own stock baskets, check trend signals, and practice buying, selling, and rebalancing with virtual capital.',
  },
  {
    q: 'Do I need real money to start?',
    a: 'No. Every account starts with ₹1,00,000 in virtual capital so you can learn and test strategies risk-free.',
  },
  {
    q: 'Are my stock baskets and trades saved privately?',
    a: 'Yes. Your baskets, holdings, and full BUY and SELL order history stay saved strictly to your own account.',
  },
];

function buildSparklinePath(closes: number[]): string {
  if (!closes || closes.length < 2) return 'M2,18 L86,10';
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  return closes
    .map((v, idx) => {
      const x = 2 + (idx / (closes.length - 1)) * 84;
      const y = 24 - ((v - min) / span) * 20;
      return `${idx === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
}

export const LandingPage: React.FC<LandingPageProps> = ({
  onLoginClick,
  onRegisterClick,
}) => {
  const [stocks, setStocks] = useState<LandingStockItem[]>(DEFAULT_NSE_SHOWCASE);
  const [stackExpanded, setStackExpanded] = useState<boolean>(true);

  const periods: Array<'Monthly' | 'Weekly' | 'Yearly'> = ['Monthly', 'Weekly', 'Yearly'];
  const [periodIdx, setPeriodIdx] = useState<number>(0);
  const [selectedDayIdx, setSelectedDayIdx] = useState<number>(3);

  const [searchTerm, setSearchTerm] = useState('');
  const [searchFocused, setSearchFocused] = useState(false);
  const [marketFilter, setMarketFilter] = useState<'all' | 'gainers' | 'losers'>('all');
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  // Interactive SIP Calculator
  const [monthlySip, setMonthlySip] = useState<number>(15000);
  const [expectedReturn, setExpectedReturn] = useState<number>(14);
  const [years, setYears] = useState<number>(5);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 5000);

    fetch(
      resolveApiUrl(
        '/api/v1/realtime/universe?symbols=RELIANCE.NS,TCS.NS,INFY.NS,ICICIBANK.NS,HDFCBANK.NS,SBIN.NS,BHARTIARTL.NS,ITC.NS'
      ),
      { signal: controller.signal }
    )
      .then((res) => (res.ok ? res.json() : null))
      .then((payload) => {
        if (!active || !payload?.data?.stocks || !Array.isArray(payload.data.stocks)) return;
        const incoming = payload.data.stocks as Array<Record<string, unknown>>;
        if (incoming.length === 0) return;

        setStocks((prev) =>
          prev.map((item) => {
            const match = incoming.find((row) => {
              const rawSym = String(row.symbol || '').replace('.NS', '').toUpperCase();
              return rawSym === item.symbol;
            });
            if (!match) return item;
            const livePrice = Number(match.price ?? match.last_price ?? item.price);
            const liveChange = Number(match.change_pct ?? match.change_percent ?? item.change);
            const spark = Array.isArray(match.sparkline)
              ? (match.sparkline as number[]).map(Number).filter((n) => Number.isFinite(n))
              : [];
            return {
              ...item,
              price: Number.isFinite(livePrice) && livePrice > 0 ? livePrice : item.price,
              change: Number.isFinite(liveChange) ? Number(liveChange.toFixed(2)) : item.change,
              path: spark.length >= 2 ? buildSparklinePath(spark) : item.path,
            };
          })
        );
      })
      .catch(() => {
        // Fallback values remain cleanly visible if offline
      })
      .finally(() => clearTimeout(timer));

    return () => {
      active = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, []);

  const currentPeriod = periods[periodIdx];
  const currentChart = CHART_SERIES_BY_PERIOD[currentPeriod];
  const activeDay = currentChart.days[selectedDayIdx] || currentChart.days[3];

  const heroStackStocks = useMemo(() => stocks.slice(0, 4), [stocks]);

  const searchMatches = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return stocks.slice(0, 5);
    return stocks.filter(
      (s) =>
        s.symbol.toLowerCase().includes(q) ||
        s.name.toLowerCase().includes(q) ||
        s.sector.toLowerCase().includes(q)
    );
  }, [searchTerm, stocks]);

  const filteredStocks = useMemo(() => {
    if (marketFilter === 'gainers') return stocks.filter((s) => s.change >= 0);
    if (marketFilter === 'losers') return stocks.filter((s) => s.change < 0);
    return stocks;
  }, [marketFilter, stocks]);

  const sipProjection = useMemo(() => {
    const months = years * 12;
    const monthlyRate = expectedReturn / 12 / 100;
    const invested = monthlySip * months;
    const futureValue =
      monthlyRate > 0
        ? monthlySip * ((Math.pow(1 + monthlyRate, months) - 1) / monthlyRate) * (1 + monthlyRate)
        : invested;
    const returns = Math.max(0, futureValue - invested);
    const returnsPct = futureValue > 0 ? Math.round((returns / futureValue) * 100) : 0;
    return {
      invested: Math.round(invested),
      returns: Math.round(returns),
      total: Math.round(futureValue),
      returnsPct,
    };
  }, [monthlySip, expectedReturn, years]);

  const scrollTo = (id: string) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div className="min-h-screen w-full flex flex-col bg-white text-[#1A1C19] font-aurelia-body antialiased selection:bg-[#D4E4CE] selection:text-[#1A1C19] overflow-x-hidden">
      {/* 1. Floating Glass Pill Navbar */}
      <header className="sticky top-0 z-40 flex justify-center px-4 pt-5 pointer-events-none">
        <nav
          aria-label="Primary navigation"
          className="pointer-events-auto inline-flex items-center gap-3 sm:gap-5 md:gap-7 rounded-full bg-white/90 backdrop-blur-md border border-[#C2C8BD]/45 shadow-lg px-3.5 sm:px-4 py-1.5"
        >
          <button
            type="button"
            onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
            aria-label="Avarice Home"
            className="inline-flex items-center gap-2 pr-1 cursor-pointer group shrink-0"
          >
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-[#1A1C19] text-white group-hover:opacity-90 transition-opacity">
              <svg className="w-4 h-4 fill-current" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 2L14.8 9.2L22 12L14.8 14.8L12 22L9.2 14.8L2 12L9.2 9.2L12 2Z" />
              </svg>
            </span>
            <span className="font-aurelia-display text-[15px] font-semibold tracking-tight text-[#1A1C19] hidden sm:inline">
              Avarice
            </span>
          </button>

          <div className="hidden md:flex items-center gap-6">
            <button
              type="button"
              onClick={() => scrollTo('portfolio-stack')}
              className="text-[14px] font-medium text-[#424840] hover:text-[#1A1C19] transition-colors cursor-pointer"
            >
              Portfolio
            </button>
            <button
              type="button"
              onClick={() => scrollTo('showcase')}
              className="text-[14px] font-medium text-[#424840] hover:text-[#1A1C19] transition-colors cursor-pointer"
            >
              Showcase
            </button>
            <button
              type="button"
              onClick={() => scrollTo('markets')}
              className="text-[14px] font-medium text-[#424840] hover:text-[#1A1C19] transition-colors cursor-pointer"
            >
              Markets
            </button>
            <button
              type="button"
              onClick={() => scrollTo('calculator')}
              className="text-[14px] font-medium text-[#424840] hover:text-[#1A1C19] transition-colors cursor-pointer"
            >
              Planner
            </button>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={onLoginClick}
              className="px-3 py-2 rounded-full text-[13px] font-medium text-[#424840] hover:text-[#1A1C19] hover:bg-[#F4F4EE] transition-colors cursor-pointer"
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={onRegisterClick}
              className="inline-flex items-center justify-center rounded-full bg-white text-[#1A1C19] border border-[#42643F]/45 px-5 py-2 shadow-sm hover:bg-[#D4E4CE]/45 hover:border-[#42643F] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#42643F] transition-colors text-[14px] font-medium cursor-pointer"
            >
              Get started
            </button>
          </div>
        </nav>
      </header>

      <main className="flex-1 flex flex-col">
        {/* 2. Hero Section */}
        <section
          id="hero"
          className="relative overflow-hidden pt-10 pb-16 flex flex-col items-center justify-between min-h-[760px]"
        >
          <MistyBotanicalBackdrop />

          <div className="relative z-10 w-full max-w-4xl mx-auto px-6 pt-6 flex flex-col items-center text-center gap-6">
            <div className="flex flex-col items-center gap-4">
              <h1 className="font-aurelia-display text-[38px] leading-[1.08] sm:text-[54px] md:text-[60px] md:leading-[64px] tracking-[-1.8px] font-semibold text-[#1A1C19] text-balance">
                <span className="block text-[#B8BEC4]">A New Way</span>
                <span className="block text-[#1A1C19]">to Manage Your</span>
                <span className="block text-[#1A1C19]">Equity Wealth</span>
              </h1>

              <p className="text-[16px] leading-[24px] text-[#424840] max-w-md">
                Track Indian stocks, organize custom baskets, and practice smart portfolio decisions in one clear workspace.
              </p>
            </div>

            {/* Expandable Frosted Portfolio Stack */}
            <div id="portfolio-stack" className="w-full max-w-sm flex flex-col gap-2 mt-2">
              <button
                type="button"
                aria-expanded={stackExpanded}
                onClick={() => setStackExpanded((v) => !v)}
                className="w-full flex items-center justify-between gap-4 rounded-[16px] bg-white/95 backdrop-blur-md border border-white px-4 py-2.5 shadow-md hover:bg-white transition-colors cursor-pointer"
              >
                <span className="flex items-center gap-2.5">
                  <span
                    className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-[#1A1C19] text-white shrink-0"
                    aria-hidden="true"
                  >
                    <svg className="w-3.5 h-3.5 fill-current" viewBox="0 0 24 24">
                      <path d="M12 2L14.8 9.2L22 12L14.8 14.8L12 22L9.2 14.8L2 12L9.2 9.2L12 2Z" />
                    </svg>
                  </span>
                  <span className="text-[14px] font-medium text-[#1A1C19]">
                    Your All-in-One Stock Portfolio
                  </span>
                </span>
                <svg className="w-5 h-5 shrink-0" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <circle cx="12" cy="12" r="9" stroke="#E2E3DD" strokeWidth="2.5" />
                  <circle cx="12" cy="12" r="9" stroke="#F7931A" strokeWidth="2.5" strokeDasharray="14 42" strokeDashoffset="0" strokeLinecap="round" />
                  <circle cx="12" cy="12" r="9" stroke="#627EEA" strokeWidth="2.5" strokeDasharray="12 44" strokeDashoffset="-16" strokeLinecap="round" />
                  <circle cx="12" cy="12" r="9" stroke="#117A37" strokeWidth="2.5" strokeDasharray="12 44" strokeDashoffset="-30" strokeLinecap="round" />
                  <circle cx="12" cy="12" r="9" stroke="#42643F" strokeWidth="2.5" strokeDasharray="8 48" strokeDashoffset="-44" strokeLinecap="round" />
                </svg>
              </button>

              {stackExpanded && (
                <div className="flex flex-col gap-2">
                  {heroStackStocks.map((asset) => {
                    const isUp = asset.change >= 0;
                    const dashFilled = Math.max(12, Math.min(48, Math.round((asset.allocation / 50) * 44)));
                    return (
                      <button
                        key={asset.symbol}
                        type="button"
                        onClick={() => scrollTo('showcase')}
                        className="w-full flex items-center justify-between gap-4 rounded-[16px] bg-white/95 backdrop-blur-md border border-white px-4 py-2.5 shadow-sm hover:bg-white hover:shadow-md transition-all cursor-pointer text-left"
                      >
                        <div className="flex items-center gap-3">
                          <span
                            style={{ backgroundColor: asset.badgeColor }}
                            className="inline-flex items-center justify-center w-8 h-8 rounded-[8px] text-white text-[11px] font-aurelia-mono font-semibold shrink-0"
                            aria-hidden="true"
                          >
                            {asset.symbol.slice(0, 3)}
                          </span>
                          <div>
                            <div className="text-[15px] font-semibold leading-[20px] text-[#1A1C19]">
                              {asset.symbol}
                            </div>
                            <div className="text-[12px] leading-[16px] font-medium text-[#424840]">
                              {asset.name}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-3">
                          <div className="text-right tabular-nums">
                            <div className="text-[15px] font-semibold leading-[20px] text-[#1A1C19] font-aurelia-mono">
                              ₹{asset.price.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                            </div>
                            <div
                              className={`text-[12px] leading-[16px] font-medium font-aurelia-mono ${
                                isUp ? 'text-[#117A37]' : 'text-[#C81E1E]'
                              }`}
                            >
                              {isUp ? `+${asset.change.toFixed(2)}%` : `${asset.change.toFixed(2)}%`}
                            </div>
                          </div>

                          <svg className="w-6 h-6 shrink-0" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                            <circle cx="12" cy="12" r="9" stroke="#E2E3DD" strokeWidth="2" />
                            <circle
                              cx="12"
                              cy="12"
                              r="9"
                              stroke={asset.ringColor}
                              strokeWidth="2.2"
                              strokeDasharray={`${dashFilled} 58`}
                              strokeLinecap="round"
                              transform="rotate(-90 12 12)"
                            />
                          </svg>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          <div className="relative z-10 mt-10">
            <a
              href="#showcase"
              className="inline-flex items-center gap-2 rounded-full bg-white/85 backdrop-blur-sm px-4 py-1.5 shadow-sm hover:bg-white transition-colors"
            >
              <span className="text-[#42643F] text-[12px]" aria-hidden="true">
                ✦
              </span>
              <span className="text-[11px] font-medium uppercase tracking-[1.2px] text-[#1A1C19]">
                SCROLL TO EXPLORE
              </span>
              <span className="text-[#42643F] text-[12px]" aria-hidden="true">
                ✦
              </span>
            </a>
          </div>
        </section>

        {/* 3. Scenic Portfolio Showcase Card */}
        <section id="showcase" className="w-full max-w-6xl mx-auto px-4 sm:px-6 py-14 sm:py-16">
          <div className="relative rounded-[24px] overflow-hidden shadow-2xl min-h-[540px] grid grid-cols-1 lg:grid-cols-12 items-end">
            <AlpineValleyBackdrop />

            <div className="relative z-10 lg:col-span-5 p-7 sm:p-10 flex flex-col gap-4">
              <h2 className="font-aurelia-display text-[28px] sm:text-[36px] leading-[1.16] tracking-[-0.9px] font-semibold text-white text-balance">
                Your Stock Portfolio, Smarter and Simpler
              </h2>
              <p className="text-[16px] leading-[24px] text-white/90 max-w-md">
                See real-time market movements, clean charts, and clear portfolio insights — built so every decision feels effortless.
              </p>
              <div className="pt-2">
                <button
                  type="button"
                  onClick={onRegisterClick}
                  className="inline-flex items-center gap-2 rounded-full bg-[#D4E4CE] hover:bg-white text-[#1A1C19] px-5 py-2.5 text-[13px] font-semibold transition-colors cursor-pointer"
                >
                  <span>Start Free Account</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="relative z-10 lg:col-span-7 p-4 sm:p-6 lg:pt-8 flex justify-end">
              <article className="w-full rounded-[24px] bg-white/95 backdrop-blur-md border border-[#C2C8BD]/45 p-5 sm:p-6 shadow-2xl flex flex-col gap-5">
                <header className="flex flex-wrap items-center justify-between gap-4">
                  <div className="flex items-center gap-3.5">
                    <button
                      type="button"
                      onClick={onLoginClick}
                      aria-label="Open portfolio"
                      className="inline-flex items-center justify-center w-11 h-11 rounded-full bg-[#D4E4CE]/75 text-[#42643F] hover:bg-[#D4E4CE] transition-colors cursor-pointer shrink-0"
                    >
                      <Wallet className="w-5 h-5" />
                    </button>
                    <div>
                      <h3 className="text-[12px] font-medium text-[#424840]">Portfolio Value</h3>
                      <p className="font-aurelia-display text-[26px] sm:text-[28px] leading-[34px] tracking-[-0.5px] font-semibold text-[#1A1C19] tabular-nums">
                        {currentChart.navWhole}
                        <span className="text-[#73796F]">{currentChart.navDecimal}</span>
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-4">
                    <div className="hidden sm:flex items-center gap-4">
                      <span className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#1A1C19]">
                        <span className="inline-block w-2 h-2 rounded-full bg-[#1A1C19]" />
                        Portfolio
                      </span>
                      <span className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#424840]">
                        <span className="inline-block w-2 h-2 rounded-full bg-[#C2C8BD]" />
                        NIFTY 50
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={() => setPeriodIdx((idx) => (idx + 1) % periods.length)}
                      className="inline-flex items-center gap-1.5 rounded-full bg-[#F4F4EE] text-[#1A1C19] border border-[#C2C8BD]/70 px-3.5 py-1.5 hover:bg-[#EEEEE9] transition-colors cursor-pointer"
                    >
                      <span className="text-[12px] font-medium">{currentPeriod}</span>
                      <ChevronDown className="w-3.5 h-3.5 text-[#424840]" />
                    </button>
                  </div>
                </header>

                <div className="relative w-full">
                  <div className="grid grid-cols-[40px_1fr] gap-2 items-stretch">
                    <div className="flex flex-col justify-between py-1 text-[11px] font-medium text-[#73796F] tabular-nums text-right pr-1 font-aurelia-mono">
                      <span>₹1.2L</span>
                      <span>₹1.1L</span>
                      <span>₹1.0L</span>
                      <span>₹95k</span>
                      <span>₹90k</span>
                    </div>

                    <div className="relative">
                      <div
                        style={{ left: activeDay.pctLeft }}
                        className="absolute -translate-x-1/2 top-2 z-10 pointer-events-none transition-all duration-200"
                      >
                        <span className="inline-flex items-center gap-1 rounded-[6px] bg-[#2F312D] text-[#F1F1EB] px-2.5 py-1 tabular-nums shadow-md whitespace-nowrap">
                          <span className="text-[11px] font-medium font-aurelia-mono">
                            {activeDay.delta}
                          </span>
                        </span>
                      </div>

                      <svg
                        viewBox="0 0 560 180"
                        className="w-full h-44 overflow-visible"
                        role="img"
                        aria-label="Portfolio performance comparison chart"
                      >
                        <line x1="0" y1="10" x2="560" y2="10" stroke="#E2E3DD" strokeDasharray="3 4" />
                        <line x1="0" y1="50" x2="560" y2="50" stroke="#E2E3DD" strokeDasharray="3 4" />
                        <line x1="0" y1="90" x2="560" y2="90" stroke="#E2E3DD" strokeDasharray="3 4" />
                        <line x1="0" y1="130" x2="560" y2="130" stroke="#E2E3DD" strokeDasharray="3 4" />
                        <line x1="0" y1="170" x2="560" y2="170" stroke="#E2E3DD" strokeDasharray="3 4" />

                        <line
                          x1={activeDay.x}
                          y1="38"
                          x2={activeDay.x}
                          y2="170"
                          stroke="#42643F"
                          strokeWidth="1.6"
                        />

                        <path
                          d={currentChart.benchmarkPath}
                          fill="none"
                          stroke="#ABACA7"
                          strokeWidth="2"
                          strokeDasharray="5 5"
                          strokeLinecap="round"
                        />
                        <path
                          d={currentChart.incomePath}
                          fill="none"
                          stroke="#1A1C19"
                          strokeWidth="2.5"
                          strokeLinecap="round"
                        />

                        <circle
                          cx={activeDay.x}
                          cy={activeDay.y}
                          r="4.5"
                          fill="#FFFFFF"
                          stroke="#1A1C19"
                          strokeWidth="2.5"
                        />
                      </svg>
                    </div>
                  </div>

                  <div className="grid grid-cols-[40px_1fr] gap-2 mt-1">
                    <span />
                    <div className="grid grid-cols-7 text-center">
                      {currentChart.days.map((pt, idx) => {
                        const isSelected = idx === selectedDayIdx;
                        return (
                          <button
                            key={pt.day}
                            type="button"
                            onClick={() => setSelectedDayIdx(idx)}
                            className={`text-[12px] py-1 transition-colors cursor-pointer ${
                              isSelected
                                ? 'text-[#1A1C19] font-semibold'
                                : 'text-[#73796F] font-medium hover:text-[#1A1C19]'
                            }`}
                          >
                            {pt.day}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>

                <div className="pt-3 border-t border-[#C2C8BD]/45 flex flex-col gap-2">
                  <div className="flex items-center justify-between">
                    <h4 className="text-[12px] font-medium text-[#424840]">Your Portfolio</h4>
                    <button
                      type="button"
                      onClick={onLoginClick}
                      className="text-[12px] font-medium text-[#42643F] hover:underline cursor-pointer"
                    >
                      Open Dashboard →
                    </button>
                  </div>

                  <div className="flex flex-col gap-1.5">
                    {stocks.slice(0, 2).map((row) => {
                      const isUp = row.change >= 0;
                      const dashFilled = Math.max(12, Math.min(48, Math.round((row.allocation / 50) * 44)));
                      return (
                        <div key={row.symbol} className="flex items-center justify-between gap-4 py-1">
                          <div className="flex items-center gap-3">
                            <span
                              style={{ backgroundColor: row.badgeColor }}
                              className="inline-flex items-center justify-center w-8 h-8 rounded-[8px] text-white text-[11px] font-aurelia-mono font-semibold shrink-0"
                            >
                              {row.symbol.slice(0, 3)}
                            </span>
                            <div className="flex items-baseline gap-2">
                              <span className="text-[14px] font-semibold text-[#1A1C19]">{row.symbol}</span>
                              <span className="text-[13px] text-[#424840] hidden sm:inline">{row.name}</span>
                            </div>
                          </div>

                          <div className="flex items-center gap-3 tabular-nums font-aurelia-mono">
                            <span className="text-[14px] font-semibold text-[#1A1C19]">
                              ₹{row.price.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                            </span>
                            <span
                              className={`text-[12px] font-medium ${
                                isUp ? 'text-[#117A37]' : 'text-[#C81E1E]'
                              }`}
                            >
                              {isUp ? `+${row.change.toFixed(2)}%` : `${row.change.toFixed(2)}%`}
                            </span>
                            <svg className="w-5 h-5 shrink-0" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                              <circle cx="12" cy="12" r="9" stroke="#E2E3DD" strokeWidth="2" />
                              <circle
                                cx="12"
                                cy="12"
                                r="9"
                                stroke={row.ringColor}
                                strokeWidth="2.2"
                                strokeDasharray={`${dashFilled} 58`}
                                strokeLinecap="round"
                                transform="rotate(-90 12 12)"
                              />
                            </svg>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </article>
            </div>
          </div>
        </section>

        {/* 4. Live NSE Equities Explorer */}
        <section id="markets" className="max-w-6xl w-full mx-auto px-4 sm:px-6 py-12 sm:py-16">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-5 mb-8">
            <div>
              <h2 className="font-aurelia-display text-[28px] sm:text-[36px] leading-[1.18] tracking-[-0.8px] font-semibold text-[#1A1C19]">
                Indian markets at your fingertips
              </h2>
              <p className="text-[14px] text-[#424840] mt-1.5 max-w-xl">
                Search leading NSE stocks or open any company to view charts and practice trades.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
              <div className="relative min-w-[240px]">
                <div className="flex items-center gap-2 bg-[#FAFAF4] border border-[#C2C8BD] focus-within:border-[#42643F] focus-within:bg-white rounded-full px-4 py-2 transition-colors">
                  <Search className="w-4 h-4 text-[#73796F] shrink-0" />
                  <input
                    type="text"
                    value={searchTerm}
                    onFocus={() => setSearchFocused(true)}
                    onBlur={() => setTimeout(() => setSearchFocused(false), 180)}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    placeholder="Search RELIANCE, TCS, INFY..."
                    className="w-full bg-transparent text-[13px] text-[#1A1C19] placeholder:text-[#73796F] focus:outline-none"
                  />
                </div>

                {searchFocused && (
                  <div className="absolute left-0 right-0 mt-1.5 bg-white border border-[#C2C8BD]/70 rounded-[16px] shadow-xl overflow-hidden z-40">
                    {searchMatches.length > 0 ? (
                      searchMatches.map((item) => (
                        <button
                          key={item.symbol}
                          type="button"
                          onClick={onLoginClick}
                          className="w-full px-4 py-2.5 flex items-center justify-between hover:bg-[#F4F4EE] transition-colors text-left cursor-pointer"
                        >
                          <div>
                            <div className="text-[13px] font-semibold text-[#1A1C19]">{item.symbol}</div>
                            <div className="text-[11px] text-[#424840]">{item.name}</div>
                          </div>
                          <div className="text-right font-aurelia-mono">
                            <div className="text-[12px] font-semibold text-[#1A1C19]">
                              ₹{item.price.toLocaleString('en-IN')}
                            </div>
                            <div
                              className={`text-[11px] ${
                                item.change >= 0 ? 'text-[#117A37]' : 'text-[#C81E1E]'
                              }`}
                            >
                              {item.change >= 0 ? '+' : ''}
                              {item.change}%
                            </div>
                          </div>
                        </button>
                      ))
                    ) : (
                      <div className="px-4 py-3 text-[12px] text-[#424840]">
                        Sign in to browse all NSE stocks.
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="inline-flex items-center bg-[#F4F4EE] border border-[#C2C8BD]/60 p-1 rounded-full gap-1">
                {[
                  { id: 'all', label: 'All' },
                  { id: 'gainers', label: 'Gainers' },
                  { id: 'losers', label: 'Losers' },
                ].map((pill) => (
                  <button
                    key={pill.id}
                    type="button"
                    onClick={() => setMarketFilter(pill.id as 'all' | 'gainers' | 'losers')}
                    className={`px-3.5 py-1.5 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                      marketFilter === pill.id
                        ? 'bg-white text-[#1A1C19] shadow-xs'
                        : 'text-[#424840] hover:text-[#1A1C19]'
                    }`}
                  >
                    {pill.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {filteredStocks.map((stock) => {
              const isUp = stock.change >= 0;
              return (
                <button
                  key={stock.symbol}
                  type="button"
                  onClick={onLoginClick}
                  className="bg-white hover:border-[#42643F] border border-[#C2C8BD]/65 rounded-[20px] p-4 text-left transition-all shadow-2xs hover:shadow-md flex flex-col justify-between gap-3 cursor-pointer"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <span
                        style={{ backgroundColor: stock.badgeColor }}
                        className="inline-flex items-center justify-center w-8 h-8 rounded-[8px] text-white text-[10px] font-aurelia-mono font-semibold shrink-0"
                      >
                        {stock.symbol.slice(0, 3)}
                      </span>
                      <div>
                        <div className="text-[14px] font-semibold text-[#1A1C19]">{stock.symbol}</div>
                        <div className="text-[11px] text-[#424840] truncate max-w-[125px]">{stock.name}</div>
                      </div>
                    </div>
                    <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-[#F4F4EE] text-[#424840]">
                      {stock.sector}
                    </span>
                  </div>

                  <div className="flex items-end justify-between gap-2 pt-1">
                    <div className="tabular-nums font-aurelia-mono">
                      <div className="text-[15px] font-semibold text-[#1A1C19]">
                        ₹{stock.price.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </div>
                      <div
                        className={`text-[12px] font-medium inline-flex items-center gap-0.5 ${
                          isUp ? 'text-[#117A37]' : 'text-[#C81E1E]'
                        }`}
                      >
                        {isUp ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                        {isUp ? `+${stock.change.toFixed(2)}%` : `${stock.change.toFixed(2)}%`}
                      </div>
                    </div>

                    <svg viewBox="0 0 88 28" className="w-20 h-7 overflow-visible">
                      <path
                        d={stock.path}
                        fill="none"
                        stroke={isUp ? '#117A37' : '#C81E1E'}
                        strokeWidth="2.2"
                        strokeLinecap="round"
                      />
                    </svg>
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* 5. Wealth & SIP Planner */}
        <section id="calculator" className="bg-[#FAFAF4] border-y border-[#C2C8BD]/45 py-16">
          <div className="max-w-5xl w-full mx-auto px-4 sm:px-6">
            <div className="text-center max-w-xl mx-auto mb-10">
              <h2 className="font-aurelia-display text-[28px] sm:text-[34px] font-semibold text-[#1A1C19] tracking-[-0.6px]">
                See how steady investing adds up
              </h2>
              <p className="text-[14px] text-[#424840] mt-1.5">
                Adjust monthly investing, return rate, and years to estimate long-term growth.
              </p>
            </div>

            <div className="bg-white border border-[#C2C8BD]/65 rounded-[24px] p-6 sm:p-9 shadow-sm grid grid-cols-1 md:grid-cols-12 gap-8 items-center">
              <div className="md:col-span-7 space-y-6">
                <div>
                  <div className="flex justify-between text-[14px] font-medium mb-2">
                    <span className="text-[#1A1C19]">Monthly Investment</span>
                    <span className="font-aurelia-mono text-[#42643F] bg-[#D4E4CE]/65 px-2.5 py-0.5 rounded-[6px] font-semibold">
                      ₹{monthlySip.toLocaleString('en-IN')}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={1000}
                    max={100000}
                    step={1000}
                    value={monthlySip}
                    onChange={(e) => setMonthlySip(Number(e.target.value))}
                    className="w-full accent-[#42643F] cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-[14px] font-medium mb-2">
                    <span className="text-[#1A1C19]">Expected Return (p.a.)</span>
                    <span className="font-aurelia-mono text-[#42643F] bg-[#D4E4CE]/65 px-2.5 py-0.5 rounded-[6px] font-semibold">
                      {expectedReturn}%
                    </span>
                  </div>
                  <input
                    type="range"
                    min={4}
                    max={30}
                    step={0.5}
                    value={expectedReturn}
                    onChange={(e) => setExpectedReturn(Number(e.target.value))}
                    className="w-full accent-[#42643F] cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-[14px] font-medium mb-2">
                    <span className="text-[#1A1C19]">Time Period</span>
                    <span className="font-aurelia-mono text-[#42643F] bg-[#D4E4CE]/65 px-2.5 py-0.5 rounded-[6px] font-semibold">
                      {years} {years === 1 ? 'Yr' : 'Yrs'}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={1}
                    max={25}
                    step={1}
                    value={years}
                    onChange={(e) => setYears(Number(e.target.value))}
                    className="w-full accent-[#42643F] cursor-pointer"
                  />
                </div>
              </div>

              <div className="md:col-span-5 bg-[#FAFAF4] border border-[#E2E3DD] rounded-[20px] p-6 space-y-4">
                <div className="space-y-2.5 text-[14px]">
                  <div className="flex justify-between">
                    <span className="text-[#424840]">Invested</span>
                    <span className="font-aurelia-mono font-semibold text-[#1A1C19]">
                      ₹{sipProjection.invested.toLocaleString('en-IN')}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#424840]">Est. returns</span>
                    <span className="font-aurelia-mono font-semibold text-[#117A37]">
                      +₹{sipProjection.returns.toLocaleString('en-IN')}
                    </span>
                  </div>
                  <div className="pt-3 border-t border-[#E2E3DD] flex justify-between items-baseline">
                    <span className="font-medium text-[#1A1C19]">Total value</span>
                    <span className="text-[20px] font-semibold font-aurelia-mono text-[#1A1C19]">
                      ₹{sipProjection.total.toLocaleString('en-IN')}
                    </span>
                  </div>
                </div>

                <div>
                  <div className="h-2.5 w-full bg-[#E2E3DD] rounded-full overflow-hidden flex">
                    <div
                      style={{ width: `${100 - sipProjection.returnsPct}%` }}
                      className="bg-[#73796F] transition-all duration-300"
                    />
                    <div
                      style={{ width: `${sipProjection.returnsPct}%` }}
                      className="bg-[#42643F] transition-all duration-300"
                    />
                  </div>
                  <div className="flex justify-between text-[11px] text-[#424840] mt-1.5">
                    <span>Invested ({100 - sipProjection.returnsPct}%)</span>
                    <span className="text-[#42643F] font-semibold">Returns ({sipProjection.returnsPct}%)</span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={onRegisterClick}
                  className="w-full py-2.5 rounded-full bg-[#42643F] hover:bg-[#355233] text-white text-[13px] font-medium transition-colors cursor-pointer"
                >
                  Start Practicing Free
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* 6. Concise FAQ */}
        <section className="max-w-3xl w-full mx-auto px-4 sm:px-6 py-16">
          <h2 className="font-aurelia-display text-[28px] font-semibold text-center text-[#1A1C19] mb-8">
            Common questions
          </h2>
          <div className="space-y-3">
            {FAQ_ITEMS.map((item, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div
                  key={item.q}
                  className="bg-white border border-[#C2C8BD]/60 rounded-[16px] overflow-hidden shadow-2xs"
                >
                  <button
                    type="button"
                    onClick={() => setOpenFaq(isOpen ? null : idx)}
                    className="w-full px-5 py-4 text-left flex items-center justify-between gap-4 cursor-pointer hover:bg-[#FAFAF4] transition-colors"
                  >
                    <span className="text-[14px] font-semibold text-[#1A1C19]">{item.q}</span>
                    <ChevronDown
                      className={`w-4 h-4 text-[#73796F] shrink-0 transition-transform duration-200 ${
                        isOpen ? 'rotate-180 text-[#42643F]' : ''
                      }`}
                    />
                  </button>
                  {isOpen && (
                    <div className="px-5 pb-4 text-[14px] text-[#424840] leading-relaxed border-t border-[#E2E3DD] pt-3">
                      {item.a}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </main>

      {/* 7. Minimal Charcoal Footer */}
      <footer className="bg-[#1A1C19] text-[#C2C8BD]">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12 grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-8 border-b border-[#424840]/50">
          <div className="space-y-3">
            <div className="flex items-center gap-2.5">
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-[#42643F] text-white">
                <svg className="w-4 h-4 fill-current" viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 2L14.8 9.2L22 12L14.8 14.8L12 22L9.2 14.8L2 12L9.2 9.2L12 2Z" />
                </svg>
              </span>
              <span className="font-aurelia-display text-[16px] font-semibold text-white">Avarice</span>
            </div>
            <p className="text-[12px] text-[#8C9388] leading-relaxed">
              Live NSE market tracking, custom stock baskets, and risk-free portfolio practice.
            </p>
          </div>

          <div className="space-y-2.5 text-[12px]">
            <div className="font-semibold text-white uppercase tracking-wider text-[11px]">Explore</div>
            <button type="button" onClick={() => scrollTo('markets')} className="block text-[#8C9388] hover:text-white cursor-pointer">
              NSE Bluechips
            </button>
            <button type="button" onClick={onLoginClick} className="block text-[#8C9388] hover:text-white cursor-pointer">
              Stock Baskets
            </button>
            <button type="button" onClick={onLoginClick} className="block text-[#8C9388] hover:text-white cursor-pointer">
              Order History
            </button>
          </div>

          <div className="space-y-2.5 text-[12px]">
            <div className="font-semibold text-white uppercase tracking-wider text-[11px]">Tools</div>
            <button type="button" onClick={() => scrollTo('calculator')} className="block text-[#8C9388] hover:text-white cursor-pointer">
              SIP Planner
            </button>
            <button type="button" onClick={() => scrollTo('showcase')} className="block text-[#8C9388] hover:text-white cursor-pointer">
              Portfolio Chart
            </button>
            <button type="button" onClick={onLoginClick} className="block text-[#8C9388] hover:text-white cursor-pointer">
              Rebalancer
            </button>
          </div>

          <div className="space-y-3 text-[12px]">
            <div className="font-semibold text-white uppercase tracking-wider text-[11px]">Get Started</div>
            <p className="text-[#8C9388]">
              Open your account with ₹1,00,000 in virtual capital.
            </p>
            <button
              type="button"
              onClick={onRegisterClick}
              className="px-4 py-2 rounded-full bg-[#42643F] hover:bg-[#5A7D56] text-white font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer"
            >
              <UserPlus className="w-3.5 h-3.5" />
              <span>Create Free Account</span>
            </button>
          </div>
        </div>

        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-center justify-between gap-3 text-[11px] text-[#8C9388]">
          <span>Simulated market practice and portfolio research. Not financial advice.</span>
          <span>© {new Date().getFullYear()} Avarice. All rights reserved.</span>
        </div>
      </footer>
    </div>
  );
};
