"""Post-hoc grounding check: assignees/deadlines the model produced must appear in the transcript."""

import re

from .schema import NOT_SPECIFIED, SummaryData


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def enforce_fidelity(data: SummaryData, transcript: str, known_names: list[str]) -> SummaryData:
    hay = _norm(transcript) + " " + " ".join(_norm(n) for n in known_names)
    for item in data.action_items:
        for field in ("assignee", "deadline"):
            val = getattr(item, field)
            if not val or _norm(val) == _norm(NOT_SPECIFIED):
                setattr(item, field, NOT_SPECIFIED)
            elif not re.search(r"(?<!\w)" + re.escape(_norm(val)) + r"(?!\w)", hay):
                setattr(item, field, NOT_SPECIFIED)
        if not item.status:
            item.status = "Open"
    return data
