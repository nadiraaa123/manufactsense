import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import Link from "next/link";

import { InfoTip } from "@/components/ui/info-tip";
import { fmtChange, roundTo } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Comparison } from "@/types/api";

interface KpiCardProps {
  label: string;
  value: string;
  comparison?: Comparison;
  /** Whether an increase is good (true), bad (false) or neutral (null). */
  higherIsBetter?: boolean | null;
  info: string;
  sub?: string;
  href?: string;
  /** For ratio metrics show change in percentage points rather than relative %. */
  pointChange?: boolean;
}

export function KpiCard({ label, value, comparison, higherIsBetter = true, info, sub, href, pointChange }: KpiCardProps) {
  let delta: string | null = null;
  let direction: "up" | "down" | "flat" = "flat";
  if (comparison && comparison.current != null && comparison.previous != null) {
    const diff = comparison.current - comparison.previous;
    direction = Math.abs(diff) < 1e-9 ? "flat" : diff > 0 ? "up" : "down";
    delta = pointChange ? `${diff > 0 ? "+" : ""}${roundTo(diff * 100, 1).toFixed(1)} pts` : fmtChange(comparison.change);
  }
  const good = higherIsBetter == null || direction === "flat" ? null : (direction === "up") === higherIsBetter;
  const Icon = direction === "up" ? ArrowUpRight : direction === "down" ? ArrowDownRight : Minus;
  const body = (
    <div className={cn("h-full rounded-lg border border-border bg-surface px-4 py-3.5 shadow-[var(--shadow-card)]", href && "transition-colors hover:border-border-strong")}>
      <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
        {label}
        <InfoTip text={info} label={`About ${label}`} />
      </div>
      <div className="tabular mt-1.5 text-2xl font-semibold tracking-tight text-ink">{value}</div>
      <div className="mt-1 flex min-h-4 flex-wrap items-center gap-x-2 text-xs">
        {delta && (
          <span className={cn("tabular inline-flex items-center gap-0.5 font-medium", good == null ? "text-muted" : good ? "text-ok" : "text-crit")}>
            <Icon className="size-3.5" aria-hidden />
            {delta}
            <span className="sr-only">{good == null ? "" : good ? "(improvement)" : "(deterioration)"}</span>
          </span>
        )}
        {delta && <span className="text-faint">vs previous period</span>}
        {sub && <span className="text-muted">{sub}</span>}
      </div>
    </div>
  );
  return href ? (
    <Link href={href} className="block rounded-lg">
      {body}
    </Link>
  ) : (
    body
  );
}
