"""Word parser. DOCX files do not store page numbers; Word calculates them when it draws the page."""

import zipfile
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.errors import DocumentParseError
from app.ingestion.parsers.common import rows_to_table_text
from app.models import Block, ParsedDocument

# A DOCX is a zip file. A tiny malicious one can expand to gigabytes ("zip bomb").
_MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024


def parse_docx(path: Path) -> ParsedDocument:
    with zipfile.ZipFile(path) as archive:
        if sum(item.file_size for item in archive.infolist()) > _MAX_UNCOMPRESSED_BYTES:
            raise DocumentParseError("This Word file expands to an unsafe size.")

    blocks: list[Block] = []
    for item in Document(str(path)).iter_inner_content():
        if isinstance(item, Table):
            text = rows_to_table_text([[cell.text for cell in row.cells] for row in item.rows])
            if text:
                blocks.append(Block("table", text))
        elif item.text.strip():
            blocks.append(_paragraph_to_block(item))
    return ParsedDocument(blocks=blocks)


def _paragraph_to_block(paragraph: Paragraph) -> Block:
    text = paragraph.text.strip()
    style = (paragraph.style.name if paragraph.style else "") or ""
    if style == "Title":
        return Block("heading", text, level=1)
    if style.startswith("Heading"):
        digits = "".join(character for character in style if character.isdigit())
        return Block("heading", text, level=int(digits or 1) + 1)
    if _is_bold_line(paragraph, text):
        return Block("heading", text, level=4)
    if style.startswith("List"):
        return Block("paragraph", f"- {text}")
    return Block("paragraph", text)


def _is_bold_line(paragraph: Paragraph, text: str) -> bool:
    """Many real documents use bold text as a heading instead of a heading style."""
    runs = [run for run in paragraph.runs if run.text.strip()]
    return bool(runs) and all(run.bold for run in runs) and len(text) <= 80 and not text.endswith((".", ":", ","))
