"use client";

import { FileSpreadsheet, FileText, Table2 } from "lucide-react";

import { ExportButton } from "@/components/shared/export-button";
import { DataNote, InsightList, PageHeader } from "@/components/shared/page-header";
import { ErrorState, PageSkeleton } from "@/components/shared/states";
import { RiskBadge, StatusBadge } from "@/components/shared/status";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { useApi } from "@/hooks/use-api";
import { fmtChange, fmtDate, fmtDateTime, fmtInt, fmtMinutes, fmtMoney, fmtNum, fmtPct, titleCase } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import type { MachineStatus, RiskLevel } from "@/types/api";

interface Kpi { metric: string; current: number | null; previous: number | null; change: number | null; format: string }
interface LineRow { key: string; code: string; label: string; actual_units: number; target_achievement: number; oee: number; availability: number; downtime_minutes: number; defect_rate: number }
interface Report {
  organization: string; generated_at: string; period: { start: string; end: string; days: number; previous_start: string; previous_end: string };
  kpis: Kpi[]; by_line: LineRow[]; by_machine: LineRow[]; downtime: { reason: string; minutes: number; shifts: number; share: number }[];
  maintenance: { type: string; jobs: number; downtime_minutes: number; cost: number }[]; anomalies: { domain: string; count: number }[];
  risks: { machine: string; name: string; status: MachineStatus; risk_level: RiskLevel; probability: number; recommended_action: string }[];
  insights: string[]; quality_insights: { text: string }[]; data_note: string;
}

function fmtKpi(v: number | null, f: string) {
  if (v == null) return "—";
  if (f === "pct") return fmtPct(v);
  if (f === "pct2") return fmtPct(v, 2);
  if (f === "int") return fmtInt(v);
  return fmtNum(v, f === "f3" ? 3 : 1);
}

export function ReportsPage() {
  const { params } = useFilters();
  const { data, error, reload } = useApi<Report>("/reports/summary", params);

  return (
    <div>
      <PageHeader title="Reports & insights" description="A period summary of production, quality, energy, maintenance and risk — the same content as the exported reports. Downloads use the filters selected above." />
      {error ? <ErrorState message={error} onRetry={reload} /> : !data ? <PageSkeleton /> : (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-3">
            <FormatCard icon={<FileText />} title="PDF report" text="Printable summary with KPIs, line table, downtime, maintenance, risks and data notes."
              action={<ExportButton path="/reports/export" params={params} format="pdf" label="Download PDF" />} />
            <FormatCard icon={<FileSpreadsheet />} title="Excel workbook" text="One sheet per section, including machine-level detail, for further analysis."
              action={<ExportButton path="/reports/export" params={params} format="xlsx" label="Download Excel" />} />
            <FormatCard icon={<Table2 />} title="CSV (KPIs)" text="Headline KPIs with previous-period comparison, for import into other tools."
              action={<ExportButton path="/reports/export" params={params} format="csv" label="Download CSV" />} />
          </div>

          <Card>
            <CardHeader title={`${data.organization} — operations summary`} description={`${fmtDate(data.period.start)} – ${fmtDate(data.period.end)} (${data.period.days} days) vs ${fmtDate(data.period.previous_start)} – ${fmtDate(data.period.previous_end)} · generated ${fmtDateTime(data.generated_at)}`} />
            <CardBody className="grid gap-6 lg:grid-cols-2">
              <Table>
                <THead><Tr><Th>Metric</Th><Th className="text-right">Current</Th><Th className="text-right">Previous</Th><Th className="text-right">Change</Th></Tr></THead>
                <TBody>{data.kpis.map((k) => (
                  <Tr key={k.metric}><Td className="text-xs">{k.metric}</Td><Td className="tabular text-right text-xs font-medium text-ink">{fmtKpi(k.current, k.format)}</Td>
                    <Td className="tabular text-right text-xs">{fmtKpi(k.previous, k.format)}</Td>
                    <Td className="tabular text-right text-xs">{k.format.startsWith("pct") && k.current != null && k.previous != null ? `${((k.current - k.previous) * 100 >= 0 ? "+" : "")}${((k.current - k.previous) * 100).toFixed(1)} pts` : fmtChange(k.change)}</Td></Tr>
                ))}</TBody>
              </Table>
              <div>
                <p className="mb-2 text-[11px] font-semibold tracking-wide text-muted uppercase">Key findings</p>
                <InsightList items={[...data.insights, ...data.quality_insights.slice(0, 3).map((q) => q.text)]} />
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Performance by line" />
            <Table>
              <THead><Tr><Th>Line</Th><Th className="text-right">Output</Th><Th className="text-right">Target ach.</Th><Th className="text-right">OEE</Th><Th className="text-right">Availability</Th><Th className="text-right">Downtime</Th><Th className="text-right">Defect rate</Th></Tr></THead>
              <TBody>{data.by_line.map((l) => (
                <Tr key={l.key}><Td className="font-medium text-ink">{l.label}</Td><Td className="tabular text-right">{fmtInt(l.actual_units)}</Td><Td className="tabular text-right">{fmtPct(l.target_achievement)}</Td>
                  <Td className="tabular text-right font-medium text-ink">{fmtPct(l.oee)}</Td><Td className="tabular text-right">{fmtPct(l.availability)}</Td><Td className="tabular text-right">{fmtMinutes(l.downtime_minutes)}</Td><Td className="tabular text-right">{fmtPct(l.defect_rate, 2)}</Td></Tr>
              ))}</TBody>
            </Table>
          </Card>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card>
              <CardHeader title="Downtime by reason" />
              <Table><THead><Tr><Th>Reason</Th><Th className="text-right">Time</Th><Th className="text-right">Share</Th></Tr></THead>
                <TBody>{data.downtime.map((d) => <Tr key={d.reason}><Td className="text-xs">{titleCase(d.reason)}</Td><Td className="tabular text-right text-xs">{fmtMinutes(d.minutes)}</Td><Td className="tabular text-right text-xs">{fmtPct(d.share)}</Td></Tr>)}</TBody></Table>
            </Card>
            <Card>
              <CardHeader title="Maintenance" />
              <Table><THead><Tr><Th>Type</Th><Th className="text-right">Jobs</Th><Th className="text-right">Downtime</Th><Th className="text-right">Cost</Th></Tr></THead>
                <TBody>{data.maintenance.map((m) => <Tr key={m.type}><Td className="text-xs">{titleCase(m.type)}</Td><Td className="tabular text-right text-xs">{m.jobs}</Td><Td className="tabular text-right text-xs">{fmtMinutes(m.downtime_minutes)}</Td><Td className="tabular text-right text-xs">{fmtMoney(m.cost)}</Td></Tr>)}</TBody></Table>
            </Card>
            <Card>
              <CardHeader title="Anomalies detected" />
              <Table><THead><Tr><Th>Domain</Th><Th className="text-right">Count</Th></Tr></THead>
                <TBody>{data.anomalies.map((a) => <Tr key={a.domain}><Td className="text-xs">{titleCase(a.domain)}</Td><Td className="tabular text-right text-xs">{a.count}</Td></Tr>)}</TBody></Table>
            </Card>
          </div>

          <Card>
            <CardHeader title="Machines needing attention" description="Current failure risk and status" />
            {data.risks.length === 0 ? <CardBody><p className="text-sm text-muted">No machines at elevated risk.</p></CardBody> : (
              <Table><THead><Tr><Th>Machine</Th><Th>Status</Th><Th>Risk</Th><Th className="text-right">Score</Th><Th>Recommended action</Th></Tr></THead>
                <TBody>{data.risks.map((r) => (
                  <Tr key={r.machine}><Td className="font-medium whitespace-nowrap text-ink">{r.machine} · {r.name}</Td><Td><StatusBadge status={r.status} /></Td><Td><RiskBadge level={r.risk_level} /></Td>
                    <Td className="tabular text-right">{fmtPct(r.probability, 0)}</Td><Td className="min-w-80 text-xs">{r.recommended_action}</Td></Tr>
                ))}</TBody></Table>
            )}
          </Card>
          <DataNote>{data.data_note}</DataNote>
        </div>
      )}
    </div>
  );
}

function FormatCard({ icon, title, text, action }: { icon: React.ReactNode; title: string; text: string; action: React.ReactNode }) {
  return (
    <Card className="flex flex-col p-5">
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-md bg-accent-soft text-accent [&_svg]:size-4.5" aria-hidden>{icon}</span>
        <div className="min-w-0">
          <h2 className="text-sm font-medium text-ink">{title}</h2>
          <p className="mt-1 text-xs leading-relaxed text-muted">{text}</p>
        </div>
      </div>
      <div className="mt-auto pt-4">{action}</div>
    </Card>
  );
}
