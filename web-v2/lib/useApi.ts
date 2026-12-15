"use client";
// Minimal data hook: loading / error / data for one async call, re-run when deps change.
import { useEffect, useState } from "react";

export interface Loadable<T> {
  data: T | undefined;
  error: Error | undefined;
  loading: boolean;
}

export function useApi<T>(load: () => Promise<T>, deps: unknown[]): Loadable<T> {
  const [state, setState] = useState<Loadable<T>>({ data: undefined, error: undefined, loading: true });
  useEffect(() => {
    let active = true;
    setState((s) => ({ ...s, loading: true }));
    load()
      .then((data) => active && setState({ data, error: undefined, loading: false }))
      .catch((error: Error) => active && setState({ data: undefined, error, loading: false }));
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return state;
}
