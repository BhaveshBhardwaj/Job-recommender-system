# Job Recommendation System

Describe your skills in plain English and get matching jobs from public job boards, ranked by how
well they fit. Built with FastAPI, with a small web page included.

## Quick start

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open <http://localhost:8000> for the page or <http://localhost:8000/docs> for the API.

## API

```bash
curl -X POST http://localhost:8000/recommend-jobs \
  -H "Content-Type: application/json" \
  -d '{"query": "Python developer with Django and FastAPI", "location": "Remote", "experience": 2}'
```

Returns the skills it recognised, the ranked jobs and any job board that could not be reached.

## How it works

1. `skills.py` finds known skills and common spellings ("k8s", "golang"). To support a new one,
   add it to `SKILLS`.
2. `sources.py` loads jobs from [Remotive](https://remotive.com) and
   [Arbeitnow](https://www.arbeitnow.com) through their public APIs and caches them for six hours.
3. `ranking.py` scores each job by the share of your skills it asks for, favours skills named in
   the title, and lowers senior roles for juniors and the reverse.

## Limitations

- Coverage is mostly remote and European roles. LinkedIn and Naukri are not included because
  neither offers a public job search API.
- If you display these listings elsewhere, follow each board's terms, including linking back.

## Development

```bash
pip install -r requirements-dev.txt
ruff check . && pytest
```
