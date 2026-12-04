import { STATUS_COLOR, STATUS_ORDER, statusLabel } from "@/components/shared/status";
import type { MachineStatus } from "@/types/api";

/** Segmented bar of machine status counts, with labelled legend (identity is never colour-only). */
export function StatusBar({ counts }: { counts: Partial<Record<MachineStatus, number>> }) {
  const total = STATUS_ORDER.reduce((s, k) => s + (counts[k] ?? 0), 0);
  if (!total) return <p className="text-sm text-muted">No machines.</p>;
  return (
    <div>
      <div className="flex h-3 w-full gap-0.5 overflow-hidden rounded" role="img" aria-label={STATUS_ORDER.map((s) => `${statusLabel(s)}: ${counts[s] ?? 0}`).join(", ")}>
        {STATUS_ORDER.filter((s) => counts[s]).map((s) => (
          <div key={s} style={{ width: `${((counts[s] ?? 0) / total) * 100}%`, background: STATUS_COLOR[s] }} />
        ))}
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-3">
        {STATUS_ORDER.map((s) => (
          <div key={s} className="flex items-center justify-between rounded-md border border-border px-3 py-2">
            <dt className="flex items-center gap-2 text-xs text-ink-2">
              <span aria-hidden className="size-2 rounded-sm" style={{ background: STATUS_COLOR[s] }} />
              {statusLabel(s)}
            </dt>
            <dd className="tabular text-sm font-semibold text-ink">{counts[s] ?? 0}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
