import pytest

from app.config import SAMPLE_DOCS_DIR
from app.ingestion.chunker import chunk_blocks
from app.ingestion.parsers import PARSERS
from app.ingestion.parsers.markdown import markdown_to_blocks
from app.ingestion.parsers.text import text_to_blocks


def sample_chunks(filename: str):
    path = SAMPLE_DOCS_DIR / filename
    parsed = PARSERS[path.suffix[1:]](path)
    return parsed, chunk_blocks(parsed.blocks, 1200, 200)


def test_pdf_keeps_page_numbers_sections_and_tables():
    parsed, chunks = sample_chunks("IT_Security_Policy.pdf")
    severity = next(c for c in chunks if "SEV-1" in c.content and "|" in c.content)
    assert parsed.page_count == 4
    assert severity.page_number == 3
    assert severity.section_heading == "6. Security incidents > 6.2 Severity levels"


def test_pdf_drops_running_headers_and_footers():
    _, chunks = sample_chunks("IT_Security_Policy.pdf")
    assert not any("Internal use only" in chunk.content for chunk in chunks)


def test_docx_reads_tables_in_document_order():
    _, chunks = sample_chunks("HR_Leave_and_Remote_Work_SOP.docx")
    table = next(c for c in chunks if "Paternity leave" in c.content)
    assert table.section_heading == "3. Other types of leave"
    assert table.page_number is None


@pytest.mark.parametrize("filename", ["API_Integration_Handbook.md", "Travel_and_Expense_Policy.txt"])
def test_text_formats_produce_sections(filename):
    _, chunks = sample_chunks(filename)
    assert sum(bool(chunk.section_heading) for chunk in chunks) >= 8


def test_markdown_hash_inside_code_is_not_a_heading():
    blocks = markdown_to_blocks("# Title\n\n```\n# a comment\nrun()\n```\n")
    assert [block.kind for block in blocks] == ["heading", "code"]


def test_numbered_list_in_text_is_not_a_heading():
    blocks = text_to_blocks("1. Open the portal\n2. Choose a date\n3. Send the request")
    assert [block.kind for block in blocks] == ["paragraph"]
