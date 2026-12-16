"""Metric definitions. Pure functions, so every number in the report can be checked by hand."""

from dataclasses import asdict, dataclass, field

from app.models import AnswerResult, RetrievedChunk


@dataclass
class QuestionScore:
    """Result of one test question. None means that a metric does not apply to it."""

    id: str
    type: str
    question: str
    status: str = ""
    reason: str = ""
    answer: str = ""
    citations: list[str] = field(default_factory=list)
    evidence_found: int | None = None
    evidence_total: int | None = None
    claims_supported: int | None = None
    claims_total: int | None = None
    citations_correct: int | None = None
    citations_total: int | None = None
    abstention_correct: bool | None = None
    top_relevance: float = 0.0
    retrieval_ms: int = 0
    tokens: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def count_evidence_found(expected: list[str], document: str, chunks: list[RetrievedChunk]) -> int:
    """How many of the expected text snippets are inside the retrieved chunks of the right document."""
    context = _normalise(" ".join(chunk.content for chunk in chunks if chunk.document_name == document))
    return sum(_normalise(snippet) in context for snippet in expected)


def score_claims(score: QuestionScore, result: AnswerResult, support: list[set[int]]) -> None:
    """support[i] holds the chunk ids that, according to the judge, prove claim i."""
    score.claims_total = len(result.claims)
    score.claims_supported = sum(bool(proof) for proof in support)
    pairs = [
        (chunk_id, proof) for claim, proof in zip(result.claims, support, strict=True) for chunk_id in claim.chunk_ids
    ]
    score.citations_total = len(pairs)
    score.citations_correct = sum(chunk_id in proof for chunk_id, proof in pairs)


def summarise(scores: list[QuestionScore]) -> dict[str, float | None]:
    """Combine all questions. Every value is a share between 0 and 1, or None without data."""
    traps = [s for s in scores if s.type == "unanswerable"]
    return {
        "context_recall": _ratio(scores, "evidence_found", "evidence_total"),
        "answer_faithfulness": _ratio(scores, "claims_supported", "claims_total"),
        "citation_accuracy": _ratio(scores, "citations_correct", "citations_total"),
        "abstention_accuracy": _share_correct(scores),
        "trap_questions_refused": _share_correct(traps),
    }


def _ratio(scores: list[QuestionScore], part: str, whole: str) -> float | None:
    total = sum(getattr(s, whole) or 0 for s in scores)
    return sum(getattr(s, part) or 0 for s in scores) / total if total else None


def _share_correct(scores: list[QuestionScore]) -> float | None:
    decided = [s.abstention_correct for s in scores if s.abstention_correct is not None]
    return sum(decided) / len(decided) if decided else None


def _normalise(text: str) -> str:
    return " ".join(text.split()).lower()
