import { useRef } from "react";
import { motion, useScroll, useTransform } from "framer-motion";
import Helix from "../components/landing/Helix";
import EquityBarChart from "../components/landing/EquityBarChart";
import BrowserFrame from "../components/landing/BrowserFrame";

export default function Landing() {
  const containerRef = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start start", "end end"],
  });

  // Section 1: Hero — "RL" lines collapse into a bar
  const heroOpacity = useTransform(scrollYProgress, [0, 0.08, 0.12], [1, 1, 0]);
  const heroScale = useTransform(scrollYProgress, [0, 0.12], [1, 0.5]);
  const heroY = useTransform(scrollYProgress, [0, 0.12], [0, -100]);

  // Section 2: Helix — bar morphs into 3D helix
  const helixOpacity = useTransform(scrollYProgress, [0.08, 0.15, 0.4, 0.45], [0, 1, 1, 0]);
  const helixScale = useTransform(scrollYProgress, [0.08, 0.15], [0.3, 1]);

  // Section 3: Equity chart — helix flattens into bars
  const chartOpacity = useTransform(scrollYProgress, [0.35, 0.42, 0.6, 0.65], [0, 1, 1, 0]);

  // Section 4: Browser frame — dashboard mockup scales up
  const frameOpacity = useTransform(scrollYProgress, [0.55, 0.62, 1], [0, 1, 1]);
  const frameScale = useTransform(scrollYProgress, [0.55, 0.75], [0.85, 1]);
  const frameY = useTransform(scrollYProgress, [0.55, 0.75], [80, 0]);

  return (
    <div ref={containerRef} className="relative" style={{ height: "400vh" }}>
      {/* ── Section 1: Hero ── */}
      <section className="sticky top-0 flex h-screen items-center justify-center overflow-hidden">
        <motion.div style={{ opacity: heroOpacity, scale: heroScale, y: heroY }} className="text-center">
          <motion.h1
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.8 }}
            className="text-5xl font-light tracking-tight text-bone sm:text-7xl"
          >
            An AI agent that
            <br />
            <span className="text-gold">learns to trade.</span>
          </motion.h1>
          {/* RL built from tiny horizontal lines */}
          <motion.div
            className="mx-auto mt-12 flex justify-center"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.3, duration: 0.6 }}
          >
            <RLGlyphLines />
          </motion.div>
          <p className="eyebrow mt-8">Scroll to explore</p>
        </motion.div>
      </section>

      {/* ── Section 2: Helix ── */}
      <section className="sticky top-0 flex h-screen items-center justify-center overflow-hidden">
        <motion.div style={{ opacity: helixOpacity, scale: helixScale }} className="w-full">
          <Helix />
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-end pb-24">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5 }}
              className="space-y-2 text-center"
            >
              <p className="eyebrow text-gold">Regime-aware</p>
              <p className="eyebrow">Risk-adjusted reward</p>
              <p className="eyebrow">Adapts in real time</p>
            </motion.div>
          </div>
        </motion.div>
      </section>

      {/* ── Section 3: Equity chart ── */}
      <section className="sticky top-0 flex h-screen items-center justify-center overflow-hidden">
        <motion.div style={{ opacity: chartOpacity }} className="w-full max-w-4xl px-6">
          <EquityBarChart />
          <div className="mt-8 text-center">
            <h2 className="text-3xl font-light text-bone">
              Built for backtests, not <span className="text-bone-faint line-through">backtest fantasies.</span>
            </h2>
            <p className="mt-3 text-sm text-bone-dim">
              Friction-aware. Slippage and fees included. Out-of-sample only.
            </p>
          </div>
        </motion.div>
      </section>

      {/* ── Section 4: Browser frame ── */}
      <section className="sticky top-0 flex h-screen items-center justify-center overflow-hidden">
        <motion.div style={{ opacity: frameOpacity, scale: frameScale, y: frameY }} className="w-full max-w-5xl px-6">
          <h2 className="mb-6 text-center text-3xl font-light text-bone">
            Everything you need. <span className="text-gold">One platform.</span>
          </h2>
          <BrowserFrame />
        </motion.div>
      </section>
    </div>
  );
}

/** "RL" built from thousands of tiny horizontal glyph lines. */
function RLGlyphLines() {
  const lines = Array.from({ length: 60 });
  return (
    <div className="relative h-32 w-48">
      {lines.map((_, i) => (
        <motion.div
          key={i}
          className="absolute h-px bg-bone/30"
          style={{
            top: `${(i / 60) * 100}%`,
            left: `${10 + (i % 3) * 5}%`,
            width: `${30 + (i % 7) * 8}%`,
          }}
          initial={{ opacity: 0, scaleX: 0 }}
          animate={{ opacity: 0.6, scaleX: 1 }}
          transition={{ delay: i * 0.01, duration: 0.4 }}
        />
      ))}
      {/* RL letters overlay */}
      <span className="absolute inset-0 flex items-center justify-center font-mono text-6xl font-bold text-bone/90">
        RL
      </span>
    </div>
  );
}
