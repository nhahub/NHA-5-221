import { Icon } from "./Icons";
import { PAGE_COMMANDS } from "../lib/commands";

export function SideRail({ current }: { current: string }) {
  return (
    <nav className="rail" aria-label="Main">
      <ul>
        {PAGE_COMMANDS.map((page) => (
          <li key={page.id}>
            <a
              className="rail-item"
              href={`#${page.id}`}
              title={page.label}
              aria-label={page.label}
              aria-current={page.id === current ? "page" : undefined}
              data-active={page.id === current ? "true" : undefined}
            >
              <Icon name={page.icon} />
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
