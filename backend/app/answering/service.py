"""The complete path from question to verified answer.

    question -> injection check -> hybrid retrieval -> relevance gate -> LLM draft -> verification -> answer

Every arrow can stop the process. When in doubt, the system abstains instead of guessing.
"""

import logging
from time import perf_counter

from app.answering.llm import LLMClient
from app.answering.prompts import ANSWER_SYSTEM_PROMPT, DraftAnswer, answer_message
from app.config import Settings
from app.errors import UserFacingError
from app.guardrails.sanitizer import clean_text, looks_like_injection
from app.guardrails.verification import ClaimVerifier
from app.models import AnswerResult, Claim, RetrievedChunk, SearchFilters
from app.retrieval.retriever import HybridRetriever
from app.storage.query_logs import QueryLogRepository

logger = logging.getLogger(__name__)

ABSTENTION_MESSAGE = "Insufficient information in the provided documents."
BLOCKED_MESSAGE = (
    "This question contains text that tries to change how the assistant works, so it was not processed. "
    "Please ask about the content of the documents."
)


class AnswerService:
    def __init__(
        self,
        settings: Settings,
        retriever: HybridRetriever,
        llm: LLMClient,
        verifier: ClaimVerifier,
        query_logs: QueryLogRepository | None = None,
    ):
        self._settings = settings
        self._retriever = retriever
        self._llm = llm
        self._verifier = verifier
        self._query_logs = query_logs  # None during evaluation, so test questions stay out of the audit log.

    def answer(self, question: str, filters: SearchFilters) -> AnswerResult:
        start = perf_counter()
        # Abstaining is the starting point. Only a verified answer changes it.
        result = AnswerResult(question=clean_text(question).strip(), status="abstained", message=ABSTENTION_MESSAGE)
        try:
            self._run(result, filters)
        except Exception as error:
            result.status, result.reason = "error", type(error).__name__
            result.message = str(error) if isinstance(error, UserFacingError) else "Internal error"
            raise
        finally:
            result.total_ms = round((perf_counter() - start) * 1000)
            self._record(result, filters)
        return result

    def _run(self, result: AnswerResult, filters: SearchFilters) -> None:
        if looks_like_injection(result.question):
            result.status, result.message, result.reason = "blocked", BLOCKED_MESSAGE, "prompt_injection"
            return

        retrieval = self._retriever.retrieve(result.question, filters)
        result.evidence = retrieval.chunks
        result.retrieval_ms, result.rerank_ms = retrieval.retrieval_ms, retrieval.rerank_ms

        if not result.evidence:
            result.reason = "no_documents"
            return
        is_relevant = result.top_relevance >= self._settings.min_relevance
        is_similar = retrieval.top_similarity >= self._settings.min_similarity
        if not is_relevant and not is_similar:
            result.reason = "low_relevance"
            return

        generation_start = perf_counter()
        try:
            self._generate(result)
        finally:
            result.generation_ms = round((perf_counter() - generation_start) * 1000)

    def _generate(self, result: AnswerResult) -> None:
        sources: dict[str, RetrievedChunk] = {f"S{i}": chunk for i, chunk in enumerate(result.evidence, start=1)}
        draft, usage = self._llm.complete(
            self._settings.answer_model, ANSWER_SYSTEM_PROMPT, answer_message(result.question, sources), DraftAnswer
        )
        result.usage.add(usage)
        if not draft.answerable or not draft.claims:
            result.reason = "not_in_sources"
            return

        verified, usage = self._verifier.verify(result.question, draft.claims, sources)
        result.usage.add(usage)
        result.removed_claims = len(draft.claims) - len(verified)
        if not verified:
            result.reason = "failed_verification"
            return

        result.status, result.message = "answered", ""
        result.claims = [Claim(c.text, [sources[source_id].chunk_id for source_id in c.sources]) for c in verified]
        result.not_covered = draft.not_covered.strip()

    def _record(self, result: AnswerResult, filters: SearchFilters) -> None:
        if self._query_logs is None:
            return
        try:
            self._query_logs.record(result, filters)
        except Exception:
            # A logging problem must not take a finished answer away from the user.
            logger.exception("Could not write the audit log")
