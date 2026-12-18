from abc import ABC, abstractmethod
import logging
from typing import Any, Dict, List, Optional
import httpx
from app.models.job import JobResponse

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """Shared async HTTP base class for all job board scrapers and API clients."""

    source_name: str = "Unknown"
    DEFAULT_HEADERS: Dict[str, str] = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }

    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout
        self.headers = dict(self.DEFAULT_HEADERS)

    @abstractmethod
    async def search_jobs(
        self,
        skills: List[str],
        location: Optional[str] = None,
        experience: Optional[int] = None,
    ) -> List[JobResponse]:
        """Search for jobs matching the given criteria."""

    async def _fetch_text(
        self, url: str, params: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """Fetch raw response text with timeout and safe error handling."""
        try:
            async with httpx.AsyncClient(
                headers=self.headers, timeout=self.timeout, follow_redirects=True
            ) as client:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    return response.text
                logger.warning(
                    "%s returned status %s for %s",
                    self.source_name,
                    response.status_code,
                    url,
                )
        except Exception as exc:
            logger.warning("%s request failed: %s", self.source_name, exc)
        return None

    async def _fetch_json(
        self, url: str, params: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Fetch JSON payload with timeout and safe error handling."""
        try:
            async with httpx.AsyncClient(
                headers=self.headers, timeout=self.timeout, follow_redirects=True
            ) as client:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    return response.json()
                logger.warning(
                    "%s returned status %s for %s",
                    self.source_name,
                    response.status_code,
                    url,
                )
        except Exception as exc:
            logger.warning("%s JSON request failed: %s", self.source_name, exc)
        return None
