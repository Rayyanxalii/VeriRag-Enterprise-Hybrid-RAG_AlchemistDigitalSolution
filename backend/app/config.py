"""All settings come from environment variables (or backend/.env). See .env.example."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DOCS_DIR = BACKEND_DIR.parent / "sample_docs"

# Fixed list so the department filter never breaks on spelling differences ("Hr" vs "HR").
DEPARTMENTS = ["General", "IT", "HR", "Procurement", "Engineering", "Finance"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # --- Secrets ---
    database_url: str
    groq_api_key: str
    # When empty, anyone can upload and delete documents.
    admin_password: str = ""

    # --- Web server ---
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 20

    # --- Groq models ---
    answer_model: str = "openai/gpt-oss-120b"
    verifier_model: str = "openai/gpt-oss-20b"
    # Used only by evaluate_rag.py. Different from the two above so that no model grades itself.
    judge_model: str = "qwen/qwen3.8-27b"

    # --- Chunking (measured in characters; 1200 characters is roughly 300 tokens) ---
    chunk_size: int = 1200
    chunk_overlap: int = 200

    # --- Retrieval ---
    bm25_candidates: int = 20
    dense_candidates: int = 20
    rerank_candidates: int = 15
    top_k: int = 5
    # Relevance gate: abstain without calling the LLM if the best passage is below BOTH values.
    # min_relevance is the reranker score (0 to 1), min_similarity the cosine similarity of the vectors.
    # One score alone is not enough: "can i bring my own laptop" finds the right section, but the
    # reranker gives it only 0.0001. The gate is lenient on purpose, because a wrong "pass" is still
    # caught by the LLM and the verifier, while a wrong "stop" is final.
    min_relevance: float = 0.0005
    min_similarity: float = 0.58

    # --- Local ONNX models ---
    model_cache_dir: Path = BACKEND_DIR / ".models"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
