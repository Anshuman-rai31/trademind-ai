import { Routes, Route, NavLink } from "react-router-dom";
import { motion } from "framer-motion";
import Landing from "./pages/Landing";
import Dashboard from "./pages/Dashboard";
import Backtest from "./pages/Backtest";

function Nav() {
  return (
    <nav className="fixed top-0 left-0 right-0 z-50 border-b border-ink-700/50 bg-ink-950/80 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3">
        <NavLink to="/" className="font-mono text-sm tracking-widest text-bone">
          TRADEMIND
        </NavLink>
        <div className="flex items-center gap-6">
          <NavLink
            to="/dashboard"
            className={({ isActive }) =>
              `text-sm transition-colors ${isActive ? "text-gold" : "text-bone-dim hover:text-bone"}`
            }
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/backtest"
            className={({ isActive }) =>
              `text-sm transition-colors ${isActive ? "text-gold" : "text-bone-dim hover:text-bone"}`
            }
          >
            Backtest
          </NavLink>
          <span className="rounded-full border border-ink-600 px-2 py-0.5 font-mono text-eyebrow text-bone-faint">
            SIMULATED
          </span>
        </div>
      </div>
    </nav>
  );
}

export default function App() {
  return (
    <div className="min-h-screen bg-ink-950">
      <Nav />
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/backtest" element={<Backtest />} />
      </Routes>
    </div>
  );
}
