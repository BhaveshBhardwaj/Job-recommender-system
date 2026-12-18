import logging
from typing import List, Optional
from app.models.job import JobResponse
from app.scrapers.base_scraper import BaseScraper
from app.utils.skill_extractor import extract_skills

logger = logging.getLogger(__name__)


class LinkedInScraper(BaseScraper):
    source_name = "LinkedIn"

    def __init__(self, timeout: float = 10.0):
        super().__init__(timeout=timeout)
        self.base_url = "https://www.linkedin.com/jobs/search"

    async def search_jobs(
        self,
        skills: List[str],
        location: Optional[str] = None,
        experience: Optional[int] = None,
    ) -> List[JobResponse]:
        """Search for jobs on LinkedIn based on skills and other criteria."""
        params = {
            "keywords": " ".join(skills),
            "location": location or "",
            "sortBy": "R",
        }
        if experience is not None:
            params["f_E"] = self._get_experience_filter(experience)

        html = await self._fetch_text(self.base_url, params=params)
        if not html:
            return []
        return self._parse_jobs(html, fallback_skills=skills)

    def _parse_jobs(
        self, html: str, fallback_skills: Optional[List[str]] = None
    ) -> List[JobResponse]:
        """Parse LinkedIn jobs from HTML response."""
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            logger.warning("beautifulsoup4 is not installed; skipping HTML parsing")
            return []

        jobs: List[JobResponse] = []
        soup = BeautifulSoup(html, "html.parser")
        job_cards = soup.find_all("div", class_="job-search-card")

        for card in job_cards:
            try:
                title_el = card.find("h3", class_="base-search-card__title")
                company_el = card.find("h4", class_="base-search-card__subtitle")
                location_el = card.find("span", class_="job-search-card__location")
                link_el = card.find("a", class_="base-card__full-link")

                if not (title_el and company_el and link_el):
                    continue

                title = title_el.text.strip()
                company = company_el.text.strip()
                job_location = location_el.text.strip() if location_el else "Remote"
                link = link_el.get("href") or ""

                description = f"{title} role at {company} ({job_location})."
                extracted = extract_skills(title, use_nlp_fallback=False)
                skills_required = extracted or list(fallback_skills or [])

                jobs.append(
                    JobResponse(
                        title=title,
                        company=company,
                        location=job_location,
                        description=description,
                        skills_required=skills_required,
                        source=self.source_name,
                        apply_link=link,
                    )
                )
            except Exception as exc:
                logger.debug("Error parsing LinkedIn job card: %s", exc)
                continue

        return jobs

    def _get_experience_filter(self, years: int) -> str:
        """Convert years of experience to LinkedIn's filter format."""
        if years <= 1:
            return "1"
        if years <= 3:
            return "2"
        if years <= 5:
            return "3"
        if years <= 10:
            return "4"
        return "5"
