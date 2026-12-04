"use client";

import { useMemo, useState } from "react";

import { BarList } from "@/components/charts/bar-list";
import { NEUTRAL, SERIES } from "@/components/charts/chart-theme";
import { TimeSeriesChart } from "@/components/charts/time-series";
import { ExportButton } from "@/components/shared/export-button";
import { KpiCard } from "@/components/shared/kpi-card";
import { DataNote, InsightList, PageHeader } from "@/components/shared/page-header";
import { ChartSkeleton, ErrorState, PageSkeleton } from "@/components/shared/states";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { Label, Select } from "@/components/ui/input";
import { Segmented } from "@/components/ui/segmented";
import { INFO } from "@/features/dashboard/metric-info";
import { useApi } from "@/hooks/use-api";
import { fmtCompact, fmtInt, fmtMinutes, fmtPct, titleCase } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import type { BreakdownRow, ProductionSummary } from "@/types/api";

type Dim = "machine" | "line" | "shift" | "category" | "product";

const COLUMNS: Column<BreakdownRow>[] = [
  { accessorKey: "label", header: "Group", cell: (c) => <span className="font-medium text-ink">{c.getValue() as string}</span> },
  { accessorKey: "actual_units", header: "Output", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
  { accessorKey: "target_units", header: "Target", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
  { accessorKey: "target_achievement", header: "Achv.", meta: { align: "right" }, cell: (c) => <Achievement v={c.getValue() as number | null} /> },
  { accessorKey: "availability", header: "Avail.", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number) },
  { accessorKey: "performance", header: "Perf.", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number) },
  { accessorKey: "quality", header: "Quality", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number) },
  { accessorKey: "oee", header: "OEE", meta: { align: "right" }, cell: (c) => <span className="font-semibold text-ink">{fmtPct(c.getValue() as number)}</span> },
  { accessorKey: "downtime_minutes", header: "Downtime", meta: { align: "right" }, cell: (c) => fmtMinutes(c.getValue() as number) },
];

function Achievement({ v }: { v: number | null }) {
  if (v == null) return <>—</>;
  const tone = v >= 0.98 ? "text-ok" : v >= 0.92 ? "text-ink-2" : "text-crit";
  return <span className={tone}>{fmtPct(v)}</span>;
}

export function ProductionPage() {
  const { params, context } = useFilters();
  const [machineId, setMachineId] = useState("");
  const [category, setCategory] = useState("");
  const [shift, setShift] = useState("");
  const [dim, setDim] = useState<Dim>("machine");

  const query = useMemo(() => {
    const q: Record<string, string | number> = { ...params };
    if (machineId) q.machine_id = Number(machineId);
    if (category) q.category = category;
    if (shift) q.shift = Number(shift);
    return q;
  }, [params, machineId, category, shift]);

  const summary = useApi<ProductionSummary>("/production/summary", query);
  const breakdown = useApi<{ rows: BreakdownRow[] }>("/production/breakdown", { ...query, by: dim });
  const machines = (context?.machines ?? []).filter((m) => !params.line_id || m.line_id === params.line_id);

  const header = (
    <PageHeader
      title="Production analytics"
      description="Output, target achievement and OEE losses by machine, line, shift and product."
      actions={<><ExportButton path="/production/export" params={query} format="csv" /><ExportButton path="/production/export" params={query} format="xlsx" label="Excel" /></>}
    />
  );

  return (
    <div>
      {header}
      <Card className="mb-4 grid grid-cols-1 gap-3 px-4 py-3 sm:grid-cols-3">
        <div>
          <Label htmlFor="f-machine">Machine</Label>
          <Select id="f-machine" value={machineId} onChange={(e) => setMachineId(e.target.value)}>
            <option value="">All machines{params.line_id ? " on line" : ""}</option>
            {machines.map((m) => <option key={m.id} value={m.id}>{m.code} — {m.name}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="f-cat">Product category</Label>
          <Select id="f-cat" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {context?.categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="f-shift">Shift</Label>
          <Select id="f-shift" value={shift} onChange={(e) => setShift(e.target.value)}>
            <option value="">All shifts</option>
            <option value="1">Shift 1 (06:00–14:00)</option>
            <option value="2">Shift 2 (14:00–22:00)</option>
            <option value="3">Shift 3 (22:00–06:00)</option>
          </Select>
        </div>
      </Card>

      {summary.error ? <ErrorState message={summary.error} onRetry={summary.reload} /> : !summary.data ? <PageSkeleton /> : (
        <SummaryView s={summary.data} />
      )}

      <Card className="mt-4">
        <CardHeader title="Performance breakdown" description="Click a column to sort. OEE components are computed from summed shift records for each group."
          actions={<Segmented label="Breakdown dimension" value={dim} onChange={setDim}
            options={[{ value: "machine", label: "Machine" }, { value: "line", label: "Line" }, { value: "shift", label: "Shift" }, { value: "category", label: "Category" }, { value: "product", label: "Product" }]} />} />
        <CardBody className="px-0 pb-1">
          {breakdown.error ? <div className="px-5 pb-4"><ErrorState message={breakdown.error} onRetry={breakdown.reload} /></div> : !breakdown.data ? <div className="px-5 pb-4"><ChartSkeleton height={240} /></div> : (
            <DataTable data={breakdown.data.rows} columns={COLUMNS} caption={`Production by ${dim}`} initialSort={[{ id: "oee", desc: false }]} empty="No production in this selection." />
          )}
        </CardBody>
      </Card>
      <DataNote>Source: synthetic shift-level production records (fixed seed). Target = 88% of ideal cycle rate over 450 planned minutes per shift.</DataNote>
    </div>
  );
}

function SummaryView({ s }: { s: ProductionSummary }) {
  const k = s.kpis;
  if (!k.actual_units.current) return <Card><CardBody className="py-10 text-center text-sm text-muted">No production records match these filters.</CardBody></Card>;
  const trend = s.trend.map((t) => ({ ...t, efficiency: t.target_achievement }));
  const totalDowntime = s.losses.reduce((a, l) => a + l.minutes, 0);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <KpiCard label="Output" value={fmtInt(k.actual_units.current)} comparison={k.actual_units} info={INFO.output} sub={`${fmtInt(k.good_units.current)} good`} />
        <KpiCard label="Target achievement" value={fmtPct(k.target_achievement.current)} comparison={k.target_achievement} pointChange info={INFO.target} />
        <KpiCard label="OEE" value={fmtPct(k.oee.current)} comparison={k.oee} pointChange info={INFO.oee} />
        <KpiCard label="Downtime" value={fmtMinutes(k.downtime_minutes.current)} comparison={k.downtime_minutes} higherIsBetter={false} info={INFO.downtime} />
      </div>

      {s.insights.length > 0 && (
        <Card className="px-5 py-4">
          <p className="mb-2 text-xs font-semibold tracking-wide text-muted uppercase">What the numbers say</p>
          <InsightList items={s.insights} />
        </Card>
      )}

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Actual vs target output" description="Good units, total output and shift targets" info={INFO.target} />
          <CardBody>
            <TimeSeriesChart ariaLabel="Actual output, good output and target over time" data={trend} height={280}
              series={[{ key: "actual_units", label: "Output", color: SERIES[0] }, { key: "good_units", label: "Good units", color: SERIES[2] }, { key: "target_units", label: "Target", color: NEUTRAL, dashed: true }]}
              yFormat={(v) => fmtCompact(v)} tooltipFormat={(v) => fmtInt(v)} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Where output was lost" description="Unit-equivalent losses against ideal output" info="Ideal output = planned time ÷ ideal cycle time. Availability loss = downtime × ideal rate; performance loss = slower cycles and short stops; quality loss = defective units." />
          <CardBody>
            <ul className="space-y-2.5">
              {s.waterfall.map((w, i) => {
                const ideal = s.waterfall[0]?.units || 1;
                const isLoss = w.units < 0;
                return (
                  <li key={w.stage}>
                    <div className="flex justify-between gap-2 text-xs">
                      <span className={i === 0 || i === s.waterfall.length - 1 ? "font-medium text-ink" : "text-ink-2"}>{w.stage}</span>
                      <span className={`tabular font-medium ${isLoss ? "text-crit" : "text-ink"}`}>{isLoss ? "−" : ""}{fmtInt(Math.abs(w.units))}</span>
                    </div>
                    <div className="mt-1 h-2 rounded-sm bg-subtle">
                      <div className="h-2 rounded-sm" style={{ width: `${Math.min(100, (Math.abs(w.units) / ideal) * 100)}%`, background: isLoss ? "var(--color-crit)" : i === 0 ? NEUTRAL : SERIES[0] }} />
                    </div>
                  </li>
                );
              })}
            </ul>
          </CardBody>
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader title="Target achievement trend" description="Output ÷ target per period" info={INFO.target} />
          <CardBody>
            <TimeSeriesChart ariaLabel="Target achievement over time" data={trend} height={220} series={[{ key: "efficiency", label: "Target achievement", color: SERIES[0], type: "area" }]}
              yFormat={(v) => fmtPct(v, 0)} tooltipFormat={(v) => fmtPct(v)} yDomain={["auto", "auto"]} reference={{ y: 1, label: "Target" }} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Downtime by reason" description={`${fmtMinutes(totalDowntime)} total across the selection`} info="Each shift records its dominant downtime reason; minutes are attributed to that reason." />
          <CardBody>
            {s.losses.length === 0 ? <p className="text-sm text-muted">No downtime recorded.</p> : (
              <BarList ariaLabel="Downtime minutes by reason" data={s.losses.map((l) => ({ label: titleCase(l.reason), value: l.minutes }))}
                valueLabel="Minutes" format={(v) => fmtMinutes(v)} color={SERIES[1]} labelWidth={150} />
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
