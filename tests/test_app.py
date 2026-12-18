from fastapi.testclient import TestClient
from app.main import app, search_cache
from app.models.job import JobResponse
from app.services.recommender import deduplicate_jobs, score_and_rank_jobs
from app.utils.skill_extractor import extract_skills, normalize_skill

client = TestClient(app)


def test_skill_extraction_and_normalization():
    skills = extract_skills("Looking for py, k8s, postgres, and node.js engineer", use_nlp_fallback=False)
    assert "Python" in skills
    assert "Kubernetes" in skills
    assert "PostgreSQL" in skills
    assert "Node.js" in skills
    assert normalize_skill("js") == "JavaScript"


def test_deduplicate_and_rank_jobs():
    jobs = [
        JobResponse(
            title="Python Developer",
            company="Acme",
            location="Remote",
            description="Python and FastAPI role",
            skills_required=["Python"],
            source="LinkedIn",
            apply_link="https://example.com/1",
        ),
        JobResponse(
            title="Python Developer",
            company="Acme",
            location="Remote",
            description="Python, FastAPI, Docker, and PostgreSQL backend engineer",
            skills_required=["Python", "FastAPI", "Docker"],
            source="Remotive",
            apply_link="https://example.com/1b",
        ),
        JobResponse(
            title="Junior Frontend Developer",
            company="Beta",
            location="Bangalore",
            description="React and TypeScript",
            skills_required=["React", "TypeScript"],
            source="Naukri",
            apply_link="https://example.com/2",
        ),
    ]

    unique = deduplicate_jobs(jobs)
    assert len(unique) == 2

    ranked = score_and_rank_jobs(
        unique,
        user_skills=["Python", "FastAPI"],
        location="Remote",
        experience=3,
    )
    assert ranked[0].company == "Acme"
    assert ranked[0].match_score > ranked[1].match_score
    assert "Python" in ranked[0].matched_skills
    assert "Docker" in ranked[0].missing_skills


def test_health_and_extract_skills_endpoints():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    res = client.post("/extract-skills", json={"text": "FastAPI and Docker"})
    assert res.status_code == 200
    assert set(res.json()["skills"]) == {"FastAPI", "Docker"}


def test_recommend_jobs_and_cache(monkeypatch):
    search_cache.clear()
    calls = {"count": 0}

    class FakeScraper:
        source_name = "FakeSource"

        async def search_jobs(self, skills, location=None, experience=None):
            calls["count"] += 1
            return [
                JobResponse(
                    title="Senior Python Engineer",
                    company="TestCo",
                    location="Remote",
                    description="Build APIs with Python and FastAPI",
                    skills_required=["Python", "FastAPI", "Docker"],
                    source=self.source_name,
                    apply_link="https://example.com/job/1",
                )
            ]

    monkeypatch.setattr("app.main._get_scrapers", lambda: [FakeScraper()])

    first = client.post(
        "/recommend-jobs",
        json={"query": "Python FastAPI", "location": "Remote", "experience": 5},
    )
    assert first.status_code == 200
    data = first.json()
    assert len(data) == 1
    assert data[0]["match_score"] > 80
    assert calls["count"] == 1

    # Second identical request should hit TTL cache
    second = client.post(
        "/recommend-jobs",
        json={"query": "Python FastAPI", "location": "Remote", "experience": 5},
    )
    assert second.status_code == 200
    assert calls["count"] == 1


def test_recommend_jobs_empty_skills_returns_400():
    res = client.post("/recommend-jobs", json={"query": "   "})
    assert res.status_code == 400


def test_recommend_from_resume_txt(monkeypatch):
    search_cache.clear()

    class FakeScraper:
        source_name = "FakeSource"

        async def search_jobs(self, skills, location=None, experience=None):
            return [
                JobResponse(
                    title="Backend Developer",
                    company="ResumeCo",
                    location="Remote",
                    description="Python and SQL",
                    skills_required=["Python", "SQL"],
                    source=self.source_name,
                    apply_link="https://example.com/resume-job",
                )
            ]

    monkeypatch.setattr("app.main._get_scrapers", lambda: [FakeScraper()])

    res = client.post(
        "/recommend-from-resume",
        files={"file": ("resume.txt", b"Experienced in Python, SQL, and Docker", "text/plain")},
        data={"location": "Remote", "experience": "2"},
    )
    assert res.status_code == 200
    body = res.json()
    assert "Python" in body["extracted_skills"]
    assert body["total_jobs"] == 1


def test_export_jobs_csv_and_json():
    job = {
        "title": "Python Dev",
        "company": "Acme",
        "location": "Remote",
        "description": "Python role",
        "skills_required": ["Python"],
        "source": "Remotive",
        "apply_link": "https://example.com/1",
        "match_score": 90.0,
        "matched_skills": ["Python"],
        "missing_skills": [],
    }
    csv_res = client.post("/export-jobs", json={"jobs": [job], "format": "csv"})
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Python Dev" in csv_res.text

    json_res = client.post("/export-jobs", json={"jobs": [job], "format": "json"})
    assert json_res.status_code == 200
    assert "application/json" in json_res.headers["content-type"]
