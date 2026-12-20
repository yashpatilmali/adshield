"""Server-side link checks (reputation + safe fetch/content inspection)."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.config import get_settings
from app.engines.link_analyzer import check_link_local, finding_for_link
from app.schemas.audit import Finding, LinkCheck, LinkSignal
from app.services import ai
from app.services.ai.base import AIError
from app.services.link_inspector import _validated_url, inspect_link
from app.services.link_intel import get_link_intel_provider


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _merge_check(local: LinkCheck, remote: LinkCheck | None, intel_signals: list[LinkSignal] | None = None) -> LinkCheck:
    signals = list(local.signals)
    redirect_chain = []
    http_status = None
    final_url = local.final_url or local.normalized_url
    content = None
    checked_at = local.checked_at or _now()
    if remote:
        signals.extend(remote.signals)
        redirect_chain = remote.redirect_chain
        http_status = remote.http_status
        final_url = remote.final_url or final_url
        content = remote.content_inspection
        checked_at = remote.checked_at or checked_at
    if intel_signals:
        signals.extend(intel_signals)

    # de-dup by (label,detail,source)
    seen = set(); dedup=[]
    for s in signals:
        k=(s.label, s.detail, s.source)
        if k in seen:
            continue
        seen.add(k); dedup.append(s)
    signals = dedup

    has_high = any(s.severity == "high" for s in signals)
    has_medium = any(s.severity == "medium" for s in signals)
    has_safe_match = any(s.source == "google_safe_browsing" and "No Safe Browsing match" in s.label for s in signals)

    if has_high or has_medium:
        verdict = "suspicious"
        title = "Suspicious link signals"
        summary = "One or more checks found suspicious signals. Do not trust this link or enter sensitive information."
    elif has_safe_match:
        verdict = "no_known_threat"
        title = "No known threat found (not authenticity-verified)"
        summary = "Reputation check found no known threat match for this URL. This is not proof the site is authentic or safe."
    else:
        verdict = "unverified"
        title = local.title or "Link not verified"
        summary = local.summary or "Link authenticity could not be verified."
        if redirect_chain or http_status is not None or content:
            summary = "Link was checked for basic signals, but authenticity/ownership was not verified."

    return LinkCheck(url=local.url, normalized_url=local.normalized_url, domain=local.domain, final_url=final_url,
                     verdict=verdict, title=title, summary=summary, redirect_chain=redirect_chain, http_status=http_status,
                     checked_at=checked_at, signals=signals, content_inspection=content)


def signals_have_only_safe(signals: list[LinkSignal]) -> bool:
    return bool(signals) and all(s.source == "google_safe_browsing" and "No Safe Browsing match" in s.label for s in signals)


async def check_url(url: str, *, inspect_content: bool = False, use_ai: bool = False) -> LinkCheck:
    local = check_link_local(url)
    settings = get_settings()
    timeout = settings.link_check_timeout_seconds
    remote = None
    # Content parsing is feature-flagged; redirect/fetch checks still run for destination signals.
    do_content = bool(inspect_content and settings.link_content_inspection)
    try:
        remote = await inspect_link(local.url, local.normalized_url, timeout=timeout, do_content=do_content)
    except Exception:
        remote = None

    intel_signals: list[LinkSignal] = []
    provider = get_link_intel_provider()
    if provider:
        try:
            results = await provider.check_urls([local.normalized_url])
            r = results.get(local.normalized_url)
            if r:
                for s in r.signals:
                    intel_signals.append(LinkSignal(**s))
                if r.error:
                    intel_signals.append(LinkSignal(label="Reputation check error", detail=r.error, severity="verify", source=r.provider))
        except Exception as e:
            intel_signals.append(LinkSignal(label="Reputation check error", detail=str(e)[:160], severity="verify", source="link_intel"))

    merged = _merge_check(local, remote, intel_signals)

    if use_ai:
        ai_provider = ai.get_ai_provider()
        if ai_provider is None:
            merged.signals.append(LinkSignal(label="AI URL context unavailable", detail="No Gemini API key/provider configured.", severity="verify", source="gemini_url_context"))
        else:
            try:
                # Reuse SSRF guard before sending URL to Gemini.
                await _validated_url(merged.normalized_url)
                evidence = {
                    "url": merged.url,
                    "normalized_url": merged.normalized_url,
                    "final_url": merged.final_url,
                    "domain": merged.domain,
                    "http_status": merged.http_status,
                    "redirect_chain": merged.redirect_chain[:5],
                    "signals": [s.model_dump() for s in merged.signals[:12]],
                    "content_inspection": merged.content_inspection.model_dump() if merged.content_inspection else None,
                }
                analysis = await ai_provider.analyze_link(merged.normalized_url, evidence)
                for s in analysis.signals[:8]:
                    merged.signals.append(LinkSignal(label=s.label, detail=s.detail, severity=s.severity, source="gemini_url_context"))
                if analysis.summary:
                    merged.summary = f"{merged.summary} AI URL-context note: {analysis.summary}"[:1000]
                if analysis.verdict == "suspicious":
                    merged.verdict = "suspicious"
                    merged.title = "Suspicious link signals"
            except AIError as e:
                merged.signals.append(LinkSignal(label="AI URL context check failed", detail=str(e)[:200], severity="verify", source="gemini_url_context"))
            except Exception as e:
                merged.signals.append(LinkSignal(label="AI URL context check failed", detail=f"{type(e).__name__}: {str(e)[:160]}", severity="verify", source="gemini_url_context"))

    return merged


async def enrich_detected_links(findings: list[Finding], link_checks: list[LinkCheck], *, inspect_content: bool = False) -> tuple[list[Finding], list[LinkCheck]]:
    """Enrich locally detected links with safe destination checks.

    - Local URL red flags: always on (already in link_checks).
    - Remote redirect/reputation/content checks: only when a reputation provider is configured
      or content inspection is requested. This keeps default audits offline-safe.
    - Content inspection: only when inspect_content requested AND server LINK_CONTENT_INSPECTION=on.
    - Fail-safe: errors become unverified evidence.
    """
    if not link_checks:
        return findings, link_checks
    settings = get_settings()
    provider = get_link_intel_provider()
    if not (provider or inspect_content or settings.link_fetch_checks):
        return findings, link_checks

    max_urls = settings.link_check_max_urls
    by_norm: dict[str, LinkCheck] = {}
    for c in link_checks[:max_urls]:
        by_norm.setdefault(c.normalized_url, c)
    checked: dict[str, LinkCheck] = {}

    for c in by_norm.values():
        try:
            checked[c.normalized_url] = await check_url(c.url, inspect_content=inspect_content)
        except Exception:
            checked[c.normalized_url] = c

    new_checks = [checked.get(c.normalized_url, c) for c in link_checks]
    new_findings = []
    for f in findings:
        if str(f.rule_id).startswith("link.") and f.start is not None:
            norm = next((c.normalized_url for c in new_checks if c.url == f.phrase), None)
            chk = checked.get(norm) if norm else None
            if chk:
                nf = finding_for_link(chk, f.start, f.end)
                nf.id = f.id
                new_findings.append(nf)
                continue
        new_findings.append(f)
    return new_findings, new_checks
