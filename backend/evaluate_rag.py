"""Automated RAG benchmark.

    python evaluate_rag.py                    full run, needs GROQ_API_KEY
    python evaluate_rag.py --retrieval-only   only Context Recall, free and without any LLM

The sample documents are indexed first if needed. Results are written to evaluation/reports.
An interrupted run continues where it stopped. After changing prompts, code or test questions, delete
evaluation/reports/.progress.json first.
On Groq's free plan a full run takes several minutes, because the script waits for rate limits.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.container import Container, build_container
from app.errors import UserFacingError
from app.models import SearchFilters
from evaluation.judge import judge_claims
from evaluation.metrics import QuestionScore, count_evidence_found, score_claims, summarise
from evaluation.report import format_percent, write_report
from scripts.seed_samples import SAMPLE_DEPARTMENTS, seed_samples

# Finished questions of an interrupted run. Repeating them would waste the small daily Groq quota.
PROGRESS_FILE = Path(__file__).parent / "evaluation" / "reports" / ".progress.json"
TEST_SET = Path(__file__).parent / "evaluation" / "test_set.json"
RATE_LIMIT_WAIT_SECONDS = 240


def evaluate_question(container: Container, case: dict, retrieval_only: bool) -> QuestionScore:
    score = QuestionScore(id=case["id"], type=case["type"], question=case["question"])
    answerable = case["type"] == "answerable"

    if retrieval_only:
        retrieval = container.retriever.retrieve(case["question"], SearchFilters())
        evidence, score.retrieval_ms = retrieval.chunks, retrieval.retrieval_ms + retrieval.rerank_ms
        score.top_relevance = max((chunk.relevance for chunk in evidence), default=0.0)
    else:
        result = container.answers.answer(case["question"], SearchFilters())
        evidence, score.retrieval_ms = result.evidence, result.retrieval_ms + result.rerank_ms
        score.status, score.reason, score.top_relevance = result.status, result.reason, result.top_relevance
        score.answer = " ".join(claim.text for claim in result.claims) or result.message
        labels = {chunk.chunk_id: chunk.citation_label for chunk in evidence}
        score.citations = [labels[chunk_id] for claim in result.claims for chunk_id in claim.chunk_ids]
        score.tokens = result.usage.prompt_tokens + result.usage.completion_tokens
        # Blocking an attack and abstaining are both correct ways to refuse a trap question.
        score.abstention_correct = (result.status == "answered") == answerable
        if result.claims:
            support = judge_claims(container.llm, container.settings.judge_model, result)
            score_claims(score, result, support)

    if answerable:
        score.evidence_total = len(case["evidence"])
        score.evidence_found = count_evidence_found(case["evidence"], case["document"], evidence)
    return score


def load_progress(run_info: dict) -> dict[str, QuestionScore]:
    """Reuse earlier results only if they were made with exactly the same settings."""
    if not PROGRESS_FILE.exists():
        return {}
    progress = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
    if progress["run"] != run_info:
        return {}
    return {score["id"]: QuestionScore(**score) for score in progress["questions"]}


def save_progress(run_info: dict, scores: list[QuestionScore]) -> None:
    data = {"run": run_info, "questions": [score.to_dict() for score in scores]}
    PROGRESS_FILE.write_text(json.dumps(data), encoding="utf-8")


def run(container: Container, retrieval_only: bool) -> None:
    print("Preparing sample documents:")
    seed_samples(container)
    extra = {d["name"] for d in container.documents.list_all() if d["status"] == "ready"} - SAMPLE_DEPARTMENTS.keys()
    if extra:
        print(f"Warning: {len(extra)} other document(s) in the library may influence the results.")

    cases = json.loads(TEST_SET.read_text(encoding="utf-8"))
    settings = container.settings
    run_info = {
        "retrieval_only": retrieval_only,
        "answer_model": settings.answer_model,
        "verifier_model": settings.verifier_model,
        "judge_model": settings.judge_model,
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "top_k": settings.top_k,
        "min_relevance": settings.min_relevance,
        "min_similarity": settings.min_similarity,
    }
    finished = {} if retrieval_only else load_progress(run_info)
    scores = []
    for number, case in enumerate(cases, start=1):
        print(f"[{number}/{len(cases)}] {case['id']} {case['question']}", flush=True)
        score = finished.get(case["id"]) or evaluate_question(container, case, retrieval_only)
        scores.append(score)
        if not retrieval_only:
            save_progress(run_info, scores)
    PROGRESS_FILE.unlink(missing_ok=True)

    run_info["date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    summary = summarise(scores)
    json_path, markdown_path = write_report(scores, summary, run_info)
    print("\nResults:")
    for name, value in summary.items():
        print(f"  {name:24} {format_percent(value)}")
    print(f"\nReports: {markdown_path}\n         {json_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the quality of VeriRag.")
    parser.add_argument("--retrieval-only", action="store_true", help="skip all language model calls")
    arguments = parser.parse_args()

    container = build_container(
        get_settings(), llm_max_wait_seconds=RATE_LIMIT_WAIT_SECONDS, record_queries=False
    )
    try:
        run(container, arguments.retrieval_only)
    except UserFacingError as error:
        # No report is written: a benchmark over half of the questions would be misleading.
        sys.exit(f"\nStopped without a report. {error}")
    finally:
        container.pool.close()


if __name__ == "__main__":
    main()
