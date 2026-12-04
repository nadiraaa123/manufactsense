import * as Tooltip from "@radix-ui/react-tooltip";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { KpiCard } from "@/components/shared/kpi-card";

const wrap = (ui: ReactNode) => render(<Tooltip.Provider>{ui}</Tooltip.Provider>);

describe("KpiCard", () => {
  it("shows value and relative change", () => {
    wrap(<KpiCard label="Output" value="510,032" info="i" comparison={{ current: 510032, previous: 522120, change: -0.02315 }} />);
    expect(screen.getByText("510,032")).toBeInTheDocument();
    expect(screen.getByText(/-2\.3%/)).toBeInTheDocument();
    expect(screen.getByText("(deterioration)")).toBeInTheDocument();
  });

  it("treats a rise as bad when lower is better", () => {
    wrap(<KpiCard label="Downtime" value="438h" info="i" higherIsBetter={false} comparison={{ current: 26328, previous: 18712, change: 0.407 }} />);
    expect(screen.getByText(/\+40\.7%/)).toHaveClass("text-crit");
  });

  it("reports ratio changes in percentage points", () => {
    wrap(<KpiCard label="OEE" value="82.2%" info="i" pointChange comparison={{ current: 0.822, previous: 0.846, change: null }} />);
    expect(screen.getByText(/-2\.4 pts/)).toHaveClass("text-crit");
  });

  it("omits the comparison when the previous period has no data", () => {
    wrap(<KpiCard label="OEE" value="82.2%" info="i" comparison={{ current: 0.822, previous: null, change: null }} />);
    expect(screen.queryByText("vs previous period")).not.toBeInTheDocument();
  });
});
