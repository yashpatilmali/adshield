"""Rule engine, scoring, highlighting and timeline."""
import time

import pytest

from app.data.samples import SAMPLES
from app.engines.detector import detect
from app.engines.highlighter import build_segments
from app.engines.timeline import build_timeline
from app.engines.trust_score import compute_score, risk_level


def audit(text):
    detection = detect(text)
    return detection, compute_score(detection.findings)


def rule_ids(text):
    return {f.rule_id for f in detect(text).findings}


@pytest.mark.parametrize("sample", SAMPLES, ids=[s["id"] for s in SAMPLES])
def test_samples_land_in_expected_band(sample):
    _, score = audit(sample["text"])
    assert score.risk_level == sample["expected_risk"]


@pytest.mark.parametrize("sample", SAMPLES, ids=[s["id"] for s in SAMPLES])
def test_evidence_timeline_and_segments_are_consistent(sample):
    text = sample["text"]
    detection, score = audit(text)
    for finding in detection.findings:
        if finding.start is not None:
            assert text[finding.start:finding.end] == finding.phrase
    segments = build_segments(text, detection.findings, detection.signals)
    assert "".join(s.text for s in segments) == text
    timeline = build_timeline(detection.findings)
    assert 100 - sum(step.points_lost for step in timeline) == score.trust_score


def test_score_is_the_published_weighted_sum():
    _, score = audit("Hurry! Flat 65% OFF. Delivery charges extra. Doctor recommended.")
    total = 100 - sum(d.weight * d.capped_penalty for d in score.dimensions)
    assert score.ceiling is None
    assert abs(score.trust_score - total) <= 0.5


@pytest.mark.parametrize("score,level", [(100, "low"), (80, "low"), (79, "medium"), (50, "medium"), (49, "high"), (0, "high")])
def test_risk_bands(score, level):
    assert risk_level(score) == level


def test_plain_ad_is_not_accused():
    detection, score = audit("Fresh bread baked daily. Visit our shop on MG Road, open 9:00 to 18:00.")
    assert detection.findings == []
    assert score.trust_score == 100


@pytest.mark.parametrize("text", [
    "No hidden charges and no delivery charges apply.",
    "We never promise guaranteed results.",
    "This is not a limited time offer.",
    "Made from 100% cotton with 24 hour customer support.",
    "Offer valid from 1 to 31 March. Starts from 10 March in all stores.",
    "Easy returns, guaranteed returns within 7 days policy.",
])
def test_negations_and_ordinary_wording_are_not_penalised(text):
    critical_or_high = [f for f in detect(text).findings if f.severity == "high"]
    assert critical_or_high == []


def test_negated_claim_is_skipped():
    assert "quality.guaranteed_results" not in rule_ids("We never promise guaranteed results.")


def test_not_only_does_not_negate_a_claim():
    assert "quality.guaranteed_results" in rule_ids("Not only guaranteed results, but independently tested.")


def test_sleep_wording_alone_is_not_an_instant_results_claim():
    found = rule_ids("This eye mask is comfortable while you sleep.")
    assert "quality.instant_results" not in found


def test_wrong_discount_arithmetic_is_caught():
    assert "price.math_mismatch" in rule_ids("Was ₹1,999 now ₹999. 70% OFF today.")


def test_correct_discount_arithmetic_is_marked_consistent():
    detection = detect("MRP ₹2,000 now ₹1,600. 20% off.")
    assert "price.math_mismatch" not in {f.rule_id for f in detection.findings}
    assert any(s.kind == "consistent" for s in detection.signals)


@pytest.mark.parametrize("text", [
    "Was $200, now $20!",
    "Worth Rs. 5,000, yours for Rs. 499",
    "~~₹999~~ ₹99",
    "MRP 2999 @ 299/-",
])
def test_price_formats(text):
    assert detect(text).findings, text


def test_critical_claims_limit_the_score():
    _, one = audit("This syrup cures diabetes.")
    _, two = audit("This syrup cures diabetes. Lose 10 kg in 7 days.")
    assert one.trust_score <= 45 and one.ceiling is not None
    assert two.trust_score <= 25


def test_hinglish_pressure_phrases():
    assert rule_ids("Sirf aaj! Jaldi karo!") >= {"urgency.today_only", "urgency.pressure_words"}


def test_different_ads_give_different_scores():
    scores = {audit(s["text"])[1].trust_score for s in SAMPLES}
    assert len(scores) >= 5


def test_link_is_flagged_but_not_verified():
    detection = detect("Win a prize now! Visit http://amaz0n-login.xyz/verify to claim your reward.")
    ids = {f.rule_id for f in detection.findings}
    assert "link.suspicious" in ids
    assert detection.link_checks
    check = detection.link_checks[0]
    assert check.verdict == "suspicious"
    assert "Not secure (HTTP)" in {s.label for s in check.signals}
    # We must not claim authenticity was verified.
    assert "not verified" in check.summary.lower() or "not be trusted" in check.summary.lower()


@pytest.mark.parametrize("text,rule", [
    ("Book before prices increase!", "urgency.pressure_words"),
    ("Offer ending soon", "urgency.limited_time"),
    ("Only 2 days left", "urgency.deadline_days"),
    ("This tea melts belly fat while you sleep", "quality.rapid_weight_loss"),
    ("Rated 4.8 stars by 12,000 buyers", "quality.popularity"),
    ("90 percent off today", "price.discount_size"),
])
def test_further_phrasings(text, rule):
    assert rule in rule_ids(text)


@pytest.mark.parametrize("text", [
    "Fair skin in just 7 days!", "Get new hair growth within 15 days", "Grow taller in 2 weeks",
])
def test_timed_body_change_is_critical(text):
    found = detect(text).findings
    assert "quality.rapid_body_change" in {f.rule_id for f in found}
    assert compute_score(found).trust_score <= 45


def test_timed_body_change_respects_negation():
    found = detect("We do not promise fair skin in 7 days.").findings
    assert "quality.rapid_body_change" not in {f.rule_id for f in found}


@pytest.mark.parametrize("text", ["1," * 5000, "lose" + " " * 9990, "* " * 5000, "a " * 5000],
                         ids=["commas", "spaces", "asterisks", "letters"])
def test_long_repetitive_input_stays_fast(text):
    """A public text box must not let one odd input stall the server."""
    started = time.perf_counter()
    detect(text)
    assert time.perf_counter() - started < 1.5
