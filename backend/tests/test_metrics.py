from app.models import AnswerResult, Claim
from evaluation.metrics import QuestionScore, count_evidence_found, score_claims, summarise
from tests.fakes import make_chunk


def test_evidence_only_counts_in_the_right_document():
    chunks = [make_chunk(content="At least  14\ncharacters")]
    assert count_evidence_found(["at least 14 characters"], "IT_Security_Policy.pdf", chunks) == 1
    assert count_evidence_found(["at least 14 characters"], "Other.pdf", chunks) == 0


def test_faithfulness_and_citation_accuracy_are_separate():
    score = QuestionScore("Q1", "answerable", "?", abstention_correct=True)
    result = AnswerResult("?", "answered", claims=[Claim("a", [1]), Claim("b", [1]), Claim("c", [2])])
    # Claim b is true but cites the wrong passage. Claim c is not proven at all.
    score_claims(score, result, [{1}, {2}, set()])
    summary = summarise([score])
    assert summary["answer_faithfulness"] == 2 / 3
    assert summary["citation_accuracy"] == 1 / 3


def test_abstention_accuracy_counts_both_kinds_of_mistake():
    scores = [
        QuestionScore("Q1", "answerable", "?", abstention_correct=False),
        QuestionScore("T1", "unanswerable", "?", abstention_correct=True),
    ]
    summary = summarise(scores)
    assert summary["abstention_accuracy"] == 0.5
    assert summary["trap_questions_refused"] == 1.0
    assert summary["answer_faithfulness"] is None
