"use client";

import { Loader2, RefreshCw } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { KpiCard } from "@/components/shared/kpi-card";
import { DataNote, PageHeader } from "@/components/shared/page-header";
import { ErrorState, PageSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { AnomaliesPanel } from "@/features/maintenance/anomalies-panel";
import { ModelReport } from "@/features/maintenance/model-report";
import { RiskOverview } from "@/features/maintenance/risk-overview";
import { WhatIf } from "@/features/maintenance/what-if";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, titleCase } from "@/lib/format";
import type { ModelInfo, ModelReport as Report, PredictionRow } from "@/types/api";

const TABS = ["risk", "anomalies", "model", "what-if"] as const;
type Tab = (typeof TABS)[number];

export function MaintenancePage() {
  const router = useRouter();
  const search = useSearchParams();
  const initial = (TABS as readonly string[]).includes(search.get("tab") ?? "") ? (search.get("tab") as Tab) : "risk";
  const [tab, setTab] = useState<Tab>(initial);
  const { can } = useAuth();
  const preds = useApi<{ model: ModelInfo | null; rows: PredictionRow[]; disclaimer?: string; message?: string }>("/maintenance/predictions");
  const report = useApi<Report>(tab === "model" ? "/maintenance/model" : null);
  const [selected, setSelected] = useState<PredictionRow | null>(null);
  const [rescoring, setRescoring] = useState(false);

  useEffect(() => {
    if (preds.data?.rows.length && !selected) setSelected(preds.data.rows[0]);
  }, [preds.data, selected]);

  function changeTab(v: string) {
    setTab(v as Tab);
    const p = new URLSearchParams(search.toString());
    if (v === "risk") p.delete("tab"); else p.set("tab", v);
    router.replace(`?${p.toString()}`, { scroll: false });
  }

  async function rescore() {
    setRescoring(true);
    try {
      await api.post("/maintenance/rescore");
      toast.success("Predictions, anomalies and statuses refreshed");
      setSelected(null);
      preds.reload();
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setRescoring(false);
    }
  }

  const rows = preds.data?.rows ?? [];
  const count = (lvl: string) => rows.filter((r) => r.risk_level === lvl).length;
  const model = preds.data?.model;

  return (
    <div>
      <PageHeader
        title="Predictive maintenance"
        description="Failure-risk scores from a classifier trained on the AI4I 2020 dataset, plus anomaly detection across condition and operations data."
        actions={can("admin") ? <Button onClick={rescore} disabled={rescoring}>{rescoring ? <Loader2 className="animate-spin" /> : <RefreshCw />}Re-run scoring</Button> : undefined}
      />
      {preds.error ? <ErrorState message={preds.error} onRetry={preds.reload} /> : !preds.data ? <PageSkeleton /> : !model ? (
        <ErrorState message={preds.data.message ?? "No model available."} />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
            <KpiCard label="High risk" value={String(count("high"))} sub={`of ${rows.length} machines`} info="Current score at or above the decision threshold." />
            <KpiCard label="Medium risk" value={String(count("medium"))} sub="Watch list" info="Current score between one third of the threshold and the threshold." />
            <KpiCard label="Model recall (test)" value={fmtPct(model.metrics.test?.recall)} sub={`Precision ${fmtPct(model.metrics.test?.precision)}`} info="Share of actual failures in the held-out AI4I test set that the model flagged. Not a measure of performance on these demo machines." />
            <KpiCard label="Active model" value={titleCase(model.algorithm)} sub={`Threshold ${fmtPct(model.decision_threshold, 0)} · v${model.version}`} info="Selected by cross-validated F2 score (recall-weighted)." />
          </div>
          <Tabs value={tab} onValueChange={changeTab} className="mt-6">
            <TabsList>
              <TabsTrigger value="risk">Risk ranking</TabsTrigger>
              <TabsTrigger value="anomalies">Anomalies</TabsTrigger>
              <TabsTrigger value="model">Model &amp; methodology</TabsTrigger>
              <TabsTrigger value="what-if">What-if</TabsTrigger>
            </TabsList>
            <TabsContent value="risk"><RiskOverview rows={rows} disclaimer={preds.data.disclaimer ?? ""} selected={selected} onSelect={setSelected} /></TabsContent>
            <TabsContent value="anomalies"><AnomaliesPanel /></TabsContent>
            <TabsContent value="model">{report.error ? <ErrorState message={report.error} onRetry={report.reload} /> : !report.data ? <PageSkeleton /> : <ModelReport data={report.data} />}</TabsContent>
            <TabsContent value="what-if"><WhatIf /></TabsContent>
          </Tabs>
        </>
      )}
      <DataNote>{preds.data?.disclaimer ?? "Predictions are model risk scores, not confirmed failures."} Demo machine readings are synthetic; the model has not been validated on real equipment.</DataNote>
    </div>
  );
}
