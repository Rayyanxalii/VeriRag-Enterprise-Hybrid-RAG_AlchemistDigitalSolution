"""Structure-aware recursive chunking.

Rules, in order of importance:
1. A chunk never mixes two sections, so its heading is always correct.
2. Paragraphs stay whole if they fit. Otherwise they split between sentences, and only a single
   sentence longer than the chunk size is split between words.
3. Long tables split between rows, and the header row is repeated in every part.
4. Neighbouring chunks of one section share a few whole sentences (the overlap).
"""

import re
from dataclasses import dataclass

from app.models import Block, Chunk

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[\"'“(\[]?[A-Z0-9])")
# "No. 5" and "1. Open the app" contain a full stop that does not end a sentence.
_ABBREVIATION = re.compile(
    r"(?:\b(?:e\.g|i\.e|etc|vs|Dr|Mr|Mrs|Ms|No|Sec|Art|Inc|Ltd|approx)|(?:^|\n)\W*\d{1,2})\.$", re.IGNORECASE
)


@dataclass
class _Piece:
    """The smallest unit that is never split again."""

    text: str
    page: int | None
    page_end: int | None
    joiner: str  # What separates it from the previous piece.
    can_overlap: bool  # Repeating half a table as overlap would be noise.


def chunk_blocks(blocks: list[Block], chunk_size: int, overlap: int) -> list[Chunk]:
    if not 0 <= overlap < chunk_size:
        raise ValueError("Chunk overlap must be at least 0 and smaller than the chunk size.")
    chunks: list[Chunk] = []
    for heading, section_blocks in _group_by_section(blocks):
        pieces = [piece for block in section_blocks for piece in _split_block(block, chunk_size)]
        chunks.extend(_pack(pieces, heading, chunk_size, overlap))
    return chunks


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for part in _SENTENCE_END.split(text):
        if sentences and _ABBREVIATION.search(sentences[-1]):
            sentences[-1] += f" {part}"
        else:
            sentences.append(part)
    return [sentence for sentence in sentences if sentence.strip()]


def _group_by_section(blocks: list[Block]) -> list[tuple[str, list[Block]]]:
    title_level = _title_level(blocks)
    path: list[tuple[int, str]] = []  # Open headings from outermost to innermost.
    sections: list[tuple[str, list[Block]]] = [("", [])]
    for block in blocks:
        if block.kind == "heading":
            path = [(level, text) for level, text in path if level < block.level]
            if block.level != title_level:
                path.append((block.level, block.text))
            sections.append((" > ".join(text for _, text in path[-2:]), []))
        else:
            sections[-1][1].append(block)
    return [(heading, content) for heading, content in sections if content]


def _title_level(blocks: list[Block]) -> int | None:
    """If the document opens with its only top-level heading, that is the title, not a section."""
    levels = [block.level for block in blocks if block.kind == "heading"]
    if len(levels) > 1 and levels[0] == min(levels) and levels.count(levels[0]) == 1:
        return levels[0]
    return None


def _split_block(block: Block, size: int) -> list[_Piece]:
    if block.kind == "table":
        texts = _split_table(block.text, size)
    elif block.kind == "code":
        texts = _split_lines(block.text, size)
    elif len(block.text) <= size:
        texts = [block.text]
    else:
        texts = [part for sentence in split_sentences(block.text) for part in _split_words(sentence, size)]

    is_prose = block.kind == "paragraph"
    return [
        # Sentences of one paragraph are rejoined with a space, separate blocks with a blank line.
        _Piece(text, block.page, block.page_end, " " if is_prose and index else "\n\n", is_prose)
        for index, text in enumerate(texts)
    ]


def _split_table(text: str, size: int) -> list[str]:
    if len(text) <= size:
        return [text]
    header, *rows = text.split("\n")
    # A header that takes more than half of the chunk is not worth repeating.
    if not rows or len(header) > size // 2:
        return _split_lines(text, size)
    return [f"{header}\n{part}" for part in _split_lines("\n".join(rows), size - len(header) - 1)]


def _split_lines(text: str, size: int) -> list[str]:
    parts: list[str] = []
    current = ""
    for line in (piece for raw in text.split("\n") for piece in _split_words(raw, size)):
        if current and len(current) + len(line) + 1 > size:
            parts.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    return [*parts, current] if current else parts


def _split_words(text: str, size: int) -> list[str]:
    parts: list[str] = []
    while len(text) > size:
        cut = text.rfind(" ", 0, size)
        cut = cut if cut > 0 else size
        parts.append(text[:cut])
        text = text[cut:].lstrip()
    return [*parts, text] if text else parts


def _pack(pieces: list[_Piece], heading: str, size: int, overlap: int) -> list[Chunk]:
    """Fill each chunk with as many pieces as fit."""
    chunks: list[Chunk] = []
    current: list[_Piece] = []
    for piece in pieces:
        if current and len(_join([*current, piece])) > size:
            chunks.append(_to_chunk(current, heading))
            current = _overlap_tail(current, overlap)
            if current and len(_join([*current, piece])) > size:
                current = []  # The next piece needs all the room.
        current.append(piece)
    if current:
        chunks.append(_to_chunk(current, heading))
    return chunks


def _overlap_tail(pieces: list[_Piece], overlap: int) -> list[_Piece]:
    """The last whole sentences of the previous chunk that fit into the overlap budget."""
    tail: list[_Piece] = []
    remaining = overlap
    for piece in reversed(pieces):
        if not piece.can_overlap:
            break
        sentences = split_sentences(piece.text)
        for index in range(len(sentences) - 1, -1, -1):
            if len(sentences[index]) > remaining:
                return tail
            remaining -= len(sentences[index]) + 1
            joiner = piece.joiner if index == 0 else " "
            tail.insert(0, _Piece(sentences[index], piece.page, piece.page_end, joiner, True))
    return tail


def _join(pieces: list[_Piece]) -> str:
    return pieces[0].text + "".join(piece.joiner + piece.text for piece in pieces[1:])


def _to_chunk(pieces: list[_Piece], heading: str) -> Chunk:
    pages = [page for piece in pieces for page in (piece.page, piece.page_end) if page is not None]
    return Chunk(
        content=_join(pieces),
        section_heading=heading,
        page_number=min(pages, default=None),
        page_end=max(pages, default=None),
    )
