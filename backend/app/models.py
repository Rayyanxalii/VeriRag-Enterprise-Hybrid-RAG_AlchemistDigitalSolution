"""Plain data objects passed between modules. No logic and no external dependencies."""

from dataclasses import dataclass, field
from pathlib import PurePath
from typing import Literal

BlockKind = Literal["heading", "paragraph", "table", "code"]


@dataclass
class Block:
    """One structural piece of a document, in reading order."""

    kind: BlockKind
    text: str
    page: int | None = None  # Only PDFs have real page numbers.
    page_end: int | None = None
    level: int = 0  # Heading depth: 1 is the biggest heading.


@dataclass
class ParsedDocument:
    blocks: list[Block]
    page_count: int | None = None


@dataclass
class Chunk:
    content: str
    section_heading: str = ""
    page_number: int | None = None
    page_end: int | None = None


@dataclass
class SearchFilters:
    document_id: str | None = None
    department: str | None = None


@dataclass
class RetrievedChunk:
    chunk_id: int
    document_id: str
    document_name: str
    department: str
    chunk_index: int  # Position inside the document, starting at 0.
    content: str
    section_heading: str
    page_number: int | None
    page_end: int | None
    bm25_rank: int | None = None
    dense_rank: int | None = None
    similarity: float | None = None  # Cosine similarity, if vector search found this chunk.
    rrf_score: float = 0.0
    relevance: float = 0.0  # Reranker score, 0 to 1.

    @property
    def document_label(self) -> str:
        return PurePath(self.document_name).stem.replace("_", " ")

    @property
    def location_label(self) -> str:
        """Where the passage is. Formats without pages fall back to the section."""
        if self.page_number is not None:
            if self.page_end and self.page_end != self.page_number:
                return f"Pages {self.page_number}-{self.page_end}"
            return f"Page {self.page_number}"
        if self.section_heading:
            return f"Section: {self.section_heading.split(' > ')[-1]}"
        return f"Passage {self.chunk_index + 1}"

    @property
    def citation_label(self) -> str:
        return f"{self.document_label}, {self.location_label}"


@dataclass
class RetrievalResult:
    chunks: list[RetrievedChunk]
    top_similarity: float = 0.0  # Best vector match, even if the reranker did not keep it.
    retrieval_ms: int = 0  # BM25 + embedding + vector search + fusion
    rerank_ms: int = 0


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def add(self, other: "TokenUsage") -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens


AnswerStatus = Literal["answered", "abstained", "blocked", "error"]


@dataclass
class Claim:
    """One statement of the answer plus the chunks that prove it."""

    text: str
    chunk_ids: list[int]


@dataclass
class AnswerResult:
    question: str
    status: AnswerStatus
    message: str = ""  # Shown instead of claims when there is no answer.
    reason: str = ""  # Why the system abstained or blocked, for the audit log.
    claims: list[Claim] = field(default_factory=list)
    not_covered: str = ""  # The part of the question the documents do not answer.
    removed_claims: int = 0  # Claims dropped because they failed verification.
    evidence: list[RetrievedChunk] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)
    retrieval_ms: int = 0
    rerank_ms: int = 0
    generation_ms: int = 0
    total_ms: int = 0

    @property
    def top_relevance(self) -> float:
        return max((chunk.relevance for chunk in self.evidence), default=0.0)
