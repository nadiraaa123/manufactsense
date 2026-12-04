"""Optional local LLM via Ollama's HTTP API. Everything degrades gracefully when it is unavailable."""
from __future__ import annotations

import logging
import re
import time

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)
_status_cache: dict = {"t": 0.0, "value": None}

SYSTEM_PROMPT = """You are ManuSense, an assistant for manufacturing operations managers.
Rules:
- Use ONLY the facts provided in the CONTEXT. Never invent numbers, machines, dates or causes.
- If the facts are insufficient to answer, say so plainly.
- Quote figures exactly as given. Keep the answer under 150 words.
- Structure: a short direct answer (2-4 sentences), then a line 'Recommended actions:' with 1-3 bullet points.
- Model risk scores are estimates, not confirmed failures; say so when discussing risk.
- Data in this demo is synthetic; do not claim live sensor connectivity."""


def status(force: bool = False) -> dict:
    """Return {'available': bool, 'models': [...], 'selected_model': str|None, 'error': str|None}. Cached 30 s."""
    if not force and _status_cache["value"] and time.time() - _status_cache["t"] < 30:
        return _status_cache["value"]
    s = get_settings()
    result = {"available": False, "models": [], "selected_model": None, "error": None, "base_url": s.ollama_base_url}
    try:
        resp = httpx.get(f"{s.ollama_base_url}/api/tags", timeout=2.0)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        result["models"] = models
        if s.ollama_model and s.ollama_model in models:
            result["selected_model"] = s.ollama_model
        elif s.ollama_model:
            result["error"] = f"Configured model '{s.ollama_model}' is not installed"
        elif models:
            result["selected_model"] = models[0]
        else:
            result["error"] = "Ollama is running but no models are installed (e.g. `ollama pull llama3.2:3b`)"
        result["available"] = result["selected_model"] is not None
    except (httpx.HTTPError, ValueError) as exc:
        result["error"] = f"Ollama not reachable at {s.ollama_base_url} ({exc.__class__.__name__})"
    _status_cache.update(t=time.time(), value=result)
    return result


def format_context(question: str, ctx) -> str:
    facts = "\n".join(f"- {f['label']}: {f['value']} [source: {f['source']}]" for f in ctx.facts)
    recs = "\n".join(f"- {r}" for r in ctx.recommendations)
    return (f"QUESTION: {question}\nPERIOD: {ctx.period.get('label')}"
            f"{' (' + ctx.period['start'] + ' to ' + ctx.period['end'] + ')' if ctx.period.get('start') else ''}\n"
            f"CONTEXT FACTS:\n{facts or '- (none)'}\nRULE-BASED SUGGESTIONS:\n{recs or '- (none)'}")


def generate(question: str, ctx, model: str) -> str:
    s = get_settings()
    payload = {"model": model, "stream": False, "options": {"temperature": 0.2},
               "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": format_context(question, ctx)}]}
    resp = httpx.post(f"{s.ollama_base_url}/api/chat", json=payload, timeout=s.ollama_timeout_seconds)
    resp.raise_for_status()
    content = resp.json().get("message", {}).get("content", "").strip()
    if not content:
        raise ValueError("Empty response from model")
    return content


_NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def unverified_numbers(text: str, ctx) -> list[str]:
    """Numbers in the LLM answer that do not appear in the supplied facts (a cheap hallucination check)."""
    def norm(x: str) -> str:
        return x.replace(",", "").rstrip(".").lstrip("0") or "0"
    allowed = {norm(n) for f in ctx.facts for n in _NUM.findall(f"{f['label']} {f['value']}")}
    allowed |= {norm(n) for n in _NUM.findall(" ".join(ctx.recommendations) + " " + ctx.answer + " " + str(ctx.period))}
    out = []
    for n in _NUM.findall(text):
        v = norm(n)
        if len(v) <= 1 or v in allowed:  # ignore list markers and single digits
            continue
        out.append(n)
    return sorted(set(out))
