"""Markdown parser: headings, paragraphs, pipe tables and fenced code blocks."""

import re
from pathlib import Path

from app.ingestion.parsers.common import read_text_file
from app.models import Block, ParsedDocument

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_TABLE_RULE = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$")
_BOLD = re.compile(r"(\*\*|__)(.+?)\1")


def parse_markdown(path: Path) -> ParsedDocument:
    return ParsedDocument(blocks=markdown_to_blocks(read_text_file(path)))


def markdown_to_blocks(text: str) -> list[Block]:
    blocks: list[Block] = []
    paragraph: list[str] = []
    table: list[str] = []
    code: list[str] | None = None  # None means "not inside a code fence".

    def flush() -> None:
        if paragraph:
            blocks.append(Block("paragraph", _BOLD.sub(r"\2", "\n".join(paragraph))))
            paragraph.clear()
        if table:
            blocks.append(Block("table", "\n".join(table)))
            table.clear()

    for line in text.splitlines():
        if _FENCE.match(line):
            if code is None:
                flush()
                code = []
            else:
                if code:
                    blocks.append(Block("code", "\n".join(code)))
                code = None
        elif code is not None:
            code.append(line)
        elif heading := _HEADING.match(line):
            flush()
            blocks.append(Block("heading", heading.group(2).strip(), level=len(heading.group(1))))
        elif line.lstrip().startswith("|"):
            if paragraph:
                flush()
            if not _TABLE_RULE.match(line):  # The |---|---| line carries no information.
                table.append(_BOLD.sub(r"\2", line.strip()))
        elif not line.strip():
            flush()
        else:
            if table:
                flush()
            paragraph.append(line.rstrip())

    if code:  # The closing fence is missing. Keep the text anyway.
        blocks.append(Block("code", "\n".join(code)))
    flush()
    return blocks
