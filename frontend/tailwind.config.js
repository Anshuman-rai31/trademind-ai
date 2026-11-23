/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#0A0A0A",
          900: "#111111",
          800: "#1A1A1A",
          700: "#222222",
          600: "#2A2A2A",
          500: "#333333",
        },
        bone: {
          DEFAULT: "#EDEAE2",
          dim: "#9A968E",
          faint: "#5A5854",
        },
        gold: {
          DEFAULT: "#D9B45A",
          dim: "#A8893E",
          glow: "rgba(217, 180, 90, 0.15)",
        },
        gain: "#6B9E6B",
        loss: "#B06B6B",
      },
      fontFamily: {
        sans: ['"Inter"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', '"SF Mono"', "monospace"],
      },
      fontSize: {
        "eyebrow": ["0.6875rem", { letterSpacing: "0.15em" }],
      },
    },
  },
  plugins: [],
};
