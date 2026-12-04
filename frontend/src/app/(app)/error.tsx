"use client";

import { ErrorState } from "@/components/shared/states";

export default function AppError({ error, reset }: { error: Error; reset: () => void }) {
  return <ErrorState message={error.message || "An unexpected error occurred while rendering this page."} onRetry={reset} />;
}
