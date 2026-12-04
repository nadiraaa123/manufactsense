# Database schema

PostgreSQL 16, managed with Alembic (`backend/alembic/versions/810b2d2ef4b0_initial_schema.py`). Models live in `backend/app/models/`. Row counts are from the seeded demo database.

## Entity-relationship diagram

```mermaid
erDiagram
  organizations ||--o{ facilities : has
  organizations ||--o{ users : has
  organizations ||--o{ notifications : receives
  facilities ||--o{ production_lines : has
  production_lines ||--o{ machines : has
  products ||--o{ production_records : "produced in"
  machines ||--o{ production_records : records
  production_records ||--o| quality_inspections : inspected
  quality_inspections ||--o{ quality_defects : lists
  machines ||--o{ energy_records : consumes
  machines ||--o{ machine_readings : reports
  machines ||--o{ maintenance_records : maintained
  machines ||--o{ machine_events : logs
  machines ||--o{ predictions : scored
  ml_models ||--o{ predictions : produced
  machine_readings ||--o{ predictions : "input to"
  machines ||--o{ anomaly_events : flagged
  users ||--o{ dataset_imports : uploads
  users ||--o{ notifications : "targeted at"

  machines {
    int id PK
    int line_id FK
    string code UK
    string status "normal|warning|critical|maintenance"
    string quality_variant "AI4I L/M/H"
    numeric ideal_cycle_time_sec ">0"
    numeric rated_power_kw
    numeric operating_hours
  }
  production_records {
    int id PK
    int machine_id FK
    int product_id FK
    date production_date
    smallint shift "1-3"
    int planned_minutes
    int downtime_minutes
    string downtime_reason
    int target_units
    int actual_units
    int good_units
  }
  predictions {
    int id PK
    int machine_id FK
    int model_id FK
    int reading_id FK
    timestamptz predicted_at
    float probability "0-1"
    string risk_level "low|medium|high"
    json contributing_factors
    text recommended_action
  }
  anomaly_events {
    int id PK
    int machine_id FK
    string domain
    timestamptz observed_at
    float anomaly_score
    string severity
    json features
    text explanation
    string status
  }
```

## Tables

### Organisation and access

| Table | Columns (✱ = NOT NULL) | Constraints |
|---|---|---|
| `organizations` (1) | id✱, name✱, is_demo✱, created_at✱, updated_at✱ | `UNIQUE(name)` |
| `facilities` (1) | id✱, organization_id✱, code✱, name✱, timezone✱, electricity_price_per_kwh✱, currency✱, timestamps | FK → organizations (cascade), `UNIQUE(organization_id, code)` |
| `production_lines` (3) | id✱, facility_id✱, code✱, name✱, description, timestamps | FK → facilities (cascade), `UNIQUE(facility_id, code)` |
| `machines` (12) | id✱, line_id✱, code✱, name✱, machine_type✱, quality_variant✱, manufacturer, commissioned_on, ideal_cycle_time_sec✱, rated_power_kw✱, status✱, operating_hours✱, timestamps | FK → production_lines (restrict), `UNIQUE(code)`, `CHECK status IN (…)`, `CHECK ideal_cycle_time_sec > 0` |
| `products` (8) | id✱, sku✱, name✱, category✱, unit_energy_kwh✱, timestamps | `UNIQUE(sku)` |
| `users` (3) | id✱, organization_id✱, email✱, full_name✱, hashed_password✱ (bcrypt), role✱, is_active✱, timestamps | FK → organizations (cascade), `CHECK role IN ('admin','analyst','viewer')`, unique email |
| `notifications` | id✱, organization_id✱, user_id, severity✱, title✱, message✱, link, is_read✱, timestamps | FK → organizations, users (cascade) |

### Operations

| Table | Columns | Constraints |
|---|---|---|
| `production_records` (6,588) | see ERD; plus source✱ (`synthetic`/`import`), timestamps | `UNIQUE(machine_id, production_date, shift)`; `shift IN (1,2,3)`; `planned_minutes > 0`; `0 ≤ downtime ≤ planned`; `0 ≤ good ≤ actual`; non-negative units |
| `quality_inspections` (6,585) | id✱, production_record_id✱, inspected_units✱, defective_units✱, reworked_units✱, inspector, source✱, timestamps | `UNIQUE(production_record_id)`; `0 ≤ defective ≤ inspected`; `0 ≤ reworked ≤ defective` |
| `quality_defects` (26,175) | id✱, inspection_id✱, category✱, quantity✱ | `UNIQUE(inspection_id, category)`; `quantity > 0` |
| `energy_records` (6,588) | id✱, machine_id✱, record_date✱, shift✱, kwh_total✱, kwh_idle✱, peak_kw✱, source✱, timestamps | `UNIQUE(machine_id, record_date, shift)`; `0 ≤ kwh_idle ≤ kwh_total` |
| `machine_readings` (6,585) | id✱, machine_id✱, recorded_at✱, air_temperature_k✱, process_temperature_k✱, rotational_speed_rpm✱, torque_nm✱, tool_wear_min✱, source✱ | `UNIQUE(machine_id, recorded_at)` |
| `maintenance_records` (1,026) | id✱, machine_id✱, maintenance_type✱, started_at✱, ended_at, downtime_minutes✱, description✱, technician, cost, source✱, timestamps | `maintenance_type IN ('preventive','corrective','tool_change','inspection')`; `ended_at IS NULL OR ended_at ≥ started_at` (NULL = open job) |
| `machine_events` (71) | id✱, machine_id✱, occurred_at✱, event_type✱, severity✱, from_status, to_status, message✱, source✱ | FK → machines (cascade) |

### Intelligence

| Table | Columns | Constraints |
|---|---|---|
| `ai4i_observations` (10,000) | udi✱ (PK), product_id✱, product_type✱, air/process temperature✱, rotational_speed_rpm✱, torque_nm✱, tool_wear_min✱, machine_failure✱, twf/hdf/pwf/osf/rnf✱ | Training data only; never joined to operations |
| `ml_models` (3) | id✱, name✱, version✱, algorithm✱, task✱, artifact_path✱, metrics✱ (json), params✱ (json), decision_threshold✱, trained_at✱, is_active✱, timestamps | One active model per task (enforced in code) |
| `predictions` (1,089) | see ERD | `probability BETWEEN 0 AND 1`; `risk_level IN (…)`; FK reading → SET NULL |
| `anomaly_events` (96) | see ERD; plus detected_at✱ | `domain IN ('machine_condition','production','downtime','energy','quality')` |
| `dataset_imports` | id✱, user_id, entity✱, filename✱, status✱ (`validated`/`committed`/`discarded`/`failed`), rows_total/valid/invalid/duplicate/inserted✱, errors✱ (json), staged_payload (json, cleared after commit/discard), message, timestamps | FK user → SET NULL |

## Design notes

- **Natural keys plus surrogate ids.** Operational facts have a unique business key (machine + date + shift, or machine + timestamp). That key powers duplicate detection on import and makes the seed idempotent.
- **Integrity in the database, not only in code.** Physical impossibilities (good > actual, idle > total, downtime > planned) are rejected by `CHECK` constraints even if a code path forgets to validate.
- **`source` columns** distinguish `synthetic` from `import` (and `model` for derived events), so the UI can label provenance.
- **Quality is 1:1 with production records.** Inspected units equal actual units in the demo; imported production rows without inspections simply have no quality data.
- **Derived data is reproducible.** `predictions`, `anomaly_events`, model-derived `machine_events` and notifications are rebuilt by the scoring job; nothing downstream depends on them as a source of truth.
- **Indexes:** in addition to PK/UK indexes, foreign keys and time columns used in range filters are indexed (see the migration).
