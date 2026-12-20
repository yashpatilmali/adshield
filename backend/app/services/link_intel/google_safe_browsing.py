"""Google Safe Browsing v4 threatMatches lookup (optional)."""
from __future__ import annotations

import httpx

from app.services.link_intel.base import LinkIntelProvider, LinkIntelResult

API = "https://safebrowsing.googleapis.com/v4/threatMatches:find"


class GoogleSafeBrowsingProvider(LinkIntelProvider):
    name = "google_safe_browsing"

    def __init__(self, api_key: str, timeout: float = 8.0, transport: httpx.AsyncBaseTransport | None = None):
        self._api_key = api_key
        self._timeout = timeout
        self._transport = transport

    async def check_urls(self, urls: list[str]) -> dict[str, LinkIntelResult]:
        if not urls:
            return {}
        payload = {
            "client": {"clientId": "adshield", "clientVersion": "1.0"},
            "threatInfo": {
                "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE", "POTENTIALLY_HARMFUL_APPLICATION"],
                "platformTypes": ["ANY_PLATFORM"],
                "threatEntryTypes": ["URL"],
                "threatEntries": [{"url": u} for u in urls],
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                resp = await client.post(API, params={"key": self._api_key}, json=payload)
        except Exception as e:
            msg = f"Safe Browsing lookup failed: {type(e).__name__}"
            return {u: LinkIntelResult(self.name, "unverified", [], msg) for u in urls}
        if resp.status_code != 200:
            msg = f"Safe Browsing HTTP {resp.status_code}"
            return {u: LinkIntelResult(self.name, "unverified", [], msg) for u in urls}
        try:
            data = resp.json()
        except ValueError:
            return {u: LinkIntelResult(self.name, "unverified", [], "Safe Browsing returned invalid JSON") for u in urls}
        matches = data.get("matches") or []
        by_url: dict[str, list[dict]] = {u: [] for u in urls}
        for m in matches:
            u = m.get("threat", {}).get("url")
            if u in by_url:
                by_url[u].append(m)
        out: dict[str, LinkIntelResult] = {}
        for u in urls:
            ms = by_url.get(u) or []
            if ms:
                types = sorted({m.get("threatType", "THREAT") for m in ms})
                out[u] = LinkIntelResult(self.name, "suspicious", [
                    {"label": "Google Safe Browsing match", "detail": f"Flagged as: {', '.join(types)}", "severity": "high", "source": self.name}
                ])
            else:
                out[u] = LinkIntelResult(self.name, "no_known_threat", [
                    {"label": "No Safe Browsing match", "detail": "Google Safe Browsing returned no known threat match for this URL (not proof of authenticity).", "severity": "verify", "source": self.name}
                ])
        return out
