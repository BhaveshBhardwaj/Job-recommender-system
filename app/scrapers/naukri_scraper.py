import logging
from typing import List, Optional
from app.models.job import JobResponse
from app.scrapers.base_scraper import BaseScraper
from app.utils.skill_extractor import extract_skills

logger = logging.getLogger(__name__)


class NaukriScraper(BaseScraper):
    source_name = "Naukri"

    def __init__(self, timeout: float = 10.0):
        super().__init__(timeout=timeout)
        self.base_url = "https://www.naukri.com/jobs-in-india"

    async def search_jobs(
        self,
        skills: List[str],
        location: Optional[str] = None,
        experience: Optional[int] = None,
    ) -> List[JobResponse]:
        """Search for jobs on Naukri.com based on skills and other criteria."""
        keywords = "-".join(s.lower().replace(" ", "-") for s in skills)
        search_url = f"{self.base_url}/{keywords}"
        if location:
            search_url += f"-in-{location.lower().replace(' ', '-')}"

        params = {}
        if experience is not None:
            params["experience"] = self._get_experience_filter(experience)

        html = await self._fetch_text(search_url, params=params or None)
        if not html:
            return []
        return self._parse_jobs(html, fallback_skills=skills)

    def _parse_jobs(
        self, html: str, fallback_skills: Optional[List[str]] = None
    ) -> List[JobResponse]:
        """Parse Naukri jobs from HTML response."""
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            logger.warning("beautifulsoup4 is not installed; skipping HTML parsing")
            return []

        jobs: List[JobResponse] = []
        soup = BeautifulSoup(html, "html.parser")
        job_cards = soup.find_all("article", class_="jobTuple")

        for card in job_cards:
            try:
                title_el = card.find("a", class_="title")
                company_el = card.find("a", class_="subTitle")
                location_el = card.find("li", class_="location")
                if not (title_el and company_el):
                    continue

                title = title_el.text.strip()
                company = company_el.text.strip()
                job_location = location_el.text.strip() if location_el else "India"
                link = title_el.get("href") or ""

                description = f"{title} at {company} ({job_location})."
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
                logger.debug("Error parsing Naukri job card: %s", exc)
                continue

        return jobs

    def _get_experience_filter(self, years: int) -> str:
        """Convert years of experience to Naukri's filter format."""
        if years <= 1:
            return "0-1"
        if years <= 3:
            return "1-3"
        if years <= 5:
            return "3-5"
        if years <= 10:
            return "5-10"
        return "10-50"
