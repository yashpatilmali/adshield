from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class LinkIntelResult:
    provider: str
    verdict: str  # suspicious | no_known_threat | unverified
    signals: list[dict] = field(default_factory=list)
    error: str | None = None


class LinkIntelProvider(ABC):
    name: str = "link_intel"

    @abstractmethod
    async def check_urls(self, urls: list[str]) -> dict[str, LinkIntelResult]:
        """Return results keyed by normalized URL."""
