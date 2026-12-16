"""Creates all objects and connects them. Used by the web app and by the command line scripts."""

from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from app.answering.llm import LLMClient
from app.answering.service import AnswerService
from app.config import Settings
from app.guardrails.verification import ClaimVerifier
from app.ingestion.pipeline import IngestionPipeline
from app.retrieval.embedder import Embedder
from app.retrieval.keyword_index import KeywordIndex
from app.retrieval.reranker import Reranker
from app.retrieval.retriever import HybridRetriever
from app.storage.database import open_pool
from app.storage.documents import DocumentRepository
from app.storage.query_logs import QueryLogRepository


@dataclass
class Container:
    settings: Settings
    pool: ConnectionPool
    documents: DocumentRepository
    query_logs: QueryLogRepository
    ingestion: IngestionPipeline
    retriever: HybridRetriever
    llm: LLMClient
    answers: AnswerService


def build_container(settings: Settings, *, llm_max_wait_seconds: float = 8, record_queries: bool = True) -> Container:
    pool = open_pool(settings.database_url)
    documents = DocumentRepository(pool)
    query_logs = QueryLogRepository(pool)
    embedder = Embedder(settings.model_cache_dir)
    retriever = HybridRetriever(
        settings, documents, KeywordIndex(documents), embedder, Reranker(settings.model_cache_dir)
    )
    llm = LLMClient(settings.groq_api_key, max_wait_seconds=llm_max_wait_seconds)
    verifier = ClaimVerifier(llm, settings.verifier_model)
    return Container(
        settings=settings,
        pool=pool,
        documents=documents,
        query_logs=query_logs,
        ingestion=IngestionPipeline(settings, documents, embedder),
        retriever=retriever,
        llm=llm,
        answers=AnswerService(settings, retriever, llm, verifier, query_logs if record_queries else None),
    )
