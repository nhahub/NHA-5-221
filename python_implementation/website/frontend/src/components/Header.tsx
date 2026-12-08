import { Icon } from "./Icons";

interface HeaderProps {
  currentLabel: string;
  onOpenCommand: () => void;
}

export function Header({ currentLabel, onOpenCommand }: HeaderProps) {
  return (
    <header className="topbar">
      <div className="topbar-left">
        <a className="logo" href="#dashboard" aria-label="Back to dashboard">
          <span className="logo-mark" aria-hidden="true">
            US
          </span>
        </a>
        <ol className="breadcrumb" aria-label="Breadcrumb">
          <li className="crumb">
            <span className="crumb-separator" aria-hidden="true">
              /
            </span>
            <a href="#dashboard">Accidents Intelligence</a>
            <span className="badge">2016–2023</span>
          </li>
          <li className="crumb">
            <span className="crumb-separator" aria-hidden="true">
              /
            </span>
            <span aria-current="page">{currentLabel}</span>
          </li>
        </ol>
        <a className="button button-tiny button-primary button-pill topbar-action" href="#predict">
          <span>Predict severity</span>
        </a>
      </div>
      <div className="topbar-right">
        <button type="button" className="search-pill" onClick={onOpenCommand} aria-haspopup="dialog">
          <span className="search-pill-label">
            <Icon name="search" size={14} />
            <span>Search…</span>
          </span>
          <kbd>Ctrl K</kbd>
        </button>
        <a className="icon-pill" href="#assistant" aria-label="AI assistant" title="AI assistant">
          <Icon name="sparkles" size={14} />
        </a>
      </div>
    </header>
  );
}
