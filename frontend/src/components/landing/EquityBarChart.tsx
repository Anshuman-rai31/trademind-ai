import { motion } from "framer-motion";

/** Ascending bar chart (equity curve) with a gold final bar. */

export default function EquityBarChart() {
  const bars = Array.from({ length: 30 }, (_, i) => {
    const height = 20 + Math.pow(i / 30, 1.5) * 180 + Math.sin(i * 0.7) * 8;
    return { i, height: Math.max(10, height) };
  });

  return (
    <div className="flex h-64 items-end justify-center gap-1">
      {bars.map((bar) => (
        <motion.div
          key={bar.i}
          className={`w-3 rounded-t ${bar.i === bars.length - 1 ? "bg-gold" : "bg-ink-500"}`}
          initial={{ height: 0, opacity: 0 }}
          whileInView={{ height: bar.height, opacity: 1 }}
          transition={{ delay: bar.i * 0.02, duration: 0.4, ease: "easeOut" }}
          style={{ height: bar.height }}
        />
      ))}
    </div>
  );
}
