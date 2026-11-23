import { motion } from "framer-motion";

/** Dashboard mockup inside a browser frame. */

export default function BrowserFrame() {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      whileInView={{ opacity: 1 }}
      transition={{ duration: 0.6 }}
      className="overflow-hidden rounded-xl border border-ink-600 bg-ink-900 shadow-2xl shadow-black/50"
    >
      {/* Browser chrome */}
      <div className="flex items-center gap-2 border-b border-ink-600 bg-ink-800 px-4 py-3">
        <div className="h-3 w-3 rounded-full bg-loss/60" />
        <div className="h-3 w-3 rounded-full bg-gold/40" />
        <div className="h-3 w-3 rounded-full bg-gain/40" />
        <div className="ml-4 flex-1">
          <div className="h-6 rounded-md bg-ink-700 px-3 py-1 font-mono text-xs text-bone-faint">
            trademind.local/dashboard
          </div>
        </div>
      </div>
      {/* Mock dashboard content */}
      <div className="grid grid-cols-12 gap-3 p-4">
        {/* Equity chart */}
        <div className="col-span-8 panel p-4">
          <div className="mb-3 h-3 w-24 skeleton-bar rounded" />
          <div className="flex h-32 items-end gap-1">
            {Array.from({ length: 40 }, (_, i) => (
              <div
                key={i}
                className="flex-1 rounded-t bg-ink-500"
                style={{ height: `${20 + Math.sin(i * 0.5) * 20 + i * 1.5}%` }}
              />
            ))}
          </div>
        </div>
        {/* Stat tiles */}
        <div className="col-span-4 space-y-2">
          {["Sharpe 1.42", "Sortino 1.78", "Max DD 9.2%", "Win Rate 56%"].map((s, i) => (
            <div key={i} className="panel p-3">
              <div className="mb-1 h-2 w-16 skeleton-bar rounded" />
              <div className="font-mono text-sm text-bone">{s}</div>
            </div>
          ))}
        </div>
        {/* Regime strip */}
        <div className="col-span-12 panel p-3">
          <div className="mb-2 h-2 w-20 skeleton-bar rounded" />
          <div className="flex gap-1">
            {Array.from({ length: 30 }, (_, i) => (
              <div
                key={i}
                className={`h-6 flex-1 rounded ${
                  i % 3 === 0 ? "bg-gold/30" : i % 3 === 1 ? "bg-gain/20" : "bg-loss/20"
                }`}
              />
            ))}
          </div>
        </div>
      </div>
    </motion.div>
  );
}
