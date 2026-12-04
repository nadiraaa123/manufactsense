"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { BarList } from "@/components/charts/bar-list";
import { lineColor, NEUTRAL, SERIES } from "@/components/charts/chart-theme";
import { StatusBar } from "@/components/charts/status-bar";
import { TimeSeriesChart } from "@/components/charts/time-series";
import { KpiCard } from "@/components/shared/kpi-card";
import { InsightList, PageHeader } from "@/components/shared/page-header";
import { ErrorState, PageSkeleton } from "@/components/shared/states";
import { SeverityBadge, StatusBadge } from "@/components/shared/status";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { INFO } from "@/features/dashboard/metric-info";
import { useApi } from "@/hooks/use-api";
import { fmtCompact, fmtDate, fmtDateTime, fmtInt, fmtMinutes, fmtNum, fmtPct } from "@/lib/format";
import { useFilterQuery, useFilters } from "@/lib/filters";
import type { DashboardSummary } from "@/types/api";

export function DashboardPage() {
  const { params, context } = useFilters();
  const q = useFilterQuery();
  const { data, error, loading, reload } = useApi<DashboardSummary>("/dashboard/summary", params);

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data || loading) return <><Header /><PageSkeleton /></>;

  const k = data.kpis;
  const empty = !k.actual_units.current;
  const trend = data.trend.map((t) => ({ ...t, oee_pct: t.oee, a: t.availability, p: t.performance, q: t.quality }));
  const qualityTrend = data.quality_trend.map((t) => ({ date: t.date, defect_rate: t.defect_rate }));
  const weekly = data.trend.length && data.filter.days > 62;

  return (
    <div>
      <Header range={`${fmtDate(data.filter.start)} – ${fmtDate(data.filter.end)}`} />
      {empty ? (
        <Card><CardBody className="py-10 text-center text-sm text-muted">No production records match the selected filters.</CardBody></Card>
      ) : (
        <div className="space-y-4">
          {data.insights.length > 0 && (
            <Card className="px-5 py-4">
              <p className="mb-2 text-xs font-semibold tracking-wide text-muted uppercase">Period summary</p>
              <InsightList items={data.insights} />
            </Card>
          )}

          <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
            <KpiCard label="Total output" value={fmtInt(k.actual_units.current)} comparison={k.actual_units} info={INFO.output} href={`/production${q}`} />
            <KpiCard label="Target achievement" value={fmtPct(k.target_achievement.current)} comparison={k.target_achievement} pointChange info={INFO.target} href={`/production${q}`} />
            <KpiCard label="OEE" value={fmtPct(k.oee.current)} comparison={k.oee} pointChange info={INFO.oee} href={`/machines${q}`} />
            <KpiCard label="Defect rate" value={fmtPct(k.defect_rate.current, 2)} comparison={k.defect_rate} pointChange higherIsBetter={false} info={INFO.defectRate} href={`/quality${q}`} />
          </div>

          <Card className="grid grid-cols-1 divide-y divide-border sm:grid-cols-3 sm:divide-x sm:divide-y-0">
            <SecondaryMetric label="Machine availability" value={fmtPct(k.availability.current)} prev={fmtPct(k.availability.previous)} info={INFO.availability} />
            <SecondaryMetric label="Total downtime" value={fmtMinutes(k.downtime_minutes.current)} prev={fmtMinutes(k.downtime_minutes.previous)} info={INFO.downtime} />
            <SecondaryMetric label="Energy consumption" value={`${fmtCompact(k.energy_kwh.current)} kWh`} prev={`${fmtNum(k.energy_per_unit_kwh.current, 3)} kWh/unit`} prevLabel="Intensity" info={INFO.energy} href={`/energy${q}`} />
          </Card>

          <div className="grid gap-4 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader title="Production output vs target" description={weekly ? "Weekly totals" : "Daily totals across selected machines"} info={INFO.target}
                actions={<DrillLink href={`/production${q}`} label="Production analytics" />} />
              <CardBody>
                <TimeSeriesChart ariaLabel="Production output versus target over time" data={trend} height={270}
                  series={[{ key: "actual_units", label: "Actual output", color: SERIES[0], type: "bar" }, { key: "target_units", label: "Target", color: NEUTRAL, dashed: true }]}
                  yFormat={(v) => fmtCompact(v)} tooltipFormat={(v) => fmtInt(v)} />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Machine status" description={`Current status of ${context?.machines.length ?? 0} machines`}
                info="Derived from open maintenance jobs, the latest model risk score (peak over the last day) and recent high-severity anomalies."
                actions={<DrillLink href={`/machines${q}`} label="Machines" />} />
              <CardBody>
                <StatusBar counts={data.machine_status} />
                <AttentionList />
              </CardBody>
            </Card>
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader title="OEE trend" description="OEE and its three components" info={INFO.oee} />
              <CardBody>
                <TimeSeriesChart ariaLabel="OEE trend with availability, performance and quality" data={trend} height={240}
                  series={[
                    { key: "oee_pct", label: "OEE", color: SERIES[0] },
                    { key: "a", label: "Availability", color: SERIES[1] },
                    { key: "p", label: "Performance", color: SERIES[2] },
                    { key: "q", label: "Quality", color: NEUTRAL, dashed: true },
                  ]}
                  yFormat={(v) => fmtPct(v, 0)} tooltipFormat={(v) => fmtPct(v)} yDomain={["auto", 1]} />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Quality performance" description="Defect rate at first inspection" info={INFO.defectRate}
                actions={<DrillLink href={`/quality${q}`} label="Quality analytics" />} />
              <CardBody>
                <TimeSeriesChart ariaLabel="Defect rate over time" data={qualityTrend} height={240}
                  series={[{ key: "defect_rate", label: "Defect rate", color: SERIES[1], type: "area" }]}
                  yFormat={(v) => fmtPct(v, 1)} tooltipFormat={(v) => fmtPct(v, 2)} yDomain={[0, "auto"]} />
              </CardBody>
            </Card>
          </div>

          <div className="grid gap-4 xl:grid-cols-5">
            <Card className="xl:col-span-2">
              <CardHeader title="Production by line" description="Units produced and OEE per manufacturing line" />
              <CardBody>
                <BarList ariaLabel="Units produced by production line" labelWidth={150}
                  data={data.by_line.map((l) => ({ label: l.label.split(" — ")[0], value: l.actual_units, color: lineColor(l.code) }))}
                  valueLabel="Units" format={(v) => fmtCompact(v)} />
                <table className="mt-3 w-full text-xs">
                  <thead><tr className="text-left text-muted"><th className="py-1 font-medium">Line</th><th className="py-1 text-right font-medium">Target achv.</th><th className="py-1 text-right font-medium">OEE</th></tr></thead>
                  <tbody>
                    {data.by_line.map((l) => (
                      <tr key={l.key} className="border-t border-border">
                        <td className="py-1.5 text-ink-2">{l.label}</td>
                        <td className="tabular py-1.5 text-right">{fmtPct(l.target_achievement)}</td>
                        <td className="tabular py-1.5 text-right font-medium text-ink">{fmtPct(l.oee)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardBody>
            </Card>
            <Card className="xl:col-span-3">
              <CardHeader title="Recent operational events" description="Failures, status changes and operator notes in the selected period" />
              <CardBody className="px-0 pb-2">
                {data.recent_events.length === 0 ? (
                  <p className="px-5 pb-4 text-sm text-muted">No events in this period.</p>
                ) : (
                  <ul className="divide-y divide-border">
                    {data.recent_events.map((e) => (
                      <li key={e.id}>
                        <Link href={`/machines/${e.machine_id}${q}`} className="flex gap-3 px-5 py-2.5 hover:bg-subtle/60">
                          <div className="w-16 shrink-0 pt-0.5"><SeverityBadge severity={e.severity} /></div>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-[13px] text-ink"><span className="font-medium">{e.machine_code}</span> · {e.message}</p>
                            <p className="text-[11px] text-muted">{fmtDateTime(e.occurred_at)} · {e.event_type.replace("_", " ")} · {e.source}</p>
                          </div>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </CardBody>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}

function AttentionList() {
  const { context } = useFilters();
  const q = useFilterQuery();
  const flagged = (context?.machines ?? []).filter((m) => m.status !== "normal");
  if (!flagged.length) return <p className="mt-4 text-xs text-muted">All machines are operating normally.</p>;
  return (
    <div className="mt-4">
      <p className="mb-1.5 text-xs font-medium text-muted">Needs attention</p>
      <ul className="divide-y divide-border rounded-md border border-border">
        {flagged.map((m) => (
          <li key={m.id}>
            <Link href={`/machines/${m.id}${q}`} className="flex items-center justify-between gap-2 px-3 py-2 text-[13px] hover:bg-subtle/60">
              <span className="truncate text-ink"><span className="font-medium">{m.code}</span> {m.name}</span>
              <StatusBadge status={m.status} />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Header({ range }: { range?: string }) {
  return (
    <PageHeader title="Operations dashboard"
      description={range ? `Plant performance for ${range}, compared with the preceding period of equal length.` : "Plant performance overview."} />
  );
}

function SecondaryMetric({ label, value, prev, prevLabel = "Previous", info, href }: { label: string; value: string; prev: string; prevLabel?: string; info: string; href?: string }) {
  const content = (
    <div className="px-5 py-3.5">
      <p className="text-xs font-medium text-muted" title={info}>{label}</p>
      <div className="mt-1 flex items-baseline justify-between gap-3">
        <span className="tabular text-lg font-semibold text-ink">{value}</span>
        <span className="tabular text-xs text-muted">{prevLabel}: {prev}</span>
      </div>
    </div>
  );
  return href ? <Link href={href} className="block hover:bg-subtle/50">{content}</Link> : content;
}

function DrillLink({ href, label }: { href: string; label: string }) {
  return (
    <Link href={href} className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
      {label} <ArrowRight className="size-3" />
    </Link>
  );
}
