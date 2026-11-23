/**
 * Generic data-fetching hook with loading/error/refetch states.
 * Used by every panel so they all share consistent UX.
 */

import { useCallback, useEffect, useState } from "react";

type Status = "loading" | "success" | "error";

export function useApiData<T>(
  fetcher: () => Promise<T>,
  deps: unknown[] = []
): {
  data: T | null;
  status: Status;
  error: string | null;
  refetch: () => void;
} {
  const [data, setData] = useState<T | null>(null);
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  const refetch = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    let cancelled = false;
    setStatus("loading");
    fetcher()
      .then((result) => {
        if (!cancelled) {
          setData(result);
          setStatus("success");
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setStatus("error");
          setError(err instanceof Error ? err.message : "Unknown error");
        }
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  return { data, status, error, refetch };
}
