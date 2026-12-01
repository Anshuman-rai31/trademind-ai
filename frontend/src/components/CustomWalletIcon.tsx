import React from 'react';

interface CustomWalletIconProps {
  className?: string;
  size?: number;
}

export const CustomWalletIcon: React.FC<CustomWalletIconProps> = ({ className = '', size = 42 }) => {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 drop-shadow-md select-none transition-transform hover:scale-105 ${className}`}
    >
      <defs>
        {/* Outer Squircle Mint-Teal Gradient from Dribbble shot */}
        <radialGradient id="dribbbleSquircle" cx="50%" cy="30%" r="70%">
          <stop offset="0%" stopColor="#A3EFE3" />
          <stop offset="60%" stopColor="#72D0C1" />
          <stop offset="100%" stopColor="#4AA89B" />
        </radialGradient>

        {/* Card Dark Teal Gradient */}
        <linearGradient id="cardBodyTeal" x1="20" y1="25" x2="100" y2="95" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#1E3C45" />
          <stop offset="100%" stopColor="#10252C" />
        </linearGradient>

        {/* Outer subtle shadow */}
        <filter id="iconShadow" x="-15%" y="-15%" width="130%" height="130%">
          <feDropShadow dx="0" dy="4" stdDeviation="5" floodColor="#082229" floodOpacity="0.3" />
        </filter>
      </defs>

      {/* Outer Squircle Container with Soft Aqua/Mint Glow */}
      <rect
        x="6"
        y="6"
        width="108"
        height="108"
        rx="36"
        fill="url(#dribbbleSquircle)"
        stroke="#C8F8F0"
        strokeWidth="1.5"
      />

      {/* Top Gloss Curve Reflection */}
      <path
        d="M16 38 C28 20 54 12 84 14 C62 20 40 28 22 46 Z"
        fill="#FFFFFF"
        fillOpacity="0.35"
      />

      {/* Dark Teal Inner Wallet Card */}
      <rect
        x="21"
        y="25"
        width="78"
        height="70"
        rx="22"
        fill="url(#cardBodyTeal)"
      />

      {/* White Wave Division 1: Left to Top */}
      <path
        d="M21 42 H50 C60 42 63 32 66 25"
        stroke="#FFFFFF"
        strokeWidth="5.5"
        strokeLinecap="round"
      />

      {/* White Wave Division 2: Bottom to Right */}
      <path
        d="M66 95 C69 88 72 78 82 78 H99"
        stroke="#FFFFFF"
        strokeWidth="5.5"
        strokeLinecap="round"
      />

      {/* Bottom-Left Circle (Clasp/Coin) */}
      <circle cx="38" cy="74" r="6.5" fill="#FFFFFF" />
    </svg>
  );
};
