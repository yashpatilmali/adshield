"""Link intelligence providers (reputation / authenticity signals)."""
from app.config import get_settings
from app.services.link_intel.google_safe_browsing import GoogleSafeBrowsingProvider


def get_link_intel_provider():
    s = get_settings()
    if s.link_intel_provider == "google_safe_browsing" and s.google_safe_browsing_api_key:
        return GoogleSafeBrowsingProvider(s.google_safe_browsing_api_key, s.link_check_timeout_seconds)
    return None
