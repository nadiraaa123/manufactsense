"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { NEUTRAL, SERIES } from "@/components/charts/chart-theme";
import { TimeSeriesChart } from "@/components/charts/time-series";
import { KpiCard } from "@/components/shared/kpi-card";
import { DataNote, PageHeader } from "@/components/shared/page-header";
import { ChartSkeleton, ErrorState, PageSkeleton } from "@/components/shared/states";
import { RiskBadge, SeverityBadge, SourceBadge, StatusBadge } from "@/components/shared/status";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Segmented } from "@/components/ui/segmented";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { INFO } from "@/features/dashboard/metric-info";
import { RiskFactors } from "@/features/machines/risk-factors";
import { useApi } from "@/hooks/use-api";
import { fmtDate, fmtDateTime, fmtInt, fmtMinutes, fmtMoney, fmtNum, fmtPct, titleCase } from "@/lib/format";
import { useFilterQuery, useFilters } from "@/lib/filters";
import type { Anomaly, MachineDetail, MachineEvent, MaintenanceRecord, Reading } from "@/types/api";

type Metric = "temp_diff_k" | "rotational_speed_rpm" | "torque_nm" | "tool_wear_min" | "power_w" | "risk_probability";
const METRICS: Record<Metric, { label: string; fmt: (v: number) => string; info: string }> = {
  temp_diff_k: { label: "Temp. difference", fmt: (v) => `${fmtNum(v)} kelvin`, info: "Process minus air temperature. Below ~8.6 K at low speed is associated with heat-dissipation failures in AI4I 2020." },
  rotational_speed_rpm: { label: "Speed", fmt: (v) => `${fmtInt(v)} rpm`, info: "Spindle rotational speed." },
  torque_nm: { label: "Torque", fmt: (v) => `${fmtNum(v)} Nm`, info: "Spindle torque." },
  tool_wear_min: { label: "Tool wear", fmt: (v) => `${fmtInt(v)} min`, info: "Cumulative cutting minutes on the current tool. Resets at tool change." },
  power_w: { label: "Power", fmt: (v) => `${fmtInt(v)} W`, info: "Mechanical power = torque × angular speed. Outside 3.5–9 kW is associated with power failures in AI4I 2020." },
  risk_probability: { label: "Risk score", fmt: (v) => fmtPct(v, 0), info: "Model failure-risk score for each reading (last 30 days of data are scored)." },
};

export function MachineDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { params } = useFilters();
  const q = useFilterQuery();
  const dateParams = { start: params.start, end: params.end };
  const detail = useApi<MachineDetail>(`/machines/${id}`, dateParams);
  const readings = useApi<{ rows: Reading[]; note: string }>(`/machines/${id}/readings`, dateParams);
  const events = useApi<{ rows: MachineEvent[] }>(`/machines/${id}/events`, dateParams);
  const maint = useApi<{ rows: MaintenanceRecord[]; totals: { maintenance_type: string; count: number; downtime_minutes: number }[] }>(`/machines/${id}/maintenance`, { ...dateParams, include_tool_changes: true });
  const anomalies = useApi<{ rows: Anomaly[] }>(`/machines/${id}/anomalies`);
  const [metric, setMetric] = useState<Metric>("temp_diff_k");

  if (detail.error) return <ErrorState message={detail.error} onRetry={detail.reload} />;
  if (!detail.data) return <PageSkeleton />;
  const { machine: m, kpis: k, prediction: p } = detail.data;

  return (
    <div>
      <Link href={`/machines${q}`} className="mb-2 inline-flex items-center gap-1 text-xs text-muted hover:text-ink"><ArrowLeft className="size-3" /> All machines</Link>
      <PageHeader
        title={`${m.code} · ${m.name}`}
        description={<span className="flex flex-wrap items-center gap-2">{m.machine_type} · {m.line.name} · {m.manufacturer} · commissioned {fmtDate(m.commissioned_on)} <StatusBadge status={m.status} /></span>}
      />

      {detail.data.open_maintenance && (
        <div role="status" className="mb-4 rounded-lg border border-maint/25 bg-maint-soft px-4 py-3 text-sm text-ink-2">
          <span className="font-medium text-ink">Open maintenance job:</span> {detail.data.open_maintenance.description} — started {fmtDateTime(detail.data.open_maintenance.started_at)}
          {detail.data.open_maintenance.technician && ` (${detail.data.open_maintenance.technician})`}.
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <KpiCard label="OEE" value={fmtPct(k.oee)} info={INFO.oee} sub={`A ${fmtPct(k.availability, 0)} · P ${fmtPct(k.performance, 0)} · Q ${fmtPct(k.quality, 0)}`} />
        <KpiCard label="Utilization" value={fmtPct(k.utilization)} info="Run time ÷ planned production time for this machine in the selected period." sub={`${fmtMinutes(k.downtime_minutes)} downtime`} />
        <KpiCard label="Output" value={fmtInt(k.actual_units)} info={INFO.output} sub={`${fmtPct(k.target_achievement)} of target`} />
        <KpiCard label="Operating hours" value={fmtInt(m.operating_hours)} info="Estimated lifetime run hours (commissioning date plus recorded run time)." sub={`Ideal cycle ${fmtNum(m.ideal_cycle_time_sec, 0)} s · ${fmtNum(m.rated_power_kw, 0)} kW`} />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card>
          <CardHeader title="Failure risk" description="Highest score in the last 3 shift snapshots" info="Risk score from the failure classifier trained on AI4I 2020. The highest of the last three per-shift synthetic snapshots is used, which is also what sets machine status. A score is not a confirmed failure." />
          <CardBody>
            {!p ? <p className="text-sm text-muted">No prediction available. Run model scoring.</p> : (
              <div>
                <div className="flex items-center gap-3">
                  <span className="tabular text-3xl font-semibold text-ink">{fmtPct(p.probability, 0)}</span>
                  <RiskBadge level={p.risk_level} />
                </div>
                <p className="mt-1 text-xs text-muted">{fmtDateTime(p.predicted_at)} · {titleCase(p.model.algorithm)} v{p.model.version}</p>
                <div className="mt-4 rounded-md border border-border bg-subtle/50 px-3 py-2.5 text-[13px] text-ink-2">
                  <p className="mb-0.5 text-[11px] font-semibold tracking-wide text-muted uppercase">Recommended action</p>
                  {p.recommended_action}
                </div>
                <p className="mt-4 mb-2 text-xs font-medium text-muted">Contributing factors</p>
                <RiskFactors factors={p.contributing_factors} />
              </div>
            )}
          </CardBody>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title="Condition history" description="Synthetic per-shift snapshots" info={METRICS[metric].info}
            actions={<Segmented label="Condition metric" value={metric} onChange={setMetric} options={(Object.keys(METRICS) as Metric[]).map((key) => ({ value: key, label: METRICS[key].label }))} />} />
          <CardBody>
            {readings.error ? <ErrorState message={readings.error} onRetry={readings.reload} /> : !readings.data ? <ChartSkeleton height={280} /> : readings.data.rows.length === 0 ? (
              <p className="py-10 text-center text-sm text-muted">No readings in this period (machine may be under maintenance).</p>
            ) : (
              <TimeSeriesChart ariaLabel={`${METRICS[metric].label} over time`} data={readings.data.rows as unknown as Record<string, unknown>[]} xKey="recorded_at" height={280}
                series={[{ key: metric, label: METRICS[metric].label, color: metric === "risk_probability" ? SERIES[1] : SERIES[0] }]}
                yFormat={(v) => metric === "risk_probability" ? fmtPct(v, 0) : fmtNum(v, 1)} tooltipFormat={(v) => METRICS[metric].fmt(v)} yDomain={metric === "risk_probability" ? [0, 1] : ["auto", "auto"]}
                reference={metric === "temp_diff_k" ? { y: 8.6, label: "8.6 K" } : undefined} />
            )}
          </CardBody>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Daily performance" description="OEE and availability for this machine" info={INFO.oee} />
        <CardBody>
          <TimeSeriesChart ariaLabel="Machine OEE and availability over time" data={detail.data.performance_trend as unknown as Record<string, unknown>[]} height={220}
            series={[{ key: "oee", label: "OEE", color: SERIES[0] }, { key: "availability", label: "Availability", color: SERIES[1] }, { key: "quality", label: "Quality", color: NEUTRAL, dashed: true }]}
            yFormat={(v) => fmtPct(v, 0)} tooltipFormat={(v) => fmtPct(v)} yDomain={["auto", 1]} />
        </CardBody>
      </Card>

      <Card className="mt-4">
        <Tabs defaultValue="events" className="px-5 pt-2 pb-5">
          <TabsList>
            <TabsTrigger value="events">Event history</TabsTrigger>
            <TabsTrigger value="maintenance">Maintenance records</TabsTrigger>
            <TabsTrigger value="anomalies">Anomalies ({anomalies.data?.rows.length ?? 0})</TabsTrigger>
          </TabsList>
          <TabsContent value="events">
            {!events.data ? <ChartSkeleton height={160} /> : events.data.rows.length === 0 ? <p className="text-sm text-muted">No events in this period.</p> : (
              <Table><THead><Tr><Th>Time</Th><Th>Type</Th><Th>Severity</Th><Th>Status change</Th><Th>Details</Th><Th>Source</Th></Tr></THead>
                <TBody>{events.data.rows.map((e) => (
                  <Tr key={e.id}><Td className="tabular text-xs whitespace-nowrap">{fmtDateTime(e.occurred_at)}</Td><Td className="text-xs">{titleCase(e.event_type)}</Td>
                    <Td><SeverityBadge severity={e.severity} /></Td><Td className="text-xs whitespace-nowrap">{e.from_status && e.to_status ? `${titleCase(e.from_status)} → ${titleCase(e.to_status)}` : "—"}</Td>
                    <Td className="min-w-72 text-xs">{e.message}</Td><Td><SourceBadge source={e.source} /></Td></Tr>
                ))}</TBody></Table>
            )}
          </TabsContent>
          <TabsContent value="maintenance">
            {!maint.data ? <ChartSkeleton height={160} /> : (
              <>
                <div className="mb-4 flex flex-wrap gap-2">
                  {maint.data.totals.map((t) => <Badge key={t.maintenance_type} tone="outline">{titleCase(t.maintenance_type)}: {t.count} jobs · {fmtMinutes(t.downtime_minutes)}</Badge>)}
                </div>
                {maint.data.rows.length === 0 ? <p className="text-sm text-muted">No maintenance in this period.</p> : (
                  <Table><THead><Tr><Th>Started</Th><Th>Type</Th><Th>Description</Th><Th className="text-right">Downtime</Th><Th>Technician</Th><Th className="text-right">Cost</Th></Tr></THead>
                    <TBody>{maint.data.rows.map((r) => (
                      <Tr key={r.id}><Td className="tabular text-xs whitespace-nowrap">{fmtDateTime(r.started_at)}</Td><Td><Badge tone={r.maintenance_type === "corrective" ? "crit" : r.maintenance_type === "preventive" ? "accent" : "neutral"}>{titleCase(r.maintenance_type)}</Badge></Td>
                        <Td className="min-w-64 text-xs">{r.description}{!r.ended_at && <Badge tone="maint" className="ml-2">In progress</Badge>}</Td><Td className="tabular text-right text-xs">{fmtMinutes(r.downtime_minutes)}</Td>
                        <Td className="text-xs">{r.technician ?? "—"}</Td><Td className="tabular text-right text-xs">{fmtMoney(r.cost)}</Td></Tr>
                    ))}</TBody></Table>
                )}
              </>
            )}
          </TabsContent>
          <TabsContent value="anomalies">
            {!anomalies.data ? <ChartSkeleton height={160} /> : anomalies.data.rows.length === 0 ? <p className="text-sm text-muted">No anomalies detected for this machine.</p> : (
              <ul className="divide-y divide-border">
                {anomalies.data.rows.map((a) => (
                  <li key={a.id} className="py-3">
                    <div className="flex flex-wrap items-center gap-2 text-xs"><SeverityBadge severity={a.severity} /><Badge tone="outline">{titleCase(a.domain)}</Badge><span className="tabular text-muted">{fmtDateTime(a.observed_at)}</span></div>
                    <p className="mt-1 text-[13px] text-ink-2">{a.explanation}</p>
                  </li>
                ))}
              </ul>
            )}
          </TabsContent>
        </Tabs>
      </Card>
      <DataNote>{readings.data?.note ?? "Condition readings are synthetic."} Status changes marked “Model” were derived by the scoring job.</DataNote>
    </div>
  );
}
