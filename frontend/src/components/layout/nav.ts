import {
  Activity, BarChart3, Bot, Cpu, Database, FileText, LayoutDashboard, Settings, ShieldCheck, Zap,
} from "lucide-react";

export const NAV = [
  { section: "Overview", items: [{ href: "/dashboard", label: "Dashboard", icon: LayoutDashboard }] },
  {
    section: "Operations",
    items: [
      { href: "/production", label: "Production Analytics", icon: BarChart3 },
      { href: "/machines", label: "Machine Performance", icon: Cpu },
      { href: "/maintenance", label: "Predictive Maintenance", icon: Activity },
      { href: "/quality", label: "Quality Analytics", icon: ShieldCheck },
      { href: "/energy", label: "Energy Analytics", icon: Zap },
    ],
  },
  {
    section: "Intelligence",
    items: [
      { href: "/assistant", label: "AI Operations Assistant", icon: Bot },
      { href: "/reports", label: "Reports & Insights", icon: FileText },
    ],
  },
  {
    section: "Administration",
    items: [
      { href: "/data", label: "Data Management", icon: Database },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
] as const;

export const LABELS: Record<string, string> = Object.fromEntries(NAV.flatMap((s) => s.items.map((i) => [i.href.slice(1), i.label])));

