from pydantic import BaseModel, Field


class JobQuery(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    location: str | None = Field(default=None, max_length=100)
    experience: int | None = Field(default=None, ge=0, le=60)
    limit: int = Field(default=20, ge=1, le=50)


class Job(BaseModel):
    title: str
    company: str
    location: str
    description: str
    skills: list[str]
    source: str
    url: str
    remote: bool = False


class Recommendation(Job):
    matched_skills: list[str]
    score: float


class RecommendationResponse(BaseModel):
    skills: list[str]
    jobs: list[Recommendation]
    unavailable_sources: list[str]
