"""Test configuration: a dedicated PostgreSQL database migrated with Alembic and seeded with a small dataset."""
import os
import tempfile
from datetime import date
from pathlib import Path

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://manusense:manusense@localhost:5432/manusense_test")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["ARTIFACTS_DIR"] = tempfile.mkdtemp(prefix="manusense_artifacts_")
os.environ["OLLAMA_BASE_URL"] = "http://127.0.0.1:9"  # guaranteed unreachable → exercises the fallback
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from alembic import command  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
AI4I_CSV = BACKEND / "data" / "raw" / "ai4i2020.csv"


@pytest.fixture(scope="session")
def migrated_db():
    from app.core.database import engine
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB)
    command.upgrade(cfg, "head")
    yield engine


@pytest.fixture(scope="session")
def seeded_db(migrated_db):
    """Reference data + 28 days of synthetic data + a quick model + scoring."""
    from app.core.config import get_settings
    from app.core.database import SessionLocal
    from app.ml.inference.failure_predictor import get_predictor
    from app.ml.training.train_failure_model import train
    from app.models import MLModel
    from app.services.data_import.ai4i import load_ai4i
    from app.services.scoring_service import score_all
    from scripts import seed

    original_generate = seed.generate
    seed.generate = lambda seed=42: original_generate(seed=seed, start=date(2026, 11, 3), end=date(2026, 11, 30))
    with SessionLocal() as db:
        seed.reset(db)
        ids = seed.seed_reference(db)
        seed.seed_synthetic(db, ids, 42)
        db.commit()
        result = train(load_ai4i(AI4I_CSV), get_settings().artifacts_dir, quick=True)
        best = result.report["models"][result.best_name]
        db.add(MLModel(name="Machine failure risk", version=result.report["version"], algorithm=best["algorithm"],
                       artifact_path="failure_model.joblib", metrics={"test": best["test"]}, decision_threshold=best["cv"]["threshold"],
                       is_active=True))
        db.commit()
        get_predictor.cache_clear()
        score_all(db, get_predictor())
        db.commit()
    seed.generate = original_generate
    yield ids


@pytest.fixture()
def db(seeded_db):
    from app.core.database import SessionLocal
    with SessionLocal() as session:
        yield session


@pytest.fixture(scope="session")
def client(seeded_db):
    from app.main import app
    with TestClient(app) as c:
        yield c


def _token(client, email):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "ManuSense!2026"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin_headers(client):
    return _token(client, "admin@manusense.demo")


@pytest.fixture(scope="session")
def analyst_headers(client):
    return _token(client, "analyst@manusense.demo")


@pytest.fixture(scope="session")
def viewer_headers(client):
    return _token(client, "viewer@manusense.demo")
