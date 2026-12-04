"use client";

import { Area, Bar, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { AXIS } from "@/components/charts/chart-theme";
import { ChartTooltip } from "@/components/charts/chart-tooltip";
import { shortDate } from "@/lib/format";

export interface Series {
  key: string;
  label: string;
  color: string;
  type?: "line" | "bar" | "area";
  dashed?: boolean;
  stackId?: string;
}

interface Props {
  data: readonly object[];
  series: Series[];
  xKey?: string;
  height?: number;
  yFormat?: (v: number) => string;
  tooltipFormat?: (v: number, key: string) => string;
  yDomain?: [number | "auto" | "dataMin" | "dataMax", number | "auto" | "dataMin" | "dataMax"];
  reference?: { y: number; label: string };
  ariaLabel: string;
}

export function TimeSeriesChart({ data, series, xKey = "date", height = 260, yFormat, tooltipFormat, yDomain, reference, ariaLabel }: Props) {
  return (
    <div role="img" aria-label={ariaLabel} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data as Record<string, unknown>[]} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap="20%">
          <CartesianGrid vertical={false} strokeDasharray="0" />
          <XAxis dataKey={xKey} {...AXIS} tickFormatter={(v: string) => shortDate(v)} minTickGap={24} />
          <YAxis {...AXIS} width={52} tickFormatter={yFormat} domain={yDomain} />
          <Tooltip
            cursor={{ stroke: "var(--color-border-strong)", strokeWidth: 1, fill: "var(--color-subtle)" }}
            content={<ChartTooltip labelFormatter={(l) => shortDate(l)} valueFormatter={tooltipFormat ?? ((v) => (yFormat ? yFormat(v) : v.toLocaleString()))} />}
          />
          {series.length > 1 && <Legend iconType="plainline" iconSize={14} verticalAlign="top" align="right" height={28} />}
          {reference && <ReferenceLine y={reference.y} stroke="var(--color-crit)" strokeDasharray="4 4" label={{ value: reference.label, position: "insideTopRight", fontSize: 11, fill: "var(--color-crit)" }} />}
          {series.map((s) =>
            s.type === "bar" ? (
              <Bar key={s.key} isAnimationActive={false} dataKey={s.key} name={s.label} fill={s.color} stackId={s.stackId} radius={s.stackId ? 0 : [3, 3, 0, 0]} maxBarSize={28} />
            ) : s.type === "area" ? (
              <Area key={s.key} isAnimationActive={false} dataKey={s.key} name={s.label} stroke={s.color} fill={s.color} fillOpacity={0.08} strokeWidth={2} dot={false} type="monotone" activeDot={{ r: 4 }} />
            ) : (
              <Line key={s.key} isAnimationActive={false} dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? "5 4" : undefined} dot={false} type="monotone" activeDot={{ r: 4 }} connectNulls />
            ),
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
