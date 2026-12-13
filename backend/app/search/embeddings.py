"""Embedding generation using Sentence Transformers with deterministic offline semantic fallback."""

from __future__ import annotations

import logging
import re
import threading
from typing import Dict, List, Optional

import numpy as np

from backend.app.config import get_settings

logger = logging.getLogger("careeros.embeddings")

# Domain synonym expansion for deterministic fallback embeddings so offline/test mode
# still captures terminology equivalence (e.g. ML <-> machine learning, backend <-> api).
DOMAIN_SYNONYMS: Dict[str, List[str]] = {
    "ml": ["machine", "learning", "scikit", "pytorch", "model"],
    "ai": ["artificial", "intelligence", "llm", "agent", "nlp"],
    "llm": ["language", "model", "generative", "rag", "prompt", "gemini", "openai"],
    "rag": ["retrieval", "augmented", "generation", "grounding", "search", "vector"],
    "backend": ["server", "api", "fastapi", "postgresql", "sql", "microservice"],
    "frontend": ["react", "javascript", "ui", "dashboard", "css", "web"],
    "fullstack": ["react", "python", "fastapi", "frontend", "backend", "api"],
    "full-stack": ["react", "python", "fastapi", "frontend", "backend", "api"],
    "nlp": ["natural", "language", "text", "embeddings", "transformers"],
    "devops": ["docker", "kubernetes", "ci", "cd", "deployment", "cloud"],
    "intern": ["internship", "student", "undergraduate", "summer", "entry"],
    "internship": ["intern", "student", "entry", "graduate"],
    "new grad": ["entry", "junior", "graduate", "early", "career"],
    "junior": ["entry", "early", "graduate", "associate"],
    "vector": ["pgvector", "embeddings", "similarity", "cosine", "semantic"],
    "search": ["retrieval", "semantic", "hybrid", "ranking", "bm25"],
    "recommend": ["recommendation", "ranking", "personalization", "collaborative"],
}


class EmbeddingService:
    """Singleton embedding generator supporting Sentence Transformers and deterministic fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model = None
        self._model_failed = False
        self._active_provider: Optional[str] = None
        self._fallback_error: Optional[str] = None
        # Fixed 384-dim projection buckets for deterministic hashed embeddings
        self._dim = get_settings().EMBEDDING_DIMENSION

    def _load_sentence_transformer(self):
        if self._model is not None or self._model_failed:
            return self._model
        with self._lock:
            if self._model is not None or self._model_failed:
                return self._model
            settings = get_settings()
            if settings.EMBEDDING_PROVIDER != "sentence-transformers":
                self._model_failed = True
                return None
            try:
                from sentence_transformers import SentenceTransformer

                logger.info(
                    "Loading SentenceTransformer model: %s",
                    settings.EMBEDDING_MODEL_NAME,
                )
                self._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
                if getattr(self._model, "get_sentence_embedding_dimension", lambda: self._dim)() != self._dim:
                    raise RuntimeError(
                        f"SentenceTransformer dimension is not exactly {self._dim}"
                    )
                self._active_provider = f"sentence-transformers:{settings.EMBEDDING_MODEL_NAME}"
                logger.info("Active embedding backend: %s", self._active_provider)
                return self._model
            except Exception as exc:
                self._model_failed = True
                self._fallback_error = str(exc)
                if not settings.EMBEDDING_ALLOW_FALLBACK:
                    logger.error(
                        "SentenceTransformer unavailable and hash fallback is disabled: %s",
                        exc,
                    )
                else:
                    logger.warning(
                        "Could not load SentenceTransformer (%s); using explicit hash fallback: %s",
                        settings.EMBEDDING_MODEL_NAME,
                        exc,
                    )
                return None

    @property
    def model_label(self) -> str:
        settings = get_settings()
        if self._active_provider:
            return self._active_provider
        if settings.EMBEDDING_PROVIDER == "sentence-transformers" and not self._model_failed:
            return f"sentence-transformers:{settings.EMBEDDING_MODEL_NAME}"
        return "deterministic-semantic-hash-384"

    @property
    def health(self) -> Dict[str, object]:
        settings = get_settings()
        return {
            "provider": self.model_label,
            "configured_provider": settings.EMBEDDING_PROVIDER,
            "model_name": settings.EMBEDDING_MODEL_NAME,
            "dimension": self._dim,
            "fallback_allowed": settings.EMBEDDING_ALLOW_FALLBACK,
            "fallback_error": self._fallback_error,
        }

    def _deterministic_embed(self, text: str) -> List[float]:
        """Generate a normalized 384-d semantic feature vector using token, synonym, and char n-gram hashing."""
        vec = np.zeros(self._dim, dtype=np.float32)
        cleaned = re.sub(r"[^\w\s\+\#\.\-]", " ", (text or "").lower())
        tokens = [t for t in cleaned.split() if len(t) >= 2]
        if not tokens:
            vec[0] = 1.0
            return vec.tolist()

        expanded: List[tuple[str, float]] = []
        for tok in tokens:
            expanded.append((tok, 1.0))
            if tok in DOMAIN_SYNONYMS:
                for syn in DOMAIN_SYNONYMS[tok]:
                    expanded.append((syn, 0.55))

        # Add bigrams for phrase fidelity
        for i in range(len(tokens) - 1):
            expanded.append((f"{tokens[i]}_{tokens[i+1]}", 0.7))

        # Add character 3-grams for morphological robustness
        for tok in tokens:
            if len(tok) >= 4:
                for i in range(len(tok) - 2):
                    expanded.append((f"c3:{tok[i:i+3]}", 0.25))

        for feature, weight in expanded:
            # Stable FNV-1a-like hash across runs/platforms (unlike built-in hash())
            h1 = 2166136261
            h2 = 0x9E3779B9
            for ch in feature.encode("utf-8"):
                h1 = ((h1 ^ ch) * 16777619) & 0xFFFFFFFF
                h2 = ((h2 ^ (ch + 17)) * 2246822519) & 0xFFFFFFFF
            idx = h1 % self._dim
            sign = 1.0 if (h2 & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        else:
            vec[0] = 1.0
        return [float(x) for x in vec.tolist()]

    def embed_text(self, text: str) -> List[float]:
        model = self._load_sentence_transformer()
        if model is not None:
            embedding = model.encode(text or "", normalize_embeddings=True)
            vector = [float(x) for x in embedding.tolist()]
        else:
            settings = get_settings()
            if settings.EMBEDDING_PROVIDER == "sentence-transformers" and not settings.EMBEDDING_ALLOW_FALLBACK:
                raise RuntimeError(
                    f"SentenceTransformer model '{settings.EMBEDDING_MODEL_NAME}' is unavailable: "
                    f"{self._fallback_error}"
                )
            vector = self._deterministic_embed(text)
        if len(vector) != self._dim:
            raise RuntimeError(f"Embedding dimension mismatch: expected {self._dim}, got {len(vector)}")
        norm = float(np.linalg.norm(np.asarray(vector, dtype=np.float32)))
        if norm == 0:
            raise RuntimeError("Embedding returned a zero vector")
        return [float(x) for x in np.asarray(vector, dtype=np.float32) / norm]
        return self._deterministic_embed(text)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        model = self._load_sentence_transformer()
        if model is not None:
            embeddings = model.encode(texts, normalize_embeddings=True)
            vectors = [[float(x) for x in row.tolist()] for row in embeddings]
        else:
            settings = get_settings()
            if settings.EMBEDDING_PROVIDER == "sentence-transformers" and not settings.EMBEDDING_ALLOW_FALLBACK:
                raise RuntimeError(
                    f"SentenceTransformer model '{settings.EMBEDDING_MODEL_NAME}' is unavailable: "
                    f"{self._fallback_error}"
                )
            vectors = [self._deterministic_embed(t) for t in texts]
        normalized: List[List[float]] = []
        for vector in vectors:
            if len(vector) != self._dim:
                raise RuntimeError(f"Embedding dimension mismatch: expected {self._dim}, got {len(vector)}")
            arr = np.asarray(vector, dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            if norm == 0:
                raise RuntimeError("Embedding returned a zero vector")
            normalized.append([float(x) for x in arr / norm])
        return normalized


_embedding_service: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)
