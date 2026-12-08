import type { ReactNode } from "react";

interface CardProps {
  title: string;
  subtitle?: string;
  value?: string;
  variant?: "stat" | "panel";
  children: ReactNode;
}

export function Card({ title, subtitle, value, variant = "panel", children }: CardProps) {
  return (
    <section className={`card card-${variant}`}>
      <header className="card-header">
        <div className="card-heading">
          <h2>{title}</h2>
          {value ? <span className="card-value">{value}</span> : null}
        </div>
        {subtitle ? <span className="heading-meta">{subtitle}</span> : null}
      </header>
      <div className="card-body">{children}</div>
    </section>
  );
}
