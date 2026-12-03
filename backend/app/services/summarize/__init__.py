import json

from pydantic import ValidationError

from .fidelity import enforce_fidelity
from .prompts import SYSTEM, build_user_prompt
from .providers import SummarizationError, get_provider
from .schema import FORMATS, SummaryData

__all__ = ["FORMATS", "SummarizationError", "SummaryData", "summarize"]


def summarize(transcript_text: str, fmt: str, title: str, attendees: list[str], speakers: list[str]) -> tuple[SummaryData, str]:
    if fmt not in FORMATS:
        raise SummarizationError(f"Unknown format '{fmt}'.")
    if not transcript_text.strip():
        raise SummarizationError("The transcript is empty; nothing to summarize.")
    provider = get_provider()
    out = provider.complete_json(SYSTEM, build_user_prompt(transcript_text, fmt, title, attendees))
    try:
        data = SummaryData.model_validate(out if isinstance(out, dict) else json.loads(out))
    except (ValidationError, json.JSONDecodeError) as exc:
        raise SummarizationError("The AI provider returned an unusable response. Please retry.") from exc
    data = enforce_fidelity(data, transcript_text, attendees + speakers)
    return data, provider.name
