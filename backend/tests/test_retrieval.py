from app.models import SearchFilters
from app.retrieval.fusion import reciprocal_rank_fusion
from app.retrieval.keyword_index import KeywordIndex, tokenize


class FakeDocuments:
    def __init__(self):
        self.version = (1,)
        texts = ["Error MW-4090 idempotency key", "Annual leave days", "Hotel rates", "Password length", "Backups"]
        self.rows = [
            {"id": i, "content": text, "section_heading": "", "document_id": f"d{i % 2}", "name": "x.txt",
             "department": "HR" if i == 1 else "IT"}
            for i, text in enumerate(texts)
        ]

    def library_version(self):
        return self.version

    def all_chunks_for_keyword_index(self):
        return self.rows


def test_rrf_prefers_items_found_by_both_searches():
    scores = reciprocal_rank_fusion([[1, 2, 3], [4, 3, 5]])
    assert next(iter(scores)) == 3
    assert scores[1] == 1 / 61


def test_codes_are_indexed_whole_and_in_parts():
    assert tokenize("What is MW-4090?") == ["mw-4090", "mw", "4090"]


def test_bm25_finds_an_exact_code():
    assert KeywordIndex(FakeDocuments()).search("MW-4090", SearchFilters(), 5) == [0]


def test_bm25_respects_filters():
    index = KeywordIndex(FakeDocuments())
    assert index.search("leave", SearchFilters(department="HR"), 5) == [1]
    assert index.search("leave", SearchFilters(department="IT"), 5) == []
    assert index.search("leave", SearchFilters(document_id="d0"), 5) == []


def test_bm25_rebuilds_when_the_library_changes():
    documents = FakeDocuments()
    index = KeywordIndex(documents)
    assert index.search("parking", SearchFilters(), 5) == []
    documents.rows[4]["content"], documents.version = "Parking fees", (2,)
    assert index.search("parking", SearchFilters(), 5) == [4]
