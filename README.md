# Job Recommendation System

A FastAPI-based job recommendation system that extracts and normalizes technical skills from natural language queries or uploaded resumes, fetches jobs concurrently from multiple platforms (LinkedIn, Naukri.com, and Remotive), ranks them by skill/location/experience relevance, and lets users bookmark and export matches.

## Features

- **Normalized Skill Extraction:** Curated tech taxonomy with alias resolution (e.g., `py` -> `Python`, `k8s` -> `Kubernetes`, `postgres` -> `PostgreSQL`) and optional spaCy fallback.
- **Multi-Source Concurrent Search:** Shared async `BaseScraper` fetching LinkedIn, Naukri.com, and Remotive's public remote jobs API in parallel.
- **Deduplication & Relevance Ranking:** Cross-source deduplication, `match_score` (0–100%), and `matched_skills` / `missing_skills` skill-gap breakdown.
- **Resume / CV Matching:** Upload `.pdf`, `.txt`, or `.md` resumes to `POST /recommend-from-resume` for automatic skill extraction and job matching.
- **TTL Caching & Diagnostics:** In-memory TTL cache for repeat queries, plus `GET /health` and `POST /extract-skills`.
- **Bookmarking & Export:** Save jobs in the browser (`localStorage`) and export curated results as CSV or JSON via `POST /export-jobs`.

## Setup

1. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. (Optional) Download the spaCy model for fallback NLP extraction:
```bash
python -m spacy download en_core_web_sm
```

## Running the Application

1. Start the FastAPI server:
```bash
uvicorn app.main:app --reload
```

2. Open `http://localhost:8000` for the web UI or `http://localhost:8000/docs` for Swagger API docs.

## Running Tests

```bash
pytest
```

## API Endpoints

- `GET /health` — Service health, active job sources, and cache size
- `POST /extract-skills` — Extract normalized skills from arbitrary text
- `POST /recommend-jobs` — Recommend and rank jobs from a natural language query
- `POST /recommend-from-resume` — Upload a `.pdf`, `.txt`, or `.md` resume for job matching
- `POST /export-jobs` — Export job results as CSV or JSON

## Contributing

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Push to the branch
5. Create a new Pull Request
