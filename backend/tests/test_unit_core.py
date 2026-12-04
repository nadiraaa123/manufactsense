"""Unit tests: security, analytics math, filters, synthetic generator, AI4I loader."""
import math
from datetime import date, timedelta
from types import SimpleNamespace

import jwt
import numpy as np
import pandas as pd
import pytest

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.data_generation.synthetic import ai4i_failure_modes, generate
from app.services.analytics.filters import AnalyticsFilter
from app.services.analytics.production import derive, loss_waterfall, pct_change
from app.services.data_import.ai4i import load_ai4i, normalise_columns
from tests.conftest import AI4I_CSV


def test_password_hashing_roundtrip():
    h = hash_password("S3cret-pass")
    assert h != "S3cret-pass"
    assert verify_password("S3cret-pass", h)
    assert not verify_password("wrong", h)
    assert not verify_password("x", "not-a-bcrypt-hash")


def test_jwt_roundtrip_and_expiry():
    token = create_access_token("42", "analyst")
    payload = decode_access_token(token)
    assert payload["sub"] == "42" and payload["role"] == "analyst"
    expired = create_access_token("42", "analyst", expires_minutes=-1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(expired)


def _row(**kw):
    base = dict(planned=900, downtime=90, target=1000, actual=900, good=882, ideal_minutes=729, records=2)
    base.update(kw)
    return SimpleNamespace(**base)


def test_oee_is_product_of_summed_components():
    k = derive(_row())
    assert k["run_minutes"] == 810
    assert k["availability"] == pytest.approx(810 / 900)
    assert k["performance"] == pytest.approx(729 / 810)
    assert k["quality"] == pytest.approx(882 / 900)
    assert k["oee"] == pytest.approx(k["availability"] * k["performance"] * k["quality"])
    assert k["target_achievement"] == pytest.approx(0.9)
    assert k["defect_rate"] == pytest.approx(18 / 900)


def test_derive_handles_empty_selection():
    k = derive(_row(planned=0, downtime=0, target=0, actual=0, good=0, ideal_minutes=0, records=0))
    assert k["oee"] is None and k["availability"] is None and k["target_achievement"] is None


def test_loss_waterfall_reconciles_to_good_output():
    k = derive(_row())
    stages = loss_waterfall(k)
    assert stages[0]["units"] + sum(s["units"] for s in stages[1:4]) == pytest.approx(stages[-1]["units"], abs=2)


def test_pct_change():
    assert pct_change(110, 100) == pytest.approx(0.1)
    assert pct_change(5, 0) is None
    assert pct_change(None, 3) is None


def test_previous_period_has_same_length_and_is_adjacent():
    f = AnalyticsFilter(date(2026, 11, 1), date(2026, 11, 30))
    p = f.previous()
    assert p.days == f.days == 30
    assert p.end == f.start - timedelta(days=1)


def test_synthetic_generator_is_reproducible_and_consistent():
    a = generate(seed=7, start=date(2026, 11, 1), end=date(2026, 11, 7))
    b = generate(seed=7, start=date(2026, 11, 1), end=date(2026, 11, 7))
    assert a.production == b.production and a.readings == b.readings
    df = pd.DataFrame(a.production)
    assert len(df) == 12 * 7 * 3
    assert (df.good_units <= df.actual_units).all()
    assert (df.downtime_minutes <= df.planned_minutes).all()
    assert (df.source == "synthetic").all()
    e = pd.DataFrame(a.energy)
    assert (e.kwh_idle <= e.kwh_total).all()
    c = generate(seed=8, start=date(2026, 11, 1), end=date(2026, 11, 7))
    assert c.production != a.production


def test_ai4i_failure_rules():
    rng = np.random.default_rng(0)
    healthy = ai4i_failure_modes(300, 310, 1500, 40, 50, "L", 220, rng)
    assert "HDF" not in healthy and "PWF" not in healthy and "OSF" not in healthy and "TWF" not in healthy
    assert "HDF" in ai4i_failure_modes(300, 308, 1300, 40, 50, "L", 220, rng)
    assert "PWF" in ai4i_failure_modes(300, 310, 2800, 40, 50, "L", 220, rng)  # 11.7 kW
    assert "OSF" in ai4i_failure_modes(300, 310, 1500, 60, 200, "L", 230, rng)  # 12000 > 11000
    assert "TWF" in ai4i_failure_modes(300, 310, 1500, 40, 225, "H", 220, rng)


def test_ai4i_loader_matches_published_statistics():
    df = load_ai4i(AI4I_CSV)
    assert len(df) == 10000
    assert int(df.machine_failure.sum()) == 339
    assert df.product_type.value_counts().to_dict() == {"L": 6000, "M": 2997, "H": 1003}


def test_ai4i_column_aliases():
    df = pd.DataFrame({"UDI": [1], "Product ID": ["M1"], "Type": ["M"], "Air temperature [K]": [300.0],
                       "Process temperature [K]": [310.0], "Rotational speed [rpm]": [1500], "Torque [Nm]": [40.0],
                       "Tool wear [min]": [0], "Machine failure": [0], "TWF": [0], "HDF": [0], "PWF": [0], "OSF": [0], "RNF": [0]})
    out = normalise_columns(df)
    assert "air_temperature_k" in out.columns and "machine_failure" in out.columns
    with pytest.raises(ValueError):
        normalise_columns(df.drop(columns=["Torque [Nm]"]))


def test_power_formula_matches_ai4i_definition():
    assert 40 * 1500 * 2 * math.pi / 60 == pytest.approx(6283.2, rel=1e-4)


def test_settings_reject_placeholder_and_short_jwt_secrets(monkeypatch):
    import pytest
    from pydantic import ValidationError

    from app.core.config import Settings
    for bad in ("replace-with-a-long-random-string-xxxxxxxxxxxxxxxx", "short"):
        monkeypatch.setenv("JWT_SECRET_KEY", bad)
        with pytest.raises(ValidationError):
            Settings(_env_file=None)
    monkeypatch.setenv("JWT_SECRET_KEY", "k" * 40)
    assert Settings(_env_file=None).jwt_secret_key == "k" * 40


def test_pyproject_dependencies_match_requirements():
    """Vercel installs from pyproject.toml, local setups from requirements.txt; they must not drift."""
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text())["project"]["dependencies"]
    reqs = [ln.strip() for ln in (root / "requirements.txt").read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    assert sorted(pyproject) == sorted(reqs)
    assert not any(r.startswith(("xgboost", "pytest", "ruff")) for r in reqs), "dev-only packages belong in requirements-dev.txt"
