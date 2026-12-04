"use client";

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { AXIS } from "@/components/charts/chart-theme";
import { ChartTooltip } from "@/components/charts/chart-tooltip";

interface Props {
  data: { label: string; value: number; color?: string }[];
  valueLabel: string;
  format: (v: number) => string;
  color?: string;
  height?: number;
  ariaLabel: string;
  labelWidth?: number;
}

/** Horizontal bar chart for ranked breakdowns (machines, lines, categories). */
export function BarList({ data, valueLabel, format, color = "var(--color-series-1)", height, labelWidth = 140, ariaLabel }: Props) {
  const h = height ?? Math.max(120, data.length * 30 + 30);
  return (
    <div role="img" aria-label={ariaLabel} style={{ height: h }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 0, left: 0 }} barCategoryGap={6}>
          <CartesianGrid horizontal={false} />
          <XAxis type="number" {...AXIS} tickFormatter={format} />
          <YAxis type="category" dataKey="label" {...AXIS} width={labelWidth} interval={0} tick={{ fontSize: 11, fill: "var(--color-ink-2)" }} />
          <Tooltip cursor={{ fill: "var(--color-subtle)" }} content={<ChartTooltip valueFormatter={(v) => format(v)} />} />
          <Bar dataKey="value" name={valueLabel} isAnimationActive={false} radius={[0, 3, 3, 0]} maxBarSize={18}>
            {data.map((d) => (
              <Cell key={d.label} fill={d.color ?? color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
