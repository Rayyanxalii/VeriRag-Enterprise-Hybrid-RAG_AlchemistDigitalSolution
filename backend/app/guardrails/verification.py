"""Faithfulness guardrail: only claims that survive every check reach the user."""

import logging

from app.answering.llm import LLMClient
from app.answering.prompts import VERIFIER_SYSTEM_PROMPT, DraftClaim, Verification, verifier_message
from app.guardrails.numbers import unsupported_numbers
from app.models import RetrievedChunk, TokenUsage

logger = logging.getLogger(__name__)


class ClaimVerifier:
    def __init__(self, llm: LLMClient, model: str):
        self._llm = llm
        self._model = model

    def verify(
        self, question: str, claims: list[DraftClaim], sources: dict[str, RetrievedChunk]
    ) -> tuple[list[DraftClaim], TokenUsage]:
        """Return the claims that are proven by their own cited sources."""
        # Free checks run first, so the model is only asked about claims that can still pass.
        candidates = [
            claim
            for claim in _with_valid_sources(claims, sources)
            if _numbers_are_in_sources(question, claim, sources)
        ]
        if not candidates:
            return [], TokenUsage()

        cited = {source_id for claim in candidates for source_id in claim.sources}
        verification, usage = self._llm.complete(
            self._model,
            VERIFIER_SYSTEM_PROMPT,
            verifier_message(question, {k: v for k, v in sources.items() if k in cited}, candidates),
            Verification,
        )
        # A claim the verifier forgot counts as unsupported, and one "no" outweighs any "yes".
        approved = {v.claim for v in verification.verdicts if v.supported}
        approved -= {v.claim for v in verification.verdicts if not v.supported}
        return [claim for number, claim in enumerate(candidates, start=1) if number in approved], usage


def _with_valid_sources(claims: list[DraftClaim], sources: dict[str, RetrievedChunk]) -> list[DraftClaim]:
    """Remove invented source ids. A claim without any real source is dropped."""
    result = []
    for claim in claims:
        valid = [source_id for source_id in dict.fromkeys(claim.sources) if source_id in sources]
        if valid and claim.text.strip():
            result.append(DraftClaim(text=claim.text.strip(), sources=valid))
    return result


def _numbers_are_in_sources(question: str, claim: DraftClaim, sources: dict[str, RetrievedChunk]) -> bool:
    texts = [question]  # Repeating a number from the question is not an invention.
    for source_id in claim.sources:
        chunk = sources[source_id]
        texts += [chunk.content, chunk.section_heading, chunk.document_label]
    missing = unsupported_numbers(claim.text, texts)
    if missing:
        logger.info("Dropped a claim with numbers missing from its sources: %s", sorted(missing))
    return not missing
