/** Typed shapes of ManuSense API responses (mirrors backend/app/api/routes). */
export type Role = "admin" | "analyst" | "viewer";
export type MachineStatus = "normal" | "warning" | "critical" | "maintenance";
export type RiskLevel = "low" | "medium" | "high";

export interface User { id: number; email: string; full_name: string; role: Role; organization_id: number }
export interface TokenResponse { access_token: string; token_type: string; expires_in: number; user: User }

export interface FilterEcho { start: string; end: string; line_id: number | null; machine_id: number | null; shift: number | null; category: string | null; days: number }
export interface Comparison { current: number | null; previous: number | null; change: number | null }

export interface Context {
  organization: { id: number; name: string; is_demo: boolean } | null;
  facilities: { id: number; code: string; name: string; currency: string; electricity_price_per_kwh: number }[];
  lines: { id: number; code: string; name: string; description: string | null }[];
  machines: { id: number; code: string; name: string; line_id: number; status: MachineStatus }[];
  categories: string[];
  data_range: { start: string | null; end: string | null };
  data_sources: { operations: string; model_training: string };
}

export interface ProductionMetrics {
  planned_minutes: number; downtime_minutes: number; run_minutes: number; target_units: number; actual_units: number;
  good_units: number; defective_units: number; target_achievement: number | null; availability: number | null;
  performance: number | null; quality: number | null; oee: number | null; defect_rate: number | null; records: number;
}
export interface TrendPoint extends ProductionMetrics { date: string }
export interface BreakdownRow extends ProductionMetrics { key: string; code: string; label: string }

export interface QualityMetrics {
  inspected_units: number; defective_units: number; reworked_units: number; scrapped_units: number;
  defect_rate: number | null; first_pass_yield: number | null; final_yield: number | null;
}

export interface MachineEvent {
  id: number; machine_id?: number; machine_code?: string; occurred_at: string; event_type: string; severity: string;
  message: string; source: string; from_status?: string | null; to_status?: string | null;
}

export interface DashboardSummary {
  filter: FilterEcho;
  kpis: Record<string, Comparison>;
  has_previous: boolean;
  trend: TrendPoint[];
  by_line: BreakdownRow[];
  machine_status: Partial<Record<MachineStatus, number>>;
  quality_trend: (QualityMetrics & { date: string })[];
  recent_events: MachineEvent[];
  insights: string[];
}

export interface ProductionSummary {
  filter: FilterEcho; kpis: Record<string, Comparison>; trend: TrendPoint[];
  losses: { reason: string; minutes: number; shifts: number; share: number }[];
  waterfall: { stage: string; units: number }[]; insights: string[];
}

export interface Reading {
  recorded_at: string; air_temperature_k: number; process_temperature_k: number; rotational_speed_rpm: number;
  torque_nm: number; tool_wear_min: number; source: string; temp_diff_k?: number; power_w?: number; risk_probability?: number | null;
}

export interface Factor { feature: string; label: string; value: number; typical_value: number; unit: string; impact: number }

export interface MachineRow {
  id: number; code: string; name: string; machine_type: string; line: { id: number; code: string; name: string };
  status: MachineStatus; operating_hours: number; quality_variant: string; latest_reading: Reading | null;
  risk: { probability: number; risk_level: RiskLevel; predicted_at: string } | null;
  oee: number | null; availability: number | null; actual_units: number | null; utilization: number | null;
}

export interface MaintenanceRecord {
  id: number; maintenance_type: string; started_at: string; ended_at: string | null; downtime_minutes: number;
  description: string; technician: string | null; cost: number | null; source: string;
}

export interface MachineDetail {
  filter: FilterEcho;
  machine: {
    id: number; code: string; name: string; machine_type: string; manufacturer: string | null; commissioned_on: string | null;
    ideal_cycle_time_sec: number; rated_power_kw: number; status: MachineStatus; operating_hours: number; quality_variant: string;
    line: { id: number; code: string; name: string };
  };
  kpis: ProductionMetrics & { utilization: number | null; energy_kwh: number; energy_per_unit_kwh: number | null };
  latest_reading: Reading | null;
  prediction: { id: number; probability: number; risk_level: RiskLevel; predicted_at: string; contributing_factors: Factor[];
                recommended_action: string; model: { id: number; algorithm: string; version: string } } | null;
  open_maintenance: MaintenanceRecord | null;
  last_maintenance: MaintenanceRecord | null;
  performance_trend: TrendPoint[];
}

export interface PredictionRow {
  machine_id: number; machine_code: string; machine_name: string; line: string; status: MachineStatus; probability: number;
  risk_level: RiskLevel; predicted_at: string; contributing_factors: Factor[]; recommended_action: string;
  peak_probability_30d: number | null; high_risk_readings_30d: number;
}

export interface ModelInfo { id: number; name: string; version: string; algorithm: string; trained_at: string; decision_threshold: number; metrics: Record<string, EvalMetrics> }
export interface EvalMetrics {
  threshold: number; accuracy: number; precision: number; recall: number; f1: number; f2: number; roc_auc: number; pr_auc: number;
  confusion_matrix: { tn: number; fp: number; fn: number; tp: number };
}

export interface ModelReport {
  active: ModelInfo;
  candidates: (ModelInfo & { is_active: boolean })[];
  report: {
    dataset: { name: string; rows: number; train_rows: number; test_rows: number; train_failures: number; test_failures: number; sha: string };
    split: { method: string; seed: number }; excluded_columns: string[]; selected_model: string; selection_rule: string;
    feature_importance: { feature: string; label: string; importance: number; std: number }[];
    eda: {
      rows: number; failures: number; failure_rate: number; missing_values: number; duplicate_udi: number;
      type_distribution: Record<string, number>; failure_rate_by_type: Record<string, number>; failure_modes: Record<string, number>;
      rows_with_failure_but_no_mode: number; rows_with_mode_but_no_failure: number;
      feature_stats: Record<string, { label: string; mean_no_failure: number; mean_failure: number; min: number; max: number }>;
      outliers_iqr: Record<string, number>; correlation_with_target: Record<string, number>;
    };
    caveats: string[]; library_versions: Record<string, string>;
  };
  comparison: Record<string, { algorithm: string; feature_set: string; cv: EvalMetrics; test: EvalMetrics; test_at_0_5: EvalMetrics }>;
  curves: { roc: [number, number][]; pr: [number, number][] };
  risk_levels: Record<RiskLevel, string>;
}

export interface Anomaly {
  id: number; machine_id: number; machine_code: string; machine_name: string; domain: string; observed_at: string;
  severity: "low" | "medium" | "high"; anomaly_score: number; explanation: string; status: string;
  features: { values: Record<string, { value: number; z: number; baseline: number }>; drivers: string[]; investigation: string };
}

export interface AnomalyResponse {
  filter: FilterEcho; total: number; page: number; page_size: number; rows: Anomaly[];
  counts: { domain: string; severity: string; count: number }[]; timeline: { date: string; count: number }[];
  method: { algorithm: string; inputs: Record<string, string>; normalisation: string; severity: string; limitations: string[] };
}

export interface Insight { severity: "warning" | "info" | "positive"; scope: string; key: string; text: string; current: number | null; previous: number | null }

export interface QualitySummary {
  filter: FilterEcho; kpis: Record<string, Comparison>; trend: (QualityMetrics & { date: string })[];
  categories: { category: string; quantity: number; share: number; cumulative_share: number }[]; insights: Insight[];
}
export interface QualityRow extends QualityMetrics { key: string; label: string }

export interface EnergyMetrics {
  kwh_total: number; kwh_idle: number; kwh_productive: number; idle_share: number | null; peak_kw: number; units: number;
  kwh_per_unit: number | null; estimated_cost: number; cost_per_unit: number | null;
}
export interface EnergySummary {
  filter: FilterEcho; kpis: Record<string, Comparison>; tariff: { price_per_kwh: number; currency: string };
  trend: (EnergyMetrics & { date: string })[]; by_line: (EnergyMetrics & { key: string; label: string })[]; assumptions: string[];
}

export interface Notification { id: number; severity: string; title: string; message: string; link: string | null; is_read: boolean; created_at: string }

export interface AssistantAnswer {
  question: string; intent: string; title: string; period: { label?: string; start?: string; end?: string };
  facts: { label: string; value: string; source: string }[]; recommendations: string[]; links: { label: string; href: string }[];
  answer: string; mode: "llm" | "rule_based"; model: string | null; llm_error: string | null; unverified_numbers: string[]; suggestions: string[];
}
export interface AssistantStatus { available: boolean; models: string[]; selected_model: string | null; error: string | null; base_url: string; mode: string; suggestions: string[] }

export interface EntitySchema {
  key: string; label: string; description: string; unique_key: string[];
  columns: { name: string; type: string; required: boolean; description: string; choices: string[]; min: number | null; max: number | null }[];
}
export interface ImportRecord {
  id: number; entity: string; filename: string; status: string; rows_total: number; rows_valid: number; rows_invalid: number;
  rows_duplicate: number; rows_inserted: number; message: string | null; created_at: string | null; user: string | null;
}
export interface ImportValidation extends ImportRecord {
  errors: { row: number; column: string; message: string }[]; duplicates: { row: number; reason: string; key: string[] }[];
  missing_by_column: Record<string, number>; unknown_columns: string[]; preview: Record<string, unknown>[]; errors_truncated: boolean;
}
