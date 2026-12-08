import { useEffect, useState } from "react";
import { toMessage } from "../lib/errors";

export interface AsyncState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
}

export function useAsync<T>(loader: () => Promise<T>, dependencies: readonly unknown[]): AsyncState<T> {
  const [state, setState] = useState<AsyncState<T>>({ data: null, error: null, loading: true });

  useEffect(() => {
    let cancelled = false;
    setState((previous) => ({ data: previous.data, error: null, loading: true }));
    loader().then(
      (data) => {
        if (!cancelled) {
          setState({ data, error: null, loading: false });
        }
      },
      (error: unknown) => {
        if (!cancelled) {
          setState({ data: null, error: toMessage(error), loading: false });
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, dependencies);

  return state;
}
