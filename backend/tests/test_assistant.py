"""Assistant tests: intent routing, grounding, fallback and the mocked LLM path."""
import pytest

from app.services.ai_assistant import llm
from app.services.ai_assistant.context import Context, classify
from app.services.ai_assistant.service import answer


@pytest.mark.parametrize("question,intent", [
    ("Which machine has the highest failure risk?", "failure_risk"),
    ("Why did production output decrease this month?", "production_change"),
    ("Which production line has the highest defect rate?", "defect_by_line"),
    ("Summarize the operational performance this week.", "period_summary"),
    ("What actions should the maintenance team prioritize?", "maintenance_priorities"),
    ("Compare energy consumption between Line A and Line B.", "energy_comparison"),
    ("What were the main downtime causes?", "downtime_causes"),
])
def test_intent_classification(question, intent):
    assert classify(question) == intent


def test_unverified_number_detection():
    ctx = Context("x", "t", {"label": "p"}, facts=[{"label": "OEE", "value": "81.2% vs 80.0%", "source": "calc"}])
    assert llm.unverified_numbers("OEE was 81.2% last period.", ctx) == []
    assert llm.unverified_numbers("OEE was 91.7% and 4,210 units.", ctx) == ["4,210", "91.7"]


def test_fallback_when_ollama_unreachable(db):
    llm._status_cache["value"] = None
    res = answer(db, "Which machine has the highest failure risk?")
    assert res["mode"] == "rule_based"
    assert res["llm_error"] and "not reachable" in res["llm_error"]
    assert res["facts"] and res["answer"]


def test_llm_path_uses_only_supplied_context(db, monkeypatch):
    captured = {}
    monkeypatch.setattr(llm, "status", lambda force=False: {"available": True, "selected_model": "fake:1b", "error": None, "models": ["fake:1b"]})

    def fake_generate(question, ctx, model):
        captured["prompt"] = llm.format_context(question, ctx)
        return "Line C has the highest defect rate. Recommended actions:\n- Review tooling. Output was 99,999 units."
    monkeypatch.setattr(llm, "generate", fake_generate)
    res = answer(db, "Which production line has the highest defect rate?")
    assert res["mode"] == "llm" and res["model"] == "fake:1b"
    assert "CONTEXT FACTS" in captured["prompt"] and "quality_inspections" in captured["prompt"]
    assert "99,999" in res["unverified_numbers"]  # hallucinated figure is surfaced
    assert res["facts"]  # retrieved facts are always returned separately from generated text


def test_llm_failure_falls_back(db, monkeypatch):
    monkeypatch.setattr(llm, "status", lambda force=False: {"available": True, "selected_model": "fake", "error": None, "models": []})
    def boom(*a, **k):
        raise TimeoutError("slow")
    monkeypatch.setattr(llm, "generate", boom)
    res = answer(db, "Summarize the operational performance this week.")
    assert res["mode"] == "rule_based" and "TimeoutError" in res["llm_error"]


@pytest.mark.parametrize("question,days", [
    ("Why did production fall last week?", 7),
    ("Summarize this week", 7),
    ("How did we do today?", 1),
    ("Compare energy over the last quarter", 90),
    ("What are the top downtime causes?", 30),
])
def test_resolve_period(db, question, days):
    from app.services.ai_assistant.context import resolve_period
    f, label = resolve_period(db, question)
    assert (f.end - f.start).days + 1 == days, label


def test_resolve_last_month_is_previous_calendar_month(db):
    from app.services.ai_assistant.context import resolve_period
    from app.services.analytics.filters import data_range
    _, hi = data_range(db)
    f, _ = resolve_period(db, "What was the OEE last month?")
    assert f.end < hi.replace(day=1) and f.start.day == 1 and f.end.month == f.start.month
