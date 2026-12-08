import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { filterCommands } from "../lib/commands";
import { Icon } from "./Icons";

interface CommandMenuProps {
  open: boolean;
  onClose: () => void;
}

export function CommandMenu({ open, onClose }: CommandMenuProps) {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      window.setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [open]);

  if (!open) {
    return null;
  }

  const matches = filterCommands(query);

  const goTo = (id: string) => {
    window.location.hash = id;
    onClose();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      onClose();
    }
  };

  return (
    <div className="overlay" onMouseDown={onClose} onKeyDown={handleKeyDown} role="presentation">
      <div
        className="command"
        role="dialog"
        aria-modal="true"
        aria-label="Command menu"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="command-input">
          <Icon name="search" size={16} />
          <input
            ref={inputRef}
            value={query}
            placeholder="Search pages…"
            aria-label="Search pages"
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && matches.length > 0) {
                goTo(matches[0].id);
              }
            }}
          />
        </div>
        <ul className="command-list">
          {matches.length === 0 ? <li className="command-empty">No pages match your search.</li> : null}
          {matches.map((command) => (
            <li key={command.id}>
              <a className="command-item" href={`#${command.id}`} onClick={onClose}>
                <Icon name={command.icon} size={16} />
                <span className="command-text">
                  <span>{command.label}</span>
                  <span className="muted">{command.description}</span>
                </span>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
