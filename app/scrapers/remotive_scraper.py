import html
import re
from typing import Any, Dict, List, Optional
from app.models.job import JobResponse
from app.scrapers.base_scraper import BaseScraper
from app.utils.skill_extractor import extract_skills, normalize_skill

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _clean_html_snippet(raw_html: str, max_len: int = 280) -> str:
    """Strip HTML tags, unescape entities, and truncate cleanly."""
    text = _HTML_TAG_RE.sub(" ", raw_html or "")
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    if len(text) > max_len:
        return text[: max_len - 3].rstrip() + "..."
    return text


class RemotiveScraper(BaseScraper):
    """Fetches live remote tech jobs from Remotive's public JSON API."""

    source_name = "Remotive"

    def __init__(self, timeout: float = 10.0, limit: int = 25):
        super().__init__(timeout=timeout)
        self.base_url = "https://remotive.com/api/remote-jobs"
        self.limit = limit

    async def search_jobs(
        self,
        skills: List[str],
        location: Optional[str] = None,
        experience: Optional[int] = None,
    ) -> List[JobResponse]:
        params = {
            "search": " ".join(skills[:4]),
            "limit": self.limit,
        }
        payload = await self._fetch_json(self.base_url, params=params)
        if not payload:
            return []
        return self._parse_jobs(payload, location=location)

    def _parse_jobs(
        self, payload: Dict[str, Any], location: Optional[str] = None
    ) -> List[JobResponse]:
        jobs: List[JobResponse] = []
        raw_jobs = payload.get("jobs") or []
        loc_filter = location.strip().lower() if location else None

        for item in raw_jobs:
            title = (item.get("title") or "").strip()
            company = (item.get("company_name") or "").strip()
            apply_link = (item.get("url") or "").strip()
            if not (title and company and apply_link):
                continue

            job_location = (item.get("candidate_required_location") or "Remote").strip()
            if loc_filter and loc_filter != "remote":
                loc_lower = job_location.lower()
                if (
                    loc_filter not in loc_lower
                    and "worldwide" not in loc_lower
                    and "anywhere" not in loc_lower
                ):
                    continue

            raw_desc = item.get("description") or ""
            tags = item.get("tags") or []
            extracted = extract_skills(
                f"{title} {' '.join(tags)} {_clean_html_snippet(raw_desc, max_len=1500)}",
                use_nlp_fallback=False,
            )
            if not extracted and tags:
                extracted = [normalize_skill(t) for t in tags[:8] if t]

            jobs.append(
                JobResponse(
                    title=title,
                    company=company,
                    location=job_location,
                    description=_clean_html_snippet(raw_desc) or f"{title} at {company}",
                    skills_required=extracted,
                    source=self.source_name,
                    apply_link=apply_link,
                )
            )

        return jobs
