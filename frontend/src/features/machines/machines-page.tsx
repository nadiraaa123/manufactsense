"use client";

import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { DataNote, PageHeader } from "@/components/shared/page-header";
import { ErrorState, PageSkeleton } from "@/components/shared/states";
import { RiskBadge, StatusBadge, STATUS_ORDER, statusLabel } from "@/components/shared/status";
import { Card } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { Input } from "@/components/ui/input";
import { Segmented } from "@/components/ui/segmented";
import { useApi } from "@/hooks/use-api";
import { fmtInt, fmtNum, fmtPct } from "@/lib/format";
import { useFilterQuery, useFilters } from "@/lib/filters";
import type { MachineRow, MachineStatus } from "@/types/api";

const STATUS_RANK: Record<MachineStatus, number> = { critical: 0, maintenance: 1, warning: 2, normal: 3 };

const COLUMNS: Column<MachineRow>[] = [
  { accessorKey: "code", header: "Machine", cell: (c) => <div><p className="font-medium text-ink">{c.row.original.code} · {c.row.original.name}</p><p className="text-xs text-muted">{c.row.original.machine_type}</p></div> },
  { id: "line", accessorFn: (r) => r.line.name, header: "Line", cell: (c) => <span className="text-xs">{(c.getValue() as string).split(" — ")[0]}</span> },
  { id: "status", accessorFn: (r) => STATUS_RANK[r.status], header: "Status", cell: (c) => <StatusBadge status={c.row.original.status} /> },
  { id: "risk", accessorFn: (r) => r.risk?.probability ?? -1, header: "Current risk", cell: (c) => c.row.original.risk ? <span className="inline-flex items-center gap-2"><RiskBadge level={c.row.original.risk.risk_level} /><span className="tabular text-xs text-muted">{fmtPct(c.row.original.risk.probability, 0)}</span></span> : "—" },
  { accessorKey: "oee", header: "OEE", meta: { align: "right" }, cell: (c) => <span className="font-medium text-ink">{fmtPct(c.getValue() as number)}</span> },
  { accessorKey: "utilization", header: "Utilization", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number) },
  { accessorKey: "actual_units", header: "Output", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
  { id: "tool_wear", accessorFn: (r) => r.latest_reading?.tool_wear_min ?? 0, header: "Tool wear", meta: { align: "right" }, cell: (c) => `${fmtInt(c.getValue() as number)} min` },
  { id: "temp", accessorFn: (r) => r.latest_reading?.process_temperature_k ?? 0, header: "Process temp.", meta: { align: "right" }, cell: (c) => `${fmtNum(c.getValue() as number)} K` },
  { accessorKey: "operating_hours", header: "Op. hours", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
];

export function MachinesPage() {
  const { params } = useFilters();
  const q = useFilterQuery();
  const router = useRouter();
  const { data, error, reload } = useApi<{ rows: MachineRow[] }>("/machines", params);
  const [status, setStatus] = useState<"all" | MachineStatus>("all");
  const [search, setSearch] = useState("");

  const rows = useMemo(() => {
    const s = search.trim().toLowerCase();
    return (data?.rows ?? []).filter((r) => (status === "all" || r.status === status) && (!s || `${r.code} ${r.name} ${r.machine_type}`.toLowerCase().includes(s)));
  }, [data, status, search]);

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    (data?.rows ?? []).forEach((r) => (c[r.status] = (c[r.status] ?? 0) + 1));
    return c;
  }, [data]);

  return (
    <div>
      <PageHeader title="Machine performance" description="Inventory, current condition and performance of each machine for the selected period. Select a machine for its history." />
      {error ? <ErrorState message={error} onRetry={reload} /> : !data ? <PageSkeleton /> : (
        <Card>
          <div className="flex flex-col gap-3 border-b border-border px-4 py-3 md:flex-row md:items-center md:justify-between">
            <Segmented label="Filter by status" value={status} onChange={setStatus}
              options={[{ value: "all", label: `All (${data.rows.length})` }, ...STATUS_ORDER.map((s) => ({ value: s, label: `${statusLabel(s)} (${counts[s] ?? 0})` }))]} />
            <label className="sr-only" htmlFor="machine-search">Search machines</label>
            <Input id="machine-search" placeholder="Search code, name or type…" value={search} onChange={(e) => setSearch(e.target.value)} className="md:w-64" />
          </div>
          <DataTable data={rows} columns={COLUMNS} caption="Machines" initialSort={[{ id: "status", desc: false }]}
            onRowClick={(r) => router.push(`/machines/${r.id}${q}`)} empty="No machines match these filters." />
        </Card>
      )}
      <DataNote>Current risk = highest model score among the last 3 shift snapshots (one production day), the same rule that sets status. Condition values are the latest synthetic snapshot (AI4I 2020 variables). ManuSense is not connected to physical machines.</DataNote>
    </div>
  );
}
