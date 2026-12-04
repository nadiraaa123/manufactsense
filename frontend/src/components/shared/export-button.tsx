"use client";

import { Download, Loader2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { downloadFile, errorMessage } from "@/lib/api";

export function ExportButton({ path, params, format, label }: { path: string; params: Record<string, unknown>; format: string; label?: string }) {
  const [busy, setBusy] = useState(false);
  return (
    <Button
      size="sm"
      disabled={busy}
      onClick={async () => {
        setBusy(true);
        try {
          await downloadFile(path, { ...params, format });
          toast.success(`${format.toUpperCase()} export downloaded`);
        } catch (e) {
          toast.error(errorMessage(e));
        } finally {
          setBusy(false);
        }
      }}
    >
      {busy ? <Loader2 className="animate-spin" /> : <Download />}
      {label ?? format.toUpperCase()}
    </Button>
  );
}
