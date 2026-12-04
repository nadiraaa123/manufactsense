"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { RiskBadge } from "@/components/shared/status";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { FieldError, Input, Label, Select } from "@/components/ui/input";
import { RiskFactors } from "@/features/machines/risk-factors";
import { whatIfSchema, type WhatIfValues } from "@/features/maintenance/schemas";
import { api, errorMessage } from "@/lib/api";
import { fmtPct } from "@/lib/format";
import type { Factor, RiskLevel } from "@/types/api";

interface Result { probability: number; risk_level: RiskLevel; threshold: number; contributing_factors: Factor[]; recommended_action: string; out_of_range_inputs: string[]; disclaimer: string }

const PRESETS: { label: string; values: WhatIfValues }[] = [
  { label: "Typical", values: { product_type: "M", air_temperature_k: 300, process_temperature_k: 310, rotational_speed_rpm: 1500, torque_nm: 40, tool_wear_min: 100 } },
  { label: "Poor cooling", values: { product_type: "L", air_temperature_k: 302.5, process_temperature_k: 310.6, rotational_speed_rpm: 1330, torque_nm: 52, tool_wear_min: 90 } },
  { label: "Worn tool, high load", values: { product_type: "L", air_temperature_k: 300, process_temperature_k: 310, rotational_speed_rpm: 1400, torque_nm: 60, tool_wear_min: 210 } },
];

const FIELDS: { name: Exclude<keyof WhatIfValues, "product_type">; label: string; unit: string; step: string }[] = [
  { name: "air_temperature_k", label: "Air temperature", unit: "K", step: "0.1" },
  { name: "process_temperature_k", label: "Process temperature", unit: "K", step: "0.1" },
  { name: "rotational_speed_rpm", label: "Rotational speed", unit: "rpm", step: "1" },
  { name: "torque_nm", label: "Torque", unit: "Nm", step: "0.1" },
  { name: "tool_wear_min", label: "Tool wear", unit: "min", step: "1" },
];

export function WhatIf() {
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<WhatIfValues>({ resolver: zodResolver(whatIfSchema), defaultValues: PRESETS[0].values, mode: "onBlur" });
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = form;

  const onSubmit = handleSubmit(async (values) => {
    setError(null);
    try {
      const { data } = await api.post<Result>("/maintenance/predict", values);
      setResult(data);
    } catch (e) {
      setResult(null);
      setError(errorMessage(e));
    }
  });

  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <Card>
        <CardHeader title="What-if scoring" description="Score a hypothetical set of process conditions with the active model" />
        <CardBody>
          <div className="mb-4 flex flex-wrap gap-2">
            <span className="self-center text-xs text-muted">Presets:</span>
            {PRESETS.map((p) => <Button key={p.label} size="sm" type="button" onClick={() => { reset(p.values); setResult(null); }}>{p.label}</Button>)}
          </div>
          <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="product_type">Product quality variant</Label>
              <Select id="product_type" {...register("product_type")}>
                <option value="L">L — low</option><option value="M">M — medium</option><option value="H">H — high</option>
              </Select>
            </div>
            {FIELDS.map((f) => (
              <div key={f.name}>
                <Label htmlFor={f.name}>{f.label} ({f.unit})</Label>
                <Input id={f.name} type="number" step={f.step} inputMode="decimal" aria-invalid={!!errors[f.name]}
                  {...register(f.name, { valueAsNumber: true })} />
                <FieldError message={errors[f.name]?.message} />
              </div>
            ))}
            <div className="sm:col-span-2">
              <Button type="submit" variant="primary" disabled={isSubmitting}>{isSubmitting && <Loader2 className="animate-spin" />}Score conditions</Button>
            </div>
          </form>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Result" />
        <CardBody>
          {error ? <p role="alert" className="text-sm text-crit">{error}</p> : !result ? <p className="text-sm text-muted">Submit conditions to see the model score and its drivers.</p> : (
            <div>
              <div className="flex items-center gap-3"><span className="tabular text-3xl font-semibold text-ink">{fmtPct(result.probability, 0)}</span><RiskBadge level={result.risk_level} /></div>
              <p className="mt-1 text-xs text-muted">Decision threshold {fmtPct(result.threshold, 0)}</p>
              {result.out_of_range_inputs.length > 0 && (
                <p className="mt-3 rounded-md bg-warn-soft px-3 py-2 text-xs text-warn">Outside the training data range: {result.out_of_range_inputs.join(", ")}. The score is an extrapolation.</p>
              )}
              <div className="mt-4 rounded-md border border-border bg-subtle/50 px-3 py-2.5 text-[13px] text-ink-2">
                <p className="mb-0.5 text-[11px] font-semibold tracking-wide text-muted uppercase">Recommended action</p>{result.recommended_action}
              </div>
              <p className="mt-4 mb-2 text-xs font-medium text-muted">Contributing factors</p>
              <RiskFactors factors={result.contributing_factors} />
              <p className="mt-4 text-xs text-muted">{result.disclaimer}</p>
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
