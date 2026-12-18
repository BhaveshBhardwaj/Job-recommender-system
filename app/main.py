import asyncio
import csv
import io
import json
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from typing import List, Optional
from app.models.job import ExportJobsRequest, JobResponse, ResumeRecommendationResponse
from app.services.recommender import deduplicate_jobs, score_and_rank_jobs
from app.utils.cache import TTLCache
from app.utils.resume_parser import extract_text_from_resume
from app.utils.skill_extractor import extract_skills
from app.scrapers.linkedin_scraper import LinkedInScraper
from app.scrapers.naukri_scraper import NaukriScraper
from app.scrapers.remotive_scraper import RemotiveScraper

app = FastAPI(title="Job Recommendation System")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")


class UserQuery(BaseModel):
    query: str
    location: Optional[str] = None
    age: Optional[int] = None
    experience: Optional[int] = None


class SkillExtractRequest(BaseModel):
    text: str


search_cache = TTLCache(ttl_seconds=300, max_size=128)


def _get_scrapers():
    return [
        LinkedInScraper(),
        NaukriScraper(),
        RemotiveScraper(),
    ]


async def _run_job_search(
    skills: List[str],
    location: Optional[str] = None,
    experience: Optional[int] = None,
) -> List[JobResponse]:
    cache_key = (
        tuple(sorted(s.lower() for s in skills)),
        (location or "").strip().lower(),
        experience,
    )
    cached = search_cache.get(cache_key)
    if cached is not None:
        return cached

    scrapers = _get_scrapers()

    results = await asyncio.gather(
        *(
            scraper.search_jobs(
                skills=skills,
                location=location,
                experience=experience,
            )
            for scraper in scrapers
        ),
        return_exceptions=True,
    )

    all_jobs: List[JobResponse] = []
    for res in results:
        if isinstance(res, list):
            all_jobs.extend(res)

    unique_jobs = deduplicate_jobs(all_jobs)
    ranked = score_and_rank_jobs(
        unique_jobs,
        user_skills=skills,
        location=location,
        experience=experience,
    )
    search_cache.set(cache_key, ranked)
    return ranked


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "sources": [s.source_name for s in _get_scrapers()],
        "cache_entries": len(search_cache),
    }


@app.post("/extract-skills")
async def extract_skills_endpoint(payload: SkillExtractRequest):
    return {"skills": extract_skills(payload.text)}


@app.post("/recommend-jobs", response_model=List[JobResponse])
async def recommend_jobs(user_query: UserQuery):
    extracted_skills = extract_skills(user_query.query)
    if not extracted_skills:
        raise HTTPException(status_code=400, detail="No skills could be extracted from the query")

    return await _run_job_search(
        skills=extracted_skills,
        location=user_query.location,
        experience=user_query.experience,
    )


@app.post("/recommend-from-resume", response_model=ResumeRecommendationResponse)
async def recommend_from_resume(
    file: UploadFile = File(...),
    location: Optional[str] = Form(default=None),
    experience: Optional[int] = Form(default=None),
):
    content = await file.read()
    try:
        resume_text = extract_text_from_resume(file.filename or "resume.txt", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    extracted_skills = extract_skills(resume_text)
    if not extracted_skills:
        raise HTTPException(
            status_code=400,
            detail="No technical skills could be extracted from the uploaded resume.",
        )

    jobs = await _run_job_search(
        skills=extracted_skills,
        location=location,
        experience=experience,
    )
    return ResumeRecommendationResponse(
        extracted_skills=extracted_skills,
        total_jobs=len(jobs),
        jobs=jobs,
    )


@app.post("/export-jobs")
async def export_jobs(payload: ExportJobsRequest):
    if not payload.jobs:
        raise HTTPException(status_code=400, detail="No jobs provided to export.")

    if payload.format == "json":
        content = json.dumps([job.model_dump() for job in payload.jobs], indent=2)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="recommended_jobs.json"'},
        )

    output = io.StringIO()
    fieldnames = [
        "title",
        "company",
        "location",
        "match_score",
        "source",
        "matched_skills",
        "missing_skills",
        "skills_required",
        "apply_link",
        "description",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for job in payload.jobs:
        writer.writerow(
            {
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "match_score": job.match_score,
                "source": job.source,
                "matched_skills": "; ".join(job.matched_skills),
                "missing_skills": "; ".join(job.missing_skills),
                "skills_required": "; ".join(job.skills_required),
                "apply_link": job.apply_link,
                "description": job.description,
            }
        )

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="recommended_jobs.csv"'},
    )

@app.get("/")
async def root():
    return FileResponse('app/static/index.html')