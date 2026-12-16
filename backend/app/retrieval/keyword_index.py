"""BM25 keyword search, held in memory and rebuilt when the library changes."""

import re
import threading
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from app.models import SearchFilters
from app.retrieval.searchable_text import searchable_text
from app.storage.documents import DocumentRepository

_TOKEN = re.compile(r"[a-z0-9]+(?:[-_./][a-z0-9]+)*")
_SEPARATOR = re.compile(r"[-_./]")
_STOP_WORDS = frozenset(
    "a an and are as at be been by can could did do does for from had has have how i if in into is it its may me my "
    "of on or our shall should so that the their them there these they this to was we were what when where which who "
    "why will with would you your".split()
)


def tokenize(text: str) -> list[str]:
    """Keep codes such as 'err-429' whole, and also index their parts."""
    tokens: list[str] = []
    for token in _TOKEN.findall(text.lower()):
        parts = _SEPARATOR.split(token)
        tokens.extend(word for word in ([token, *parts] if len(parts) > 1 else parts) if word not in _STOP_WORDS)
    return tokens


@dataclass
class _Snapshot:
    version: tuple
    rows: list[tuple[int, str, str]]  # chunk id, document id, department
    bm25: BM25Okapi | None


class KeywordIndex:
    def __init__(self, documents: DocumentRepository):
        self._documents = documents
        self._lock = threading.Lock()
        self._snapshot: _Snapshot | None = None

    def search(self, question: str, filters: SearchFilters, limit: int) -> list[int]:
        """Return chunk ids, best match first. Chunks without any matching word are left out."""
        snapshot = self._current_snapshot()
        tokens = tokenize(question)
        if snapshot.bm25 is None or not tokens:
            return []
        scored = [
            (score, chunk_id)
            for score, (chunk_id, document_id, department) in zip(
                snapshot.bm25.get_scores(tokens), snapshot.rows, strict=True
            )
            if score > 0
            and filters.document_id in (None, document_id)
            and filters.department in (None, department)
        ]
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [chunk_id for _, chunk_id in scored[:limit]]

    def _current_snapshot(self) -> _Snapshot:
        version = self._documents.library_version()
        with self._lock:
            if self._snapshot is None or self._snapshot.version != version:
                self._snapshot = self._build(version)
            return self._snapshot

    def _build(self, version: tuple) -> _Snapshot:
        chunks = self._documents.all_chunks_for_keyword_index()
        corpus = [tokenize(searchable_text(c["name"], c["section_heading"], c["content"])) for c in chunks]
        return _Snapshot(
            version=version,
            rows=[(c["id"], c["document_id"], c["department"]) for c in chunks],
            bm25=BM25Okapi(corpus) if any(corpus) else None,
        )
