# Contributing to ManuSense

Thanks for helping. ManuSense is a portfolio and demo project. Its value depends on being **honest about what it is**, so the rules below on data and claims matter as much as the code rules.

## Ground rules

1. **No fabricated numbers.** Dashboard values come from the API, and the API computes them from the database. Never hardcode a metric, a chart series or a "sample" response in the frontend.
2. **No fake success.** Never paste test results you did not run, and never swallow an error and show placeholder data. An empty or error state is correct when there is no data.
3. **Label synthetic data.** Anything generated must be marked `source = "synthetic"` in the database and labelled DEMO in the UI.
4. **No secrets in git.** `.env` and `.env.local` are ignored. Add new settings to `.env.example` with a safe placeholder or an empty value. Nothing starting with `NEXT_PUBLIC_` may ever hold a secret, because it is shipped to the browser.
5. **Free and local.** Do not add paid APIs, hosted services or telemetry. The LLM is optional and local (Ollama), and every feature must keep working without it.

## Setup

Follow **Quick start** in the [README](README.md#6-quick-start). In short:

```bash
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m scripts.bootstrap          # .env, migrations, seed, train, score
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && cp .env.example .env.local && npm install && npm run dev
```

### Test database

The backend tests run against a real PostgreSQL database (not SQLite) so that `CHECK` constraints, window functions and date arithmetic behave as they do in production. Create an empty database once:

```bash
sudo -u postgres psql -c "CREATE DATABASE manusense_test OWNER manusense;"
```

The default URL is `postgresql+psycopg://manusense:manusense@localhost:5432/manusense_test`. Override it with `TEST_DATABASE_URL`. The suite runs the migrations and seeds 28 days of data, so **never point it at a database you care about.**

## Checks to run before you open a PR

```bash
cd backend
ruff check .
python -m pytest
```

```bash
cd frontend
npm run lint && npm run typecheck && npm test && npm run build
```

All of these must pass. If you change UI, also open the affected pages at desktop width and at a phone width (about 390 px), and check for console errors and horizontal overflow.

## Where things go

| Change | Location |
|---|---|
| New table or column | model in `backend/app/models/`, then `alembic revision --autogenerate -m "…"`. Review the generated file; constraints are not always detected |
| New metric | a SQL-side aggregation in `backend/app/services/analytics/`, exposed through a route in `backend/app/api/routes/`. Add a test that checks it against a hand calculation |
| Shared query filters | `Filter` in `backend/app/api/dependencies.py`. Don't re-declare `start`/`end`/`line_id` per route |
| ML features | `backend/app/ml/features.py` only (training and inference share it) |
| New assistant question type | a function in `backend/app/services/ai_assistant/context.py` that returns facts, plus a keyword entry in `INTENT_KEYWORDS`. Never let the LLM produce SQL or numbers |
| Frontend page | the route wrapper in `frontend/src/app/(app)/…/page.tsx`, the implementation in `frontend/src/features/<module>/` |
| Number formatting | `frontend/src/lib/format.ts`. Don't call `toFixed` directly in components (it rounds inconsistently) |
| Form validation | a Zod schema next to the feature (`schemas.ts`) with a unit test |

## Conventions

**Python**
- Type hints on public functions. Pydantic models for request bodies.
- Business rules belong in services, not routes. Routes handle HTTP and permissions.
- Use `require_roles(...)` for any write. The frontend's disabled buttons are not a security control.
- Use `strict=True` on `zip()` when pairing model outputs with input rows.

**TypeScript and React**
- Fetch data with `useApi` (`src/hooks/use-api.ts`) and call the API through `src/lib/api.ts`. Don't use ad-hoc `fetch` calls.
- Keep filter state in the URL (`useFilters`) so that views can be shared.
- Charts follow the palette in `globals.css`: fixed series order, status colours reserved for status, always shown with a label.
- Respect accessibility: tables have captions, interactive rows can be reached with the keyboard, and focus rings stay visible.

**Tests**
- Every bug fix comes with a test that fails without the fix.
- Metric tests compare against values calculated independently, not against the output of the same function.
- Frontend tests stub the network with plain functions. Rejected `vi.fn` promises have caused unhandled-rejection noise.

## Commits and pull requests

- Write small, focused commits with an imperative subject line, e.g. "Add energy cost by shift", and a body that explains *why*.
- One topic per PR. Describe what changed, how you verified it (paste the real test output), and any known gaps.
- If a change affects a number shown in the UI or the docs (metrics, model results), update the README or `docs/` in the same PR.

## Retraining the model

```bash
cd backend
python -m scripts.train_model
python -m scripts.score
```

Commit the new `app/ml/artifacts/` together with any doc updates. Copy the numbers in [docs/ML_METHODOLOGY.md](docs/ML_METHODOLOGY.md) from `failure_model_report.json`; never round them by hand.
