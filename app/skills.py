"""Extract known skills from free text with a curated vocabulary."""

import re

# Canonical skill -> extra spellings.
SKILLS: dict[str, tuple[str, ...]] = {
    "Accounting": (), "Agile": ("scrum",), "Android": (), "Angular": ("angularjs",),
    "Ansible": (), "Apache Spark": ("spark", "pyspark"), "AWS": ("amazon web services",),
    "Azure": (), "Bash": ("shell scripting",), "C#": ("csharp",), "C++": ("cpp",),
    "CI/CD": ("continuous integration",), "Computer Vision": ("opencv",), "Content Writing": (),
    "CSS": (), "Customer Support": ("customer service",), "Cybersecurity": ("cyber security",),
    "Data Analysis": ("data analytics", "data analyst"), "Data Engineering": ("data engineer",),
    "Data Science": ("data scientist",), "Deep Learning": (), "DevOps": (), "Django": (),
    "Docker": (), "Excel": (), "FastAPI": (), "Figma": (), "Flask": (), "Flutter": (),
    "GCP": ("google cloud",), "Git": (), "Go": ("golang",), "GraphQL": (), "HTML": (),
    "iOS": (), "Java": (), "JavaScript": ("js", "ecmascript"), "Kafka": (), "Kotlin": (),
    "Kubernetes": ("k8s",), "Laravel": (), "Linux": (), "LLM": ("llms", "large language models"),
    "Machine Learning": ("ml",), "Marketing": (), "MongoDB": (), "MySQL": (),
    "Next.js": ("nextjs",),
    "NLP": ("natural language processing",), "Node.js": ("nodejs", "node js"), "NumPy": (),
    "Pandas": (), "PHP": (), "PostgreSQL": ("postgres",), "Power BI": ("powerbi",),
    "Product Management": ("product manager",), "Project Management": ("project manager",),
    "Python": (), "PyTorch": (), "React": ("reactjs", "react.js"), "React Native": (),
    "Redis": (), "REST API": ("restful", "rest apis"), "Ruby on Rails": ("rails",), "Rust": (),
    "Sales": (), "SEO": (), "Selenium": (), "Spring Boot": (), "SQL": (), "Swift": (),
    "Tableau": (), "TensorFlow": (), "Terraform": (), "TypeScript": (), "UI/UX": ("ux design",),
    "Vue": ("vue.js", "vuejs"),
}  # fmt: skip

# These are also everyday English words, so they only count when written like a skill.
CASE_SENSITIVE = {"Go", "Excel", "Swift", "Rust"}


def _pattern(skill: str, aliases: tuple[str, ...]) -> re.Pattern:
    spellings = "|".join(re.escape(alias) for alias in aliases)
    name = re.escape(skill)
    if skill in CASE_SENSITIVE:
        options = f"{name}|(?i:{spellings})" if spellings else name
        flags = 0
    else:
        options, flags = "|".join(filter(None, (name, spellings))), re.IGNORECASE
    # \b does not work next to symbols, as in C++ or C#.
    return re.compile(rf"(?<![\w.+#])(?:{options})(?![\w+#])", flags)


_PATTERNS = {skill: _pattern(skill, aliases) for skill, aliases in SKILLS.items()}


def extract_skills(text: str) -> list[str]:
    found = [skill for skill, pattern in _PATTERNS.items() if pattern.search(text)]
    if "React Native" in found and "React" in found:
        without = re.sub(r"react native", " ", text, flags=re.IGNORECASE)
        if not _PATTERNS["React"].search(without):
            found.remove("React")
    return found
