"""Writes the benchmark as JSON (for machines) and Markdown (for people)."""

import json
from pathlib import Path

from evaluation.metrics import QuestionScore

REPORTS_DIR = Path(__file__).with_name("reports")

_METRICS = [
    ("context_recall", "Context Recall", "Expected text snippets that were found by retrieval"),
    ("answer_faithfulness", "Answer Faithfulness", "Claims that the retrieved passages prove, according to the judge"),
    ("citation_accuracy", "Citation Accuracy", "Citations that point to a passage which proves the claim"),
    ("abstention_accuracy", "Abstention Accuracy", "Questions correctly answered or correctly refused"),
    ("trap_questions_refused", "Trap questions refused", "Unanswerable questions that were refused"),
]


def write_report(scores: list[QuestionScore], summary: dict, run_info: dict) -> tuple[Path, Path]:
    REPORTS_DIR.mkdir(exist_ok=True)
    # Retrieval-only runs get their own files, so they never overwrite a full benchmark.
    name = "retrieval_only" if run_info["retrieval_only"] else "benchmark"
    json_path, markdown_path = REPORTS_DIR / f"{name}.json", REPORTS_DIR / f"{name}.md"
    data = {"run": run_info, "summary": summary, "questions": [score.to_dict() for score in scores]}
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    markdown_path.write_text(_to_markdown(scores, summary, run_info), encoding="utf-8")
    return json_path, markdown_path


def format_percent(value: float | None) -> str:
    return "not measured" if value is None else f"{value:.1%}"


def _to_markdown(scores: list[QuestionScore], summary: dict, run_info: dict) -> str:
    lines = [
        "# VeriRag benchmark",
        "",
        f"Run on {run_info['date']} with {len(scores)} questions "
        f"({sum(s.type == 'unanswerable' for s in scores)} of them unanswerable).",
        "",
    ]
    if run_info["retrieval_only"]:
        lines += ["Retrieval only. No language model was used, so answers were not evaluated.", ""]
    else:
        lines += [
            f"Answers: `{run_info['answer_model']}`. Verification: `{run_info['verifier_model']}`. "
            f"Judge: `{run_info['judge_model']}`.",
            "",
        ]
    lines += ["| Metric | Result | Meaning |", "|---|---|---|"]
    lines += [f"| {title} | {format_percent(summary[key])} | {meaning} |" for key, title, meaning in _METRICS]
    lines += ["", "## Questions", "", "| Id | Question | Outcome | Evidence | Claims | Citations | Decision |"]
    lines += ["|---|---|---|---|---|---|---|"]
    for s in scores:
        outcome = f"{s.status} ({s.reason})" if s.reason else s.status or "-"
        decision = {True: "correct", False: "WRONG", None: "-"}[s.abstention_correct]
        lines.append(
            f"| {s.id} | {s.question} | {outcome} | {_fraction(s.evidence_found, s.evidence_total)} "
            f"| {_fraction(s.claims_supported, s.claims_total)} "
            f"| {_fraction(s.citations_correct, s.citations_total)} | {decision} |"
        )
    return "\n".join(lines) + "\n"


def _fraction(part: int | None, whole: int | None) -> str:
    return "-" if whole is None else f"{part}/{whole}"
