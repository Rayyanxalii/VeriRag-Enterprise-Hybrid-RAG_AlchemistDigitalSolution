"""Audit log: one row for every question asked."""

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.models import AnswerResult, SearchFilters


class QueryLogRepository:
    def __init__(self, pool: ConnectionPool):
        self._pool = pool

    def record(self, result: AnswerResult, filters: SearchFilters) -> None:
        labels = {chunk.chunk_id: chunk.citation_label for chunk in result.evidence}
        cited_ids = dict.fromkeys(chunk_id for claim in result.claims for chunk_id in claim.chunk_ids)
        with self._pool.connection() as connection:
            connection.execute(
                """insert into query_logs
                   (question, document_id, department, status, reason, answer, citations, top_relevance,
                    retrieval_ms, rerank_ms, generation_ms, total_ms, prompt_tokens, completion_tokens)
                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    result.question,
                    filters.document_id,
                    filters.department,
                    result.status,
                    result.reason,
                    " ".join(claim.text for claim in result.claims) or result.message,
                    Jsonb(list(dict.fromkeys(labels[chunk_id] for chunk_id in cited_ids))),
                    result.top_relevance,
                    result.retrieval_ms,
                    result.rerank_ms,
                    result.generation_ms,
                    result.total_ms,
                    result.usage.prompt_tokens,
                    result.usage.completion_tokens,
                ),
            )

    def recent(self, limit: int) -> list[dict]:
        with self._pool.connection() as connection:
            return connection.execute(
                "select * from query_logs order by created_at desc limit %s", (limit,)
            ).fetchall()

    def summary(self) -> dict:
        with self._pool.connection() as connection:
            return connection.execute(
                """select count(*)::int as total_queries,
                          (count(*) filter (where status = 'answered'))::int as answered,
                          (count(*) filter (where status = 'abstained'))::int as abstained,
                          (count(*) filter (where status = 'blocked'))::int as blocked,
                          (count(*) filter (where status = 'error'))::int as errors,
                          coalesce(sum(prompt_tokens), 0)::int as prompt_tokens,
                          coalesce(sum(completion_tokens), 0)::int as completion_tokens,
                          coalesce(avg(retrieval_ms + rerank_ms) filter (where status <> 'blocked'), 0)::int
                              as avg_retrieval_ms,
                          coalesce(avg(total_ms) filter (where status = 'answered'), 0)::int as avg_answer_ms
                   from query_logs"""
            ).fetchone()
