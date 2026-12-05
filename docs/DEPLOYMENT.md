# Deployment (Vercel + Supabase, free tiers)

This guide hosts ManuSense on free tiers. Each part maps to a service:

| Part | Service | Notes |
|---|---|---|
| PostgreSQL | Supabase (free) | Region `ap-southeast-1` (Singapore) |
| API (FastAPI) | Vercel Hobby, Python function, region `sin1` | Same region as the database |
| Frontend (Next.js) | Vercel Hobby | |

> **Status:** the configuration below was tested locally: the build script ran against an empty database and again against a seeded one, and the API ran in serverless mode. It has **not yet been verified on Vercel itself**. Update this note after the first successful deployment.

## What happens on deploy

The backend's `pyproject.toml` tells Vercel's FastAPI preset to run `python -m scripts.deploy_build` after installing dependencies. That script:

1. runs `alembic upgrade head` (every deploy);
2. if the database is **empty**, seeds the demo plant (6 months, 12 machines, plus the 10,000 AI4I rows), registers the committed model (`app/ml/artifacts/failure_model.joblib`, which matches `failure_model_report.json`) and scores the machines. This takes about 20 s locally;
3. if the database is **already seeded**, only checks that a model is registered. Existing data is never reset.

The model is **not** retrained on Vercel. Training needs XGBoost, which would push the function close to Vercel's 500 MB Python bundle limit. The runtime bundle without it is about 320 MB unzipped. Retrain locally (`requirements-dev.txt`) and commit the new artefact if you change the model.

## 1. Database (Supabase)

1. Create a project (free tier) in `ap-southeast-1`.
2. In the SQL editor, create a dedicated role and schema. Generate the password yourself, using letters and digits only so it needs no URL-encoding:

   ```sql
   create role manusense_app login password '<random-password>';
   grant manusense_app to postgres;  -- PostgreSQL 16+: required before giving the role a schema
   create schema manusense authorization manusense_app;
   alter role manusense_app set search_path = manusense;
   ```

   **Why a separate schema:** Supabase exposes the `public` schema through its auto-generated REST API (PostgREST) to anyone holding the project's public `anon` key. Tables in `manusense`, owned by `manusense_app`, are not exposed, and the API never uses Supabase's own keys.

3. Note the two pooler connection strings (**Connect → Connection string**). The user is `manusense_app.<project-ref>`:
   - **Transaction pooler**, port **6543**: used by the running API.
   - **Session pooler**, port **5432**: used for migrations and seeding (DDL and bulk inserts need a session).

## 2. API (Vercel project, root directory `backend`)

Create a Vercel project from the GitHub repository with **Root Directory = `backend`**. The framework is detected as FastAPI. Set these environment variables (Production):

| Variable | Value |
|---|---|
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | `postgresql+psycopg://manusense_app.<ref>:<password>@<pooler-host>:6543/postgres` |
| `DATABASE_POOL` | `null` (no client-side pool, no prepared statements: required behind the transaction pooler) |
| `MIGRATION_DATABASE_URL` | the same, but port `5432` (session pooler) |
| `JWT_SECRET_KEY` | 48+ random characters (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `CORS_ORIGINS` | the frontend URL, e.g. `https://manusense.vercel.app` |
| `ALLOW_REGISTRATION` | `false` |
| `DEMO_USER_PASSWORD` | optional. Leave empty to keep the public demo password shown on the login page |

Mark the database URLs and the JWT secret as **sensitive**. Check `https://<api>.vercel.app/health`: it should return `{"status": "ok", "database": true, …}`.

## 3. Frontend (Vercel project, root directory `frontend`)

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://<api>.vercel.app/api/v1` |
| `NEXT_PUBLIC_SHOW_DEMO_ACCOUNTS` | `true` for a public demo, `false` otherwise |

`NEXT_PUBLIC_*` values are inlined at build time, so **redeploy the frontend after changing them.** Then add the final frontend URL to the API's `CORS_ORIGINS` and redeploy the API.

## Known limitations of this setup

- **The database pauses.** Supabase free projects pause after about a week without activity, and the demo then fails until someone restores the project in the dashboard. For a portfolio link that should always work, plan for that, or visit the site regularly.
- **Cold starts.** The first request after an idle period loads pandas and scikit-learn and takes several seconds. Later requests are fast.
- **No local LLM.** Ollama is not available on Vercel. The assistant runs in rule-based mode, as designed.
- **CORS covers the production URL only.** Frontend preview deployments cannot call the API unless you add their URLs to `CORS_ORIGINS`.
- **The public demo is writable.** With the demo panel shown, anyone can sign in as the demo *admin* and change the tariff, import data or re-run scoring. To restore the data, reset the `manusense` schema, then redeploy the API (the build reseeds an empty database).
- **No rate limiting** on the login endpoint (see the README's security section).
