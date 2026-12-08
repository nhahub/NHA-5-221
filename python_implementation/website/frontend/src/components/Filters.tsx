interface FiltersProps {
  years: readonly number[];
  states: readonly string[];
  year: number | undefined;
  state: string | undefined;
  onYearChange: (year: number | undefined) => void;
  onStateChange: (state: string | undefined) => void;
}

export function Filters({ years, states, year, state, onYearChange, onStateChange }: FiltersProps) {
  const hasFilters = year !== undefined || state !== undefined;
  return (
    <div className="filters" role="group" aria-label="Dashboard filters">
      <label className="field">
        <span>Year</span>
        <select className="select-tiny" value={year ?? ""} onChange={(event) => onYearChange(event.target.value === "" ? undefined : Number(event.target.value))}>
          <option value="">All years</option>
          {years.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>State</span>
        <select className="select-tiny" value={state ?? ""} onChange={(event) => onStateChange(event.target.value === "" ? undefined : event.target.value)}>
          <option value="">All states</option>
          {states.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        className="button button-tiny button-raised"
        disabled={!hasFilters}
        onClick={() => {
          onYearChange(undefined);
          onStateChange(undefined);
        }}
      >
        Reset filters
      </button>
    </div>
  );
}
