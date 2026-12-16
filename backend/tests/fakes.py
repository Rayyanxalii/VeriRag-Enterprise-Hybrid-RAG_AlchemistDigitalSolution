"""Stand-ins for the parts that need a network, a database or an API key."""

from app.config import Settings
from app.models import RetrievalResult, RetrievedChunk, TokenUsage


def make_settings(**overrides) -> Settings:
    return Settings(_env_file=None, **{"database_url": "unused", "groq_api_key": "unused", **overrides})


def make_chunk(chunk_id: int = 1, content: str = "Passwords must have at least 14 characters.", **overrides):
    values = {
        "chunk_id": chunk_id,
        "document_id": "doc",
        "document_name": "IT_Security_Policy.pdf",
        "department": "IT",
        "chunk_index": 0,
        "content": content,
        "section_heading": "2. Passwords > 2.1 Rules",
        "page_number": 4,
        "page_end": 4,
        "relevance": 0.9,
    }
    return RetrievedChunk(**{**values, **overrides})


class FakeRetriever:
    def __init__(self, chunks: list[RetrievedChunk], top_similarity: float = 0.0):
        self.chunks = chunks
        self.top_similarity = top_similarity
        self.calls = 0

    def retrieve(self, question, filters) -> RetrievalResult:
        self.calls += 1
        return RetrievalResult(self.chunks, self.top_similarity, retrieval_ms=5, rerank_ms=7)


class FakeLLM:
    """Returns the prepared outputs one after the other and remembers the messages."""

    def __init__(self, *outputs):
        self.outputs = list(outputs)
        self.messages: list[str] = []

    def complete(self, model, system, user, schema):
        self.messages.append(user)
        output = self.outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return output, TokenUsage(100, 10)
