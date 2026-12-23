"""Score jobs against the skills, location and experience a person gives."""

import re

from .models import Job, Recommendation

ANYWHERE = ("worldwide", "anywhere")
SENIOR = re.compile(r"\b(senior|sr|lead|principal|staff|head|director|vp)\b", re.IGNORECASE)
JUNIOR = re.compile(r"\b(junior|jr|intern|internship|trainee|graduate|entry[- ]level)\b", re.I)


def matches_location(job: Job, wanted: str | None) -> bool:
    if not wanted or not wanted.strip():
        return True
    wanted, location = wanted.strip().lower(), job.location.lower()
    if wanted == "remote":
        return job.remote
    return wanted in location or (job.remote and any(word in location for word in ANYWHERE))


def seniority_penalty(title: str, years: int | None) -> float:
    if years is None:
        return 0.0
    if (years < 3 and SENIOR.search(title)) or (years > 5 and JUNIOR.search(title)):
        return 0.3
    return 0.0


def rank(
    jobs: list[Job], skills: list[str], location: str | None, years: int | None, limit: int
) -> list[Recommendation]:
    """Score = share of wanted skills found, plus a bonus for those named in the title."""
    results, seen = [], set()
    for job in jobs:
        matched = [skill for skill in skills if skill in job.skills]
        identity = (job.title.lower(), job.company.lower())
        if not matched or identity in seen or not matches_location(job, location):
            continue
        seen.add(identity)
        in_title = sum(skill.lower() in job.title.lower() for skill in matched)
        score = 0.8 * len(matched) / len(skills) + 0.2 * in_title / len(skills)
        score = max(0.0, score - seniority_penalty(job.title, years))
        results.append(
            Recommendation(**job.model_dump(), matched_skills=matched, score=round(score, 3))
        )
    return sorted(results, key=lambda result: (-result.score, result.title))[:limit]
