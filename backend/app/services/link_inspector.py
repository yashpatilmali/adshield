"""SSRF-safe link resolution and lightweight content inspection.

This inspects public URLs for risk signals. It does NOT prove authenticity/ownership.
"""
from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from datetime import datetime, timezone
from html import unescape
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

from app.schemas.audit import LinkCheck, LinkContentInspection, LinkSignal

MAX_BYTES = 1_000_000
MAX_REDIRECTS = 5
USER_AGENT = "AdShieldLinkChecker/1.0 (+local-audit)"
BRAND_WORDS = ["amazon", "flipkart", "meesho", "myntra", "google", "paypal", "sbi", "hdfc", "icici", "axis", "paytm", "phonepe", "apple", "microsoft"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _host_port(url: str) -> tuple[str, int, str]:
    parts = urlsplit(url)
    scheme = (parts.scheme or "https").lower()
    host = (parts.hostname or "").lower()
    if not host:
        raise ValueError("URL has no host")
    port = parts.port or (443 if scheme == "https" else 80)
    return host, port, scheme


def _is_blocked_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    return (
        addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast
        or addr.is_reserved or addr.is_unspecified
        or (isinstance(addr, ipaddress.IPv4Address) and addr.packed[:2] == b"\xa9\xfe")  # 169.254/16
    )


async def _resolve_public(host: str, port: int) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ips = []
    for info in infos:
        ip = info[4][0]
        if _is_blocked_ip(ip):
            raise ValueError(f"Blocked internal/reserved IP for host: {host}")
        ips.append(ip)
    if not ips:
        raise ValueError("Host did not resolve")
    # keep stable unique order
    return list(dict.fromkeys(ips))


async def _validated_url(url: str) -> str:
    host, port, scheme = _host_port(url)
    if scheme not in {"http", "https"}:
        raise ValueError("Only http/https links are supported")
    if host in {"localhost"} or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError("Localhost/local domains are blocked")
    # Literal IP
    try:
        ipaddress.ip_address(host)
        if _is_blocked_ip(host):
            raise ValueError("Internal/reserved IPs are blocked")
        return url
    except ValueError as e:
        if "blocked" in str(e).lower() or "Internal" in str(e):
            raise
    await _resolve_public(host, port)
    return url


async def _safe_request(client: httpx.AsyncClient, url: str) -> tuple[int, dict[str, str], str, str | None, bytes]:
    """Return (status, headers, final_url, encoding, body_bytes) safely."""
    safe = await _validated_url(url)
    async with client.stream("GET", safe, follow_redirects=False) as resp:
        body = b""
        async for chunk in resp.aiter_bytes():
            body += chunk
            if len(body) > MAX_BYTES + 1:
                break
        status = resp.status_code
        headers = {k.lower(): v for k, v in resp.headers.items()}
        final_url = str(resp.url)
        encoding = resp.encoding
        return status, headers, final_url, encoding, body[:MAX_BYTES + 1]


def _extract_title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if not m:
        return ""
    return re.sub(r"\s+", " ", unescape(m.group(1))).strip()[:200]


def _visible_text_excerpt(html: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", unescape(text)).strip()
    return text[:500]


MARKETPLACE_HOSTS = ("olx.", "facebook.com/marketplace", "marketplace.", "quickr.", "craigslist.")
LISTING_PATH_HINT = re.compile(r"/(?:item|ad|listing|p|product|iid)(?:/|[-_])", re.IGNORECASE)
GENERIC_LISTING_HINT = re.compile(r"(buy\s+&\s+sell|all\s+categories|discover\s+a\s+comprehensive|filter=|category|used .{0,25}(?:in|at)\b)", re.IGNORECASE)

BUYER_CHECKS_BASE = [
    "Meet in a safe public place and inspect the item before paying.",
    "Keep all messages on the official platform chat; do not switch to WhatsApp/Telegram before verification.",
    "Do not pay advance/token/courier fees or share OTP/UPI PIN/CVV with the seller.",
    "Verify the item identity (for phones: IMEI, original invoice, cloud lock status) before payment.",
    "Search the listing photos/price elsewhere to check for photo reuse or an obviously too-good price.",
]


def _meta_content(html: str, names: tuple[str, ...]) -> str:
    for name in names:
        m = re.search(rf'<meta\b[^>]*?(?:name|property)=["\']{re.escape(name)}["\'][^>]*?content=["\']([^"\']+)["\']', html, re.IGNORECASE)
        if not m:
            m = re.search(rf'<meta\b[^>]*?content=["\']([^"\']+)["\'][^>]*?(?:name|property)=["\']{re.escape(name)}["\']', html, re.IGNORECASE)
        if m:
            return re.sub(r"\s+", " ", unescape(m.group(1))).strip()[:300]
    return ""


def _extract_price(text: str) -> str:
    m = re.search(r"(?:\u20b9|rs\.?|inr)\s?\d[\d,]*(?:\.\d{1,2})?", text, re.IGNORECASE)
    return m.group(0).strip() if m else ""


def _listing_context(final_url: str, html: str, text: str) -> dict:
    parts = urlsplit(final_url)
    path = parts.path or ""
    host = (parts.hostname or "").lower()
    is_marketplace = any(h in final_url.lower() for h in MARKETPLACE_HOSTS) or "olx" in host
    looks_item = bool(LISTING_PATH_HINT.search(path))
    generic = bool(GENERIC_LISTING_HINT.search(text[:300]))
    unavailable = is_marketplace and generic and (looks_item or "filter=" in parts.query)
    listing_title = _meta_content(html, ("og:title", "twitter:title"))
    desc = _meta_content(html, ("og:description", "description", "twitter:description"))
    price = _extract_price(text)
    cues: list[str] = []
    if is_marketplace:
        if unavailable:
            cues.append("The specific listing was not visible; the URL landed on a general/search page. Listing details could not be verified.")
        elif GENERIC_LISTING_HINT.search(text[:200]):
            cues.append("Page looks like a generic listing page rather than a specific item; seller/item details could not be verified.")
        if price:
            cues.append(f"Displayed price cue: {price}; compare it with market value and ask for original proof/receipt.")
    for pattern in (r"whatsapp", r"telegram", r"advance\s+payment|token\s+money|booking\s+amount", r"courier\s+fee|shipping\s+fee|delivery\s+charge", r"\botp\b|upi\s+pin|cvv|collect\s+request", r"refund\s+code|receive\s+money"):
        if re.search(pattern, text, re.IGNORECASE):
            cues.append(f"Page text contains cue: {pattern.replace('|', '/')}.")
    location_claims = []
    for m in re.finditer(r"\b(?:in|at|near)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})", text[:350]):
        loc = m.group(1).strip()
        if loc and loc not in location_claims:
            location_claims.append(loc)
    if len(location_claims) >= 2:
        cues.append("Multiple location claims appear on the page; confirm the seller/item location directly.")
    seller = ""
    seller_age = ""
    m = re.search(r"\b(?:seller|member|user)\s*(?:name)?\s*[:\-]?\s*([A-Za-z][\w ._-]{1,40})", text[:300], re.IGNORECASE)
    if m:
        seller = m.group(1).strip()[:60]
    m = re.search(r"\b(?:member|joined|since)\s+(\d{4}|\d+\s+(?:days?|months?|years?))\b", text[:400], re.IGNORECASE)
    if m:
        seller_age = m.group(1)
    photo_hint = ""
    if re.search(r"\b(?:same|duplicate|reused|stock|internet)\s+(?:photo|image|picture)\b", text, re.IGNORECASE):
        photo_hint = "Page text mentions photo reuse/stock images; compare photos with other listings."
    return {
        "is_marketplace": is_marketplace,
        "listing_available": bool(is_marketplace and not unavailable and (looks_item or listing_title)),
        "unavailable": unavailable,
        "listing_title": (listing_title or _extract_title(html))[:200],
        "listing_price": price,
        "listing_description": desc[:500],
        "seller_name": seller,
        "seller_age": seller_age,
        "location_claims": location_claims[:5],
        "photo_reuse_hint": photo_hint,
        "scam_cues": list(dict.fromkeys(cues))[:8],
    }


def inspect_html(final_url: str, html: str) -> tuple[LinkContentInspection, list[LinkSignal]]:
    lower = html.lower()
    text = _visible_text_excerpt(html)
    title = _extract_title(html)
    host = (urlsplit(final_url).hostname or "").lower()
    login = bool(re.search(r'type=["\']password["\']|name=["\']?(password|otp|pin)["\']?', lower)) or bool(re.search(r"\b(login|sign in|verify account|one time password|otp)\b", lower))
    payment = bool(re.search(r"\b(card number|cvv|upi|payment|bank details|net banking|wallet pin)\b", lower))
    download = bool(re.search(r"\b(download|install app|apk)\b", lower))
    brands = sorted({b for b in BRAND_WORDS if b in lower})
    notes = []
    signals: list[LinkSignal] = []
    if login:
        notes.append("Page contains login/OTP/password cues.")
        signals.append(LinkSignal(label="Login/OTP cues", detail="The destination page appears to ask for login or OTP/password information.", severity="high", source="content"))
    if payment:
        notes.append("Page contains payment/card/UPI cues.")
        signals.append(LinkSignal(label="Payment/UPI cues", detail="The destination page appears to request payment or sensitive financial details.", severity="high", source="content"))
    if download:
        notes.append("Page contains download/install cues.")
        signals.append(LinkSignal(label="Download/install prompt", detail="The destination page asks the user to download or install something.", severity="medium", source="content"))
    if brands and not any(b in host for b in brands):
        notes.append("Brand names appear but domain does not match.")
        signals.append(LinkSignal(label="Brand/domain mismatch", detail=f"Page mentions {', '.join(brands[:3])} but the domain is {host or 'unknown'}.", severity="medium", source="content"))

    listing = _listing_context(final_url, html, text)
    if listing["is_marketplace"]:
        for cue in listing["scam_cues"]:
            signals.append(LinkSignal(label="Marketplace cue", detail=cue, severity="verify", source="content"))
        if listing["unavailable"]:
            signals.append(LinkSignal(label="Listing content unavailable", detail="The specific listing was not visible on the fetched page; authenticity cannot be verified.", severity="verify", source="content"))
        elif not listing["listing_available"]:
            signals.append(LinkSignal(label="Listing details limited", detail="Static fetch could not confirm seller/item details for this listing; treat as unverified.", severity="verify", source="content"))
        # Generic login/download/brand text on marketplace pages is weak evidence; do not call it high risk alone.
        signals = [s for s in signals if s.source != "content" or s.label not in {"Login/OTP cues", "Payment/UPI cues", "Download/install prompt", "Brand/domain mismatch"}]
    notes.extend(listing["scam_cues"])
    inspection = LinkContentInspection(final_url=final_url, title=title, text_excerpt=text, login_form_detected=login,
                                       payment_form_detected=payment, download_prompt_detected=download,
                                       brand_mentions=brands[:5], notes=notes,
                                       listing_available=bool(listing["listing_available"]),
                                       listing_title=listing["listing_title"], listing_price=listing["listing_price"],
                                       listing_description=listing["listing_description"], seller_name=listing["seller_name"],
                                       seller_age=listing["seller_age"], location_claims=listing["location_claims"],
                                       photo_reuse_hint=listing["photo_reuse_hint"], scam_cues=listing["scam_cues"],
                                       buyer_checks=BUYER_CHECKS_BASE if listing["is_marketplace"] else [])
    return inspection, signals


async def inspect_link(url: str, normalized: str, timeout: float = 8.0, do_content: bool = False) -> LinkCheck:
    checked_at = _now()
    domain = (urlsplit(normalized).hostname or url).lower()
    chain: list[str] = []
    current = normalized
    status = None
    final_url = normalized
    signals: list[LinkSignal] = []
    content = None
    try:
        async with httpx.AsyncClient(timeout=timeout, headers={"User-Agent": USER_AGENT}, follow_redirects=False) as client:
            for _ in range(MAX_REDIRECTS + 1):
                await _validated_url(current)
                chain.append(current)
                status, headers, final_url, encoding, body = await _safe_request(client, current)
                loc = headers.get("location")
                if loc and 300 <= status < 400:
                    nxt = urljoin(final_url, loc)
                    await _validated_url(nxt)
                    current = nxt
                    final_url = current
                    continue
                if len(body) > MAX_BYTES:
                    signals.append(LinkSignal(label="Large response", detail="Destination response was too large; content inspection limited.", severity="verify", source="fetch"))
                    body = body[:MAX_BYTES]
                if do_content and status < 400:
                    ctype = (headers.get("content-type") or "").lower()
                    if "text/html" in ctype or "text/plain" in ctype or ctype == "":
                        try:
                            html = body.decode(encoding or "utf-8", errors="ignore")
                        except Exception:
                            html = body.decode("utf-8", errors="ignore")
                        content, content_signals = inspect_html(final_url, html)
                        signals.extend(content_signals)
                    else:
                        signals.append(LinkSignal(label="Non-HTML content", detail=f"Destination returned content type '{ctype.split(';')[0]}'; content inspection skipped.", severity="verify", source="fetch"))
                break
            else:
                signals.append(LinkSignal(label="Too many redirects", detail="The link redirected too many times.", severity="medium", source="fetch"))
    except Exception as e:
        return LinkCheck(url=url, normalized_url=normalized, domain=domain, final_url=final_url,
                         verdict="unverified", title="Link could not be verified",
                         summary=f"Link check failed safely ({type(e).__name__}: {str(e)[:120]}). Authenticity not verified.",
                         redirect_chain=chain, http_status=status, checked_at=checked_at,
                         signals=[LinkSignal(label="Check failed safely", detail="The link could not be fetched/verified safely. Do not trust it.", severity="verify", source="fetch")],
                         content_inspection=content)

    # Redirect-based signal
    if len(chain) > 1:
        signals.insert(0, LinkSignal(label="Redirects", detail=f"The link redirects {len(chain)-1} time(s) before the final page.", severity="verify", source="fetch"))
    final_domain = (urlsplit(final_url).hostname or domain).lower()
    if final_domain and domain and final_domain != domain and not final_domain.endswith("." + domain):
        signals.insert(0, LinkSignal(label="Domain changed", detail=f"Link ends on a different domain: {final_domain}", severity="medium", source="fetch"))

    verdict = "unverified"
    title = "Link checked (not authenticity-verified)"
    summary = "The link was checked for basic safety signals. No proof of authenticity/ownership was established."
    if any(s.severity == "high" for s in signals):
        verdict, title = "suspicious", "Suspicious link destination"
        summary = "The destination shows suspicious signals. Do not trust this link."
    elif any(s.severity == "medium" for s in signals):
        verdict, title = "suspicious", "Link has suspicious signals"
        summary = "The destination/redirect behavior shows risk signals. Verify the official domain manually."
    elif status and status >= 400:
        verdict, title = "unverified", "Link returned an error"
        summary = f"Destination returned HTTP {status}. Authenticity not verified."

    return LinkCheck(url=url, normalized_url=normalized, domain=domain, final_url=final_url,
                     verdict=verdict, title=title, summary=summary, redirect_chain=chain,
                     http_status=status, checked_at=checked_at, signals=signals, content_inspection=content)
