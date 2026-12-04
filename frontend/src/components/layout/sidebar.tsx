"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { NAV } from "@/components/layout/nav";
import { useFilterQuery } from "@/lib/filters";
import { cn } from "@/lib/utils";

export function Logo() {
  return (
    <div className="flex items-center gap-2">
      <svg viewBox="0 0 24 24" className="size-6" aria-hidden>
        <rect width="24" height="24" rx="5" fill="var(--color-ink)" />
        <path d="M6 16.5V8l6 5 6-5v8.5" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="text-[15px] font-semibold tracking-tight text-ink">ManuSense</span>
    </div>
  );
}

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const query = useFilterQuery();
  return (
    <nav aria-label="Main" className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
      {NAV.map((section) => (
        <div key={section.section}>
          <p className="px-2 pb-1.5 text-[10.5px] font-semibold tracking-[0.08em] text-faint uppercase">{section.section}</p>
          <ul className="space-y-0.5">
            {section.items.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              const keepFilters = !["/assistant", "/data", "/settings"].includes(item.href);
              return (
                <li key={item.href}>
                  <Link
                    href={`${item.href}${keepFilters ? query : ""}`}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex items-center gap-2.5 rounded-md px-2 py-1.5 text-[13px] font-medium transition-colors",
                      active ? "bg-accent-soft text-accent" : "text-ink-2 hover:bg-subtle hover:text-ink",
                    )}
                  >
                    <item.icon className="size-4 shrink-0" aria-hidden />
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col border-r border-border bg-surface lg:flex">
      <div className="flex h-14 items-center border-b border-border px-5">
        <Logo />
      </div>
      <SidebarNav />
      <div className="border-t border-border px-5 py-3 text-[11px] leading-relaxed text-faint">
        Demo environment · synthetic operations data · no live machine connectivity
      </div>
    </aside>
  );
}
