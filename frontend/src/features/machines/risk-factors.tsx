import { fmtNum } from "@/lib/format";
import type { Factor } from "@/types/api";

/** Occlusion-based contributions: how much each measured value moves the risk score versus a typical value. */
export function RiskFactors({ factors }: { factors: Factor[] }) {
  const max = Math.max(0.01, ...factors.map((f) => Math.abs(f.impact)));
  return (
    <ul className="space-y-2.5">
      {factors.map((f) => (
        <li key={f.feature}>
          <div className="flex items-baseline justify-between gap-2 text-xs">
            <span className="text-ink-2">{f.label}</span>
            <span className="tabular text-muted">
              <span className="font-medium text-ink">{fmtNum(f.value, f.unit === "rpm" || f.unit === "min" ? 0 : 1)} {f.unit}</span> · typical {fmtNum(f.typical_value, f.unit === "rpm" || f.unit === "min" ? 0 : 1)}
            </span>
          </div>
          <div className="mt-1 flex items-center gap-2">
            <div className="h-1.5 flex-1 rounded-sm bg-subtle">
              <div className="h-1.5 rounded-sm" style={{ width: `${(Math.abs(f.impact) / max) * 100}%`, background: f.impact > 0 ? "var(--color-crit)" : "var(--color-ok)" }} />
            </div>
            <span className={`tabular w-14 text-right text-[11px] font-medium ${f.impact > 0 ? "text-crit" : "text-ok"}`}>
              {f.impact > 0 ? "+" : ""}{(f.impact * 100).toFixed(1)} pts
            </span>
          </div>
        </li>
      ))}
    </ul>
  );
}
