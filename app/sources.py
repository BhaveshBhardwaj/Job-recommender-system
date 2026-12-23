"""Job boards with public APIs. Each source maps its response to the shared Job model."""

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx
from bs4 import BeautifulSoup

from .models import Job
from .skills import extract_skills

log = logging.getLogger(__name__)
CACHE_SECONDS = 6 * 3600  # Remotive asks clients to fetch at most four times a day.
MAX_DESCRIPTION = 5000


def plain_text(markup: str) -> str:
    return " ".join(BeautifulSoup(markup or "", "html.parser").get_text(" ").split())


def _job(*, title, company, location, markup, tags, source, url, remote) -> Job:
    description = plain_text(markup)
    return Job(
        title=title.strip(),
        company=company.strip(),
        location=(location or "Not specified").strip(),
        description=description[:MAX_DESCRIPTION],
        skills=extract_skills(" , ".join([title, *(tags or []), description])),
        source=source,
        url=url,
        remote=remote,
    )


def parse_remotive(payload: dict) -> list[Job]:
    return [
        _job(
            title=item["title"],
            company=item["company_name"],
            location=item.get("candidate_required_location"),
            markup=item.get("description", ""),
            tags=item.get("tags"),
            source="Remotive",
            url=item["url"],
            remote=True,
        )
        for item in payload.get("jobs", [])
    ]


def parse_arbeitnow(payload: dict) -> list[Job]:
    return [
        _job(
            title=item["title"],
            company=item["company_name"],
            location=item.get("location"),
            markup=item.get("description", ""),
            tags=item.get("tags"),
            source="Arbeitnow",
            url=item["url"],
            remote=bool(item.get("remote")),
        )
        for item in payload.get("data", [])
    ]


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    parse: Callable[[dict], list[Job]]


SOURCES = (
    Source("Remotive", "https://remotive.com/api/remote-jobs", parse_remotive),
    Source("Arbeitnow", "https://www.arbeitnow.com/api/job-board-api", parse_arbeitnow),
)


class JobFeed:
    """Fetches all sources concurrently and caches them. One failing source is not fatal."""

    def __init__(self, client: httpx.AsyncClient, sources=SOURCES, clock=time.monotonic):
        self._client = client
        self._sources = sources
        self._clock = clock
        self._cache: dict[str, tuple[float, list[Job]]] = {}
        self._lock = asyncio.Lock()

    async def _load(self, source: Source) -> list[Job] | None:
        cached = self._cache.get(source.name)
        if cached and self._clock() - cached[0] < CACHE_SECONDS:
            return cached[1]
        try:
            response = await self._client.get(source.url)
            response.raise_for_status()
            jobs = await asyncio.to_thread(source.parse, response.json())
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("%s is unavailable: %s", source.name, type(error).__name__)
            return cached[1] if cached else None
        self._cache[source.name] = (self._clock(), jobs)
        return jobs

    async def jobs(self) -> tuple[list[Job], list[str]]:
        """Return (jobs, names of unavailable sources)."""
        async with self._lock:
            results = await asyncio.gather(*(self._load(source) for source in self._sources))
        jobs = [job for result in results if result for job in result]
        missing = [s.name for s, result in zip(self._sources, results) if result is None]
        return jobs, missing
