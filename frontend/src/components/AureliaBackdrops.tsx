import React from 'react';

/**
 * Misty sky & organic mossy-ridge botanical atmosphere for the Hero section,
 * inspired by the Aurelia reference backdrop with smooth white top fade.
 */
export const MistyBotanicalBackdrop: React.FC = () => (
  <div className="absolute inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
    <svg
      viewBox="0 0 1440 820"
      preserveAspectRatio="xMidYMax slice"
      className="w-full h-full object-cover object-bottom"
    >
      <defs>
        <linearGradient id="aureliaMistySky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="38%" stopColor="#F5F7F4" />
          <stop offset="68%" stopColor="#DCE4E8" />
          <stop offset="100%" stopColor="#C4D1C7" />
        </linearGradient>

        <radialGradient id="mistGlowCenter" cx="50%" cy="62%" r="55%">
          <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.92" />
          <stop offset="55%" stopColor="#E6ECEF" stopOpacity="0.45" />
          <stop offset="100%" stopColor="#C8D4CC" stopOpacity="0" />
        </radialGradient>

        <linearGradient id="distantSageHill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#9FB39E" stopOpacity="0.42" />
          <stop offset="100%" stopColor="#6D846D" stopOpacity="0.65" />
        </linearGradient>

        <linearGradient id="foregroundMossBranch" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#4F6D4B" stopOpacity="0.78" />
          <stop offset="55%" stopColor="#3B5538" stopOpacity="0.88" />
          <stop offset="100%" stopColor="#263925" stopOpacity="0.95" />
        </linearGradient>

        <filter id="softMistBlur" x="-10%" y="-10%" width="120%" height="120%">
          <feGaussianBlur stdDeviation="16" />
        </filter>
      </defs>

      {/* Base misty sky */}
      <rect width="1440" height="820" fill="url(#aureliaMistySky)" />

      {/* Distant misty hills */}
      <path
        d="M0,590 Q240,515 510,565 T1030,545 T1440,575 L1440,820 L0,820 Z"
        fill="url(#distantSageHill)"
      />
      <path
        d="M0,655 Q360,590 740,645 T1440,615 L1440,820 L0,820 Z"
        fill="#7E967C"
        fillOpacity="0.38"
      />

      {/* Left organic mossy canopy & delicate branch silhouettes */}
      <g opacity="0.85">
        <path
          d="M-40,785 C80,730 190,695 340,680 C445,670 520,692 615,725 L-40,820 Z"
          fill="url(#foregroundMossBranch)"
        />
        {/* Sweeping mossy bough curving inward from lower-left */}
        <path
          d="M-20,640 C130,615 245,645 360,690 C285,678 195,672 95,695 L-20,715 Z"
          fill="#42643F"
          fillOpacity="0.72"
        />
        <ellipse cx="145" cy="655" rx="95" ry="26" fill="#5A7D56" fillOpacity="0.45" />
        <ellipse cx="265" cy="688" rx="75" ry="22" fill="#42643F" fillOpacity="0.4" />
        <ellipse cx="75" cy="705" rx="115" ry="30" fill="#2F462D" fillOpacity="0.52" />
      </g>

      {/* Right organic misty pine & moss ridge */}
      <g opacity="0.82">
        <path
          d="M840,735 C975,685 1125,655 1295,670 C1360,676 1410,692 1465,710 L1465,820 L760,820 Z"
          fill="url(#foregroundMossBranch)"
        />
        <ellipse cx="1160" cy="680" rx="110" ry="28" fill="#5A7D56" fillOpacity="0.42" />
        <ellipse cx="1320" cy="702" rx="125" ry="32" fill="#3B5538" fillOpacity="0.55" />
      </g>

      {/* Soft mist bands drifting over lower horizon */}
      <ellipse cx="720" cy="610" rx="680" ry="120" fill="url(#mistGlowCenter)" filter="url(#softMistBlur)" />
      <ellipse cx="420" cy="705" rx="340" ry="52" fill="#FFFFFF" fillOpacity="0.45" filter="url(#softMistBlur)" />
      <ellipse cx="1080" cy="720" rx="360" ry="55" fill="#EEF3EE" fillOpacity="0.5" filter="url(#softMistBlur)" />
    </svg>

    {/* Exact Aurelia top white fade scrim */}
    <div className="absolute inset-0 bg-gradient-to-b from-white via-white/80 to-transparent" />
  </div>
);

/**
 * Sunlit mountain cliff & misty valley backdrop for the Showcase section,
 * providing deep natural contrast under white editorial headline copy.
 */
export const AlpineValleyBackdrop: React.FC = () => (
  <div className="absolute inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
    <svg
      viewBox="0 0 1200 620"
      preserveAspectRatio="xMidYMid slice"
      className="w-full h-full object-cover"
    >
      <defs>
        <linearGradient id="alpineSky" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#6E8B8D" />
          <stop offset="45%" stopColor="#4A6B60" />
          <stop offset="100%" stopColor="#263B32" />
        </linearGradient>

        <radialGradient id="alpineSun" cx="76%" cy="22%" r="42%">
          <stop offset="0%" stopColor="#FFF7DE" stopOpacity="0.85" />
          <stop offset="35%" stopColor="#DCE8D4" stopOpacity="0.4" />
          <stop offset="100%" stopColor="#4A6B60" stopOpacity="0" />
        </radialGradient>

        <linearGradient id="ridgeFar" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#5D7B69" />
          <stop offset="100%" stopColor="#2C4238" />
        </linearGradient>

        <linearGradient id="ridgeMid" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3B5747" />
          <stop offset="100%" stopColor="#1B2A22" />
        </linearGradient>

        <linearGradient id="cliffForeground" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#2A332D" />
          <stop offset="50%" stopColor="#1A221D" />
          <stop offset="100%" stopColor="#0E1310" />
        </linearGradient>

        <linearGradient id="waterfallRibbon" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#EBF4F0" stopOpacity="0.88" />
          <stop offset="100%" stopColor="#B8D4CA" stopOpacity="0.12" />
        </linearGradient>
      </defs>

      <rect width="1200" height="620" fill="url(#alpineSky)" />
      <rect width="1200" height="620" fill="url(#alpineSun)" />

      {/* Distant sunlit granite peaks */}
      <path
        d="M0,310 L145,215 L295,275 L465,165 L655,260 L860,130 L1045,220 L1200,145 L1200,620 L0,620 Z"
        fill="url(#ridgeFar)"
      />

      {/* Mid-ground sunlit valley cliff & subtle valley waterfall */}
      <path
        d="M0,375 L220,285 L430,360 L690,235 L920,310 L1200,220 L1200,620 L0,620 Z"
        fill="url(#ridgeMid)"
      />
      <path d="M842,265 C848,325 836,385 852,460 L838,465 C824,388 834,328 828,268 Z" fill="url(#waterfallRibbon)" />

      {/* Valley sunlit sage mist */}
      <ellipse cx="640" cy="360" rx="460" ry="75" fill="#DCE8D5" fillOpacity="0.16" />

      {/* Foreground granite ridge on bottom-left */}
      <path
        d="M0,335 L165,375 L350,455 L560,555 L740,620 L0,620 Z"
        fill="url(#cliffForeground)"
      />

      {/* Subtle alpine pine silhouettes */}
      <g fill="#111914" opacity="0.82">
        <polygon points="105,365 117,325 129,365" />
        <polygon points="128,372 138,338 148,372" />
        <polygon points="318,452 330,415 342,452" />
        <polygon points="995,295 1006,262 1017,295" />
      </g>
    </svg>

    {/* Bottom-left scrim matching Aurelia's contrast overlay */}
    <div className="absolute inset-0 bg-gradient-to-tr from-black/85 via-black/40 to-transparent" />
  </div>
);
