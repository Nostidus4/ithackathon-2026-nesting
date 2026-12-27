import type { ReactNode } from "react";
import clsx from "clsx";

/** The statement of a working screen: one big figure and a few supporting numbers on the dark panel, the marker drawing right under it at full width. */
export function Hero({
  label,
  figure,
  stats,
  aside,
  children,
  className,
  testid,
}: {
  label: ReactNode;
  figure: ReactNode;
  stats?: { label: string; value: ReactNode }[];
  aside?: ReactNode;
  children?: ReactNode;
  className?: string;
  testid?: string;
}) {
  return (
    <section className={clsx("hero", className)} data-testid={testid}>
      <div className="hero-top">
        <div className="hero-main">
          <span className="hero-label">{label}</span>
          <strong className="hero-fig" data-vt-eff>
            {figure}
          </strong>
        </div>
        {stats && (
          <dl className="hero-stats">
            {stats.map((s) => (
              <div key={s.label}>
                <dt>{s.label}</dt>
                <dd>{s.value}</dd>
              </div>
            ))}
          </dl>
        )}
        {aside && <div className="hero-aside">{aside}</div>}
      </div>
      {children && <div className="hero-body">{children}</div>}
    </section>
  );
}
