import re
from typing import Dict, List, Optional

# Canonical skill names mapped to lowercase aliases for normalization
SKILL_ALIASES: Dict[str, str] = {
    # Programming Languages
    "python": "Python",
    "py": "Python",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "java": "Java",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    ".net": ".NET",
    "dotnet": ".NET",
    "golang": "Go",
    "go": "Go",
    "rust": "Rust",
    "ruby": "Ruby",
    "php": "PHP",
    "swift": "Swift",
    "kotlin": "Kotlin",
    "scala": "Scala",
    "sql": "SQL",
    "bash": "Bash",
    "shell": "Bash",
    # Web & Backend Frameworks
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "node": "Node.js",
    "express": "Express.js",
    "express.js": "Express.js",
    "expressjs": "Express.js",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "vue": "Vue.js",
    "vue.js": "Vue.js",
    "vuejs": "Vue.js",
    "angular": "Angular",
    "spring boot": "Spring Boot",
    "springboot": "Spring Boot",
    "graphql": "GraphQL",
    "rest api": "REST API",
    "restful": "REST API",
    "rest": "REST API",
    "html": "HTML",
    "html5": "HTML",
    "css": "CSS",
    "css3": "CSS",
    "tailwind": "Tailwind CSS",
    "tailwind css": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    # Data, ML & AI
    "machine learning": "Machine Learning",
    "ml": "Machine Learning",
    "deep learning": "Deep Learning",
    "dl": "Deep Learning",
    "nlp": "NLP",
    "natural language processing": "NLP",
    "llm": "LLM",
    "llms": "LLM",
    "langchain": "LangChain",
    "rag": "RAG",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "tf": "TensorFlow",
    "scikit-learn": "Scikit-learn",
    "sklearn": "Scikit-learn",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "apache spark": "Spark",
    "spark": "Spark",
    "airflow": "Airflow",
    "computer vision": "Computer Vision",
    "generative ai": "Generative AI",
    "genai": "Generative AI",
    # Databases
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "redis": "Redis",
    "elasticsearch": "Elasticsearch",
    "sqlite": "SQLite",
    "snowflake": "Snowflake",
    "bigquery": "BigQuery",
    "dynamodb": "DynamoDB",
    # Cloud & DevOps
    "aws": "AWS",
    "amazon web services": "AWS",
    "azure": "Azure",
    "gcp": "GCP",
    "google cloud": "GCP",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "terraform": "Terraform",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "git": "Git",
    "github actions": "GitHub Actions",
    "linux": "Linux",
    "jenkins": "Jenkins",
    "nginx": "Nginx",
    "microservices": "Microservices",
    "kafka": "Kafka",
}

# Precompile regex patterns sorted longest-first so multi-word skills match before sub-tokens
_SORTED_ALIASES = sorted(SKILL_ALIASES.keys(), key=len, reverse=True)
_SKILL_PATTERNS = [
    (
        alias,
        SKILL_ALIASES[alias],
        re.compile(r"(?<![A-Za-z0-9_])" + re.escape(alias) + r"(?![A-Za-z0-9_])", re.IGNORECASE),
    )
    for alias in _SORTED_ALIASES
]

_nlp_model = None
_nlp_load_attempted = False


def _get_spacy_nlp():
    """Lazy-load spaCy model if available, without triggering downloads at import time."""
    global _nlp_model, _nlp_load_attempted
    if _nlp_load_attempted:
        return _nlp_model
    _nlp_load_attempted = True
    try:
        import spacy

        _nlp_model = spacy.load("en_core_web_sm")
    except Exception:
        _nlp_model = None
    return _nlp_model


def normalize_skill(skill: str) -> str:
    """Normalize a raw skill string to its canonical display name if known."""
    cleaned = skill.strip()
    if not cleaned:
        return ""
    return SKILL_ALIASES.get(cleaned.lower(), cleaned)


def extract_skills(text: str, use_nlp_fallback: bool = True) -> List[str]:
    """
    Extract and normalize technical skills from natural language text or job descriptions.

    Uses boundary-aware taxonomy matching first, and optionally falls back to spaCy
    noun-chunk / entity extraction if no known skills are matched.
    """
    if not text or not text.strip():
        return []

    found: List[str] = []
    seen = set()

    for _alias, canonical, pattern in _SKILL_PATTERNS:
        if pattern.search(text) and canonical not in seen:
            seen.add(canonical)
            found.append(canonical)

    if found or not use_nlp_fallback:
        return found

    # Optional spaCy fallback for niche/domain terms not in taxonomy
    nlp = _get_spacy_nlp()
    if nlp is not None:
        doc = nlp(text.lower())
        candidates = set()
        for chunk in doc.noun_chunks:
            candidates.add(chunk.text)
        for ent in doc.ents:
            if ent.label_ in ("ORG", "PRODUCT"):
                candidates.add(ent.text)

        for candidate in candidates:
            tokens = [
                token.text
                for token in nlp(candidate)
                if not token.is_stop and not token.is_punct and len(token.text) > 1
            ]
            cleaned = normalize_skill(" ".join(tokens))
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                found.append(cleaned)

    return found
