from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.services.ai_assistant import llm
from app.services.ai_assistant.context import SUGGESTED_QUESTIONS, build_context

log = logging.getLogger(__name__)


def answer(db: Session, question: str, use_llm: bool = True) -> dict:
    ctx = build_context(db, question)
    result = {
        "question": question, "intent": ctx.intent, "title": ctx.title, "period": ctx.period,
        "facts": ctx.facts, "recommendations": ctx.recommendations, "links": ctx.links,
        "answer": ctx.answer, "mode": "rule_based", "model": None, "llm_error": None, "unverified_numbers": [],
        "suggestions": [q for q in SUGGESTED_QUESTIONS if q != question][:4],
    }
    if not use_llm:
        return result
    st = llm.status()
    if not st["available"]:
        result["llm_error"] = st["error"]
        return result
    try:
        text = llm.generate(question, ctx, st["selected_model"])
        result.update(answer=text, mode="llm", model=st["selected_model"], unverified_numbers=llm.unverified_numbers(text, ctx))
    except Exception as exc:  # network errors, timeouts, malformed responses — fall back, never fail the request
        log.warning("LLM generation failed, using rule-based answer: %s", exc)
        result["llm_error"] = f"Local model call failed ({exc.__class__.__name__}); showing the rule-based answer."
    return result
