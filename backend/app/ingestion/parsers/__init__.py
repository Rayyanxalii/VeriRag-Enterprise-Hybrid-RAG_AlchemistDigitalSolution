"""Turns an uploaded file into structured blocks. One module per file format."""

from collections.abc import Callable
from pathlib import Path

from app.ingestion.parsers.docx import parse_docx
from app.ingestion.parsers.markdown import parse_markdown
from app.ingestion.parsers.pdf import parse_pdf
from app.ingestion.parsers.text import parse_text
from app.models import ParsedDocument

# To support a new format, write a parser and add it here.
PARSERS: dict[str, Callable[[Path], ParsedDocument]] = {
    "pdf": parse_pdf,
    "docx": parse_docx,
    "md": parse_markdown,
    "txt": parse_text,
}
