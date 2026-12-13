"""Text normalization, skill extraction, and content hashing utilities."""

from __future__ import annotations

import hashlib
import re
from typing import Iterable, List

KNOWN_TECH_SKILLS = [
    "python", "java", "javascript", "typescript", "react", "node.js", "fastapi",
    "django", "flask", "sql", "postgresql", "pgvector", "mysql", "mongodb", "redis",
    "sqlalchemy", "alembic", "docker", "docker compose", "kubernetes", "aws", "gcp",
    "azure", "git", "github actions", "ci/cd", "linux", "pytest", "llm", "langgraph",
    "langchain", "rag", "embeddings", "sentence transformers", "pytorch", "tensorflow",
    "scikit-learn", "numpy", "pandas", "nlp", "machine learning", "deep learning",
    "rest api", "graphql", "pydantic", "jwt", "bcrypt", "html", "css", "tailwind",
    "airflow", "etl", "data visualization", "evaluation", "recommendations", "ranking",
    "tool calling", "json", "gemini", "openai", "statistics", "regex", "indexing", "csv",
]

SKILL_ALIASES = {
    "reactjs": "react",
    "react.js": "react",
    "postgres": "postgresql",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "ml": "machine learning",
    "dl": "deep learning",
    "rest": "rest api",
    "restful": "rest api",
    "sentence-transformers": "sentence transformers",
    "vector database": "pgvector",
    "vector db": "pgvector",
    "retrieval augmented generation": "rag",
    "retrieval-augmented generation": "rag",
    "large language models": "llm",
    "llms": "llm",
}


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def normalize_text(text: str) -> str:
    cleaned = normalize_whitespace(text).lower()
    cleaned = re.sub(r"[^\w\s\+\#\.\-/]", " ", cleaned)
    return normalize_whitespace(cleaned)


def normalize_skill(skill: str) -> str:
    s = normalize_whitespace(skill).lower()
    return SKILL_ALIASES.get(s, s)


def extract_skills_from_text(text: str, explicit_skills: Iterable[str] = ()) -> List[str]:
    """Extract normalized skills from explicit list plus known taxonomy matching."""
    seen = {}
    for sk in explicit_skills:
        norm = normalize_skill(sk)
        if norm and norm not in seen:
            seen[norm] = normalize_whitespace(sk)

    lowered = f" {(text or '').lower()} "
    for candidate in KNOWN_TECH_SKILLS:
        pattern = r"(?<![a-z0-9])" + re.escape(candidate) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            norm = normalize_skill(candidate)
            if norm not in seen:
                seen[norm] = candidate.title() if len(candidate) > 3 else candidate.upper()

    for alias, canonical in SKILL_ALIASES.items():
        pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
        if re.search(pattern, lowered) and canonical not in seen:
            seen[canonical] = canonical.title() if len(canonical) > 3 else canonical.upper()

    return list(seen.keys())


def compute_sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()
