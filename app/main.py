"""HTTP API and static page for job recommendations."""

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from .models import JobQuery, RecommendationResponse
from .ranking import rank
from .skills import extract_skills
from .sources import JobFeed

INDEX = Path(__file__).parent / "static" / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        app.state.feed = JobFeed(client)
        yield


app = FastAPI(title="Job Recommendation System", lifespan=lifespan)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/recommend-jobs")
async def recommend_jobs(query: JobQuery, request: Request) -> RecommendationResponse:
    skills = extract_skills(query.query)
    if not skills:
        raise HTTPException(422, "No known skills found. Try naming some, such as Python or SQL.")
    jobs, unavailable = await request.app.state.feed.jobs()
    if not jobs and unavailable:
        raise HTTPException(503, "Job sources are unavailable right now. Try again later.")
    return RecommendationResponse(
        skills=skills,
        jobs=rank(jobs, skills, query.location, query.experience, query.limit),
        unavailable_sources=unavailable,
    )
