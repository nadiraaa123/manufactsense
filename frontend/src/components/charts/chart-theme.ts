/** Chart palette: validated reference categorical order (blue, orange, aqua) — fixed per entity, never cycled. */
export const SERIES = ["var(--color-series-1)", "var(--color-series-2)", "var(--color-series-3)"] as const;
export const NEUTRAL = "var(--color-series-neutral)";

/** Production lines keep a stable colour everywhere (LA blue, LB orange, LC aqua). */
export function lineColor(code: string): string {
  const idx = { LA: 0, LB: 1, LC: 2 }[code];
  return idx == null ? NEUTRAL : SERIES[idx];
}

export const AXIS = { stroke: "var(--color-border-strong)", tickLine: false, axisLine: false, tick: { fontSize: 11 } } as const;
