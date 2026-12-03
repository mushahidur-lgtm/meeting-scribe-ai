"""LLM providers. Kept separate from transcription; selected by SUMMARY_PROVIDER."""

import re

import httpx

from ...config import get_settings
from .schema import NOT_SPECIFIED


class SummarizationError(Exception):
    """Safe-to-display summarisation failure."""


class FakeProvider:
    """Deterministic heuristic extractor. Used by tests/CI/demo; also documents expected JSON shape."""

    name = "fake"

    def complete_json(self, system: str, user: str) -> dict:
        m = re.search(r"<transcript>\n(.*)\n</transcript>", user, re.S)
        text = m.group(1) if m else ""
        lines = [re.sub(r"^\[[\d:]+\]\s*[^:]*:\s*", "", ln).strip() for ln in text.splitlines() if ln.strip()]
        decisions = [ln for ln in lines if re.search(r"\b(decided|agreed to|we will)\b", ln, re.I)]
        questions = [ln for ln in lines if "?" in ln]
        risks = [ln for ln in lines if re.search(r"\brisk|blocker|slip\b", ln, re.I)]
        actions = []
        for ln in lines:
            am = re.search(r"\b([A-Z][a-z]+) will (.+?)(?:[.!?]|$)", ln)
            if am:
                actions.append({"task": f"{am.group(2).strip()}", "assignee": am.group(1), "deadline": NOT_SPECIFIED, "status": "Open"})
            elif re.search(r"\bshould provide\b", ln):
                dm = re.search(r"\bby ([A-Z][a-z]+day)\b", ln)
                actions.append({"task": ln, "assignee": NOT_SPECIFIED, "deadline": dm.group(1) if dm else NOT_SPECIFIED, "status": "Open"})
        nxt = [ln for ln in lines if re.search(r"follow up|next week|next step", ln, re.I)]
        first = lines[0] if lines else ""
        return {
            "overview": f"Discussion of {len(lines)} points. " + first,
            "executive_summary": " ".join(lines[:3]),
            "detailed_summary": " ".join(lines),
            "discussion_points": lines[:6],
            "decisions": decisions,
            "action_items": actions,
            "open_questions": questions,
            "risks": risks,
            "next_steps": nxt,
        }


def _extract_json(raw: str) -> str:
    raw = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", raw, re.S)
    if fence:
        return fence.group(1).strip()
    start, end = raw.find("{"), raw.rfind("}")
    return raw[start : end + 1] if start != -1 and end > start else raw


class AnthropicProvider:
    name = "anthropic"

    def complete_json(self, system: str, user: str) -> str:
        s = get_settings()
        if not s.ai_api_key:
            raise SummarizationError("AI provider is not configured (AI_API_KEY missing).")
        try:
            r = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": s.ai_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": s.ai_model, "max_tokens": 8000, "system": system, "messages": [{"role": "user", "content": user}]},
                timeout=180,
            )
            r.raise_for_status()
            return _extract_json("".join(b.get("text", "") for b in r.json().get("content", [])))
        except httpx.HTTPError as exc:
            raise SummarizationError(f"AI provider request failed ({type(exc).__name__}).") from exc


class OpenAICompatibleProvider:
    """OpenAI-style /chat/completions: OpenAI, Ollama, vLLM, LM Studio (local = no data leaves your machine)."""

    name = "openai_compatible"

    def complete_json(self, system: str, user: str) -> str:
        s = get_settings()
        if not s.ai_base_url:
            raise SummarizationError("AI provider is not configured (AI_BASE_URL missing).")
        headers = {"content-type": "application/json"}
        if s.ai_api_key:
            headers["authorization"] = f"Bearer {s.ai_api_key}"
        try:
            r = httpx.post(
                s.ai_base_url.rstrip("/") + "/chat/completions",
                headers=headers,
                timeout=300,
                json={"model": s.ai_model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
            )
            r.raise_for_status()
            return _extract_json(r.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, IndexError) as exc:
            raise SummarizationError(f"AI provider request failed ({type(exc).__name__}).") from exc


def get_provider():
    p = get_settings().summary_provider
    if p == "fake":
        return FakeProvider()
    if p == "anthropic":
        return AnthropicProvider()
    if p == "openai_compatible":
        return OpenAICompatibleProvider()
    raise SummarizationError(f"Unknown summary provider '{p}'.")
