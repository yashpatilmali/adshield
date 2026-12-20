"""Turns findings into plain-language consumer advice. No legal verdicts."""
from app.models.rule import SEVERITY_RANK
from app.schemas.audit import Advisory, AdvisoryElement, Finding, Recommendation, ScoreBreakdown

_DIMENSION_PHRASES = {
    "price": "the price or conditions",
    "urgency": "pressure to buy quickly",
    "quality": "product or guarantee claims",
}


def _unique(items: list[str], limit: int) -> list[str]:
    return list(dict.fromkeys(items))[:limit]


def _overall(score: ScoreBreakdown, findings: list[Finding]) -> str:
    suspicious_count = sum(f.status == "suspicious" for f in findings)
    unverified_count = sum(f.status == "unverified" for f in findings)
    areas = [_DIMENSION_PHRASES[d.key] for d in score.dimensions if d.issues]
    joined = areas[0] if len(areas) == 1 else ", ".join(areas[:-1]) + " and " + areas[-1] if areas else ""
    if not findings:
        return ("No suspicious wording was detected. That is not proof that the claims are true, "
                "so normal shopping care still applies.")

    pattern = "pattern" if suspicious_count == 1 else "patterns"
    assessment = (
        f"Detected {suspicious_count} suspicious wording {pattern} related to {joined}."
        if suspicious_count else "No suspicious wording pattern was detected."
    )
    if unverified_count:
        claims = "claim" if unverified_count == 1 else "claims"
        verb = "needs" if unverified_count == 1 else "need"
        additional = "additional " if suspicious_count else ""
        assessment += f" {unverified_count} {additional}{claims} {verb} independent verification."
    if score.risk_level == "high":
        assessment += " The combined shopping-risk score is high; verify before paying."
    elif score.risk_level == "medium":
        assessment += " The combined shopping-risk score is medium; check these points before buying."
    else:
        assessment += " The combined shopping-risk score is low; confirm the final price and terms."
    return assessment + " A suspicious label is not proof that an ad is false or illegal."


def _verify_list(findings: list[Finding]) -> list[str]:
    dimensions = {f.dimension for f in findings}
    rules = {f.rule_id for f in findings}
    checks = ["Read the final payable amount at checkout, including delivery and taxes."]
    if "price" in dimensions:
        checks.append("Compare the price with at least two other sellers or a price-history tool.")
    if "urgency" in dimensions:
        checks.append("Reload the page or come back later: see whether the timer or stock count resets.")
    if rules & {"quality.certification", "quality.clinical_claim", "quality.authority_endorsement"}:
        checks.append("Look up any certificate, licence or study on the issuing body's official website.")
    if any(r.startswith("link.") for r in rules):
        checks.append("Do not open ad links blindly. Type the brand's official website yourself and compare the exact domain.")
    if "quality" in dimensions:
        checks.append("Search for independent reviews outside the seller's own page.")
    checks.append("Read the return, refund and warranty terms.")
    checks.append("Confirm the seller's legal name, address and working contact details.")
    return _unique(checks, 7)


def _precautions(findings: list[Finding], score: ScoreBreakdown) -> list[str]:
    rules = {f.rule_id for f in findings}
    precautions = []
    health = {"quality.cure_claim", "quality.rapid_weight_loss", "quality.rapid_body_change", "quality.absolute_safety",
              "quality.no_effort", "quality.body_claim", "quality.miracle"}
    if rules & health:
        precautions.append("Talk to a doctor or pharmacist before using it, and do not stop prescribed medicine.")
    if rules & {"quality.guaranteed_returns", "quality.easy_income"}:
        precautions.append("Check that the company is registered with the financial regulator (SEBI in India) "
                           "before sending any money.")
    if "price.auto_renew" in rules:
        precautions.append("Set a reminder to cancel before the renewal date, and check how to cancel first.")
    if any(r.startswith("link.") for r in rules):
        precautions.append("Do not enter passwords, OTPs, or card/UPI details on a link from an ad until you verify the domain.")
    if score.risk_level != "low":
        precautions.append("Prefer cash on delivery or a credit card over advance bank or UPI transfers.")
    precautions.append("Save a screenshot of the advertisement and keep your bill.")
    precautions.append("Never share an OTP, UPI PIN or card CVV with a seller.")
    if score.risk_level == "high":
        precautions.append("If you have already paid and feel misled, you can contact India's National Consumer "
                           "Helpline on 1915 or at consumerhelpline.gov.in.")
    return _unique(precautions, 6)


def build_advisory(findings: list[Finding], score: ScoreBreakdown, notice: str | None = None) -> Advisory:
    ranked = sorted(findings, key=lambda f: (-SEVERITY_RANK[f.severity], -f.points))
    def elements_for(status: str) -> list[AdvisoryElement]:
        return [
            AdvisoryElement(finding_id=f.id, phrase=f.phrase, title=f.title,
                            explanation=f.consumer_explanation, severity=f.severity)
            for f in ranked if f.status == status
        ][:6]

    questions = _unique(
        [f.question for f in ranked] + ["What is the total amount I will pay, including all charges?",
                                        "What is your return and refund policy?"], 6)
    recommendation = {
        "high": Recommendation(
            action="Do not pay yet",
            text="Hold off until the main claims are independently confirmed. A genuine seller can answer the "
                 "questions above; if they cannot or will not, walk away."),
        "medium": Recommendation(
            action="Verify before you pay",
            text="Get clear answers to the questions above first. Do not let a deadline decide for you."),
        "low": Recommendation(
            action="Proceed with normal care",
            text="Nothing serious stood out. Still confirm the final price and return terms before paying."),
    }[score.risk_level]
    if notice and score.risk_level == "low":
        recommendation = Recommendation(
            action="Check this ad another way",
            text="It was not properly read. Ask someone who reads the language, or turn on AI analysis.")
    return Advisory(
        overall_assessment=notice if notice and score.risk_level == "low" else _overall(score, findings),
        suspicious_elements=elements_for("suspicious"), unverified_claims=elements_for("unverified"),
        seller_questions=questions,
        verify_before_payment=_verify_list(findings), precautions=_precautions(findings, score),
        final_recommendation=recommendation,
    )
