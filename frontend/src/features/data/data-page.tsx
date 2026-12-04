"use client";

import { CheckCircle2, FileUp, Loader2, Trash2, UploadCloud, XCircle } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { ExportButton } from "@/components/shared/export-button";
import { DataNote, PageHeader } from "@/components/shared/page-header";
import { ErrorState, PageSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDateTime, fmtInt, titleCase } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import { cn } from "@/lib/utils";
import type { EntitySchema, ImportRecord, ImportValidation } from "@/types/api";

const STATUS_TONE: Record<string, "ok" | "accent" | "crit" | "neutral" | "warn"> = { committed: "ok", validated: "accent", failed: "crit", discarded: "neutral" };
const ACCEPT = ".csv,.xlsx";
const TYPE_LABEL: Record<string, string> = { str: "text", int: "whole number", float: "number", date: "date (YYYY-MM-DD)", datetime: "date-time (ISO 8601)" };

export function DataPage() {
  const { can } = useAuth();
  const { params } = useFilters();
  const canImport = can("admin", "analyst");
  const entities = useApi<{ rows: EntitySchema[] }>("/data/entities");
  const history = useApi<{ rows: ImportRecord[] }>("/data/imports");
  const [entity, setEntity] = useState("production");
  const [file, setFile] = useState<File | null>(null);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState<"validate" | "commit" | "discard" | null>(null);
  const [result, setResult] = useState<ImportValidation | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const schema = useMemo(() => entities.data?.rows.find((e) => e.key === entity), [entities.data, entity]);

  function pick(f: File | undefined | null) {
    setResult(null);
    setUploadError(null);
    if (!f) return setFile(null);
    if (!/\.(csv|xlsx)$/i.test(f.name)) { setFile(null); setUploadError("Only .csv and .xlsx files are supported."); return; }
    if (f.size > 10 * 1024 * 1024) { setFile(null); setUploadError("File is larger than 10 MB."); return; }
    setFile(f);
  }

  async function validate() {
    if (!file) return;
    setBusy("validate"); setUploadError(null);
    const body = new FormData();
    body.append("entity", entity);
    body.append("file", file);
    try {
      const { data } = await api.post<ImportValidation>("/data/imports/validate", body);
      setResult(data);
      history.reload();
    } catch (e) {
      setUploadError(errorMessage(e));
    } finally { setBusy(null); }
  }

  async function act(kind: "commit" | "discard") {
    if (!result) return;
    setBusy(kind);
    try {
      const { data } = await api.post<ImportRecord>(`/data/imports/${result.id}/${kind}`);
      toast.success(kind === "commit" ? `${fmtInt(data.rows_inserted)} rows added` : "Import discarded");
      setResult(null); setFile(null);
      if (inputRef.current) inputRef.current.value = "";
      history.reload();
    } catch (e) {
      toast.error(errorMessage(e));
    } finally { setBusy(null); }
  }

  if (entities.error) return <ErrorState message={entities.error} onRetry={entities.reload} />;
  if (!entities.data) return <PageSkeleton />;

  return (
    <div>
      <PageHeader title="Data management" description="Import operational records from CSV or Excel, review validation results before anything is saved, and export stored data." />
      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Import data" description={canImport ? "Files are validated and staged first; nothing is written until you confirm." : "Your role can view and export data. Imports require the analyst or admin role."} />
          <CardBody className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-[240px_1fr] sm:items-end">
              <div>
                <Label htmlFor="entity">Dataset</Label>
                <Select id="entity" value={entity} onChange={(e) => { setEntity(e.target.value); setResult(null); }}>
                  {entities.data.rows.map((e) => <option key={e.key} value={e.key}>{e.label}</option>)}
                </Select>
              </div>
              <div className="flex flex-wrap gap-2">
                <ExportButton path={`/data/templates/${entity}`} params={{}} format="csv" label="CSV template" />
                <ExportButton path={`/data/templates/${entity}`} params={{}} format="xlsx" label="Excel template + guide" />
              </div>
            </div>
            {schema && <p className="text-xs text-muted">{schema.description} Rows are unique by <span className="font-medium text-ink-2">{schema.unique_key.join(" + ")}</span>; existing rows are reported as duplicates and skipped.</p>}

            {canImport && (
              <>
                <label
                  htmlFor="file"
                  onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
                  onDragLeave={() => setDrag(false)}
                  onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
                  className={cn("flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-border-strong px-6 py-8 text-center transition-colors hover:bg-subtle/50", drag && "border-accent bg-accent-soft/40")}
                >
                  <UploadCloud className="size-6 text-faint" aria-hidden />
                  <span className="mt-2 text-sm font-medium text-ink">{file ? file.name : "Drop a file here or click to browse"}</span>
                  <span className="mt-0.5 text-xs text-muted">{file ? (file.size < 1024 ? `${file.size} bytes` : `${fmtInt(file.size / 1024)} KB`) : "CSV or XLSX, up to 10 MB"}</span>
                  <input ref={inputRef} id="file" type="file" accept={ACCEPT} className="sr-only" onChange={(e) => pick(e.target.files?.[0])} />
                </label>
                {uploadError && <p role="alert" className="text-sm text-crit">{uploadError}</p>}
                <Button variant="primary" onClick={validate} disabled={!file || busy !== null}>{busy === "validate" ? <Loader2 className="animate-spin" /> : <FileUp />}Validate file</Button>
              </>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Expected columns" description={schema?.label} />
          <div className="max-h-[420px] overflow-y-auto">
            <Table>
              <THead><Tr><Th>Column</Th><Th>Rule</Th></Tr></THead>
              <TBody>{schema?.columns.map((c) => (
                <Tr key={c.name}>
                  <Td className="align-top"><code className="text-xs text-ink">{c.name}</code>{c.required && <span className="ml-1 text-crit" aria-label="required">*</span>}</Td>
                  <Td className="text-xs">{TYPE_LABEL[c.type] ?? c.type}{c.choices.length ? `: ${c.choices.join(", ")}` : c.min != null && c.max != null ? ` (${c.min}–${c.max})` : ""}<p className="text-[11px] text-muted">{c.description}</p></Td>
                </Tr>
              ))}</TBody>
            </Table>
          </div>
        </Card>
      </div>

      {result && <ValidationView r={result} busy={busy} onCommit={() => act("commit")} onDiscard={() => act("discard")} />}

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Import history" />
          {history.error ? <CardBody><ErrorState message={history.error} onRetry={history.reload} /></CardBody> : !history.data ? <CardBody><p className="text-sm text-muted">Loading…</p></CardBody> : history.data.rows.length === 0 ? (
            <CardBody><p className="text-sm text-muted">No imports yet. The demo data was loaded by the seed script.</p></CardBody>
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <THead><Tr><Th>When</Th><Th>Dataset</Th><Th>File</Th><Th>Status</Th><Th className="text-right">Rows</Th><Th className="text-right">Valid</Th><Th className="text-right">Invalid</Th><Th className="text-right">Duplicates</Th><Th className="text-right">Inserted</Th><Th>By</Th></Tr></THead>
                <TBody>{history.data.rows.map((h) => (
                  <Tr key={h.id}><Td className="tabular text-xs whitespace-nowrap">{fmtDateTime(h.created_at)}</Td><Td className="text-xs">{titleCase(h.entity)}</Td><Td className="max-w-48 truncate text-xs" title={h.filename}>{h.filename}</Td>
                    <Td><Badge tone={STATUS_TONE[h.status] ?? "neutral"}>{titleCase(h.status)}</Badge></Td>
                    <Td className="tabular text-right text-xs">{fmtInt(h.rows_total)}</Td><Td className="tabular text-right text-xs">{fmtInt(h.rows_valid)}</Td><Td className="tabular text-right text-xs">{fmtInt(h.rows_invalid)}</Td>
                    <Td className="tabular text-right text-xs">{fmtInt(h.rows_duplicate)}</Td><Td className="tabular text-right text-xs">{fmtInt(h.rows_inserted)}</Td><Td className="text-xs">{h.user ?? "—"}</Td></Tr>
                ))}</TBody>
              </Table>
            </div>
          )}
        </Card>
        <Card>
          <CardHeader title="Export stored data" description={`Uses the selected date range (${params.start} – ${params.end})`} />
          <CardBody className="space-y-3">
            {entities.data.rows.map((e) => (
              <div key={e.key} className="flex items-center justify-between gap-2">
                <span className="text-[13px] text-ink-2">{e.label}</span>
                <div className="flex gap-1.5">
                  <ExportButton path={`/data/export/${e.key}`} params={{ start: params.start, end: params.end }} format="csv" />
                  <ExportButton path={`/data/export/${e.key}`} params={{ start: params.start, end: params.end }} format="xlsx" label="Excel" />
                </div>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>
      <DataNote>Imported rows feed the dashboards immediately. Failure-risk scores and anomalies are recomputed when an admin re-runs scoring (Predictive maintenance page).</DataNote>
    </div>
  );
}

function ValidationView({ r, busy, onCommit, onDiscard }: { r: ImportValidation; busy: string | null; onCommit: () => void; onDiscard: () => void }) {
  const cols = r.preview.length ? Object.keys(r.preview[0]) : [];
  const missing = Object.entries(r.missing_by_column).filter(([, n]) => n > 0);
  const canCommit = r.status === "validated" && r.rows_valid > 0;
  return (
    <Card className="mt-4">
      <CardHeader title={`Validation: ${r.filename}`} description={r.message ?? undefined}
        actions={r.status === "validated" && <div className="flex gap-2">
          <Button variant="ghost" onClick={onDiscard} disabled={busy !== null}>{busy === "discard" ? <Loader2 className="animate-spin" /> : <Trash2 />}Discard</Button>
          <Button variant="primary" onClick={onCommit} disabled={!canCommit || busy !== null}>{busy === "commit" ? <Loader2 className="animate-spin" /> : <CheckCircle2 />}Import {fmtInt(r.rows_valid)} valid {r.rows_valid === 1 ? "row" : "rows"}</Button>
        </div>} />
      <CardBody className="space-y-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Rows in file" value={r.rows_total} />
          <Stat label="Valid" value={r.rows_valid} tone="ok" />
          <Stat label="Invalid (skipped)" value={r.rows_invalid} tone={r.rows_invalid ? "crit" : undefined} />
          <Stat label="Duplicates (skipped)" value={r.rows_duplicate} tone={r.rows_duplicate ? "warn" : undefined} />
        </div>
        {r.status === "failed" && <p role="alert" className="flex items-center gap-2 text-sm text-crit"><XCircle className="size-4" /> No rows can be imported. Fix the errors below and upload again.</p>}
        {r.unknown_columns.length > 0 && <p className="text-xs text-warn">Ignored unknown columns: {r.unknown_columns.join(", ")}</p>}
        {missing.length > 0 && <p className="text-xs text-muted">Missing values: {missing.map(([c, n]) => `${c} (${n})`).join(", ")}</p>}
        {r.errors.length > 0 && (
          <div>
            <p className="mb-1.5 text-xs font-medium text-ink">Row errors{r.errors_truncated && " (first 200 shown)"}</p>
            <div className="max-h-56 overflow-y-auto rounded-md border border-border">
              <Table><THead><Tr><Th className="text-right">Row</Th><Th>Column</Th><Th>Problem</Th></Tr></THead>
                <TBody>{r.errors.map((e, i) => <Tr key={i}><Td className="tabular text-right text-xs">{e.row}</Td><Td><code className="text-xs">{e.column}</code></Td><Td className="text-xs">{e.message}</Td></Tr>)}</TBody></Table>
            </div>
          </div>
        )}
        {r.duplicates.length > 0 && (
          <p className="text-xs text-muted">Duplicate rows: {r.duplicates.slice(0, 10).map((d) => `row ${d.row} (${d.reason})`).join("; ")}{r.duplicates.length > 10 && "…"}</p>
        )}
        {cols.length > 0 && (
          <div>
            <p className="mb-1.5 text-xs font-medium text-ink">Preview (first {r.preview.length} rows as parsed)</p>
            <div className="overflow-x-auto rounded-md border border-border">
              <Table><THead><Tr>{cols.map((c) => <Th key={c}>{c}</Th>)}</Tr></THead>
                <TBody>{r.preview.map((row, i) => <Tr key={i}>{cols.map((c) => <Td key={c} className="text-xs whitespace-nowrap">{row[c] == null ? <span className="text-faint">—</span> : String(row[c])}</Td>)}</Tr>)}</TBody></Table>
            </div>
          </div>
        )}
      </CardBody>
    </Card>
  );
}

function Stat({ label, value, tone }: { label: string; value: number; tone?: "ok" | "crit" | "warn" }) {
  return (
    <div className="rounded-md border border-border px-3 py-2">
      <p className="text-[11px] text-muted">{label}</p>
      <p className={cn("tabular text-lg font-semibold text-ink", tone === "ok" && "text-ok", tone === "crit" && "text-crit", tone === "warn" && "text-warn")}>{fmtInt(value)}</p>
    </div>
  );
}
