import React from 'react';

/**
 * Crisp isometric financial cityscape illustration inspired by Groww's hero artwork.
 * Uses pure vector paths on transparent background to blend seamlessly onto #FFFFFF.
 */
export const GrowwCityscapeIllustration: React.FC = () => {
  return (
    <div className="w-full max-w-[1220px] mx-auto select-none pointer-events-none">
      <svg
        viewBox="0 0 1200 470"
        className="w-full h-auto block"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-label="Isometric financial market cityscape illustration"
      >
        <defs>
          <linearGradient id="orbGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#536DFE" />
            <stop offset="52%" stopColor="#3B82F6" />
            <stop offset="53%" stopColor="#6EE7B7" />
            <stop offset="100%" stopColor="#00B386" />
          </linearGradient>
          <linearGradient id="mintRoof" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#7DE2C6" />
            <stop offset="100%" stopColor="#46C2A0" />
          </linearGradient>
          <linearGradient id="towerMint" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#7AE2C5" />
            <stop offset="50%" stopColor="#B8EFE0" />
            <stop offset="100%" stopColor="#F1F5F9" />
          </linearGradient>
        </defs>

        {/* Ground Isometric Roads & Campus Paths */}
        <g stroke="#94A3B8" strokeWidth="1.2">
          {/* Outer Elevated Highway / Viaduct */}
          <path
            d="M40 275 L270 155 Q310 135 350 155 L580 275 L960 75 L1035 112 L620 330 L320 175 L80 300 Z"
            fill="#EEF3F8"
          />
          <path
            d="M40 275 L270 155 Q310 135 350 155 L580 275 L960 75"
            stroke="#475569"
            strokeWidth="1.4"
            fill="none"
          />

          {/* Main Lower Boulevard & Plaza */}
          <path
            d="M120 465 L490 272 L670 365 L520 465 Z"
            fill="#F1F5F9"
            stroke="#64748B"
          />
          {/* Right Roundabout Loop */}
          <path
            d="M610 465 C600 360 700 280 860 280 C980 280 1070 335 1130 400 L1130 465 Z"
            fill="#F1F5F9"
            stroke="#64748B"
          />
          <ellipse cx="835" cy="390" rx="135" ry="68" fill="#FFFFFF" stroke="#64748B" />
        </g>

        {/* Green Park Strips */}
        <g>
          {/* Bottom Left Linear Park */}
          <path
            d="M70 405 L290 465 L220 465 L55 420 Z"
            fill="#A7F3D0"
            stroke="#334155"
            strokeWidth="1.3"
          />
          {/* Right Garden Island */}
          <path
            d="M840 318 L935 268 L1020 312 L925 362 Z"
            fill="#F8FAFC"
            stroke="#334155"
            strokeWidth="1.3"
          />
          <path
            d="M858 318 L935 278 L1002 312 L925 352 Z"
            fill="#86EFAC"
            fillOpacity="0.65"
            stroke="#00B386"
            strokeWidth="1.2"
          />
        </g>

        {/* Far-Left Market Open 9:15 Clock Tower */}
        <g transform="translate(8, 190)">
          <polygon points="10,45 55,22 85,37 40,60" fill="#E2E8F0" stroke="#334155" strokeWidth="1.4" />
          <polygon points="10,45 40,60 40,210 10,195" fill="#CBD5E1" stroke="#334155" strokeWidth="1.4" />
          <polygon points="40,60 85,37 85,187 40,210" fill="#F8FAFC" stroke="#334155" strokeWidth="1.4" />
          {/* Clock Dial */}
          <ellipse cx="62" cy="88" rx="14" ry="18" fill="#FFFFFF" stroke="#334155" strokeWidth="1.4" />
          <line x1="62" y1="88" x2="62" y2="77" stroke="#334155" strokeWidth="1.6" strokeLinecap="round" />
          <line x1="62" y1="88" x2="70" y2="91" stroke="#00B386" strokeWidth="1.6" strokeLinecap="round" />
          <text x="48" y="132" fill="#1E293B" fontSize="13" fontWeight="800" fontFamily="monospace">
            9:15
          </text>
          <rect x="47" y="150" width="28" height="4" rx="2" fill="#94A3B8" />
        </g>

        {/* Left Cylindrical Stock Exchange Tower + Dark LED Ticker Wrap */}
        <g transform="translate(120, 42)">
          {/* Lower Base Drum */}
          <path
            d="M35 230 C35 200 185 200 185 230 L185 305 C185 335 35 335 35 305 Z"
            fill="#F8FAFC"
            stroke="#334155"
            strokeWidth="1.5"
          />
          <ellipse cx="110" cy="230" rx="75" ry="30" fill="#E2E8F0" stroke="#334155" strokeWidth="1.5" />

          {/* Curved LED Ticker Screen Wrap */}
          <path
            d="M35 238 C35 268 185 268 185 238 L185 278 C185 308 35 308 35 278 Z"
            fill="#1E293B"
            stroke="#0F172A"
            strokeWidth="1.5"
          />
          {/* LED Ticker Price Bars */}
          <g fontSize="7" fontWeight="700" fontFamily="monospace">
            <text x="46" y="266" fill="#34D399">RELIANCE ▲</text>
            <text x="104" y="274" fill="#34D399">TCS ▲</text>
            <text x="142" y="268" fill="#FB7185">INFY ▼</text>
            <text x="46" y="284" fill="#94A3B8">NIFTY +1.2%</text>
            <text x="115" y="288" fill="#34D399">SBI ▲</text>
          </g>

          {/* Tall Cylinder Shaft */}
          <path
            d="M72 52 C72 34 148 34 148 52 L148 228 C148 244 72 244 72 228 Z"
            fill="url(#towerMint)"
            stroke="#334155"
            strokeWidth="1.5"
          />
          {/* Cylinder Floor Rings */}
          {[85, 118, 152, 185].map((y) => (
            <path
              key={y}
              d={`M72 ${y} C72 ${y + 12} 148 ${y + 12} 148 ${y}`}
              stroke="#64748B"
              strokeWidth="1"
              fill="none"
            />
          ))}
          <ellipse cx="110" cy="52" rx="38" ry="15" fill="#E2E8F0" stroke="#334155" strokeWidth="1.5" />
          {/* Roof Spire */}
          <line x1="110" y1="18" x2="110" y2="48" stroke="#334155" strokeWidth="2" />
          <circle cx="110" cy="16" r="3" fill="#EF4444" />
        </g>

        {/* Center-Left Classical Pillared Exchange Hall with Mint Pitched Roof */}
        <g transform="translate(275, 212)">
          {/* Main Building Left Side */}
          <polygon points="15,120 130,62 130,145 15,202" fill="#8CE2CA" stroke="#334155" strokeWidth="1.5" />
          {/* Arched Windows on Left Wall */}
          {[32, 54, 76, 98].map((x, idx) => (
            <rect
              key={x}
              x={x}
              y={135 - idx * 11}
              width="10"
              height="18"
              rx="5"
              fill="#D1FAE5"
              stroke="#334155"
              strokeWidth="1"
            />
          ))}

          {/* Long Side Wing */}
          <polygon points="130,62 325,160 325,212 130,115" fill="#F8FAFC" stroke="#334155" strokeWidth="1.5" />
          {/* Wing Roof */}
          <polygon points="118,52 175,24 355,114 298,142" fill="#E2E8F0" stroke="#334155" strokeWidth="1.5" />

          {/* Front Classical Portico */}
          <polygon points="120,130 220,80 310,126 210,176" fill="#F8FAFC" stroke="#334155" strokeWidth="1.5" />
          {/* Classical Steps */}
          <polygon points="210,176 310,126 322,132 222,182" fill="#E2E8F0" stroke="#334155" strokeWidth="1.2" />
          <polygon points="222,182 322,132 332,138 232,188" fill="#CBD5E1" stroke="#334155" strokeWidth="1.2" />

          {/* Portico Columns */}
          {[140, 158, 176, 194, 212].map((cx, i) => (
            <rect
              key={cx}
              x={cx + i * 2}
              y={128 - i * 8}
              width="5"
              height="36"
              fill="#FFFFFF"
              stroke="#334155"
              strokeWidth="1.1"
            />
          ))}

          {/* Mint Tiled Gable Roof */}
          <polygon points="95,95 182,12 292,66 205,148" fill="url(#mintRoof)" stroke="#334155" strokeWidth="1.5" />
          {/* Roof Pediment Triangle */}
          <polygon points="205,148 255,90 302,114" fill="#FFFFFF" stroke="#334155" strokeWidth="1.5" />
          <circle cx="254" cy="113" r="10" fill="#E2E8F0" stroke="#334155" strokeWidth="1.2" />
        </g>

        {/* Center-Right Split Circular AI Research Campus */}
        <g transform="translate(650, 96)">
          {/* Shadow Base */}
          <ellipse cx="145" cy="145" rx="115" ry="58" fill="#E2E8F0" stroke="#334155" strokeWidth="1.4" />
          {/* Back Curved Wing */}
          <path
            d="M40 92 C40 42 230 35 242 88 L242 136 C215 160 80 160 40 130 Z"
            fill="#F8FAFC"
            stroke="#334155"
            strokeWidth="1.5"
          />
          <path
            d="M40 92 C40 42 230 35 242 88 C210 112 75 112 40 92 Z"
            fill="#9BE8D2"
            stroke="#334155"
            strokeWidth="1.5"
          />
          {/* Solar Panels on Roof */}
          <polygon points="105,62 155,48 182,62 132,76" fill="#CBD5E1" stroke="#334155" strokeWidth="1.1" />
          <line x1="130" y1="55" x2="156" y2="69" stroke="#475569" strokeWidth="1" />

          {/* Front Left Quadrant */}
          <path
            d="M52 125 L142 112 L142 175 L52 165 Z"
            fill="#7BE2C5"
            stroke="#334155"
            strokeWidth="1.5"
          />
          {/* Front Right Quadrant */}
          <path
            d="M158 112 L244 128 L244 176 L158 184 Z"
            fill="#60D3B4"
            stroke="#334155"
            strokeWidth="1.5"
          />
          <ellipse cx="148" cy="112" rx="75" ry="30" fill="#F8FAFC" stroke="#334155" strokeWidth="1.5" />
        </g>

        {/* Center Plaza Glowing Groww-Inspired Mint & Blue Orb Pedestal */}
        <g transform="translate(705, 290)">
          <ellipse cx="45" cy="96" rx="44" ry="20" fill="#E2E8F0" stroke="#334155" strokeWidth="1.4" />
          <ellipse cx="45" cy="86" rx="32" ry="14" fill="#0F172A" stroke="#334155" strokeWidth="1.4" />
          <ellipse cx="45" cy="82" rx="24" ry="10" fill="#FFFFFF" stroke="#334155" strokeWidth="1.2" />
          {/* Floating Blue/Mint Orb */}
          <circle cx="45" cy="36" r="24" fill="url(#orbGrad)" stroke="#334155" strokeWidth="1.5" />
          <ellipse cx="45" cy="70" rx="22" ry="7" fill="#00B386" fillOpacity="0.22" />
        </g>

        {/* Right Side Billboard ("EQUITY & AI Sahi Hai") */}
        <g transform="translate(948, 128)">
          <rect x="46" y="72" width="7" height="72" fill="#CBD5E1" stroke="#334155" strokeWidth="1.3" />
          <polygon points="0,30 98,-12 98,54 0,96" fill="#6EE7B7" stroke="#334155" strokeWidth="1.6" />
          <g transform="skewY(-23)">
            <text x="12" y="54" fill="#FFFFFF" fontSize="14" fontWeight="900" fontFamily="sans-serif">
              NSE &amp; AI
            </text>
            <text x="16" y="70" fill="#064E3B" fontSize="11" fontWeight="700" fontStyle="italic">
              Discipline
            </text>
          </g>
        </g>

        {/* Clean Vector Trees & Palms */}
        {[
          { x: 472, y: 120, tall: true },
          { x: 545, y: 155, tall: false },
          { x: 878, y: 105, tall: true },
          { x: 1090, y: 270, tall: true },
          { x: 920, y: 310, tall: false },
          { x: 955, y: 318, tall: false },
          { x: 642, y: 316, tall: false },
          { x: 425, y: 425, tall: false },
        ].map((tree, idx) => (
          <g key={idx} transform={`translate(${tree.x}, ${tree.y})`}>
            <line x1="0" y1="0" x2="0" y2={tree.tall ? 34 : 22} stroke="#334155" strokeWidth="1.6" />
            {tree.tall ? (
              <g stroke="#334155" strokeWidth="1.2" fill="#86EFAC">
                <path d="M0,0 Q-16,-10 -22,6 Q-8,4 0,0 Z" />
                <path d="M0,0 Q16,-10 22,6 Q8,4 0,0 Z" />
                <path d="M0,0 Q-12,-18 0,-22 Q12,-18 0,0 Z" />
              </g>
            ) : (
              <ellipse cx="0" cy="-6" rx="13" ry="18" fill="#86EFAC" stroke="#334155" strokeWidth="1.3" />
            )}
          </g>
        ))}
      </svg>
    </div>
  );
};
