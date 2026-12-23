import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Job
from app.ranking import rank
from app.skills import extract_skills
from app.sources import CACHE_SECONDS, JobFeed

REMOTIVE = {
    "jobs": [
        {
            "title": "Senior Python Developer",
            "company_name": "Acme",
            "candidate_required_location": "Worldwide",
            "description": "<p>Django &amp; Docker</p><script>",
            "tags": ["python"],
            "url": "https://remotive.com/1",
        }
    ]
}
ARBEITNOW = {
    "data": [
        {
            "title": "Python Developer",
            "company_name": "Beta",
            "location": "Berlin",
            "description": "Django",
            "tags": [],
            "url": "https://www.arbeitnow.com/1",
            "remote": False,
        }
    ]
}


def make_feed(handler, clock=lambda: 0.0):
    return JobFeed(httpx.AsyncClient(transport=httpx.MockTransport(handler)), clock=clock)


def both(request):
    return httpx.Response(200, json=REMOTIVE if "remotive" in request.url.host else ARBEITNOW)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Python developer with Django and FastAPI", ["Django", "FastAPI", "Python"]),
        ("C++, C# and Node.js.", ["C#", "C++", "Node.js"]),
        ("JavaScript only", ["JavaScript"]),
        ("React Native app", ["React Native"]),
        ("React and React Native", ["React", "React Native"]),
        ("I want to go and excel at work", []),
        ("golang or Go", ["Go"]),
    ],
)
def test_extract_skills(text, expected):
    assert extract_skills(text) == expected


def test_feed_parses_caches_and_expires():
    now, calls = [0.0], []

    def handler(request):
        calls.append(request.url.host)
        return both(request)

    async def scenario():
        feed = make_feed(handler, lambda: now[0])
        jobs, missing = await feed.jobs()
        await feed.jobs()
        assert len(calls) == 2
        now[0] = CACHE_SECONDS + 1
        await feed.jobs()
        assert len(calls) == 4
        return jobs, missing

    jobs, missing = asyncio.run(scenario())
    assert missing == []
    assert jobs[0].description == "Django & Docker"
    assert jobs[0].skills == ["Django", "Docker", "Python"]


def test_one_broken_source_is_reported():
    def handler(request):
        return httpx.Response(500) if "remotive" in request.url.host else both(request)

    jobs, missing = asyncio.run(make_feed(handler).jobs())
    assert [job.company for job in jobs] == ["Beta"]
    assert missing == ["Remotive"]


def job(title, skills, location="Worldwide", remote=True):
    return Job(
        title=title,
        company=title,
        location=location,
        description="",
        skills=skills,
        source="t",
        url="https://x",
        remote=remote,
    )


def test_ranking():
    jobs = [
        job("Senior Python Lead", ["Python", "SQL"]),
        job("Python Engineer", ["Python", "SQL"]),
        job("Analyst", ["SQL"]),
        job("Chef", []),
    ]
    order = [result.title for result in rank(jobs, ["Python", "SQL"], None, 1, 10)]
    assert order == ["Python Engineer", "Senior Python Lead", "Analyst"]


def test_location_filter():
    jobs = [job("A", ["SQL"], "Berlin", False), job("B", ["SQL"]), job("C", ["SQL"], "USA")]
    assert [r.title for r in rank(jobs, ["SQL"], "berlin", None, 10)] == ["A", "B"]
    assert [r.title for r in rank(jobs, ["SQL"], "Remote", None, 10)] == ["B", "C"]


def test_api():
    with TestClient(app) as client:
        app.state.feed = make_feed(both)
        body = client.post("/recommend-jobs", json={"query": "python django", "experience": 0})
        assert [j["company"] for j in body.json()["jobs"]] == ["Beta", "Acme"]
        assert client.post("/recommend-jobs", json={"query": "hello there"}).status_code == 422
        app.state.feed = make_feed(lambda request: httpx.Response(500))
        assert client.post("/recommend-jobs", json={"query": "python"}).status_code == 503
        assert "searchForm" in client.get("/").text
