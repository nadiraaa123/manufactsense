"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { SERIES } from "@/components/charts/chart-theme";
import { TimeSeriesChart } from "@/components/charts/time-series";
import { ChartSkeleton, ErrorState } from "@/components/shared/states";
import { SeverityBadge } from "@/components/shared/status";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDateTime, fmtInt, fmtNum, titleCase } from "@/lib/format";
import { useFilterQuery, useFilters } from "@/lib/filters";
import { cn } from "@/lib/utils";
import type { Anomaly, AnomalyResponse } from "@/types/api";

const DOMAINS = ["condition", "production", "downtime", "energy", "quality"];
const STATUS_TONE: Record<string, "outline" | "accent" | "ok" | "neutral"> = { open: "outline", acknowledged: "accent", resolved: "ok", dismissed: "neutral" };

export function AnomaliesPanel() {
  const { params } = useFilters();
  const q = useFilterQuery();
  const { can } = useAuth();
  const [domain, setDomain] = useState("");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const query = useMemo(() => ({ ...params, domain: domain || undefined, severity: severity || undefined, status: status || undefined, page, page_size: 25 }), [params, domain, severity, status, page]);
  const { data, error, reload } = useApi<AnomalyResponse>("/anomalies", query);
  const canTriage = can("admin", "analyst");

  const summary = useMemo(() => {
    const by: Record<string, Record<string, number>> = {};
    data?.counts.forEach((c) => { by[c.domain] ??= {}; by[c.domain][c.severity] = c.count; });
    return by;
  }, [data]);

  async function setAnomalyStatus(a: Anomaly, next: string) {
    try {
      await api.patch(`/anomalies/${a.id}`, { status: next });
      toast.success(`Marked ${next}`);
      reload();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  if (error) return <ErrorState message={error} onRetry={reload} />;
  return (
    <div className="space-y-4">
      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Anomalies over time" description="Detected unusual observations per day, all domains" />
          <CardBody>
            {!data ? <ChartSkeleton height={180} /> : data.timeline.length === 0 ? <p className="py-8 text-center text-sm text-muted">No anomalies in this period.</p> : (
              <TimeSeriesChart ariaLabel="Anomalies per day" data={data.timeline} height={180} series={[{ key: "count", label: "Anomalies", color: SERIES[0], type: "bar" }]} yFormat={(v) => fmtInt(v)} />
            )}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="By domain" description="Count by severity (high · medium · low)" />
          <CardBody>
            <ul className="space-y-2 text-[13px]">
              {DOMAINS.map((d) => (
                <li key={d} className="flex items-center justify-between">
                  <span className="text-ink-2">{titleCase(d)}</span>
                  <span className="tabular text-xs text-muted">
                    <span className="font-medium text-crit">{summary[d]?.high ?? 0}</span> · <span className="font-medium text-warn">{summary[d]?.medium ?? 0}</span> · {summary[d]?.low ?? 0}
                  </span>
                </li>
              ))}
            </ul>
          </CardBody>
        </Card>
      </div>

      <Card>
        <div className="flex flex-col gap-3 border-b border-border px-5 py-3 sm:flex-row sm:items-end">
          <Filter id="a-domain" label="Domain" value={domain} onChange={(v) => { setDomain(v); setPage(1); }} options={DOMAINS} />
          <Filter id="a-severity" label="Severity" value={severity} onChange={(v) => { setSeverity(v); setPage(1); }} options={["high", "medium", "low"]} />
          <Filter id="a-status" label="Status" value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={["open", "acknowledged", "resolved", "dismissed"]} />
          <p className="text-xs text-muted sm:ml-auto">{data ? `${fmtInt(data.total)} anomalies` : "…"}</p>
        </div>
        {!data ? <CardBody><ChartSkeleton height={240} /></CardBody> : data.rows.length === 0 ? (
          <CardBody><p className="py-6 text-center text-sm text-muted">No anomalies match these filters.</p></CardBody>
        ) : (
          <ul className="divide-y divide-border">
            {data.rows.map((a) => {
              const expanded = open === a.id;
              return (
                <li key={a.id} className="px-5 py-3">
                  <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
                    <button type="button" className="flex flex-1 items-start gap-3 text-left" aria-expanded={expanded} onClick={() => setOpen(expanded ? null : a.id)}>
                      <ChevronDown className={cn("mt-0.5 size-4 shrink-0 text-faint transition-transform", expanded && "rotate-180")} />
                      <span className="flex-1">
                        <span className="flex flex-wrap items-center gap-2 text-xs">
                          <SeverityBadge severity={a.severity} />
                          <Badge tone="outline">{titleCase(a.domain)}</Badge>
                          <span className="font-medium text-ink">{a.machine_code} · {a.machine_name}</span>
                          <span className="tabular text-muted">{fmtDateTime(a.observed_at)}</span>
                          <Badge tone={STATUS_TONE[a.status] ?? "outline"}>{titleCase(a.status)}</Badge>
                        </span>
                        <span className="mt-1 block text-[13px] text-ink-2">{a.explanation}</span>
                      </span>
                    </button>
                    {canTriage && a.status === "open" && (
                      <div className="flex gap-2 pl-7 md:pl-0">
                        <Button size="sm" onClick={() => setAnomalyStatus(a, "acknowledged")}>Acknowledge</Button>
                        <Button size="sm" variant="ghost" onClick={() => setAnomalyStatus(a, "dismissed")}>Dismiss</Button>
                      </div>
                    )}
                    {canTriage && a.status === "acknowledged" && (
                      <div className="flex gap-2 pl-7 md:pl-0"><Button size="sm" onClick={() => setAnomalyStatus(a, "resolved")}>Mark resolved</Button></div>
                    )}
                  </div>
                  {expanded && (
                    <div className="mt-3 ml-7 grid gap-4 rounded-md border border-border bg-subtle/40 p-3 md:grid-cols-2">
                      <div>
                        <p className="mb-1.5 text-[11px] font-semibold tracking-wide text-muted uppercase">Observed vs machine baseline</p>
                        <table className="w-full text-xs">
                          <thead><tr className="text-muted"><th className="py-1 text-left font-medium">Variable</th><th className="text-right font-medium">Value</th><th className="text-right font-medium">Baseline</th><th className="text-right font-medium">Robust z</th></tr></thead>
                          <tbody>{Object.entries(a.features.values).map(([k, v]) => (
                            <tr key={k} className={cn(a.features.drivers.includes(k) && "font-medium text-ink")}>
                              <td className="py-0.5">{titleCase(k)}</td><td className="tabular text-right">{fmtNum(v.value)}</td><td className="tabular text-right">{fmtNum(v.baseline)}</td>
                              <td className={cn("tabular text-right", Math.abs(v.z) >= 4 && "text-crit")}>{v.z > 0 ? "+" : ""}{fmtNum(v.z)}</td>
                            </tr>
                          ))}</tbody>
                        </table>
                      </div>
                      <div className="text-[13px]">
                        <p className="mb-1.5 text-[11px] font-semibold tracking-wide text-muted uppercase">Suggested investigation</p>
                        <p className="text-ink-2">{a.features.investigation}</p>
                        <p className="mt-2 text-xs text-muted">Isolation Forest score {fmtNum(a.anomaly_score, 3)} (more negative = more unusual).</p>
                        <Link href={`/machines/${a.machine_id}${q}`} className="mt-2 inline-block text-xs font-medium text-accent hover:underline">Open machine →</Link>
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        {data && data.total > data.page_size && (
          <div className="flex items-center justify-between border-t border-border px-5 py-3 text-xs text-muted">
            <span>Page {data.page} of {Math.ceil(data.total / data.page_size)}</span>
            <div className="flex gap-2">
              <Button size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <Button size="sm" disabled={page * data.page_size >= data.total} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          </div>
        )}
      </Card>

      {data && (
        <Card>
          <CardHeader title="How anomalies are detected" description={data.method.algorithm} />
          <CardBody className="grid gap-4 text-[13px] text-ink-2 md:grid-cols-2">
            <div className="space-y-2">
              <p><span className="font-medium text-ink">Normalisation:</span> {data.method.normalisation}</p>
              <p><span className="font-medium text-ink">Severity:</span> {data.method.severity}</p>
              <ul className="list-disc space-y-1 pl-5 text-xs">{Object.entries(data.method.inputs).map(([k, v]) => <li key={k}><span className="font-medium">{titleCase(k)}:</span> {v}</li>)}</ul>
            </div>
            <div>
              <p className="mb-1 font-medium text-ink">Limitations</p>
              <ul className="list-disc space-y-1 pl-5 text-xs">{data.method.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
            </div>
          </CardBody>
        </Card>
      )}
    </div>
  );
}

function Filter({ id, label, value, onChange, options }: { id: string; label: string; value: string; onChange: (v: string) => void; options: string[] }) {
  return (
    <div className="sm:w-44">
      <Label htmlFor={id}>{label}</Label>
      <Select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">All</option>
        {options.map((o) => <option key={o} value={o}>{titleCase(o)}</option>)}
      </Select>
    </div>
  );
}
