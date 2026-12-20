"""The Gemini layer, tested against a fake HTTP transport (no key or network needed)."""
import asyncio
import json

import httpx
import pytest

from app.engines.detector import detect
from app.engines.trust_score import compute_score
from app.services import ai
from app.services.ai.base import AIError
from app.services.ai.gemini import GeminiProvider
from app.services.ai.merge import merge_ai_findings
from app.services.link_service import check_url

AD = "Hurry! Our pillow ends insomnia for everyone."


def ai_item(phrase):
    return {"phrase": phrase, "title": "Sleep cure claim", "dimension": "quality", "severity": "high",
            "status": "unverified", "reason": "Broad health promise.",
            "consumer_explanation": "A pillow cannot promise this.", "verification_question": "What study shows it?"}


def reply(answer: str, status=200):
    body = {"status": "completed", "steps": [
        {"type": "thought", "signature": "x"},
        {"type": "model_output", "content": [{"type": "text", "text": answer}]}]}
    return lambda request: httpx.Response(status, json=body if status == 200 else {"error": {"message": "bad key"}})


def provider(handler):
    return GeminiProvider("test-key", "gemini-test", transport=httpx.MockTransport(handler))


GOOD = json.dumps({"findings": [ai_item("ends insomnia for everyone"), ai_item("words that are not in the ad")],
                   "summary": "One health claim.", "visual_observations": [], "extracted_text": ""})


def test_request_shape_and_parsing():
    seen = {}

    def handler(request):
        seen["url"], seen["key"] = str(request.url), request.headers["x-goog-api-key"]
        seen["body"] = json.loads(request.content)
        return reply(GOOD)(request)

    analysis = asyncio.run(provider(handler).analyze_text(AD))
    assert seen["url"].endswith("/v1beta/interactions") and seen["key"] == "test-key"
    assert seen["body"]["model"] == "gemini-test" and seen["body"]["store"] is False
    assert seen["body"]["response_format"]["mime_type"] == "application/json"
    assert len(analysis.findings) == 2


def test_image_request_sends_the_picture():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return reply(GOOD)(request)

    asyncio.run(provider(handler).analyze_image(b"\xff\xd8fake", "image/jpeg", "ocr text"))
    assert seen["body"]["input"][0]["type"] == "image" and seen["body"]["input"][0]["data"]


def test_ai_adds_real_quotes_discards_invented_ones_and_cannot_raise_the_score():
    analysis = asyncio.run(provider(reply(GOOD)).analyze_text(AD))
    rules = detect(AD).findings
    merged, counts = merge_ai_findings(AD, rules, analysis)
    assert counts == {"added": 1, "enriched": 0, "discarded": 1}
    added = next(f for f in merged if f.source == "ai")
    assert added.phrase == "ends insomnia for everyone"
    assert added.points == 70
    merged_score = compute_score(merged).trust_score
    rules_score = compute_score(detect(AD).findings).trust_score
    assert merged_score < rules_score
    assert (rules_score - merged_score) >= 20


@pytest.mark.parametrize("handler", [
    reply("this is not json"),
    reply(json.dumps({"findings": [{"phrase": "x"}]})),  # breaks the schema
    reply(GOOD, status=400),
])
def test_bad_answers_raise_ai_error(handler):
    with pytest.raises(AIError):
        asyncio.run(provider(handler).analyze_text(AD))


def test_ai_has_material_score_impact():
    text = "Amazing product for everyone."
    analysis = asyncio.run(provider(reply(json.dumps({
        "findings": [ai_item("Amazing product for everyone")],
        "summary": "Broad claim.", "visual_observations": [], "extracted_text": ""
    }))).analyze_text(text))
    merged, counts = merge_ai_findings(text, [], analysis)
    assert counts["added"] == 1
    score = compute_score(merged)
    # One high AI finding should now materially affect the score (35% quality weight * 70 points = 24.5 deduction).
    assert merged[0].points == 70
    assert score.trust_score == 76
    assert score.risk_level == "medium" 


def test_api_uses_ai_when_available(client, monkeypatch):
    monkeypatch.setattr(ai, "get_ai_provider", lambda: provider(reply(GOOD)))
    body = client.post("/api/audit/text", json={"text": AD, "use_ai": True}).json()
    assert body["ai"]["used"] is True and body["ai"]["added"] == 1
    assert any(f["source"] == "ai" for f in body["findings"])


def test_api_falls_back_when_ai_fails(client, monkeypatch):
    monkeypatch.setattr(ai, "get_ai_provider", lambda: provider(reply(GOOD, status=400)))
    body = client.post("/api/audit/text", json={"text": AD, "use_ai": True}).json()
    assert body["ai"]["used"] is False and "rule-based" in body["ai"]["message"]
    assert body["findings"]


LINK_GOOD = json.dumps({
    "verdict": "suspicious",
    "confidence": "high",
    "summary": "Page asks for OTP and impersonates a bank login.",
    "signals": [
        {"label": "OTP request", "detail": "Page asks user to enter OTP/password.", "severity": "high"},
        {"label": "Brand impersonation", "detail": "Uses bank branding on unrelated domain.", "severity": "high"}
    ]
})


def test_gemini_link_request_uses_url_context_tool():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return reply(LINK_GOOD)(request)

    analysis = asyncio.run(provider(handler).analyze_link("https://example.com/login", {"domain": "example.com"}))
    assert seen["body"]["tools"] == [{"type": "url_context"}]
    assert "https://example.com/login" in seen["body"]["input"][0]["text"]
    assert analysis.verdict == "suspicious"
    assert analysis.signals[0].label == "OTP request"


def test_check_url_uses_gemini_url_context_when_requested(monkeypatch):
    monkeypatch.setattr(ai, "get_ai_provider", lambda: provider(reply(LINK_GOOD)))

    async def fake_inspect(url, normalized, timeout=8.0, do_content=False):
        from app.schemas.audit import LinkCheck
        return LinkCheck(url=url, normalized_url=normalized, domain="example.com", final_url=normalized,
                         verdict="unverified", title="t", summary="s", redirect_chain=[normalized], http_status=200)

    monkeypatch.setattr("app.services.link_service.inspect_link", fake_inspect)
    monkeypatch.setattr("app.services.link_service.get_link_intel_provider", lambda: None)
    # avoid DNS resolution in SSRF guard by making validator no-op for this public test URL
    async def ok_validated(url): return url
    monkeypatch.setattr("app.services.link_service._validated_url", ok_validated)

    result = asyncio.run(check_url("https://example.com/login", use_ai=True))
    assert result.verdict == "suspicious"
    assert any(s.source == "gemini_url_context" for s in result.signals)
    assert any("OTP request" == s.label for s in result.signals)


def test_check_url_ai_failure_is_fail_safe(monkeypatch):
    monkeypatch.setattr(ai, "get_ai_provider", lambda: provider(reply(LINK_GOOD, status=400)))
    async def fake_inspect(url, normalized, timeout=8.0, do_content=False):
        from app.schemas.audit import LinkCheck
        return LinkCheck(url=url, normalized_url=normalized, domain="example.com", final_url=normalized,
                         verdict="unverified", title="t", summary="s", redirect_chain=[normalized], http_status=200)
    monkeypatch.setattr("app.services.link_service.inspect_link", fake_inspect)
    monkeypatch.setattr("app.services.link_service.get_link_intel_provider", lambda: None)
    async def ok_validated(url): return url
    monkeypatch.setattr("app.services.link_service._validated_url", ok_validated)

    result = asyncio.run(check_url("https://example.com/login", use_ai=True))
    assert result.verdict != "safe"
    assert any(s.source == "gemini_url_context" and "failed" in s.label.lower() for s in result.signals)


def test_marketplace_scam_rules_detect_chat_instructions():
    text = ("iPhone 13 for 12000. Pay token amount first, send UPI PIN/OTP, "
            "courier fee extra. Move to WhatsApp: 9876543210. Pay via UPI and scan this QR code. "
            "Enter this code to receive refund.")
    findings = detect(text).findings
    ids = {f.rule_id for f in findings}
    assert "price.advance_payment_scam" in ids
    assert "price.upi_qr_request" in ids
    assert "price.otp_request" in ids
    assert "quality.off_platform_contact" in ids
    assert "quality.refund_code_scam" in ids
    score = compute_score(findings)
    # advance payment + QR/UPI + OTP + refund-code are high-severity cues.
    assert score.trust_score <= 70
