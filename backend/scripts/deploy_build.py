"""Build step for hosted deployments (Vercel runs it after installing dependencies).

1. Apply Alembic migrations.
2. If the database is empty: seed the demo plant, register the committed model, score the machines.
   If it is already seeded: only make sure a model is registered. Existing data is never reset.

Runs only when MIGRATION_DATABASE_URL is set (a direct or session-mode connection: transaction poolers
do not support the DDL and bulk inserts done here). Without it the step is skipped, so builds that
have no database configured, such as previews, still succeed.

Usage:  python -m scripts.deploy_build
"""
import os
import subprocess
import sys


def run(env: dict, *args: str) -> None:
    print(f"\n$ python {' '.join(args)}", flush=True)
    subprocess.run([sys.executable, *args], check=True, env=env)


def main() -> int:
    url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not url:
        print("MIGRATION_DATABASE_URL is not set; skipping migrations and seeding.")
        return 0
    # Child processes talk to the database over the direct connection with a normal pool.
    env = {**os.environ, "DATABASE_URL": url, "DATABASE_POOL": "queue"}
    run(env, "-m", "alembic", "upgrade", "head")
    probe = subprocess.run(
        [sys.executable, "-c",
         "from sqlalchemy import select;from app.core.database import SessionLocal;from app.models import Organization;"
         "db=SessionLocal();print('seeded' if db.execute(select(Organization.id)).first() else 'empty')"],
        check=True, env=env, capture_output=True, text=True,
    )
    state = probe.stdout.strip().splitlines()[-1]
    print(f"\nDatabase state: {state}", flush=True)
    if state == "empty":
        run(env, "-m", "scripts.seed")
        run(env, "-m", "scripts.register_model")
        run(env, "-m", "scripts.score")
    else:
        run(env, "-m", "scripts.register_model")
    return 0


if __name__ == "__main__":
    sys.exit(main())
