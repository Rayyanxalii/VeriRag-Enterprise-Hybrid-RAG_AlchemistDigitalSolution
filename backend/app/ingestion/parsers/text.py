"""Plain text parser. TXT has no formatting, so headings are recognised by common conventions."""

import re
from pathlib import Path

from app.ingestion.parsers.common import read_text_file
from app.models import Block, ParsedDocument

_NUMBERED_LINE = re.compile(r"^(\d+(?:\.\d+)*)[.)]?\s+[A-Z].{0,80}$")
_UNDERLINE = re.compile(r"^(=|-){3,}$")


def parse_text(path: Path) -> ParsedDocument:
    return ParsedDocument(blocks=text_to_blocks(read_text_file(path)))


def text_to_blocks(text: str) -> list[Block]:
    blocks: list[Block] = []
    for group in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = [line.strip() for line in group.splitlines() if line.strip()]
        if not lines:
            continue
        level = _heading_level(lines)
        if level:
            blocks.append(Block("heading", lines[0], level=level))
            lines = [line for line in lines[1:] if not _UNDERLINE.match(line)]
        if lines:
            blocks.append(Block("paragraph", "\n".join(lines)))
    return blocks


def _heading_level(lines: list[str]) -> int:
    """Return 1 or more if the first line is a heading, 0 for normal text."""
    first = lines[0]
    if len(lines) > 1 and _UNDERLINE.match(lines[1]):
        return 1 if lines[1].startswith("=") else 2
    if len(first) > 90 or first.endswith((".", ",", ";", ":")):
        return 0
    numbered = _NUMBERED_LINE.match(first)
    # "1. First step / 2. Second step" is a list, not a heading followed by text.
    is_list = len(lines) > 1 and bool(_NUMBERED_LINE.match(lines[1]))
    if numbered and not is_list:
        return 2 + numbered.group(1).count(".")
    return 2 if first.isupper() and len(first) > 3 else 0
