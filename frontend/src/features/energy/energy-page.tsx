"use client";

import Link from "next/link";
import { useState } from "react";

import { BarList } from "@/components/charts/bar-list";
import { lineColor, NEUTRAL, SERIES } from "@/components/charts/chart-theme";
import { TimeSeriesChart } from "@/components/charts/time-series";
import { KpiCard } from "@/components/shared/kpi-card";
import { DataNote, PageHeader } from "@/components/shared/page-header";
import { ChartSkeleton, ErrorState, PageSkeleton } from "@/components/shared/states";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { Segmented } from "@/components/ui/segmented";
import { INFO } from "@/features/dashboard/metric-info";
import { useApi } from "@/hooks/use-api";
import { fmtInt, fmtMoney, fmtNum, fmtPct } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import type { EnergyMetrics, EnergySummary } from "@/types/api";

type Row = EnergyMetrics & { key: string; label: string };
type Dim = "machine" | "line" | "shift";

function columns(currency: string): Column<Row>[] {
  return [
    { accessorKey: "label", header: "Group", cell: (c) => <span className="font-medium text-ink">{c.getValue() as string}</span> },
    { accessorKey: "kwh_total", header: "kWh", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
    { accessorKey: "kwh_per_unit", header: "kWh / unit", meta: { align: "right" }, cell: (c) => <span className="font-medium text-ink">{fmtNum(c.getValue() as number, 3)}</span> },
    { accessorKey: "idle_share", header: "Idle share", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number) },
    { accessorKey: "peak_kw", header: "Peak kW", meta: { align: "right" }, cell: (c) => fmtNum(c.getValue() as number) },
    { accessorKey: "units", header: "Units", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
    { accessorKey: "estimated_cost", header: "Est. cost", meta: { align: "right" }, cell: (c) => fmtMoney(c.getValue() as number, currency) },
    { accessorKey: "cost_per_unit", header: "Cost / unit", meta: { align: "right" }, cell: (c) => fmtMoney(c.getValue() as number, currency, 3) },
  ];
}

export function EnergyPage() {
  const { params } = useFilters();
  const summary = useApi<EnergySummary>("/energy/summary", params);
  const [dim, setDim] = useState<Dim>("machine");
  const breakdown = useApi<{ rows: Row[] }>("/energy/breakdown", { ...params, by: dim });

  if (summary.error) return <ErrorState message={summary.error} onRetry={summary.reload} />;
  if (!summary.data) return <PageSkeleton />;
  const { kpis, trend, by_line, tariff, assumptions } = summary.data;
  const cur = tariff.currency;

  return (
    <div>
      <PageHeader title="Energy analytics" description={<>Estimated electricity use, intensity and cost. Tariff: {fmtMoney(tariff.price_per_kwh, cur, 3)} per kWh (<Link href="/settings" className="text-accent hover:underline">change in Settings</Link>).</>} />
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <KpiCard label="Energy used" value={`${fmtInt(kpis.kwh_total.current)} kWh`} comparison={kpis.kwh_total} higherIsBetter={false} info={INFO.energy} sub={`Peak ${fmtNum(kpis.peak_kw.current)} kW (shift average)`} />
        <KpiCard label="Energy per unit" value={`${fmtNum(kpis.kwh_per_unit.current, 3)} kWh`} comparison={kpis.kwh_per_unit} higherIsBetter={false} info={INFO.energyPerUnit} />
        <KpiCard label="Estimated cost" value={fmtMoney(kpis.estimated_cost.current, cur)} comparison={kpis.estimated_cost} higherIsBetter={false} info="kWh × configured flat tariff. Excludes demand charges and time-of-use pricing." sub={`${fmtMoney(kpis.cost_per_unit.current, cur, 3)} per unit`} />
        <KpiCard label="Idle energy share" value={fmtPct(kpis.idle_share.current)} comparison={kpis.idle_share} pointChange higherIsBetter={false} info="Share of energy drawn while machines were powered but not cutting (idle and standby)." />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Energy use" description="Productive and idle kWh per period" info={INFO.energy} />
          <CardBody>
            <TimeSeriesChart ariaLabel="Productive and idle energy over time" data={trend} height={260}
              series={[{ key: "kwh_productive", label: "Productive", color: SERIES[0], type: "bar", stackId: "e" }, { key: "kwh_idle", label: "Idle / standby", color: SERIES[1], type: "bar", stackId: "e" }]}
              yFormat={(v) => fmtInt(v)} tooltipFormat={(v) => `${fmtInt(v)} kWh`} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Energy intensity by line" description="kWh per unit produced" info={INFO.energyPerUnit} />
          <CardBody>
            <BarList ariaLabel="Energy per unit by line" data={by_line.map((l) => ({ label: l.label.split(" — ")[0], value: l.kwh_per_unit ?? 0, color: lineColor(l.key) }))} valueLabel="kWh / unit" format={(v) => fmtNum(v, 3)} labelWidth={70} />
            <p className="mt-3 text-xs text-muted">Lines run different part mixes, so intensity differences partly reflect product, not efficiency.</p>
          </CardBody>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Energy intensity trend" description="kWh per unit produced" info={INFO.energyPerUnit} />
        <CardBody>
          <TimeSeriesChart ariaLabel="Energy per unit over time" data={trend} height={200} series={[{ key: "kwh_per_unit", label: "kWh / unit", color: NEUTRAL }]}
            yFormat={(v) => fmtNum(v, 3)} tooltipFormat={(v) => `${fmtNum(v, 3)} kWh`} yDomain={["auto", "auto"]} />
        </CardBody>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Energy breakdown" description="Click a column to sort"
          actions={<Segmented label="Group energy by" value={dim} onChange={setDim} options={[{ value: "machine", label: "Machine" }, { value: "line", label: "Line" }, { value: "shift", label: "Shift" }]} />} />
        {breakdown.error ? <CardBody><ErrorState message={breakdown.error} onRetry={breakdown.reload} /></CardBody> : !breakdown.data ? <CardBody><ChartSkeleton height={200} /></CardBody> : (
          <DataTable data={breakdown.data.rows} columns={columns(cur)} caption={`Energy by ${dim}`} initialSort={[{ id: "kwh_total", desc: true }]} />
        )}
      </Card>

      <Card className="mt-4">
        <CardHeader title="Assumptions" description="How these estimates are produced" />
        <CardBody><ul className="list-disc space-y-1.5 pl-5 text-[13px] text-ink-2">{assumptions.map((a) => <li key={a}>{a}</li>)}</ul></CardBody>
      </Card>
      <DataNote>Energy values are synthetic estimates, not meter readings.</DataNote>
    </div>
  );
}
