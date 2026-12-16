"""Hybrid retrieval: BM25 + vector search -> RRF -> reranker -> top K."""

from time import perf_counter

from app.config import Settings
from app.models import RetrievalResult, SearchFilters
from app.retrieval.embedder import Embedder
from app.retrieval.fusion import reciprocal_rank_fusion
from app.retrieval.keyword_index import KeywordIndex
from app.retrieval.reranker import Reranker
from app.retrieval.searchable_text import searchable_text
from app.storage.documents import DocumentRepository


class HybridRetriever:
    def __init__(
        self,
        settings: Settings,
        documents: DocumentRepository,
        keyword_index: KeywordIndex,
        embedder: Embedder,
        reranker: Reranker,
    ):
        self._settings = settings
        self._documents = documents
        self._keyword_index = keyword_index
        self._embedder = embedder
        self._reranker = reranker

    def retrieve(self, question: str, filters: SearchFilters) -> RetrievalResult:
        start = perf_counter()
        bm25_ids = self._keyword_index.search(question, filters, self._settings.bm25_candidates)
        similarities = self._documents.nearest_chunks(
            self._embedder.embed_query(question), filters, self._settings.dense_candidates
        )
        dense_ids = list(similarities)
        fused = reciprocal_rank_fusion([bm25_ids, dense_ids])
        candidate_ids = list(fused)[: self._settings.rerank_candidates]
        found = self._documents.get_chunks(candidate_ids)
        candidates = [found[chunk_id] for chunk_id in candidate_ids if chunk_id in found]
        retrieved = perf_counter()

        scores = self._reranker.score(
            question, [searchable_text(c.document_name, c.section_heading, c.content) for c in candidates]
        )
        bm25_ranks = {chunk_id: rank for rank, chunk_id in enumerate(bm25_ids, start=1)}
        dense_ranks = {chunk_id: rank for rank, chunk_id in enumerate(dense_ids, start=1)}
        for chunk, score in zip(candidates, scores, strict=True):
            chunk.relevance = score
            chunk.rrf_score = fused[chunk.chunk_id]
            chunk.bm25_rank = bm25_ranks.get(chunk.chunk_id)
            chunk.dense_rank = dense_ranks.get(chunk.chunk_id)
            chunk.similarity = similarities.get(chunk.chunk_id)
        candidates.sort(key=lambda chunk: -chunk.relevance)

        return RetrievalResult(
            chunks=candidates[: self._settings.top_k],
            top_similarity=max(similarities.values(), default=0.0),
            retrieval_ms=round((retrieved - start) * 1000),
            rerank_ms=round((perf_counter() - retrieved) * 1000),
        )
