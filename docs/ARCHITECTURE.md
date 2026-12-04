# Architecture

## Goals and constraints

- Runs locally on free, open-source software only: no paid APIs, no cloud services, no IoT hardware.
- Every displayed number is computed from the database. The frontend formats values but never derives business metrics.
- Synthetic data is labelled as synthetic everywhere it appears (UI badge, data notes, exports, docs).
- The system stays useful when optional pieces are missing: no Ollama gives a rule-based assistant; no model artifact gives an explicit 503 and an empty state.

## System context

```mermaid
flowchart TB
  user([Plant manager / analyst / viewer])
  subgraph local[Local machine or private server]
    fe[Next.js frontend :3000]
    api[FastAPI backend :8000]
    pg[(PostgreSQL)]
    art[[ML artifacts<br/>failure_model.joblib<br/>failure_model_report.json]]
    ol[Ollama :11434<br/>optional]
  end
  user --> fe
  fe -- HTTPS/JSON, Bearer JWT --> api
  api --> pg
  api --> art
  api -. chat over facts .-> ol
```

## Backend layers

```mermaid
flowchart LR
  subgraph routes[app/api/routes]
    direction TB
    auth & dashboard & production & machines & maintenance & anomalies & quality & energy & assistant & data & reports & notifications & settings & meta
  end
  deps[app/api/dependencies.py<br/>DbSession · CurrentUser · require_roles · Filter]
  subgraph services[app/services]
    analytics[analytics/<br/>filters · production · quality · energy]
    scoring[scoring_service<br/>predictions · anomalies · statuses]
    asst[ai_assistant/<br/>context · llm · service]
    imp[data_import/<br/>schemas · validator · service]
    rep[reporting/<br/>export · report]
  end
  subgraph ml[app/ml]
    feat[features] --> train[training] --> inf[inference]
    anom[anomaly]
  end
  models[app/models<br/>SQLAlchemy]
  routes --> deps
  routes --> services
  scoring --> inf & anom
  asst --> analytics & scoring
  rep --> analytics & asst
  services --> models
```

- **Routes** are thin. They validate input with Pydantic and FastAPI parameters, enforce roles, and call services.
- **`Filter` dependency.** Every analytics endpoint accepts the same `start`, `end`, `line_id`, `machine_id`, `shift` and `category`. Without dates, the default is the last 30 days *of available data*, not of the wall clock, because the demo data ends on 2026-11-30.
- **Analytics** aggregate in SQL. OEE is computed from summed components (planned, run and downtime minutes; ideal-time × units; good units) so that ratios are never averaged.
- **Scoring** is a batch job: `python -m scripts.score`, or `POST /maintenance/rescore` (admin). It:
  1. scores the last 30 days of condition readings with the active model, batching predictions and occlusion explanations;
  2. runs anomaly detection per domain;
  3. derives machine status — open maintenance → `maintenance`; current risk high → `critical`; current risk medium or a high-severity anomaly in the last 3 days → `warning`; otherwise `normal`;
  4. writes status-change events and notifications.
- **Current risk** is one rule, defined once in `scoring_service.current_predictions`: the highest score among a machine's last 3 shift snapshots (one production day). The status derivation, machine list, risk ranking, assistant and reports all use it, so a status badge and the risk shown beside it cannot disagree. A regression test guards this.

## Frontend structure

```mermaid
flowchart TB
  layout[app/layout.tsx<br/>Providers: Auth · Tooltip · Toaster]
  login[/login/]
  shell["(app)/layout.tsx → AppShell<br/>auth guard · FilterProvider · Sidebar · Topbar · Breadcrumbs"]
  pages["(app)/dashboard, production, machines, machines/[id],<br/>maintenance, quality, energy, assistant, reports, data, settings"]
  feat[features/*: page components]
  comps[components/ui · shared · charts · layout]
  hooks[hooks/use-api · lib/api · lib/filters · lib/format]
  layout --> login & shell --> pages --> feat --> comps & hooks
```

- **Rendering model.** The JWT is stored in `localStorage`, so the session can only be resolved in the browser. The authenticated shell renders inside `Suspense` and resolves on the client. Pages export `instant = false` because the shell renders no children during prerendering (Next.js 16 with Cache Components).
- **Data fetching.** `useApi(path, params)` performs an Axios GET with abort-on-change. For the same path it keeps showing the previous data while new filters load, and it never shows another resource's data (for example, machine 1's data under machine 7's URL).
- **Filters** (date range and line) live in the URL search params. Page-local filters (machine, shift, category, tabs) stay local or go in the URL where shareability matters (`?tab=`).
- **Charts.** Recharts with one theme (`chart-theme.ts`). Series colours come from a validated categorical palette, fixed per production line. Status colours are reserved and always paired with an icon and label. Animation is off. There are no dual axes.

## Key flows

### Login

```mermaid
sequenceDiagram
  participant B as Browser
  participant API
  B->>API: POST /auth/login {email, password}
  API->>API: bcrypt verify · issue JWT (sub, role, exp)
  API-->>B: {access_token, user}
  B->>B: store token (localStorage) · redirect to ?next or /dashboard
  B->>API: GET /… Authorization: Bearer …
  API-->>B: 401 on expiry → client clears token → /login
```

### Data import

```mermaid
sequenceDiagram
  participant U as Analyst
  participant API
  participant DB
  U->>API: POST /data/imports/validate (multipart: entity, file)
  API->>API: size check · parse CSV/XLSX · normalise headers
  API->>API: per-row type/range/choice checks · cross-field rules
  API->>DB: resolve machine/product codes · find existing keys
  API->>DB: INSERT dataset_imports (status=validated, staged_payload)
  API-->>U: counts · errors · duplicates · missing · preview
  alt confirm
    U->>API: POST /data/imports/{id}/commit
    API->>DB: insert valid rows (transaction) · status=committed
  else discard
    U->>API: POST /data/imports/{id}/discard
  end
```

## Error handling

- Validation errors return `422` with `{"detail": "...", "errors": [{"field", "message"}]}`. The frontend joins them into readable text.
- Database errors are logged and return a generic `500` without SQL details.
- Every page has loading skeletons, an error state with retry, and empty states. Missing values render as "—", never 0.

## Deliberate trade-offs

| Decision | Why | Cost |
|---|---|---|
| JWT in `localStorage` | Simple local setup, no CSRF handling | XSS could steal tokens; use httpOnly cookies in production |
| Batch scoring, not streaming | No live data source exists; honest about cadence | Risk is as fresh as the last scoring run |
| Keyword intent routing for the assistant | Deterministic and auditable; no arbitrary SQL | Narrow question coverage; paraphrases can misroute |
| Single-process API with an in-memory model | Easy to run | Horizontal scaling would need a shared model cache |
