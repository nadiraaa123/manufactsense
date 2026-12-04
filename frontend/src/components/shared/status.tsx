import { AlertOctagon, AlertTriangle, CheckCircle2, Wrench } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { MachineStatus, RiskLevel } from "@/types/api";

const STATUS: Record<MachineStatus, { label: string; tone: "ok" | "warn" | "crit" | "maint"; Icon: typeof CheckCircle2 }> = {
  normal: { label: "Normal", tone: "ok", Icon: CheckCircle2 },
  warning: { label: "Warning", tone: "warn", Icon: AlertTriangle },
  critical: { label: "Critical", tone: "crit", Icon: AlertOctagon },
  maintenance: { label: "Under maintenance", tone: "maint", Icon: Wrench },
};

export const STATUS_ORDER: MachineStatus[] = ["normal", "warning", "critical", "maintenance"];
export const STATUS_COLOR: Record<MachineStatus, string> = {
  normal: "var(--color-ok)", warning: "var(--color-warn)", critical: "var(--color-crit)", maintenance: "var(--color-maint)",
};

export function StatusBadge({ status }: { status: MachineStatus }) {
  const s = STATUS[status] ?? STATUS.normal;
  return (
    <Badge tone={s.tone}>
      <s.Icon className="size-3" aria-hidden />
      {s.label}
    </Badge>
  );
}

export function statusLabel(status: MachineStatus) {
  return STATUS[status]?.label ?? status;
}

const RISK: Record<RiskLevel, { label: string; tone: "ok" | "warn" | "crit" }> = {
  low: { label: "Low", tone: "ok" }, medium: { label: "Medium", tone: "warn" }, high: { label: "High", tone: "crit" },
};

export function RiskBadge({ level }: { level: RiskLevel }) {
  const r = RISK[level];
  return <Badge tone={r.tone}>{r.label} risk</Badge>;
}

export function SeverityBadge({ severity }: { severity: string }) {
  const tone = severity === "high" || severity === "critical" ? "crit" : severity === "medium" || severity === "warning" ? "warn" : "neutral";
  return <Badge tone={tone}>{severity.charAt(0).toUpperCase() + severity.slice(1)}</Badge>;
}

export function SourceBadge({ source }: { source: string }) {
  const label = source === "synthetic" ? "Synthetic" : source === "import" ? "Imported" : source === "model" ? "Model" : source === "ai4i" ? "AI4I 2020" : source;
  return <Badge tone="outline">{label}</Badge>;
}
