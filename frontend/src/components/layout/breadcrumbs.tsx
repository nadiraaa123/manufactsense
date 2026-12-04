"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { LABELS } from "@/components/layout/nav";
import { useFilterQuery, useFilters } from "@/lib/filters";

export function Breadcrumbs() {
  const pathname = usePathname();
  const query = useFilterQuery();
  const { context } = useFilters();
  const parts = pathname.split("/").filter(Boolean);
  const crumbs = parts.map((p, i) => {
    const href = "/" + parts.slice(0, i + 1).join("/");
    let label = LABELS[p] ?? p;
    if (parts[i - 1] === "machines") {
      const m = context?.machines.find((x) => String(x.id) === p);
      label = m ? `${m.code} ${m.name}` : `Machine ${p}`;
    }
    return { href, label };
  });
  return (
    <nav aria-label="Breadcrumb" className="mb-3">
      <ol className="flex flex-wrap items-center gap-1 text-xs text-muted">
        <li><Link href={`/dashboard${query}`} className="hover:text-ink">ManuSense</Link></li>
        {crumbs.map((c, i) => (
          <li key={c.href} className="flex items-center gap-1">
            <ChevronRight className="size-3 text-faint" aria-hidden />
            {i === crumbs.length - 1 ? (
              <span aria-current="page" className="text-ink-2">{c.label}</span>
            ) : (
              <Link href={`${c.href}${query}`} className="hover:text-ink">{c.label}</Link>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}
