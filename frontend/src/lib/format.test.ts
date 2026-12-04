import { describe, expect, it } from "vitest";

import { fmtChange, fmtFixed, fmtInt, fmtMinutes, fmtMoney, fmtPct, roundTo, titleCase } from "@/lib/format";

describe("format", () => {
  it("rounds decimals without binary float artefacts", () => {
    expect(roundTo(0.8235, 3)).toBe(0.824);
    expect(fmtPct(0.8235)).toBe("82.4%");
    expect(fmtFixed(0.8235, 3)).toBe("0.824");
    expect(fmtChange(-0.0235)).toBe("-2.4%");
  });

  it("renders missing values as a dash, never as zero", () => {
    expect(fmtPct(null)).toBe("—");
    expect(fmtInt(undefined)).toBe("—");
    expect(fmtMoney(Number.NaN)).toBe("—");
  });

  it("formats minutes without '60m' carry errors", () => {
    expect(fmtMinutes(119.7)).toBe("2h 0m");
    expect(fmtMinutes(59.6)).toBe("1h 0m");
    expect(fmtMinutes(26328)).toBe("438h 48m");
    expect(fmtMinutes(45)).toBe("45m");
  });

  it("signs changes and keeps acronyms", () => {
    expect(fmtChange(0.407)).toBe("+40.7%");
    expect(titleCase("xgboost")).toBe("XGBoost");
    expect(titleCase("material_shortage")).toBe("Material Shortage");
  });

  it("formats currency with requested precision", () => {
    expect(fmtMoney(15707.2)).toBe("$15,707");
    expect(fmtMoney(0.0312, "USD", 3)).toBe("$0.031");
  });
});
