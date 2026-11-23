/** Accessible toggle switch. */

import { motion } from "framer-motion";

export function Toggle({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label?: string;
  disabled?: boolean;
}) {
  return (
    <button
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-6 w-11 items-center rounded-full border transition-colors duration-200 ${
        checked ? "border-gold/50 bg-gold/20" : "border-ink-500 bg-ink-700"
      } ${disabled ? "opacity-50" : "cursor-pointer"}`}
    >
      <motion.span
        layout
        transition={{ type: "spring", stiffness: 500, damping: 30 }}
        className={`inline-block h-4 w-4 rounded-full ${
          checked ? "bg-gold" : "bg-bone-faint"
        } ${checked ? "ml-auto mr-1" : "ml-1"}`}
      />
    </button>
  );
}
