"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { Building2, Menu, X } from "lucide-react";
import { useState } from "react";

import { DateRangeFilter } from "@/components/layout/date-range-filter";
import { NotificationCenter } from "@/components/layout/notification-center";
import { Logo, SidebarNav } from "@/components/layout/sidebar";
import { UserMenu } from "@/components/layout/user-menu";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/input";
import { useFilters } from "@/lib/filters";

export function FacilitySelector() {
  const { context } = useFilters();
  const facility = context?.facilities[0];
  return (
    <div className="flex min-w-0 items-center gap-2">
      <Building2 className="size-4 shrink-0 text-muted" aria-hidden />
      <label htmlFor="facility" className="sr-only">Facility</label>
      <Select id="facility" className="hidden h-8 w-auto max-w-[15rem] truncate sm:block border-transparent bg-transparent pl-1 text-[13px] font-medium hover:bg-subtle" value={facility?.id ?? ""} onChange={() => undefined}>
        {context?.facilities.map((f) => (
          <option key={f.id} value={f.id}>{context.organization?.name} · {f.name}</option>
        ))}
      </Select>
      {context?.organization?.is_demo && (
        <Badge tone="warn" title="All operational data in this environment is synthetic">DEMO<span className="hidden sm:inline">&nbsp;DATA</span></Badge>
      )}
    </div>
  );
}

export function LineFilter() {
  const { context, lineId, setLine } = useFilters();
  return (
    <>
      <label htmlFor="line-filter" className="sr-only">Production line</label>
      <Select id="line-filter" className="h-8 w-auto text-[13px]" value={lineId ?? ""} onChange={(e) => setLine(e.target.value ? Number(e.target.value) : null)}>
        <option value="">All lines</option>
        {context?.lines.map((l) => (
          <option key={l.id} value={l.id}>{l.name.split(" — ")[0]}</option>
        ))}
      </Select>
    </>
  );
}

export function Topbar({ showFilters }: { showFilters: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-border bg-surface/95 px-3 backdrop-blur sm:px-5">
      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Trigger asChild>
          <button className="rounded-md p-2 text-ink-2 hover:bg-subtle lg:hidden" aria-label="Open navigation">
            <Menu className="size-5" />
          </button>
        </Dialog.Trigger>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-ink/30 lg:hidden" />
          <Dialog.Content className="fixed inset-y-0 left-0 z-50 flex w-72 flex-col bg-surface shadow-[var(--shadow-pop)] lg:hidden">
            <div className="flex h-14 items-center justify-between border-b border-border px-5">
              <Dialog.Title asChild><div><Logo /></div></Dialog.Title>
              <Dialog.Close className="rounded p-1 text-muted hover:bg-subtle" aria-label="Close navigation"><X className="size-4" /></Dialog.Close>
            </div>
            <SidebarNav onNavigate={() => setOpen(false)} />
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <FacilitySelector />
      <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
        {showFilters && (
          <>
            <div className="hidden md:block"><LineFilter /></div>
            <DateRangeFilter />
          </>
        )}
        <NotificationCenter />
        <UserMenu />
      </div>
    </header>
  );
}
