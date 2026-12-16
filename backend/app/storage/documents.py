"""Database queries for documents and their chunks."""

from typing import Any

import numpy as np
from psycopg.errors import UniqueViolation
from psycopg_pool import ConnectionPool

from app.errors import DuplicateDocumentError
from app.models import Chunk, RetrievedChunk, SearchFilters

# Reused by every search. A null filter value means "do not filter".
_FILTER_SQL = """
    d.status = 'ready'
    and (%(document_id)s::uuid is null or d.id = %(document_id)s::uuid)
    and (%(department)s::text is null or d.department = %(department)s::text)
"""


class DocumentRepository:
    def __init__(self, pool: ConnectionPool):
        self._pool = pool

    def create(self, *, name: str, file_type: str, department: str, size_bytes: int, content_hash: str) -> dict:
        try:
            with self._pool.connection() as connection:
                # A failed upload should not block the user from trying the same file again.
                connection.execute(
                    "delete from documents where content_hash = %s and status = 'failed'", (content_hash,)
                )
                return connection.execute(
                    """insert into documents (name, file_type, department, size_bytes, content_hash)
                       values (%s, %s, %s, %s, %s) returning *""",
                    (name, file_type, department, size_bytes, content_hash),
                ).fetchone()
        except UniqueViolation as error:
            raise DuplicateDocumentError("This exact file is already in the library.") from error

    def list_all(self) -> list[dict]:
        with self._pool.connection() as connection:
            return connection.execute("select * from documents order by uploaded_at desc").fetchall()

    def get(self, document_id: str) -> dict | None:
        with self._pool.connection() as connection:
            return connection.execute("select * from documents where id = %s", (document_id,)).fetchone()

    def find_by_hash(self, content_hash: str) -> dict | None:
        with self._pool.connection() as connection:
            return connection.execute("select * from documents where content_hash = %s", (content_hash,)).fetchone()

    def delete(self, document_id: str) -> bool:
        with self._pool.connection() as connection:
            return connection.execute("delete from documents where id = %s", (document_id,)).rowcount > 0

    def save_index(
        self,
        document_id: str,
        chunks: list[Chunk],
        embeddings: np.ndarray,
        page_count: int | None,
        flagged_passages: int,
    ) -> None:
        """Store all chunks and mark the document ready in one transaction: all or nothing."""
        rows = [
            (document_id, index, c.content, c.section_heading, c.page_number, c.page_end, embedding)
            for index, (c, embedding) in enumerate(zip(chunks, embeddings, strict=True))
        ]
        with self._pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.executemany(
                    """insert into chunks
                       (document_id, chunk_index, content, section_heading, page_number, page_end, embedding)
                       values (%s, %s, %s, %s, %s, %s, %s)""",
                    rows,
                )
            connection.execute(
                """update documents set status = 'ready', chunk_count = %s, page_count = %s, flagged_passages = %s
                   where id = %s""",
                (len(chunks), page_count, flagged_passages, document_id),
            )

    def mark_failed(self, document_id: str, message: str) -> None:
        with self._pool.connection() as connection:
            connection.execute(
                "update documents set status = 'failed', error_message = %s where id = %s", (message, document_id)
            )

    def fail_interrupted(self) -> None:
        """Documents still 'processing' at startup were cut off by a restart and will never finish."""
        with self._pool.connection() as connection:
            connection.execute(
                """update documents set status = 'failed',
                   error_message = 'The server restarted during indexing. Please upload the file again.'
                   where status = 'processing'"""
            )

    # --- Search support ---

    def library_version(self) -> tuple[Any, ...]:
        """Changes whenever a ready document is added or removed. Tells BM25 when to rebuild."""
        with self._pool.connection() as connection:
            row = connection.execute(
                """select count(*) as documents, max(uploaded_at) as newest, coalesce(sum(chunk_count), 0) as chunks
                   from documents where status = 'ready'"""
            ).fetchone()
        return tuple(row.values())

    def all_chunks_for_keyword_index(self) -> list[dict]:
        with self._pool.connection() as connection:
            return connection.execute(
                """select c.id, c.content, c.section_heading, d.id::text as document_id, d.name, d.department
                   from chunks c join documents d on d.id = c.document_id
                   where d.status = 'ready' order by c.id"""
            ).fetchall()

    def nearest_chunks(self, embedding: np.ndarray, filters: SearchFilters, limit: int) -> dict[int, float]:
        """Chunk ids with their cosine similarity, most similar first."""
        with self._pool.connection() as connection:
            rows = connection.execute(
                f"""select c.id, 1 - (c.embedding <=> %(embedding)s) as similarity
                    from chunks c join documents d on d.id = c.document_id
                    where {_FILTER_SQL}
                    order by c.embedding <=> %(embedding)s limit %(limit)s""",
                {
                    "document_id": filters.document_id,
                    "department": filters.department,
                    "embedding": embedding,
                    "limit": limit,
                },
            ).fetchall()
        return {row["id"]: row["similarity"] for row in rows}

    def get_chunks(self, chunk_ids: list[int]) -> dict[int, RetrievedChunk]:
        with self._pool.connection() as connection:
            rows = connection.execute(
                """select c.id as chunk_id, d.id::text as document_id, d.name as document_name, d.department,
                          c.chunk_index, c.content, c.section_heading, c.page_number, c.page_end
                   from chunks c join documents d on d.id = c.document_id
                   where c.id = any(%s)""",
                (chunk_ids,),
            ).fetchall()
        return {row["chunk_id"]: RetrievedChunk(**row) for row in rows}
