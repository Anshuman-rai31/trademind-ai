import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { apiFetch } from '../api/client';

export interface StockPredictionData {
  symbol: string;
  short_symbol: string;
  name: string;
  rating: 'Strong Buy' | 'Buy' | 'Hold' | 'Sell' | 'Strong Sell';
  recommendation_mean: number;
  gauge_score: number;
  total_analysts: number;
  target_analysts_count: number;
  source_mode: string;
  breakdown: {
    strong_buy: number;
    buy: number;
    hold: number;
    sell: number;
    strong_sell: number;
  };
  current_price: number | null;
  price_target: {
    mean: number | null;
    high: number | null;
    low: number | null;
    upside_pct: number | null;
  };
  volatility: {
    label: 'Low' | 'Average' | 'High';
    annualized_pct: number;
  };
  industry: {
    sector: string;
    name: string;
    recommendation: string;
  };
  last_updated: string;
}

interface AnalystPredictionCardProps {
  symbol: string;
  compact?: boolean;
}

// Helper for SVG arc paths along semi-circle (180deg -> 0deg, center 120,108, radius 76)
function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = (angleDeg * Math.PI) / 180;
  return {
    x: cx + r * Math.cos(rad),
    y: cy + r * Math.sin(rad),
  };
}

function describeArc(cx: number, cy: number, r: number, startAngle: number, endAngle: number) {
  const start = polarToCartesian(cx, cy, r, startAngle);
  const end = polarToCartesian(cx, cy, r, endAngle);
  return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 0 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
}

const RATING_COLORS: Record<string, string> = {
  'Strong Buy': 'text-emerald-700',
  Buy: 'text-green-600',
  Hold: 'text-lime-600',
  Sell: 'text-rose-600',
  'Strong Sell': 'text-red-700',
};

export const AnalystPredictionCard: React.FC<AnalystPredictionCardProps> = ({
  symbol,
  compact = false,
}) => {
  const [data, setData] = useState<StockPredictionData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    if (!symbol) return;
    let cancelled = false;
    setLoading(true);

    apiFetch(`/api/v1/realtime/prediction/${encodeURIComponent(symbol)}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((payload) => {
        if (!cancelled && payload?.success && payload?.data) {
          setData(payload.data as StockPredictionData);
        }
      })
      .catch(() => {
        // Keep last valid state on transient error
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [symbol]);

  // 5 arc segments spanning -180° (left, Strong Sell) to 0° (right, Strong Buy)
  const segments = [
    { start: -178, end: -146, color: '#B91C1C' }, // Strong Sell
    { start: -142, end: -110, color: '#DC2626' }, // Sell
    { start: -106, end: -74, color: '#84CC16' },  // Hold
    { start: -70, end: -38, color: '#15803D' },   // Buy
    { start: -34, end: -2, color: '#166534' },    // Strong Buy
  ];

  // Needle angle: gauge_score 0 (left) -> -90deg rotation from straight-up, 50 -> 0deg, 100 -> +90deg
  const needleRotation = data ? (data.gauge_score / 100) * 180 - 90 : 0;

  const breakdownRows = data
    ? [
        { label: 'Strong Buy', count: data.breakdown.strong_buy, color: 'bg-emerald-700' },
        { label: 'Buy', count: data.breakdown.buy, color: 'bg-green-600' },
        { label: 'Hold', count: data.breakdown.hold, color: 'bg-lime-500' },
        { label: 'Sell', count: data.breakdown.sell, color: 'bg-rose-500' },
        { label: 'Strong Sell', count: data.breakdown.strong_sell, color: 'bg-red-700' },
      ]
    : [];

  const maxCount = data ? Math.max(1, data.total_analysts) : 1;
  const ratingClass = data ? RATING_COLORS[data.rating] || 'text-emerald-700' : 'text-slate-400';
  const industryRatingClass = data
    ? RATING_COLORS[data.industry.recommendation] || 'text-emerald-700'
    : 'text-slate-600';

  return (
    <div
      className={`bg-white rounded-[26px] border border-[#CBD5E1] shadow-sm flex flex-col justify-between ${
        compact ? 'p-4 sm:p-5' : 'p-5 sm:p-6'
      }`}
    >
      {/* Header */}
      <div className="text-center space-y-1">
        <div className="flex items-center justify-center gap-2">
          <h3 className="text-xs font-extrabold tracking-widest uppercase text-slate-900">
            Analyst &amp; Market Outlook
          </h3>
          {loading && <RefreshCw className="w-3 h-3 animate-spin text-slate-400" />}
        </div>

        <div className={`text-2xl font-extrabold tracking-tight pt-0.5 ${ratingClass}`}>
          {data ? data.rating : 'Analyzing...'}
        </div>

        <p className="text-[11px] text-slate-500 font-medium">
          {data
            ? `Based on ${data.total_analysts} ${
                data.source_mode === 'AI Quantitative Consensus' ? 'model signals' : 'analysts'
              }, ${data.last_updated}`
            : `Evaluating ${symbol.replace('.NS', '')}...`}
        </p>
      </div>

      {/* Semi-Circular Speedometer Gauge */}
      <div className="relative flex flex-col items-center my-2">
        <svg viewBox="0 0 240 132" className="w-full max-w-[260px] overflow-visible">
          {segments.map((seg, i) => (
            <path
              key={i}
              d={describeArc(120, 108, 72, seg.start, seg.end)}
              fill="none"
              stroke={seg.color}
              strokeWidth="4.5"
              strokeLinecap="round"
            />
          ))}

          {/* Labels positioned around the 5 arc segments */}
          <text x="20" y="96" textAnchor="middle" className="fill-slate-600 text-[9px] font-medium">
            Strong
          </text>
          <text x="20" y="107" textAnchor="middle" className="fill-slate-600 text-[9px] font-medium">
            Sell
          </text>

          <text x="58" y="42" textAnchor="middle" className="fill-slate-600 text-[9px] font-medium">
            Sell
          </text>

          <text x="120" y="20" textAnchor="middle" className="fill-slate-600 text-[9px] font-medium">
            Hold
          </text>

          <text x="182" y="42" textAnchor="middle" className="fill-slate-600 text-[9px] font-medium">
            Buy
          </text>

          <text x="220" y="96" textAnchor="middle" className="fill-slate-600 text-[9px] font-medium">
            Strong
          </text>
          <text x="220" y="107" textAnchor="middle" className="fill-slate-600 text-[9px] font-medium">
            Buy
          </text>

          {/* Animated Tapered Grey Needle */}
          <g
            style={{
              transform: `rotate(${needleRotation}deg)`,
              transformOrigin: '120px 108px',
              transition: 'transform 0.7s cubic-bezier(0.22, 1, 0.36, 1)',
            }}
          >
            <polygon points="115.5,108 124.5,108 120.8,44 119.2,44" fill="#94A3B8" />
            <circle cx="120" cy="108" r="5" fill="#94A3B8" />
          </g>
        </svg>
      </div>

      {/* 5-Row Horizontal Distribution Bars */}
      <div className="space-y-2 my-3">
        {breakdownRows.map((row) => {
          const widthPct = data && data.total_analysts > 0 ? Math.round((row.count / maxCount) * 100) : 0;
          return (
            <div key={row.label} className="grid grid-cols-12 items-center gap-2 text-xs">
              <span className="col-span-4 text-slate-700 font-medium truncate">{row.label}</span>
              <div className="col-span-6 h-1.5 bg-slate-200/80 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${row.color}`}
                  style={{ width: `${widthPct}%` }}
                />
              </div>
              <span className="col-span-2 text-right font-mono font-semibold text-slate-800">
                {row.count}
              </span>
            </div>
          );
        })}
      </div>

      {/* Bottom Summary Metrics */}
      <div className="pt-3 mt-1 border-t border-slate-200 space-y-3 text-xs">
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="font-semibold text-slate-800">12 Month Price Target</div>
            <div className="text-[11px] text-slate-500">
              Based on {data?.target_analysts_count ?? '--'} analysts
              {data?.price_target.upside_pct !== null && data?.price_target.upside_pct !== undefined && (
                <span
                  className={`ml-1 font-mono font-bold ${
                    data.price_target.upside_pct >= 0 ? 'text-emerald-600' : 'text-rose-600'
                  }`}
                >
                  ({data.price_target.upside_pct >= 0 ? '+' : ''}
                  {data.price_target.upside_pct}%)
                </span>
              )}
            </div>
          </div>
          <div className="font-mono font-bold text-slate-900 text-right shrink-0">
            {data?.price_target.mean
              ? `INR ${data.price_target.mean.toLocaleString('en-IN', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}`
              : '--'}
          </div>
        </div>

        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="font-semibold text-slate-800">Price Volatility</div>
            <div className="text-[11px] text-slate-500">
              Last updated: {data?.last_updated ?? '--'}
            </div>
          </div>
          <div className="font-bold text-slate-900 text-right shrink-0">
            {data?.volatility.label ?? '--'}
          </div>
        </div>

        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="font-semibold text-slate-800">Industry Recommendation</div>
            <div className="text-[11px] text-slate-500">
              {data?.industry.sector ?? 'Equities'} • {data?.last_updated ?? '--'}
            </div>
          </div>
          <div className={`font-extrabold text-right shrink-0 ${industryRatingClass}`}>
            {data?.industry.recommendation ?? '--'}
          </div>
        </div>
      </div>
    </div>
  );
};
