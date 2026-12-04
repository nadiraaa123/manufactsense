"use client";

import Link from "next/link";

import { RiskBadge, StatusBadge } from "@/components/shared/status";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { RiskFactors } from "@/features/machines/risk-factors";
import { fmtDateTime, fmtPct } from "@/lib/format";
import { useFilterQuery } from "@/lib/filters";
import type { PredictionRow } from "@/types/api";

const RISK_RANK = { high: 2, medium: 1, low: 0 } as const;

export function RiskOverview({ rows, disclaimer, onSelect, selected }: { rows: PredictionRow[]; disclaimer: string; onSelect: (r: PredictionRow) => void; selected: PredictionRow | null }) {
  const q = useFilterQuery();
  const columns: Column<PredictionRow>[] = [
    { accessorKey: "machine_code", header: "Machine", cell: (c) => <div className="min-w-36"><p className="font-medium whitespace-nowrap text-ink">{c.row.original.machine_code} · {c.row.original.machine_name}</p><p className="text-xs text-muted">{c.row.original.line.split(" — ")[0]}</p></div> },
    { id: "risk", accessorFn: (r) => RISK_RANK[r.risk_level] * 10 + r.probability, header: "Risk level", cell: (c) => <RiskBadge level={c.row.original.risk_level} /> },
    { accessorKey: "probability", header: "Score", meta: { align: "right" }, cell: (c) => <span className="font-medium text-ink">{fmtPct(c.getValue() as number, 0)}</span> },
    { accessorKey: "peak_probability_30d", header: "30-day peak", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number, 0) },
    { accessorKey: "high_risk_readings_30d", header: "High-risk (30d)", meta: { align: "right" } },
    { id: "status", accessorFn: (r) => r.status, header: "Status", cell: (c) => <StatusBadge status={c.row.original.status} /> },
    { id: "driver", accessorFn: (r) => r.contributing_factors[0]?.label ?? "", header: "Main driver", enableSorting: false, cell: (c) => {
      const f = c.row.original.contributing_factors.find((x) => x.impact > 0.005);
      return <span className="text-xs text-ink-2">{f ? f.label : "—"}</span>;
    } },
  ];
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card className="xl:col-span-2">
        <CardHeader title="Machines ranked by failure risk" description="Select a row to see why the model scored it" info={disclaimer} />
        <DataTable data={rows} columns={columns} caption="Failure risk by machine" initialSort={[{ id: "risk", desc: true }]} onRowClick={onSelect}
          rowClassName={(r) => (selected?.machine_id === r.machine_id ? "bg-accent-soft/50" : undefined)} />
      </Card>
      <Card>
        {!selected ? <CardBody><p className="text-sm text-muted">Select a machine.</p></CardBody> : (
          <>
            <CardHeader title={`${selected.machine_code} · ${selected.machine_name}`} description={`Scored ${fmtDateTime(selected.predicted_at)}`}
              actions={<Link className="text-xs font-medium text-accent hover:underline" href={`/machines/${selected.machine_id}${q}`}>Machine page →</Link>} />
            <CardBody>
              <div className="flex items-center gap-3"><span className="tabular text-3xl font-semibold text-ink">{fmtPct(selected.probability, 0)}</span><RiskBadge level={selected.risk_level} /></div>
              <div className="mt-4 rounded-md border border-border bg-subtle/50 px-3 py-2.5 text-[13px] text-ink-2">
                <p className="mb-0.5 text-[11px] font-semibold tracking-wide text-muted uppercase">Recommended action</p>
                {selected.recommended_action}
              </div>
              <p className="mt-4 mb-2 text-xs font-medium text-muted">Contributing factors <span className="font-normal">(change in score vs. a typical value)</span></p>
              <RiskFactors factors={selected.contributing_factors} />
            </CardBody>
          </>
        )}
      </Card>
    </div>
  );
}
