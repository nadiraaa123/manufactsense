/** Formatting helpers. All return an em dash for missing values so the UI never shows "NaN". */
const DASH = "—";

export function fmtInt(v: number | null | undefined): string {
  return v == null || Number.isNaN(v) ? DASH : Math.round(v).toLocaleString("en-US");
}

export function fmtNum(v: number | null | undefined, digits = 1): string {
  return v == null || Number.isNaN(v) ? DASH : v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** Decimal rounding that avoids binary float artefacts (0.8235 → 0.824, not 0.823). */
export function roundTo(v: number, digits: number): number {
  const sign = v < 0 ? -1 : 1; // Math.round rounds -2.5 to -2; round half away from zero instead
  return sign * Number(`${Math.round(Number(`${Math.abs(v)}e${digits}`))}e-${digits}`);
}

export function fmtFixed(v: number | null | undefined, digits: number): string {
  return v == null || Number.isNaN(v) ? DASH : roundTo(v, digits).toFixed(digits);
}

export function fmtPct(v: number | null | undefined, digits = 1): string {
  return v == null || Number.isNaN(v) ? DASH : `${roundTo(v * 100, digits).toFixed(digits)}%`;
}

export function fmtCompact(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return DASH;
  return Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(v);
}

export function fmtMoney(v: number | null | undefined, currency = "USD", digits = 0): string {
  if (v == null || Number.isNaN(v)) return DASH;
  return Intl.NumberFormat("en-US", { style: "currency", currency, maximumFractionDigits: digits, minimumFractionDigits: digits }).format(v);
}

export function fmtMinutes(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return DASH;
  const total = Math.round(v);
  const h = Math.floor(total / 60);
  const m = total % 60;
  return h ? `${h.toLocaleString("en-US")}h ${m}m` : `${m}m`;
}

export function fmtDate(iso: string | null | undefined, opts: Intl.DateTimeFormatOptions = { month: "short", day: "numeric", year: "numeric" }): string {
  if (!iso) return DASH;
  const d = iso.length === 10 ? new Date(`${iso}T00:00:00Z`) : new Date(iso);
  return d.toLocaleDateString("en-US", { timeZone: "UTC", ...opts });
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return DASH;
  return new Date(iso).toLocaleString("en-US", { timeZone: "UTC", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }) + " UTC";
}

export function shortDate(iso: string): string {
  return fmtDate(iso, { month: "short", day: "numeric" });
}

export function titleCase(s: string | null | undefined): string {
  if (!s) return DASH;
  const special: Record<string, string> = { xgboost: "XGBoost", oee: "OEE", fpy: "FPY" };
  if (special[s.toLowerCase()]) return special[s.toLowerCase()];
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Change between periods as signed percent string, e.g. "+3.2%". */
export function fmtChange(v: number | null | undefined, digits = 1): string {
  if (v == null || Number.isNaN(v)) return DASH;
  const s = roundTo(v * 100, digits).toFixed(digits);
  return `${v > 0 ? "+" : ""}${s}%`;
}
