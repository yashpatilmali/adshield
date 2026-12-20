"""Pydantic models for the audit API."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Dimension = Literal["price", "urgency", "quality"]
Severity = Literal["high", "medium", "verify"]
ClaimStatus = Literal["suspicious", "unverified"]
RiskLevel = Literal["low", "medium", "high"]
MAX_TEXT_LENGTH = 10_000


class TextAuditRequest(BaseModel):
    text: str = Field(..., max_length=MAX_TEXT_LENGTH)
    use_ai: bool = False
    check_links: bool = True
    inspect_link_content: bool = False

    @field_validator("text")
    @classmethod
    def not_empty(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Paste at least a few words of advertisement text.")
        return value


class Finding(BaseModel):
    id: str = ""
    rule_id: str
    dimension: Dimension
    category: str
    severity: Severity
    status: ClaimStatus
    title: str
    tactic: str
    phrase: str
    start: int | None = None  # None: the finding is about the ad as a whole
    end: int | None = None
    points: float
    why: str
    consumer_explanation: str
    question: str
    source: Literal["rules", "ai"] = "rules"
    critical: bool = False
    also: list[str] = Field(default_factory=list)


class Signal(BaseModel):
    """Something that did NOT raise a concern: a stated term or a sum that adds up."""

    id: str = ""
    kind: Literal["consistent", "disclosed"]
    title: str
    note: str
    phrase: str
    start: int
    end: int


class Reason(BaseModel):
    finding_id: str
    title: str
    phrase: str
    severity: Severity
    points: float


class DimensionScore(BaseModel):
    key: Dimension
    label: str
    weight: float
    score: int
    penalty_points: float
    capped_penalty: float
    deduction: float
    issues: int
    reasons: list[Reason]


class Ceiling(BaseModel):
    limit: int
    deduction: float
    reason: str


class ScoreBreakdown(BaseModel):
    trust_score: int
    risk_level: RiskLevel
    risk_label: str
    dimensions: list[DimensionScore]
    ceiling: Ceiling | None = None


class Segment(BaseModel):
    text: str
    level: Literal["high", "medium", "verify", "clear"] | None = None
    ref: str | None = None


class TimelineStep(BaseModel):
    step: int
    finding_id: str
    scope: Literal["phrase", "ad"]
    phrase: str
    title: str
    tactic: str
    severity: Severity
    status: ClaimStatus
    explanation: str
    points_lost: int
    score_after: int


class AdvisoryElement(BaseModel):
    finding_id: str
    phrase: str
    title: str
    explanation: str
    severity: Severity


class Recommendation(BaseModel):
    action: str
    text: str


class Advisory(BaseModel):
    overall_assessment: str
    suspicious_elements: list[AdvisoryElement]
    unverified_claims: list[AdvisoryElement] = Field(default_factory=list)
    seller_questions: list[str]
    verify_before_payment: list[str]
    precautions: list[str]
    final_recommendation: Recommendation


class AIInfo(BaseModel):
    requested: bool = False
    used: bool = False
    provider: str | None = None
    model: str | None = None
    added: int = 0
    enriched: int = 0
    discarded: int = 0
    summary: str = ""
    message: str | None = None


class OCRLine(BaseModel):
    text: str
    confidence: float
    box: tuple[float, float, float, float]  # x0, y0, x1, y1 in image pixels
    start: int = 0
    end: int = 0
    level: Severity | None = None
    finding_id: str | None = None


class OCRInfo(BaseModel):
    engine: str
    width: int
    height: int
    mean_confidence: float
    lines: list[OCRLine]


class LinkSignal(BaseModel):
    label: str
    detail: str
    severity: Severity = "verify"
    source: str = "heuristic"  # heuristic | fetch | content | google_safe_browsing | link_intel


class LinkContentInspection(BaseModel):
    final_url: str = ""
    title: str = ""
    text_excerpt: str = ""
    login_form_detected: bool = False
    payment_form_detected: bool = False
    download_prompt_detected: bool = False
    brand_mentions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    # Marketplace/listing analysis (best-effort from static public content).
    listing_available: bool = False
    listing_title: str = ""
    listing_price: str = ""
    listing_description: str = ""
    seller_name: str = ""
    seller_age: str = ""
    location_claims: list[str] = Field(default_factory=list)
    photo_reuse_hint: str = ""
    scam_cues: list[str] = Field(default_factory=list)
    buyer_checks: list[str] = Field(default_factory=list)


class LinkCheck(BaseModel):
    url: str
    normalized_url: str
    domain: str
    final_url: str = ""
    verdict: Literal["suspicious", "unverified", "no_known_threat", "clear"]
    title: str
    summary: str
    redirect_chain: list[str] = Field(default_factory=list)
    http_status: int | None = None
    checked_at: str | None = None
    signals: list[LinkSignal] = Field(default_factory=list)
    content_inspection: LinkContentInspection | None = None


class AuditResult(BaseModel):
    id: int | None = None
    created_at: str
    source_type: Literal["text", "image"]
    title: str
    text: str
    score: ScoreBreakdown
    findings: list[Finding]
    signals: list[Signal]
    segments: list[Segment]
    timeline: list[TimelineStep]
    advisory: Advisory
    ai: AIInfo
    ocr: OCRInfo | None = None
    notice: str | None = None
    visual_observations: list[str] = Field(default_factory=list)
    image_url: str | None = None
    link_checks: list[LinkCheck] = Field(default_factory=list)
