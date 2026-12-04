import { Suspense, type ReactNode } from "react";

import { AppShell } from "@/components/layout/app-shell";

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <Suspense fallback={<div className="flex min-h-screen items-center justify-center text-sm text-muted">Loading ManuSense…</div>}>
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}
