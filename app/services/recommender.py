import re
from typing import Dict, List, Optional, Tuple
from app.models.job import JobResponse
from app.utils.skill_extractor import extract_skills, normalize_skill


def _norm_text(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", value.lower())).strip()


def deduplicate_jobs(jobs: List[JobResponse]) -> List[JobResponse]:
    """
    Deduplicate jobs across sources by normalized (title, company) or apply_link,
    retaining the entry with the richest skills/description metadata.
    """
    by_key: Dict[Tuple[str, str], JobResponse] = {}
    seen_links = set()

    for job in jobs:
        link = job.apply_link.strip()
        key = (_norm_text(job.title), _norm_text(job.company))

        if key in by_key:
            existing = by_key[key]
            if len(job.skills_required) > len(existing.skills_required) or (
                len(job.description) > len(existing.description)
            ):
                by_key[key] = job
            continue

        if link and link in seen_links:
            continue

        by_key[key] = job
        if link:
            seen_links.add(link)

    return list(by_key.values())


def score_and_rank_jobs(
    jobs: List[JobResponse],
    user_skills: List[str],
    location: Optional[str] = None,
    experience: Optional[int] = None,
) -> List[JobResponse]:
    """
    Compute skill-gap breakdown (matched_skills, missing_skills) and a 0-100
    relevance match_score, returning jobs sorted highest-match first.
    """
    normalized_user = []
    user_seen = set()
    for skill in user_skills:
        canon = normalize_skill(skill)
        if canon and canon.lower() not in user_seen:
            user_seen.add(canon.lower())
            normalized_user.append(canon)

    loc_query = location.strip().lower() if location else None
    ranked: List[JobResponse] = []

    for job in jobs:
        job_skills = [normalize_skill(s) for s in job.skills_required if s]
        text_skills = extract_skills(
            f"{job.title} {job.description}", use_nlp_fallback=False
        )
        combined_job_skills: List[str] = []
        seen_job = set()
        for s in job_skills + text_skills:
            if s and s.lower() not in seen_job:
                seen_job.add(s.lower())
                combined_job_skills.append(s)

        matched = [s for s in normalized_user if s.lower() in seen_job]
        missing = [s for s in combined_job_skills if s.lower() not in user_seen]

        # Skill score (75 pts)
        if normalized_user:
            skill_ratio = len(matched) / len(normalized_user)
        else:
            skill_ratio = 0.0
        skill_points = skill_ratio * 75.0

        # Location score (15 pts)
        loc_points = 0.0
        job_loc = job.location.lower()
        if not loc_query:
            loc_points = 10.0
        elif loc_query in job_loc or "remote" in job_loc or "worldwide" in job_loc:
            loc_points = 15.0

        # Title/experience alignment (10 pts)
        exp_points = 5.0
        title_lower = job.title.lower()
        if experience is not None:
            if experience <= 2 and any(k in title_lower for k in ("junior", "entry", "intern", "associate")):
                exp_points = 10.0
            elif experience >= 5 and any(k in title_lower for k in ("senior", "lead", "staff", "principal")):
                exp_points = 10.0
            elif 2 < experience < 5 and not any(k in title_lower for k in ("intern", "principal", "staff")):
                exp_points = 8.0

        total_score = round(min(100.0, skill_points + loc_points + exp_points), 1)

        ranked.append(
            job.model_copy(
                update={
                    "skills_required": combined_job_skills,
                    "matched_skills": matched,
                    "missing_skills": missing,
                    "match_score": total_score,
                }
            )
        )

    ranked.sort(key=lambda j: j.match_score, reverse=True)
    return ranked
