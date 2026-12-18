from pydantic import BaseModel, Field
from typing import List, Literal


class JobResponse(BaseModel):
    title: str
    company: str
    location: str
    description: str
    skills_required: List[str]
    source: str
    apply_link: str
    match_score: float = 0.0
    matched_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)


class ResumeRecommendationResponse(BaseModel):
    extracted_skills: List[str]
    total_jobs: int
    jobs: List[JobResponse]


class ExportJobsRequest(BaseModel):
    jobs: List[JobResponse]
    format: Literal["csv", "json"] = "csv"
