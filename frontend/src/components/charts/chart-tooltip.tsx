"use client";

interface Row { name?: string | number; value?: unknown; color?: string; dataKey?: unknown; payload?: Record<string, unknown> }

export function ChartTooltip({
  active, payload, label, labelFormatter, valueFormatter,
}: {
  active?: boolean;
  payload?: Row[];
  label?: string | number;
  labelFormatter?: (l: string) => string;
  valueFormatter?: (v: number, key: string) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="min-w-40 rounded-md border border-border bg-surface px-3 py-2 text-xs shadow-[var(--shadow-pop)]">
      {label != null && <div className="mb-1.5 font-medium text-ink">{labelFormatter ? labelFormatter(String(label)) : label}</div>}
      <div className="space-y-1">
        {payload.map((p) => (
          <div key={String(p.dataKey ?? p.name)} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-muted">
              <span aria-hidden className="size-2 rounded-sm" style={{ background: p.color }} />
              {p.name}
            </span>
            <span className="tabular font-medium text-ink">
              {typeof p.value === "number" ? (valueFormatter ? valueFormatter(p.value, String(p.dataKey)) : p.value.toLocaleString()) : String(p.value ?? "—")}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
