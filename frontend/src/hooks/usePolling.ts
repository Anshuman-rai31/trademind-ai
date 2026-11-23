/**
 * Polling hook — re-runs a fetcher at a fixed interval.
 * Stops when `active` is false or on unmount.
 */

import { useEffect, useRef, useState } from "react";

export function usePolling<T>(
  fetcher: () => Promise<T>,
  intervalMs: number,
  active: boolean
): { data: T | null; loading: boolean } {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const cancelledRef = useRef(false);

  useEffect(() => {
    cancelledRef.current = false;
    if (!active) return;

    const poll = async () => {
      if (cancelledRef.current) return;
      setLoading(true);
      try {
        const result = await fetcher();
        if (!cancelledRef.current) setData(result);
      } catch {
        // Silent — keep last good data
      } finally {
        if (!cancelledRef.current) setLoading(false);
      }
    };

    poll();
    timerRef.current = setInterval(poll, intervalMs);

    return () => {
      cancelledRef.current = true;
      if (timerRef.current) clearInterval(timerRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, intervalMs]);

  return { data, loading };
}
