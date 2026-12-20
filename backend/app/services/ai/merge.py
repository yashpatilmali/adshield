"""Adds AI findings on top of the rule findings.

The AI can only ADD evidence. It can never remove a rule finding or raise the score,
so text inside an ad that tries to manipulate the model cannot make the ad look safer.
A phrase the AI quotes must really exist in the ad, otherwise it is discarded.
"""
import re

from app.engines.detector import assign_ids
from app.engines.text_utils import normalize, overlaps
from app.models.rule import DIMENSION_LABELS
from app.schemas.audit import Finding
from app.services.ai.base import AIAnalysis

# AI findings materially affect score (additive only; they can never remove rule findings or raise score).
AI_POINTS = {"high": 70, "medium": 45, "verify": 20}
AI_DIMENSION_CAP = 100


def locate(text: str, phrase: str) -> tuple[int, int] | None:
    words = normalize(phrase).strip().strip('"').split()
    if not words:
        return None
    match = re.search(r"\s+".join(map(re.escape, words)), normalize(text), re.IGNORECASE)
    return (match.start(), match.end()) if match else None


def merge_ai_findings(text: str, findings: list[Finding], analysis: AIAnalysis) -> tuple[list[Finding], dict]:
    merged = list(findings)
    used_points: dict[str, float] = {}
    stats = {"added": 0, "enriched": 0, "discarded": 0}
    for item in analysis.findings:
        span = locate(text, item.phrase)
        if span is None:
            stats["discarded"] += 1
            continue
        start, end = span
        existing = next((f for f in merged if f.start is not None and overlaps(f.start, f.end, start, end)), None)
        if existing:
            if existing.source == "rules" and not any(a.startswith("AI: ") for a in existing.also):
                existing.also.append(f"AI: {item.reason}")
                stats["enriched"] += 1
            continue
        points = max(0, min(AI_POINTS[item.severity], AI_DIMENSION_CAP - used_points.get(item.dimension, 0)))
        used_points[item.dimension] = used_points.get(item.dimension, 0) + points
        merged.append(Finding(
            rule_id="ai.semantic", dimension=item.dimension, category=DIMENSION_LABELS[item.dimension],
            severity=item.severity, status=item.status, title=item.title, tactic="Contextual claim",
            phrase=text[start:end], start=start, end=end, points=points, why=item.reason,
            consumer_explanation=item.consumer_explanation, question=item.verification_question, source="ai",
        ))
        stats["added"] += 1
    return assign_ids(merged), stats
