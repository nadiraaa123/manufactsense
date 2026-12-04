"use client";

import * as Tooltip from "@radix-ui/react-tooltip";
import type { ReactNode } from "react";
import { Toaster } from "sonner";

import { AuthProvider } from "@/lib/auth";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <Tooltip.Provider delayDuration={150}>
        {children}
        <Toaster position="bottom-right" richColors closeButton toastOptions={{ className: "text-sm" }} />
      </Tooltip.Provider>
    </AuthProvider>
  );
}
