/** Error state with Retry button. */

import { motion } from "framer-motion";

export function ErrorState({
  message = "Failed to load",
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="flex flex-col items-center justify-center gap-3 p-8 text-center"
    >
      <span className="text-sm text-loss">{message}</span>
      {onRetry && (
        <button onClick={onRetry} className="pill-btn-ghost text-xs">
          Retry
        </button>
      )}
    </motion.div>
  );
}
