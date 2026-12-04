"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { AXIS, NEUTRAL, SERIES } from "@/components/charts/chart-theme";
import { BarList } from "@/components/charts/bar-list";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { fmtDateTime, fmtFixed, fmtInt, fmtNum, fmtPct, titleCase } from "@/lib/format";
import type { EvalMetrics, ModelReport as Report } from "@/types/api";

const m3 = (v: number | undefined) => fmtFixed(v, 3);

function Confusion({ cm }: { cm: EvalMetrics["confusion_matrix"] }) {
  const cell = (label: string, v: number, tone: string) => (
    <div className={`rounded-md border border-border px-3 py-2.5 ${tone}`}>
      <p className="text-[11px] text-muted">{label}</p>
      <p className="tabular text-lg font-semibold text-ink">{fmtInt(v)}</p>
    </div>
  );
  return (
    <div>
      <div className="grid grid-cols-[auto_1fr_1fr] items-center gap-2 text-xs">
        <span />
        <span className="text-center text-muted">Predicted: no failure</span>
        <span className="text-center text-muted">Predicted: failure</span>
        <span className="text-right text-muted">Actual: no failure</span>
        {cell("True negatives", cm.tn, "bg-surface")}
        {cell("False alarms", cm.fp, "bg-warn-soft/60")}
        <span className="text-right text-muted">Actual: failure</span>
        {cell("Missed failures", cm.fn, "bg-crit-soft/60")}
        {cell("Caught failures", cm.tp, "bg-ok-soft/60")}
      </div>
    </div>
  );
}

export function ModelReport({ data }: { data: Report }) {
  const { active, report: r, comparison, curves } = data;
  const sel = comparison[r.selected_model];
  const test = sel?.test;
  const eda = r.eda;
  const pr = curves.pr.map(([recall, precision]) => ({ recall, precision }));
  const modelsInOrder = Object.entries(comparison).sort(([, a], [, b]) => b.cv.f2 - a.cv.f2);

  return (
    <div className="space-y-4">
      <div className="grid gap-4 xl:grid-cols-3">
        <Card>
          <CardHeader title="Active model" description={`${titleCase(active.algorithm)} · v${active.version}`} />
          <CardBody className="space-y-2 text-[13px]">
            <Row k="Trained" v={fmtDateTime(active.trained_at)} />
            <Row k="Dataset" v={`${r.dataset.name} · ${fmtInt(r.dataset.rows)} rows`} />
            <Row k="Train / test" v={`${fmtInt(r.dataset.train_rows)} / ${fmtInt(r.dataset.test_rows)} (${r.dataset.test_failures} test failures)`} />
            <Row k="Split" v={r.split.method} />
            <Row k="Decision threshold" v={fmtNum(active.decision_threshold, 3)} />
            <Row k="Selection rule" v={r.selection_rule} />
            <Row k="Excluded columns" v={r.excluded_columns.join(", ")} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Held-out test performance" description="At the tuned decision threshold" info="Recall is prioritised: a missed failure costs more than a false alarm. Threshold maximises F2 on out-of-fold training predictions, never on the test set." />
          <CardBody>
            {test && (
              <>
                <div className="mb-4 grid grid-cols-3 gap-3">
                  <Metric label="Recall" value={fmtPct(test.recall)} />
                  <Metric label="Precision" value={fmtPct(test.precision)} />
                  <Metric label="PR-AUC" value={m3(test.pr_auc)} />
                </div>
                <Confusion cm={test.confusion_matrix} />
              </>
            )}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Precision–recall curve" description="Test set, selected model" info="Each point is a possible threshold. Up-and-right is better. With 3.4% failures, PR is more informative than ROC." />
          <CardBody>
            <div role="img" aria-label="Precision recall curve" style={{ height: 220 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={pr} margin={{ top: 4, right: 8, bottom: 14, left: -12 }}>
                  <CartesianGrid vertical={false} />
                  <XAxis dataKey="recall" type="number" domain={[0, 1]} {...AXIS} tickFormatter={(v) => fmtPct(v, 0)} label={{ value: "Recall", position: "insideBottom", offset: -8, fontSize: 11, fill: "var(--color-muted)" }} />
                  <YAxis dataKey="precision" type="number" domain={[0, 1]} {...AXIS} tickFormatter={(v) => fmtPct(v, 0)} />
                  <Tooltip formatter={(v) => fmtPct(Number(v))} labelFormatter={(v) => `Recall ${fmtPct(Number(v))}`} />
                  <Line dataKey="precision" name="Precision" stroke={SERIES[0]} strokeWidth={2} dot={false} isAnimationActive={false} type="stepAfter" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader title="Model comparison" description="5-fold cross-validation on training data and held-out test results" info="'Raw only' variants use the five sensor inputs and product type without engineered physics features — a check on how much the engineered features (which mirror AI4I's generating rules) inflate scores." />
        <div className="overflow-x-auto">
          <Table>
            <THead><Tr><Th>Model</Th><Th>Features</Th><Th className="text-right">CV F2</Th><Th className="text-right">CV PR-AUC</Th><Th className="text-right">Test recall</Th><Th className="text-right">Test precision</Th><Th className="text-right">Test F1</Th><Th className="text-right">Test ROC-AUC</Th><Th className="text-right">Test PR-AUC</Th><Th className="text-right">Threshold</Th></Tr></THead>
            <TBody>
              {modelsInOrder.map(([key, c]) => (
                <Tr key={key} className={key === r.selected_model ? "bg-accent-soft/40" : undefined}>
                  <Td className="font-medium text-ink">{titleCase(c.algorithm)} {key === r.selected_model && <Badge tone="accent" className="ml-1">Selected</Badge>}</Td>
                  <Td className="text-xs">{c.feature_set === "raw_only" ? "Raw only" : "Raw + engineered"}</Td>
                  <Td className="tabular text-right">{m3(c.cv.f2)}</Td><Td className="tabular text-right">{m3(c.cv.pr_auc)}</Td>
                  <Td className="tabular text-right">{m3(c.test.recall)}</Td><Td className="tabular text-right">{m3(c.test.precision)}</Td>
                  <Td className="tabular text-right">{m3(c.test.f1)}</Td><Td className="tabular text-right">{m3(c.test.roc_auc)}</Td>
                  <Td className="tabular text-right">{m3(c.test.pr_auc)}</Td><Td className="tabular text-right">{m3(c.test.threshold)}</Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        </div>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader title="Feature importance" description="Permutation importance on the test set (drop in PR-AUC)" info="How much average precision falls when a feature's values are shuffled. Global importance — per-machine explanations use occlusion instead." />
          <CardBody>
            <BarList ariaLabel="Feature importance" data={r.feature_importance.map((f) => ({ label: f.label, value: f.importance }))} valueLabel="Importance" format={(v) => fmtNum(v, 3)} labelWidth={200} color={NEUTRAL} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Exploratory data analysis" description={`${r.dataset.name} — data quality and failure patterns`} />
          <CardBody className="space-y-4 text-[13px]">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Metric label="Rows" value={fmtInt(eda.rows)} /><Metric label="Failures" value={`${fmtInt(eda.failures)} (${fmtPct(eda.failure_rate)})`} />
              <Metric label="Missing values" value={fmtInt(eda.missing_values)} /><Metric label="Duplicate IDs" value={fmtInt(eda.duplicate_udi)} />
            </div>
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted">Failure modes (a row can have several)</p>
              <div className="flex flex-wrap gap-1.5">{Object.entries(eda.failure_modes).map(([k, v]) => <Badge key={k} tone="outline">{k}: {v}</Badge>)}</div>
              <p className="mt-1.5 text-xs text-muted">{eda.rows_with_failure_but_no_mode} failures have no recorded mode; {eda.rows_with_mode_but_no_failure} rows have a mode without a failure flag. Left as-is (documented dataset quirk).</p>
            </div>
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted">Failure rate by product type</p>
              <div className="flex flex-wrap gap-1.5">{Object.entries(eda.failure_rate_by_type).map(([k, v]) => <Badge key={k} tone="outline">{k}: {fmtPct(v)} of {fmtInt(eda.type_distribution[k])}</Badge>)}</div>
            </div>
            <Table>
              <THead><Tr><Th>Variable</Th><Th className="text-right">Mean (no failure)</Th><Th className="text-right">Mean (failure)</Th><Th className="text-right">IQR outliers</Th></Tr></THead>
              <TBody>{Object.entries(eda.feature_stats).map(([k, s]) => (
                <Tr key={k}><Td className="text-xs">{s.label}</Td><Td className="tabular text-right text-xs">{fmtNum(s.mean_no_failure)}</Td><Td className="tabular text-right text-xs">{fmtNum(s.mean_failure)}</Td><Td className="tabular text-right text-xs">{eda.outliers_iqr[k] ?? "—"}</Td></Tr>
              ))}</TBody>
            </Table>
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader title="Limitations" description="Read before relying on these scores" />
        <CardBody>
          <ul className="list-disc space-y-1.5 pl-5 text-[13px] text-ink-2">{r.caveats.map((c) => <li key={c}>{c}</li>)}</ul>
          <p className="mt-3 text-xs text-muted">Risk levels: {Object.entries(data.risk_levels).map(([k, v]) => `${titleCase(k)} — ${v}`).join(" · ")}</p>
        </CardBody>
      </Card>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return <div className="grid grid-cols-[130px_1fr] gap-2"><span className="text-muted">{k}</span><span className="text-ink-2">{v}</span></div>;
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="rounded-md border border-border px-3 py-2"><p className="text-[11px] text-muted">{label}</p><p className="tabular text-base font-semibold text-ink">{value}</p></div>;
}
