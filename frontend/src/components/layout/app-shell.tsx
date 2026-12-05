"use client";

import { usePathname, useRouter } from "next/navigation";
import { use, useEffect, type ReactNode } from "react";
import { browser } from "react-dom";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { ErrorState, PageSkeleton } from "@/components/shared/states";
import { AssistantProvider } from "@/features/assistant/assistant-context";
import { AssistantLauncher } from "@/features/assistant/assistant-launcher";
import { useAuth } from "@/lib/auth";
import { FilterProvider, useFilters } from "@/lib/filters";

const NO_FILTER_ROUTES = ["/assistant", "/data", "/settings"];

function ShellBody({ children }: { children: ReactNode }) {
  const { ready, contextError, reloadContext } = useFilters();
  const pathname = usePathname();
  const showFilters = !NO_FILTER_ROUTES.some((r) => pathname.startsWith(r));
  return (
    <div className="min-h-screen">
      <Sidebar />
      <div className="lg:pl-60">
        <Topbar showFilters={showFilters} />
        <main id="main" className="mx-auto w-full max-w-[1440px] px-3 pt-5 pb-24 sm:px-6 sm:pt-6">
          <Breadcrumbs />
          {contextError ? <ErrorState message={contextError} onRetry={reloadContext} /> : ready ? children : <PageSkeleton />}
        </main>
      </div>
      <AssistantLauncher />
    </div>
  );
}

/** Authenticated application shell. Renders only in the browser (token lives in localStorage). */
export function AppShell({ children }: { children: ReactNode }) {
  use(browser("The session token is stored in localStorage."));
  const { status } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (status === "anonymous") router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [status, router, pathname]);

  if (status !== "authenticated") {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-muted" aria-busy="true">
        {status === "loading" ? "Loading your workspace…" : "Redirecting to sign in…"}
      </div>
    );
  }
  return (
    <FilterProvider>
      <AssistantProvider>
        <ShellBody>{children}</ShellBody>
      </AssistantProvider>
    </FilterProvider>
  );
}
