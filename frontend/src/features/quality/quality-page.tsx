"use client";

import { useState } from "react";

import { BarList } from "@/components/charts/bar-list";
import { NEUTRAL, SERIES } from "@/components/charts/chart-theme";
import { TimeSeriesChart } from "@/components/charts/time-series";
import { KpiCard } from "@/components/shared/kpi-card";
import { DataNote, InsightList, PageHeader } from "@/components/shared/page-header";
import { ChartSkeleton, ErrorState, PageSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { Segmented } from "@/components/ui/segmented";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { INFO } from "@/features/dashboard/metric-info";
import { useApi } from "@/hooks/use-api";
import { fmtInt, fmtPct, titleCase } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import type { QualityRow, QualitySummary } from "@/types/api";

type Dim = "line" | "machine" | "shift" | "category";

const COLUMNS: Column<QualityRow>[] = [
  { accessorKey: "label", header: "Group", cell: (c) => <span className="font-medium text-ink">{c.getValue() as string}</span> },
  { accessorKey: "inspected_units", header: "Inspected", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
  { accessorKey: "defective_units", header: "Defective", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
  { accessorKey: "defect_rate", header: "Defect rate", meta: { align: "right" }, cell: (c) => <span className="font-medium text-ink">{fmtPct(c.getValue() as number, 2)}</span> },
  { accessorKey: "first_pass_yield", header: "FPY", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number) },
  { accessorKey: "reworked_units", header: "Reworked", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
  { accessorKey: "scrapped_units", header: "Scrapped", meta: { align: "right" }, cell: (c) => fmtInt(c.getValue() as number) },
  { accessorKey: "final_yield", header: "Final yield", meta: { align: "right" }, cell: (c) => fmtPct(c.getValue() as number) },
];

export function QualityPage() {
  const { params } = useFilters();
  const summary = useApi<QualitySummary>("/quality/summary", params);
  const [dim, setDim] = useState<Dim>("machine");
  const breakdown = useApi<{ rows: QualityRow[] }>("/quality/breakdown", { ...params, by: dim });
  const [allInsights, setAllInsights] = useState(false);

  if (summary.error) return <ErrorState message={summary.error} onRetry={summary.reload} />;
  if (!summary.data) return <PageSkeleton />;
  const { kpis, trend, categories, insights } = summary.data;
  const sortedInsights = [...insights].sort((a, b) => Math.abs((b.current ?? 0) - (b.previous ?? 0)) - Math.abs((a.current ?? 0) - (a.previous ?? 0)));
  const shown = allInsights ? sortedInsights : sortedInsights.slice(0, 4);

  return (
    <div>
      <PageHeader title="Quality analytics" description="First-pass yield, defect rates and defect categories from synthetic inspection records." />
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <KpiCard label="First-pass yield" value={fmtPct(kpis.first_pass_yield.current)} comparison={kpis.first_pass_yield} pointChange info={INFO.fpy} />
        <KpiCard label="Defect rate" value={fmtPct(kpis.defect_rate.current, 2)} comparison={kpis.defect_rate} pointChange higherIsBetter={false} info={INFO.defectRate} sub={`${fmtInt(kpis.defective_units.current)} of ${fmtInt(kpis.inspected_units.current)} units`} />
        <KpiCard label="Scrapped units" value={fmtInt(kpis.scrapped_units.current)} comparison={kpis.scrapped_units} higherIsBetter={false} info="Defective units that could not be reworked." />
        <KpiCard label="Final yield" value={fmtPct(kpis.final_yield.current)} comparison={kpis.final_yield} pointChange info="Share of inspected units shipped as good after rework (inspected − scrapped) ÷ inspected." sub={`${fmtInt(kpis.reworked_units.current)} reworked`} />
      </div>

      {insights.length > 0 && (
        <Card className="mt-4">
          <CardBody>
            <p className="mb-2 text-[11px] font-semibold tracking-wide text-muted uppercase">What the numbers say</p>
            <InsightList items={shown.map((i) => i.text)} />
            {insights.length > 4 && <Button variant="link" size="sm" className="mt-2" onClick={() => setAllInsights((v) => !v)}>{allInsights ? "Show fewer" : `Show all ${insights.length}`}</Button>}
          </CardBody>
        </Card>
      )}

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Yield trend" description="First-pass and final yield per period" info={INFO.fpy} />
          <CardBody>
            <TimeSeriesChart ariaLabel="First-pass yield and final yield over time" data={trend} height={340}
              series={[{ key: "first_pass_yield", label: "First-pass yield", color: SERIES[0] }, { key: "final_yield", label: "Final yield", color: NEUTRAL, dashed: true }]}
              yFormat={(v) => fmtPct(v, 1)} tooltipFormat={(v) => fmtPct(v, 2)} yDomain={["auto", 1]} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Defects by category" description="Pareto: largest causes first" info="Share of recorded defect quantity. A defective unit can carry more than one defect record." />
          <CardBody>
            {categories.length === 0 ? <p className="text-sm text-muted">No defects recorded.</p> : (
              <>
                <BarList ariaLabel="Defect quantity by category" data={categories.map((c) => ({ label: titleCase(c.category), value: c.quantity }))} valueLabel="Defects" format={(v) => fmtInt(v)} labelWidth={110} />
                <Table className="mt-2">
                  <THead><Tr><Th>Category</Th><Th className="text-right">Share</Th><Th className="text-right">Cumulative</Th></Tr></THead>
                  <TBody>{categories.map((c) => (
                    <Tr key={c.category}><Td className="text-xs">{titleCase(c.category)}</Td><Td className="tabular text-right text-xs">{fmtPct(c.share)}</Td><Td className="tabular text-right text-xs">{fmtPct(c.cumulative_share)}</Td></Tr>
                  ))}</TBody>
                </Table>
              </>
            )}
          </CardBody>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Defect rate trend" description="Defective ÷ inspected units" info={INFO.defectRate} />
        <CardBody>
          <TimeSeriesChart ariaLabel="Defect rate over time" data={trend} height={200} series={[{ key: "defect_rate", label: "Defect rate", color: SERIES[1], type: "area" }]}
            yFormat={(v) => fmtPct(v, 1)} tooltipFormat={(v) => fmtPct(v, 2)} />
        </CardBody>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Quality breakdown" description="Click a column to sort"
          actions={<Segmented label="Group quality by" value={dim} onChange={setDim} options={[{ value: "machine", label: "Machine" }, { value: "line", label: "Line" }, { value: "shift", label: "Shift" }, { value: "category", label: "Product category" }]} />} />
        {breakdown.error ? <CardBody><ErrorState message={breakdown.error} onRetry={breakdown.reload} /></CardBody> : !breakdown.data ? <CardBody><ChartSkeleton height={200} /></CardBody> : (
          <DataTable data={breakdown.data.rows} columns={COLUMNS} caption={`Quality by ${dim}`} initialSort={[{ id: "defect_rate", desc: true }]} />
        )}
      </Card>
      <DataNote>Source: synthetic inspection and defect records (fixed seed). Insights compare the selected period with the preceding period of equal length.</DataNote>
    </div>
  );
}
