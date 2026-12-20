"""Deterministic URL/link checks.

This module does NOT browse the web or verify destination content. It only inspects
the URL text that appears in the ad and reports visible risk signals.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from app.models.rule import DIMENSION_LABELS
from app.schemas.audit import Finding, LinkCheck, LinkSignal

URL_RE = re.compile(r"\b((?:https?://|www\.)[^\s<>'\")]+)", re.IGNORECASE)
TRAILING_PUNCT = ".,;:!?)]}>\"'"
SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly",
    "rb.gy", "cutt.ly", "shorturl.at", "rebrand.ly", "tiny.cc", "t.ly",
}
SUSPICIOUS_TLDS = {
    "xyz", "top", "click", "loan", "work", "gq", "tk", "ml", "cf", "ga", "zip", "mov",
}
BRAND_KEYWORDS = {
    "amazon", "flipkart", "meesho", "myntra", "google", "paypal", "apple", "microsoft",
    "facebook", "instagram", "whatsapp", "telegram", "sbi", "hdfc", "icici", "axis",
    "paytm", "phonepe", "bhim", "upi",
}
ACTION_WORDS = {"login", "verify", "secure", "update", "payment", "refund", "claim", "winner", "kyc", "account", "signin", "password", "otp"}


def _clean_url(raw: str) -> str:
    url = raw.strip().strip(TRAILING_PUNCT)
    while url.endswith(")") and url.count(")") > url.count("("):
        url = url[:-1]
    return url


def extract_urls(text: str) -> list[tuple[str, int, int]]:
    seen: set[str] = set()
    out: list[tuple[str, int, int]] = []
    for m in URL_RE.finditer(text):
        raw = _clean_url(m.group(1))
        start = m.start(1)
        end = start + len(raw)
        key = raw.lower()
        if not raw or key in seen:
            continue
        seen.add(key)
        out.append((raw, start, end))
    return out


def normalize_url(url: str) -> str:
    return url if re.match(r"^https?://", url, re.IGNORECASE) else f"https://{url}"


def local_signals_for(url: str, normalized: str) -> list[LinkSignal]:
    parts = urlsplit(normalized)
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    full = normalized.lower()
    path = (parts.path or "").lower()
    signals: list[LinkSignal] = []

    if parts.scheme == "http":
        signals.append(LinkSignal(label="Not secure (HTTP)", detail="The link uses http instead of https.", severity="medium", source="heuristic"))
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host):
        signals.append(LinkSignal(label="IP address link", detail="The link goes to a raw IP address instead of a normal website name.", severity="high", source="heuristic"))
    if "@" in url:
        signals.append(LinkSignal(label="Contains @", detail="Links containing '@' can hide the real destination.", severity="high", source="heuristic"))
    if host in SHORTENERS:
        signals.append(LinkSignal(label="Shortened URL", detail="Short links hide the real destination until opened.", severity="medium", source="heuristic"))
    if host.count(".") >= 3:
        signals.append(LinkSignal(label="Many subdomains", detail="Long subdomains are often used to imitate real brands.", severity="verify", source="heuristic"))
    if "xn--" in host:
        signals.append(LinkSignal(label="Punycode domain", detail="Punycode can be used to make a fake domain look like a real one.", severity="high", source="heuristic"))
    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    if tld in SUSPICIOUS_TLDS:
        signals.append(LinkSignal(label="Risky TLD", detail=f"The .{tld} domain ending is commonly abused in scam links.", severity="verify", source="heuristic"))
    if any(ch.isdigit() for ch in host) and any(b in host for b in BRAND_KEYWORDS):
        signals.append(LinkSignal(label="Brand + numbers", detail="The domain mixes a known brand name with numbers, which can indicate impersonation.", severity="medium", source="heuristic"))
    if any(b in host for b in BRAND_KEYWORDS) and any(w in full for w in ACTION_WORDS):
        signals.append(LinkSignal(label="Brand/action bait", detail="The link combines a brand name with action words like login/verify/refund.", severity="high", source="heuristic"))
    if any(w in path for w in ACTION_WORDS) and not any(s.label == "Brand/action bait" for s in signals):
        signals.append(LinkSignal(label="Sensitive action path", detail="The URL path asks for sensitive actions (login/verify/payment/refund/KYC).", severity="medium", source="heuristic"))
    if len(url) > 120:
        signals.append(LinkSignal(label="Very long URL", detail="Very long links can hide the real destination or tracking parameters.", severity="verify", source="heuristic"))
    return signals


def check_link_local(url: str) -> LinkCheck:
    raw = _clean_url(url)
    normalized = normalize_url(raw)
    parts = urlsplit(normalized)
    domain = (parts.hostname or raw).lower()
    signals = local_signals_for(raw, normalized)
    if not signals:
        return LinkCheck(url=raw, normalized_url=normalized, domain=domain, final_url=normalized, verdict="unverified",
                         title="Link not verified",
                         summary="No obvious URL red flags were detected from the text alone. Authenticity is not verified.",
                         signals=[])
    high = sum(1 for s in signals if s.severity == "high")
    medium = sum(1 for s in signals if s.severity == "medium")
    suspicious = high > 0 or medium > 0
    verdict = "suspicious" if suspicious else "unverified"
    title = "Suspicious link" if suspicious else "Link needs verification"
    summary = ("The URL shows visible risk signals. This is not proof of fraud, but the link should not be trusted without verification."
               if suspicious else "The URL has some risk signals. Authenticity is not verified.")
    return LinkCheck(url=raw, normalized_url=normalized, domain=domain, final_url=normalized, verdict=verdict,
                     title=title, summary=summary, signals=signals)


def finding_for_link(check: LinkCheck, start: int, end: int) -> Finding:
    signals = check.signals
    has_reputation_hit = any(s.source == "google_safe_browsing" and "match" in s.label.lower() and check.verdict == "suspicious" for s in signals)
    high = sum(1 for s in signals if s.severity == "high")
    medium = sum(1 for s in signals if s.severity == "medium")
    suspicious = check.verdict == "suspicious"
    severity = "high" if has_reputation_hit or high >= 1 else "medium" if medium >= 1 else "verify"
    points = 55 if has_reputation_hit else 45 if high >= 2 else 35 if high == 1 or medium >= 2 else 20 if medium == 1 else 8
    status = "suspicious" if suspicious else "unverified"
    why = "; ".join(f"{s.label}: {s.detail}" for s in signals[:4]) or "The ad includes a link, but authenticity could not be confirmed."
    title = check.title or ("Suspicious link" if suspicious else "Link needs verification")
    rule_id = "link.suspicious" if suspicious else "link.unverified"
    return Finding(
        rule_id=rule_id, dimension="quality", category=DIMENSION_LABELS["quality"],
        severity=severity, status=status, title=title,
        tactic="Suspicious link" if suspicious else "External link",
        phrase=check.url, start=start, end=end, points=points, why=why,
        consumer_explanation="Treat this link as untrusted. Open the brand's official website by typing it yourself instead of using the ad link. A 'no known threat' result is not proof a site is authentic.",
        question="Does this exact domain match the brand's official website/app, and was this link checked by reputation tools?",
        source="rules",
    )


def analyze_links(text: str) -> tuple[list[Finding], list[LinkCheck]]:
    findings: list[Finding] = []
    checks: list[LinkCheck] = []
    for raw, start, end in extract_urls(text):
        check = check_link_local(raw)
        check.url = raw
        checks.append(check)
        findings.append(finding_for_link(check, start, end))
    return findings, checks
