"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";

import { useApi } from "@/hooks/use-api";
import type { Context } from "@/types/api";

/** Global analytical filters (date range + production line), persisted in the URL so views are shareable. */
export interface Filters {
  start: string;
  end: string;
  lineId: number | null;
}

interface FilterState extends Filters {
  context: Context | undefined;
  contextError: string | null;
  ready: boolean;
  setRange: (start: string, end: string) => void;
  setLine: (lineId: number | null) => void;
  /** Query params for API calls. */
  params: Record<string, string | number>;
  reloadContext: () => void;
}

const FilterContext = createContext<FilterState | null>(null);

export function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function FilterProvider({ children }: { children: ReactNode }) {
  const search = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const ctx = useApi<Context>("/meta/context");
  const dataEnd = ctx.data?.data_range.end ?? null;
  const dataStart = ctx.data?.data_range.start ?? null;

  const end = search.get("end") ?? dataEnd ?? "";
  const start = search.get("start") ?? (dataEnd ? addDays(dataEnd, -29) : "");
  const clampedStart = dataStart && start && start < dataStart && !search.get("start") ? dataStart : start;
  const lineParam = search.get("line");
  const lineId = lineParam ? Number(lineParam) : null;

  const update = useCallback(
    (patch: Record<string, string | null>) => {
      const next = new URLSearchParams(search.toString());
      Object.entries(patch).forEach(([k, v]) => (v == null || v === "" ? next.delete(k) : next.set(k, v)));
      router.replace(`${pathname}?${next.toString()}`, { scroll: false });
    },
    [search, router, pathname],
  );

  const setRange = useCallback((s: string, e: string) => update({ start: s, end: e }), [update]);
  const setLine = useCallback((id: number | null) => update({ line: id == null ? null : String(id) }), [update]);

  const value = useMemo<FilterState>(() => {
    const params: Record<string, string | number> = {};
    if (clampedStart) params.start = clampedStart;
    if (end) params.end = end;
    if (lineId) params.line_id = lineId;
    return {
      start: clampedStart, end, lineId, context: ctx.data, contextError: ctx.error, ready: !!ctx.data,
      setRange, setLine, params, reloadContext: ctx.reload,
    };
  }, [clampedStart, end, lineId, ctx.data, ctx.error, ctx.reload, setRange, setLine]);

  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>;
}

export function useFilters(): FilterState {
  const ctx = useContext(FilterContext);
  if (!ctx) throw new Error("useFilters must be used inside <FilterProvider>");
  return ctx;
}

/** Carry the current global filters to another page (drill-down links). */
export function useFilterQuery(): string {
  const search = useSearchParams();
  const keep = new URLSearchParams();
  ["start", "end", "line"].forEach((k) => {
    const v = search.get(k);
    if (v) keep.set(k, v);
  });
  const q = keep.toString();
  return q ? `?${q}` : "";
}
