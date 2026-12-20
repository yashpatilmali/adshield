"""Orchestrates one audit: rules, optional AI, score, timeline, advisory."""
from datetime import datetime, timezone

from app.engines.detector import detect
from app.engines.highlighter import build_segments
from app.engines.text_utils import mostly_unreadable
from app.engines.timeline import build_timeline
from app.engines.trust_score import compute_score
from app.models.rule import SEVERITY_RANK
from app.schemas.audit import AIInfo, AuditResult, OCRInfo
from app.services import ai
from app.services.advisory_service import build_advisory
from app.services.ai.base import AIError
from app.services.ai.merge import merge_ai_findings


class UnreadableAd(Exception):
    """The rules cannot read this ad and no AI is available, so there is nothing honest to report."""


def _title(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= 70 else line[:67].rstrip() + "..."


def _annotate_ocr(ocr: dict, findings) -> OCRInfo:
    """Give each OCR line the colour of the most serious finding that touches it."""
    for line in ocr["lines"]:
        hits = [f for f in findings if f.start is not None and f.start < line["end"] and line["start"] < f.end]
        if hits:
            worst = max(hits, key=lambda f: SEVERITY_RANK[f.severity])
            line["level"], line["finding_id"] = worst.severity, worst.id
    return OCRInfo(**{k: v for k, v in ocr.items() if k != "text"})


async def run_audit(text: str, *, use_ai: bool = False, ocr: dict | None = None,
                    vision: tuple[bytes, str] | None = None,
                    check_links: bool = True, inspect_link_content: bool = False) -> AuditResult:
    """Audit `text`. `vision` is (image bytes, mime type) when image inspection was requested."""
    detection = detect(text)
    if not check_links:
        detection.link_checks = []
        detection.findings = [f for f in detection.findings if not str(f.rule_id).startswith('link.')]
    elif detection.link_checks:
        from app.services.link_service import enrich_detected_links
        try:
            detection.findings, detection.link_checks = await enrich_detected_links(
                detection.findings, detection.link_checks, inspect_content=inspect_link_content)
        except Exception:
            # Fail safe: keep local heuristic link checks.
            pass
    findings = detection.findings
    info = AIInfo(requested=use_ai or vision is not None)
    observations: list[str] = []

    if info.requested:
        provider = ai.get_ai_provider()
        if provider is None:
            info.message = "No AI key is configured, so this result comes from the rule engine only."
        else:
            info.provider, info.model = provider.name, provider.model
            try:
                analysis = (await provider.analyze_image(*vision, text) if vision
                            else await provider.analyze_text(text))
                findings, counts = merge_ai_findings(text, findings, analysis)
                observations = analysis.visual_observations if vision else []
                info = info.model_copy(update={"used": True, "summary": analysis.summary, **counts})
            except AIError as error:
                reason = str(error).rstrip().rstrip(".")
                info.message = f"AI analysis was not available ({reason}). Showing the rule-based result."

    notice = None
    if mostly_unreadable(text) and not info.used:
        if not findings:
            raise UnreadableAd(
                "Most of this ad is in a script the rule engine cannot read (it reads English and a few Hinglish "
                "phrases), so it was not scored. Turn on AI analysis, or paste an English version.")
        notice = ("Much of this ad is in a script the rule engine cannot read. Only the English parts were "
                  "checked, so there may be problems it missed.")

    score = compute_score(findings)
    signals = [s for s in detection.signals
               if not any(f.start is not None and f.start < s.end and s.start < f.end for f in findings)]
    return AuditResult(
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        source_type="image" if ocr is not None else "text",
        title=_title(text), text=text, score=score, findings=findings, signals=signals,
        segments=build_segments(text, findings, signals), timeline=build_timeline(findings),
        advisory=build_advisory(findings, score, notice), ai=info, notice=notice,
        ocr=_annotate_ocr(ocr, findings) if ocr is not None else None,
        visual_observations=observations, link_checks=detection.link_checks,
    )
