"""Upload to searchable: validate -> parse -> sanitise -> chunk -> embed -> store."""

import hashlib
import logging
import threading
import zipfile
from pathlib import Path, PurePath

from app.config import DEPARTMENTS, Settings
from app.errors import DocumentParseError, FileTooLargeError, UnsupportedFileError, UserFacingError
from app.guardrails.sanitizer import clean_text, neutralise_document_text
from app.ingestion.chunker import chunk_blocks
from app.ingestion.parsers import PARSERS
from app.models import Chunk, ParsedDocument
from app.retrieval.embedder import Embedder
from app.retrieval.searchable_text import searchable_text
from app.storage.documents import DocumentRepository

logger = logging.getLogger(__name__)


class IngestionPipeline:
    def __init__(self, settings: Settings, documents: DocumentRepository, embedder: Embedder):
        self._settings = settings
        self._documents = documents
        self._embedder = embedder
        # One document at a time keeps memory use predictable on a small server.
        self._lock = threading.Lock()

    def register(self, path: Path, filename: str, department: str) -> dict:
        """Fast checks that can reject the upload immediately. Creates the 'processing' record."""
        name = clean_text(PurePath(filename.replace("\\", "/")).name).strip()
        file_type = PurePath(name).suffix.lower().lstrip(".")
        size = path.stat().st_size

        if file_type not in PARSERS:
            raise UnsupportedFileError("Only PDF, DOCX, MD and TXT files are supported.")
        if len(name) > 200:
            raise UserFacingError("The file name is too long. Please shorten it to 200 characters.")
        if department not in DEPARTMENTS:
            raise UserFacingError("Unknown department.")
        if size == 0:
            raise DocumentParseError("The file is empty.")
        if size > self._settings.max_upload_bytes:
            raise FileTooLargeError(f"The file is larger than {self._settings.max_upload_mb} MB.")
        _check_content_matches_type(path, file_type)

        return self._documents.create(
            name=name,
            file_type=file_type,
            department=department,
            size_bytes=size,
            content_hash=hashlib.sha256(path.read_bytes()).hexdigest(),
        )

    def process(self, path: Path, document: dict) -> None:
        """Slow part. Runs in the background, so failures are stored on the document, not raised."""
        document_id = str(document["id"])
        try:
            with self._lock:
                parsed = PARSERS[document["file_type"]](path)
                chunks, flagged = self._to_safe_chunks(parsed)
                if not chunks:
                    raise DocumentParseError("No readable text was found in this file.")
                embeddings = self._embedder.embed_passages(
                    [searchable_text(document["name"], c.section_heading, c.content) for c in chunks]
                )
                self._documents.save_index(document_id, chunks, embeddings, parsed.page_count, flagged)
            logger.info("Indexed document %s: %d chunks, %d flagged", document_id, len(chunks), flagged)
        except UserFacingError as error:
            self._documents.mark_failed(document_id, str(error))
        except Exception:
            logger.exception("Could not index document %s", document_id)
            self._documents.mark_failed(document_id, "This file could not be indexed. It may be damaged or encrypted.")

    def _to_safe_chunks(self, parsed: ParsedDocument) -> tuple[list[Chunk], int]:
        flagged_total = 0
        for block in parsed.blocks:
            block.text, flagged = neutralise_document_text(block.text)
            flagged_total += flagged
        blocks = [block for block in parsed.blocks if block.text.strip()]
        return chunk_blocks(blocks, self._settings.chunk_size, self._settings.chunk_overlap), flagged_total


def _check_content_matches_type(path: Path, file_type: str) -> None:
    """A file extension is only a claim, so look at the content."""
    with path.open("rb") as file:
        start = file.read(1024)
    if file_type == "pdf" and b"%PDF-" not in start:
        raise UnsupportedFileError("This file is not a valid PDF.")
    if file_type == "docx":
        if not zipfile.is_zipfile(path):
            raise UnsupportedFileError("This file is not a valid DOCX.")
        with zipfile.ZipFile(path) as archive:
            if "word/document.xml" not in archive.namelist():
                raise UnsupportedFileError("This file is not a valid DOCX.")
    if file_type in ("md", "txt") and b"\x00" in start:
        raise UnsupportedFileError("This file is not plain text. Please save it as UTF-8.")
