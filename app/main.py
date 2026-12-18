import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
from app.models.job import JobResponse
from app.services.recommender import deduplicate_jobs, score_and_rank_jobs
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


@app.post("/recommend-jobs", response_model=List[JobResponse])
async def recommend_jobs(user_query: UserQuery):
    # Extract skills from user query
    extracted_skills = extract_skills(user_query.query)

    if not extracted_skills:
        raise HTTPException(status_code=400, detail="No skills could be extracted from the query")

    scrapers = [
        LinkedInScraper(),
        NaukriScraper(),
        RemotiveScraper(),
    ]

    results = await asyncio.gather(
        *(
            scraper.search_jobs(
                skills=extracted_skills,
                location=user_query.location,
                experience=user_query.experience,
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
    return score_and_rank_jobs(
        unique_jobs,
        user_skills=extracted_skills,
        location=user_query.location,
        experience=user_query.experience,
    )

@app.get("/")
async def root():
    return FileResponse('app/static/index.html')