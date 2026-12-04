# ManuSense — Manufacturing Intelligence Platform

ManuSense is a locally runnable analytics platform for discrete manufacturing. It covers OEE and production losses, machine condition, failure-risk prediction, anomaly detection, quality, energy, reporting and a guarded operations assistant. Everything in it is free and open source, and nothing calls a paid API or cloud service.

> **Honesty notice.** This is a portfolio and demo system. All operational data (production, quality, energy, maintenance and machine readings) is **synthetic**, generated with a fixed seed for the fictitious company *Meridian Components (Demo)*. The UI marks it **DEMO DATA**. The failure model is trained on the public **AI4I 2020** dataset, which is itself synthetic. ManuSense does not connect to machines, PLCs or meters, and no number in this repository describes real equipment.

![Operations dashboard](docs/screenshots/02-dashboard.jpg)

---

## Contents

1. [What it does](#1-what-it-does)
2. [Screenshots](#2-screenshots)
3. [Tech stack](#3-tech-stack)
4. [Architecture](#4-architecture)
5. [Data: what is real and what is synthetic](#5-data-what-is-real-and-what-is-synthetic)
6. [Quick start](#6-quick-start)
7. [Configuration](#7-configuration)
8. [Demo accounts and roles](#8-demo-accounts-and-roles)
9. [Modules](#9-modules)
10. [Metric definitions](#10-metric-definitions)
11. [Machine learning summary](#11-machine-learning-summary)
12. [AI operations assistant](#12-ai-operations-assistant)
13. [Importing your own data](#13-importing-your-own-data)
14. [Testing](#14-testing)
15. [Security](#15-security)
16. [Limitations](#16-limitations)
17. [Deployment, project structure and contributing](#17-deployment-project-structure-and-contributing)

---

## 1. What it does

| Area | What you get |
|---|---|
| Executive dashboard | OEE (A × P × Q), output vs target, defect rate, downtime, energy, all compared with the previous period. Also machine status, trends and recent events. |
| Production analytics | Filters for line, machine, shift, product category and dates. A unit-equivalent loss waterfall, downtime by reason, a sortable breakdown, and CSV/Excel export. |
| Machine performance | Inventory with status, current risk, OEE and utilisation. A detail page per machine with condition history, risk drivers, events, maintenance and anomalies. |
| Predictive maintenance | Risk ranking with per-machine explanations, a what-if scoring form, and a full model report covering EDA, a six-model comparison, confusion matrix, PR curve, importance and limitations. |
| Anomaly detection | Isolation Forest over condition, production, downtime, energy and quality, each compared with the machine's own baseline. Severity, timeline, explanations, and a triage workflow (acknowledge, dismiss, resolve). |
| Quality analytics | First-pass yield, final yield, defect rate, Pareto of defect categories, and breakdowns. |
| Energy analytics | kWh, intensity per unit, idle share, and cost from a tariff you can configure. The assumptions are stated on the page. |
| AI operations assistant | Answers come from controlled analytics functions; the assistant never writes SQL. Verified facts are kept separate from the generated text. An optional local LLM via Ollama is supported, with a rule-based fallback. |
| Data management | CSV/XLSX upload, then validation (types, ranges, references, duplicates, missing values), preview, confirm or discard, import history, templates and export. |
| Reports | A period summary page, plus PDF, Excel and CSV exports with matching content. |
| Auth | JWT login and registration, bcrypt password hashing, and admin / analyst / viewer roles. |

## 2. Screenshots

| | |
|---|---|
| ![Login](docs/screenshots/01-login.jpg) Login | ![Production](docs/screenshots/03-production.jpg) Production analytics |
| ![Machines](docs/screenshots/04-machines.jpg) Machine inventory | ![Machine detail](docs/screenshots/05-machine-detail.jpg) Machine detail |
| ![Predictive maintenance](docs/screenshots/06-predictive-maintenance.jpg) Risk ranking | ![Model report](docs/screenshots/07-model-report.jpg) Model report |
| ![Anomalies](docs/screenshots/08-anomalies.jpg) Anomalies | ![Quality](docs/screenshots/09-quality.jpg) Quality |
| ![Energy](docs/screenshots/10-energy.jpg) Energy | ![Assistant](docs/screenshots/11-assistant.jpg) Assistant (rule-based mode) |
| ![Reports](docs/screenshots/12-reports.jpg) Reports | ![Data import](docs/screenshots/13-data-import-validation.jpg) Import validation |
| ![Settings](docs/screenshots/14-settings.jpg) Settings | ![Mobile](docs/screenshots/15-mobile-dashboard.jpg) Mobile |

## 3. Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router, TypeScript), Tailwind CSS 4, Radix primitives (shadcn-style components), Recharts, Lucide, Axios, React Hook Form + Zod, TanStack Table, Sonner |
| Backend | FastAPI, SQLAlchemy 2, Pydantic 2, PyJWT, bcrypt; versioned REST API under `/api/v1` |
| Data | PostgreSQL 16, Alembic migrations, pandas, NumPy, OpenPyXL |
| ML | scikit-learn (Logistic Regression, Random Forest, Isolation Forest), XGBoost |
| Reporting | ReportLab (PDF), OpenPyXL (Excel) |
| LLM (optional) | Ollama on localhost, with the installed model auto-detected |
| Tests | pytest (backend), Vitest + Testing Library (frontend), Playwright (manual end-to-end checks) |

## 4. Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[Next.js app<br/>React + Recharts]
  end
  subgraph API[FastAPI /api/v1]
    R[Routers] --> S[Analytics services<br/>production · quality · energy]
    R --> ML[Failure predictor<br/>anomaly detector]
    R --> AS[Assistant<br/>intent → context → answer]
    R --> IM[Import validator]
    R --> RP[Report builder<br/>PDF · XLSX · CSV]
  end
  DB[(PostgreSQL)]
  ART[[Model artifact<br/>joblib + report.json]]
  OL[Ollama<br/>optional, local]
  UI -- JWT bearer --> R
  S --> DB
  ML --> DB
  ML --> ART
  AS --> S
  AS -. facts only .-> OL
  IM --> DB
```

The frontend never computes business metrics; every number comes from the API, which aggregates in SQL. Model scoring runs as a batch job (`scripts.score`, or **Re-run scoring** as admin) and stores predictions, anomalies and derived machine statuses. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md), [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md).

## 5. Data: what is real and what is synthetic

| Data | Origin | Used for |
|---|---|---|
| AI4I 2020 (10,000 rows) | Public dataset (CC BY 4.0), itself synthetic. See [backend/data/README.md](backend/data/README.md) for provenance and validation. | Training and evaluating the failure classifier |
| Production, quality, energy, maintenance, events | Generated by `app/data_generation` (seed 42, Jun–Nov 2026, 12 machines, 3 lines, 3 shifts) | Every dashboard |
| Machine condition readings | Generated per shift, using AI4I variables and failure physics | Risk scoring and condition anomalies |
| Degradation episodes | Scripted: B-03 cooling degradation, C-02 overload, A-04 spindle vibration with an open maintenance job, C-04 air leak in Sept | Showing that risk and anomaly detection react |

Because the episodes are scripted, the "right answers" are known in advance. The demo shows that the pipeline behaves sensibly. It does **not** show that it would find faults in a real plant.

## 6. Quick start

**Prerequisites:** Python 3.12+ (developed on 3.13), Node.js 20+ (developed on 22), and PostgreSQL 14+ (developed on 16). Ollama is optional.

```bash
git clone <your-fork-url> manusense && cd manusense
```

**1. Database.** Create a role and database. Use any password you like and put it in `DATABASE_URL`.

```bash
sudo -u postgres psql -c "CREATE ROLE manusense LOGIN PASSWORD 'manusense';" -c "CREATE DATABASE manusense OWNER manusense;"
```

**2. Backend**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime + XGBoost (training), pytest, ruff
python -m scripts.bootstrap
```

`bootstrap` creates `backend/.env` from `.env.example` with a random JWT secret, but only if `.env` doesn't exist yet. It then runs the Alembic migrations, seeds the demo plant, trains the model and scores the machines. Training takes about a minute on a laptop. Then start the API:

```bash
uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>. Health check: <http://localhost:8000/health>.

**3. Frontend** (in a second terminal)

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open <http://localhost:3000> and sign in with a demo account (see §8).

**Optional: local LLM**

```bash
ollama pull llama3.2
```

With Ollama running on `localhost:11434`, the assistant detects the model within about 30 seconds and uses it to phrase answers. Without Ollama, everything still works in rule-based mode.

## 7. Configuration

Backend (`backend/.env`; template at [backend/.env.example](backend/.env.example)):

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://manusense:manusense@localhost:5432/manusense` | SQLAlchemy URL |
| `DATABASE_POOL` | `queue` | `null` for serverless hosting behind a transaction pooler (no pool, no prepared statements) |
| `MIGRATION_DATABASE_URL` | empty | Direct or session connection used by `scripts.deploy_build`; also used by Alembic when set |
| `JWT_SECRET_KEY` | none (required) | At least 32 characters. Placeholder values are rejected at start-up. `python -m scripts.init_env` generates one. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | `http://localhost:11434` / empty | Leave the model empty to auto-select the first installed one |
| `ALLOW_REGISTRATION` | `true` | Self-registered users get the **viewer** role |
| `DEMO_USER_PASSWORD` | empty | Password for seeded demo users. Set it before seeding any shared copy. |

Frontend (`frontend/.env.local`):

| Variable | Default | Notes |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | Public by design; holds no secret |
| `NEXT_PUBLIC_SHOW_DEMO_ACCOUNTS` | `true` | Set to `false` to hide the demo-credentials panel on the login page |

The electricity tariff is stored in the database. An admin can change it under **Settings**.

## 8. Demo accounts and roles

Seeded accounts all use the public demo password **`ManuSense!2026`**, unless you set `DEMO_USER_PASSWORD` before seeding.

| Account | Role | Can |
|---|---|---|
| `admin@manusense.demo` | admin | Everything: tariff, user list, model re-scoring |
| `analyst@manusense.demo` | analyst | View everything, import data, triage anomalies |
| `viewer@manusense.demo` | viewer | Read-only dashboards, reports and exports |

Roles are enforced on the API. The UI only hides controls a role can't use.

## 9. Modules

All pages share the facility selector, line filter, date range (presets or custom), notifications, breadcrumbs and profile menu. Filters live in the URL, so a view can be shared by copying the link.

- **Dashboard (`/dashboard`).** Period summary sentences generated from the data, four KPI cards with previous-period deltas, secondary metrics, output vs target, machine status with an attention list, and OEE, quality and line trends.
- **Production (`/production`).** Local filters for machine, category and shift; a loss waterfall from ideal output to good output; target-achievement trend; downtime by reason; a breakdown by machine, line, shift, category or product; export.
- **Machines (`/machines`, `/machines/{id}`).** Status, current risk, OEE, utilisation, tool wear and temperature. The detail page shows the risk score with occlusion-based drivers and a recommended action, condition history across six metrics, daily OEE, events, maintenance (including tool changes and cost) and anomalies.
- **Predictive maintenance (`/maintenance`).** Tabs for risk ranking, anomalies, model and methodology, and what-if scoring.
- **Quality (`/quality`)** and **Energy (`/energy`).** KPIs, trends, breakdowns, and stated assumptions.
- **Assistant (`/assistant`).** See §12.
- **Reports (`/reports`).** Exactly what the exports contain.
- **Data management (`/data`).** See §13.
- **Settings (`/settings`).** Tariff (admin only), account, assistant status and user list.

## 10. Metric definitions

| Metric | Definition |
|---|---|
| Availability | Run time ÷ planned production time (450 min per shift after a 30-min break) |
| Performance | (Ideal cycle time × units produced) ÷ run time |
| Quality (first pass) | Good units ÷ units produced. Reworked parts count as defects. |
| **OEE** | Availability × Performance × Quality, computed from **summed** shift components for the selection (never an average of shift OEEs) |
| Target | 88% of the ideal cycle rate over planned time |
| First-pass yield | 1 − defective ÷ inspected |
| Final yield | (inspected − scrapped) ÷ inspected |
| Energy intensity | kWh ÷ units over the same machine-shifts |
| Estimated cost | kWh × flat tariff (no demand charges or time-of-use pricing) |
| Period comparison | The selected range vs the immediately preceding range of equal length. Rates change in **percentage points**; counts and totals change in relative %. |

## 11. Machine learning summary

Full write-up: [docs/ML_METHODOLOGY.md](docs/ML_METHODOLOGY.md). Headline figures from the stored training report, on a held-out stratified 20% test set (2,000 rows, 68 failures):

| Model | Features | CV F2 | Test recall | Test precision | Test PR-AUC |
|---|---|---|---|---|---|
| **Random Forest (selected)** | raw + engineered | 0.857 | 0.824 | 0.933 | 0.876 |
| XGBoost | raw + engineered | 0.826 | 0.824 | 0.862 | 0.887 |
| Random Forest | raw only | 0.758 | 0.779 | 0.609 | 0.798 |
| Logistic Regression | raw + engineered | 0.536 | 0.574 | 0.375 | 0.434 |

- Recall gets priority. The decision threshold (0.406) maximises F2 on out-of-fold **training** predictions. The test set is never used for tuning.
- Excluded from the features: identifiers and the five failure-mode flags, which would be label leakage.
- **These scores are optimistic.** AI4I was generated from simple physical rules, and the engineered features (temperature difference, power, wear × torque) mirror those rules. The raw-only rows show the effect: PR-AUC drops from 0.876 to 0.798. Expect much lower performance on real equipment.

Anomaly detection uses Isolation Forest on per-machine robust z-scores (median and MAD), with one model per domain. It is unsupervised, so an anomaly means "unusual for this machine", not "fault".

## 12. AI operations assistant

```mermaid
sequenceDiagram
  participant U as User
  participant A as /assistant/ask
  participant C as Context builder
  participant DB as PostgreSQL
  participant L as Ollama (optional)
  U->>A: question
  A->>C: classify intent (keywords) + period ("last week", "this month", …)
  C->>DB: fixed analytics function (no generated SQL)
  DB-->>C: rows
  C-->>A: facts + recommendations + links
  alt Ollama available
    A->>L: system prompt + facts only
    L-->>A: phrased answer
    A->>A: flag numbers not present in facts
  else unavailable / error
    A->>A: rule-based answer from the same facts
  end
  A-->>U: answer · verified facts table · sources · mode badge
```

Supported questions cover failure risk, production change, defects by line, period summary, maintenance priorities, energy comparison, downtime causes and the status of a specific machine. Anything outside these falls back to a period summary and says so. **The live Ollama path has only been tested with a mocked server** (see §16).

## 13. Importing your own data

Supported entities: **production records, energy records, maintenance records and machine condition readings.**

1. Download the CSV template or the Excel template; the Excel version includes a column guide.
2. Upload a CSV or XLSX file of up to 10 MB. Headers are case- and space-insensitive.
3. The upload is validated before anything is written. Checks cover required columns, types, ranges and allowed values; machine and product codes; cross-field rules (downtime ≤ planned time, good ≤ actual, idle ≤ total); duplicates within the file and against the database; and missing values per column.
4. Review the counts, row-level errors and a parsed preview. Then **import the valid rows** or **discard**.
5. Every attempt is recorded in import history. Dashboards reflect imported rows immediately. An admin re-runs scoring to refresh risk and anomalies.

## 14. Testing

```bash
cd backend && ruff check . && python -m pytest
```

```bash
cd frontend && npm test && npm run lint && npm run typecheck && npm run build
```

Results from the most recent run in the development environment:

| Suite | Result |
|---|---|
| Backend pytest (unit, ML, import, assistant and API tests against a migrated, seeded PostgreSQL test database) | **65 passed** |
| Frontend Vitest (format utils, API error handling, Zod schemas, KPI card, what-if form, data hook) | **29 passed** |
| Ruff (backend) / ESLint / `tsc --noEmit` / `next build` | clean / clean / clean / success |
| Playwright sweep of all 14 routes, desktop and iPhone 13 | no console errors, no horizontal overflow |

The backend tests need an empty PostgreSQL database. The default is `postgresql+psycopg://manusense:manusense@localhost:5432/manusense_test`; override it with `TEST_DATABASE_URL`. The suite migrates the database and seeds it with 28 days of data. See [CONTRIBUTING.md](CONTRIBUTING.md).

## 15. Security

- Passwords are hashed with bcrypt. JWTs are HS256 with expiry, and the signing key is required, must be at least 32 characters, and placeholders are rejected.
- Role checks live in FastAPI dependencies (`require_roles`). Registration can only create viewers.
- The assistant cannot execute arbitrary SQL. Questions map to a fixed set of parameterised queries.
- Uploads are size-limited and parsed with pandas or openpyxl (no macros evaluated). Rows are validated before insert, and inserts use the ORM.
- CORS is restricted to configured origins. The `X-Powered-By` header is disabled.
- No secrets in the frontend or the repo: `.env` files are gitignored, and `.env.example` files hold placeholders only.
- **Known trade-off:** the JWT is kept in `localStorage` for simplicity, which makes it reachable by any XSS. A hardened deployment should switch to httpOnly, SameSite cookies with CSRF protection. There is also no rate limiting on login and no refresh-token rotation.

## 16. Limitations

- **Synthetic everywhere.** Operational data is generated, and AI4I is generated. Patterns are plausible but have not been validated against a real plant.
- **Model scores are inflated** by features that mirror the dataset's generating rules. Probabilities from tree ensembles are uncalibrated, so treat them as rankings.
- **Domain shift.** The model was trained on AI4I rows and is applied to the generator's readings. Those readings follow AI4I physics by construction, which real machines would not.
- **Occlusion explanations** change one input at a time to its median. For correlated inputs they can look counter-intuitive; for example, process temperature appears to raise risk through the temperature difference.
- **Ollama is untested live** in this repository's environment; the integration is tested with a mocked HTTP server. Answer quality depends on the model you install.
- **Single facility.** The schema supports several, but the UI and seed assume one.
- **Batch scoring.** Predictions refresh when scoring runs; there is no streaming.
- **No production deployment has been tested.**

## 17. Deployment, project structure and contributing

**Project structure**

```
backend/
  app/
    api/routes/        REST endpoints (auth, dashboard, production, machines, maintenance, anomalies,
                       quality, energy, assistant, data, reports, notifications, settings, meta)
    core/              settings, database, security, logging
    models/            SQLAlchemy models
    services/          analytics/, ai_assistant/, data_import/, reporting/, scoring_service.py
    ml/                features, training, inference, anomaly detection, artifacts/
    data_generation/   deterministic synthetic plant
  alembic/             migrations
  scripts/             init_env, bootstrap, seed, train_model, register_model, score, deploy_build
  tests/
  data/raw/            AI4I 2020 CSV (+ README with provenance)
frontend/
  src/app/             routes ((app)/… authenticated shell, login)
  src/features/        page-level feature components
  src/components/      ui/, shared/, charts/, layout/
  src/lib/ · hooks/ · types/
docs/                  architecture, schema, API, ML methodology, screenshots
```

**Hosting.** [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) describes a free-tier setup: Supabase Postgres, the API as a Vercel Python function, and the frontend on Vercel. The build step migrates and, on an empty database, seeds and scores automatically using the committed model. That guide lists the limitations: the free database pauses when idle, cold starts, and a writable public demo.

A `docker-compose.yml` is not included because Docker could not be run in the development environment to test one.

**Contributing.** See [CONTRIBUTING.md](CONTRIBUTING.md).

**Licence.** No licence file has been chosen yet. Add one (for example MIT or Apache-2.0) before publishing. The AI4I dataset is CC BY 4.0 and must stay attributed.
