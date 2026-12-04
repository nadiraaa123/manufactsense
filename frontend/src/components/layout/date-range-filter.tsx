"use client";

import * as Popover from "@radix-ui/react-popover";
import { CalendarDays, ChevronDown } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { fmtDate } from "@/lib/format";
import { addDays, useFilters } from "@/lib/filters";

const PRESETS = [
  { days: 7, label: "Last 7 days" },
  { days: 30, label: "Last 30 days" },
  { days: 90, label: "Last 90 days" },
];

export function DateRangeFilter() {
  const { start, end, setRange, context } = useFilters();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState({ start, end });
  const min = context?.data_range.start ?? undefined;
  const max = context?.data_range.end ?? undefined;
  const invalid = !draft.start || !draft.end || draft.start > draft.end;

  return (
    <Popover.Root open={open} onOpenChange={(o) => { setOpen(o); if (o) setDraft({ start, end }); }}>
      <Popover.Trigger asChild>
        <Button size="sm" aria-label="Date range">
          <CalendarDays className="text-muted" />
          <span className="tabular hidden sm:inline">{start ? `${fmtDate(start, { month: "short", day: "numeric" })} – ${fmtDate(end)}` : "Select dates"}</span>
          <ChevronDown className="text-muted" />
        </Button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content align="end" sideOffset={6} className="z-50 w-72 rounded-lg border border-border bg-surface p-4 shadow-[var(--shadow-pop)]">
          <p className="mb-2 text-xs font-medium text-muted">Relative to the latest data ({fmtDate(max)})</p>
          <div className="mb-4 grid grid-cols-2 gap-1.5">
            {PRESETS.map((p) => (
              <Button key={p.days} size="sm" variant="ghost" className="justify-start border border-border"
                onClick={() => { if (max) { setRange(addDays(max, -(p.days - 1)), max); setOpen(false); } }}>
                {p.label}
              </Button>
            ))}
            <Button size="sm" variant="ghost" className="justify-start border border-border"
              onClick={() => { if (min && max) { setRange(min, max); setOpen(false); } }}>
              Full dataset
            </Button>
          </div>
          <form
            onSubmit={(e) => { e.preventDefault(); if (!invalid) { setRange(draft.start, draft.end); setOpen(false); } }}
            className="space-y-3 border-t border-border pt-3"
          >
            <div className="grid grid-cols-2 gap-2">
              <div>
                <Label htmlFor="range-start">From</Label>
                <Input id="range-start" type="date" min={min} max={max} value={draft.start} onChange={(e) => setDraft((d) => ({ ...d, start: e.target.value }))} className="px-2 text-xs" />
              </div>
              <div>
                <Label htmlFor="range-end">To</Label>
                <Input id="range-end" type="date" min={min} max={max} value={draft.end} onChange={(e) => setDraft((d) => ({ ...d, end: e.target.value }))} className="px-2 text-xs" />
              </div>
            </div>
            {draft.start > draft.end && <p className="text-xs text-crit">Start date must be before end date.</p>}
            <Button type="submit" variant="primary" size="sm" className="w-full" disabled={invalid}>Apply range</Button>
          </form>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
