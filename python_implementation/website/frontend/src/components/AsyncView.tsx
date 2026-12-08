import type { ReactNode } from "react";
import type { AsyncState } from "../hooks/useAsync";

interface AsyncViewProps<T> {
  state: AsyncState<T>;
  isEmpty?: (data: T) => boolean;
  children: (data: T) => ReactNode;
}

export function AsyncView<T>({ state, isEmpty, children }: AsyncViewProps<T>) {
  if (state.error) {
    return (
      <div className="state state-error" role="alert">
        {state.error}
      </div>
    );
  }
  if (state.data === null) {
    return (
      <div className="state" role="status">
        Loading…
      </div>
    );
  }
  if (isEmpty && isEmpty(state.data)) {
    return <div className="state">No records match the selected filters.</div>;
  }
  return <div className={state.loading ? "async-content is-refreshing" : "async-content"}>{children(state.data)}</div>;
}
