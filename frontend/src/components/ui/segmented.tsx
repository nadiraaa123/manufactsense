"use client";

import { cn } from "@/lib/utils";

interface Option<T extends string> { value: T; label: string }

/** Small segmented control for switching a chart/table dimension. */
export function Segmented<T extends string>({ value, onChange, options, label }: { value: T; onChange: (v: T) => void; options: Option<T>[]; label: string }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex max-w-full overflow-x-auto rounded-md border border-border bg-subtle p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            "shrink-0 rounded px-2.5 py-1 text-xs font-medium whitespace-nowrap text-muted transition-colors",
            value === o.value ? "bg-surface text-ink shadow-[var(--shadow-card)]" : "hover:text-ink",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
