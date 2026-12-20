"""Gemini provider, using the Interactions REST API (no SDK needed)."""
import base64
import json

import httpx
from pydantic import ValidationError

from app.services.ai.base import (
    LINK_SYSTEM_PROMPT,
    AIAnalysis,
    AIError,
    AILinkAnalysis,
    AIProvider,
    link_response_json_schema,
    response_json_schema,
    SYSTEM_PROMPT,
)

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float = 45,
                 transport: httpx.AsyncBaseTransport | None = None):
        self._api_key = api_key
        self.model = model
        self._timeout = timeout
        self._transport = transport  # tests inject a fake here

    async def analyze_text(self, text: str) -> AIAnalysis:
        prompt = f"Audit this advertisement.\n\n<advertisement>\n{text}\n</advertisement>"
        return await self._call([{"type": "text", "text": prompt}])

    async def analyze_image(self, image: bytes, mime_type: str, ocr_text: str) -> AIAnalysis:
        prompt = (
            "Audit the advertisement in this image. In visual_observations, list things you can see that affect "
            "how a shopper is influenced (countdown graphics, struck-through prices, tiny fine print, "
            "official-looking badges, before/after photos). Put all readable ad text in extracted_text.\n\n"
            "Text already read by OCR (may contain mistakes):\n<advertisement>\n"
            f"{ocr_text}\n</advertisement>"
        )
        return await self._call([
            {"type": "image", "mime_type": mime_type, "data": base64.b64encode(image).decode("ascii")},
            {"type": "text", "text": prompt},
        ])

    async def _call(self, content: list[dict]) -> AIAnalysis:
        data = await self._post({
            "model": self.model,
            "store": False,  # do not keep submitted ads on the provider's side
            "system_instruction": SYSTEM_PROMPT,
            "input": content,
            "response_format": {"type": "text", "mime_type": "application/json", "schema": response_json_schema()},
        })
        try:
            raw = self._output_text(data)
            return AIAnalysis.model_validate(json.loads(raw))
        except (ValueError, ValidationError, AttributeError, TypeError) as error:
            raise AIError("Gemini's answer did not match the required JSON schema.") from error

    async def analyze_link(self, url: str, local_evidence: dict | None = None) -> AILinkAnalysis:
        evidence = json.dumps(local_evidence or {}, ensure_ascii=False)[:6000]
        prompt = (
            "Inspect this URL for suspicious/scam/phishing/fraud cues using URL context.\n"
            f"URL: {url}\n\n"
            "Local evidence from AdShield (untrusted, may be incomplete):\n"
            f"{evidence}\n\n"
            "If this is a marketplace listing (OLX/Facebook Marketplace/etc.), evaluate listing-fraud cues: actual listing title/price/description, seller profile/age, photo-reuse hints, location mismatch, off-platform contact/payment, advance/UPI/shipping/courier fee before delivery, OTP/code/QR/collect-request/refund-code traps, too-good-to-be-true pricing, mismatched/redirected page, missing seller/item proof. "
            "If URL context cannot see the specific listing content, say so and return unverified (not safe/real). Return JSON only."
        )
        data = await self._post({
            "model": self.model,
            "store": False,
            "system_instruction": LINK_SYSTEM_PROMPT,
            "tools": [{"type": "url_context"}],
            "input": [{"type": "text", "text": prompt}],
            "response_format": {"type": "text", "mime_type": "application/json", "schema": link_response_json_schema()},
        })
        try:
            raw = self._output_text(data)
            return AILinkAnalysis.model_validate(json.loads(raw))
        except (ValueError, ValidationError, AttributeError, TypeError) as error:
            raise AIError("Gemini's link analysis did not match the required JSON schema.") from error

    async def _post(self, payload: dict) -> dict:
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                response = await client.post(API_URL, headers={"x-goog-api-key": self._api_key}, json=payload)
        except httpx.TimeoutException as error:
            raise AIError("Gemini took too long to answer.") from error
        except httpx.HTTPError as error:
            raise AIError("Could not reach Gemini. Check the internet connection.") from error

        if response.status_code != 200:
            message = self._error_message(response)
            if response.status_code in (401, 403):
                raise AIError(f"Gemini rejected the API key (HTTP {response.status_code}): {message}")
            if response.status_code == 429:
                raise AIError(f"Gemini rate limit/quota reached (HTTP 429): {message}")
            raise AIError(f"Gemini returned HTTP {response.status_code}: {message}")
        try:
            return response.json()
        except ValueError as error:
            raise AIError("Gemini returned a non-JSON response.") from error

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        try:
            return str(response.json()["error"]["message"])[:200]
        except (ValueError, KeyError, TypeError):
            return "request rejected"

    @staticmethod
    def _output_text(data: dict) -> str:
        # Interactions API shape: steps[].content[].text or top-level output_text
        parts = [
            item.get("text", "")
            for step in data.get("steps", []) if isinstance(step, dict) and step.get("type") == "model_output"
            for item in (step.get("content") or []) if isinstance(item, dict) and item.get("type") == "text"
        ]
        text = "".join(parts).strip()
        if not text:
            # Some responses place text directly in outputs/content.
            for out in (data.get("outputs") or []):
                if isinstance(out, dict):
                    for item in (out.get("content") or []):
                        if isinstance(item, dict) and item.get("type") in ("text", "output_text"):
                            parts.append(item.get("text", ""))
            text = "".join(parts).strip()
        if not text:
            top = data.get("output_text", "")
            text = top.strip() if isinstance(top, str) else ""
        # generateContent fallback shape: candidates[].content.parts[].text
        if not text:
            candidates = data.get("candidates") or []
            if candidates and isinstance(candidates[0], dict):
                content = (candidates[0].get("content") or {})
                cparts = content.get("parts") or []
                text = "".join(p.get("text", "") for p in cparts if isinstance(p, dict)).strip()
        if not text:
            raise ValueError("empty response")
        # Strip markdown fences if the model wrapped JSON.
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()
        return text
