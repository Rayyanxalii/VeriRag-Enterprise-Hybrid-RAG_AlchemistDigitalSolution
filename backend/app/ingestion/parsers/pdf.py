"""PDF parser.

A PDF only stores characters and their positions, so structure is rebuilt from layout:
bigger or bold short lines are headings, vertical gaps separate paragraphs, ruled grids are tables.
Scanned PDFs contain only images and are rejected, because there is no OCR step.
"""

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
from pdfplumber.page import Page

from app.errors import DocumentParseError
from app.ingestion.parsers.common import rows_to_table_text
from app.models import Block, ParsedDocument

_LIST_ITEM = re.compile(r"^(?:[•●▪◦‣*-]|\(?[a-z0-9]{1,2}[.)])\s+", re.IGNORECASE)
_MARGIN = 0.08  # Top and bottom share of the page where running headers and footers live.


@dataclass
class _Line:
    text: str
    page: int
    top: float
    bottom: float
    size: float
    bold: bool
    in_margin: bool


@dataclass
class _TableItem:
    text: str
    page: int
    top: float


def parse_pdf(path: Path) -> ParsedDocument:
    items: list[_Line | _TableItem] = []
    with pdfplumber.open(path) as pdf:
        page_count = len(pdf.pages)
        for number, page in enumerate(pdf.pages, start=1):
            items.extend(_read_page(page, number))
            page.close()  # Frees the page's layout cache. Important on a 512 MB server.

    if not items:
        raise DocumentParseError("No text found. The PDF looks scanned, and scanned images are not supported.")

    running = _running_header_texts([item for item in items if isinstance(item, _Line)], page_count)
    kept = [i for i in items if not (isinstance(i, _Line) and i.in_margin and _template(i.text) in running)]
    return ParsedDocument(blocks=_build_blocks(kept), page_count=page_count)


def _read_page(page: Page, number: int) -> list[_Line | _TableItem]:
    items: list[_Line | _TableItem] = []
    table_areas = []
    for table in page.find_tables():
        rows = table.extract()
        # Boxes around a single paragraph are also detected as "tables". Leave those as text.
        if len(rows) < 2 or len(rows[0]) < 2:
            continue
        table_areas.append(table.bbox)
        items.append(_TableItem(rows_to_table_text(rows), number, table.bbox[1]))

    def outside_tables(obj: dict) -> bool:
        middle_x, middle_y = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
        return not any(x0 <= middle_x <= x1 and y0 <= middle_y <= y1 for x0, y0, x1, y1 in table_areas)

    for line in page.filter(outside_tables).extract_text_lines(strip=True):
        characters = [c for c in line["chars"] if c["text"].strip()]
        if not characters:
            continue
        items.append(
            _Line(
                text=line["text"],
                page=number,
                top=line["top"],
                bottom=line["bottom"],
                size=round(Counter(c["size"] for c in characters).most_common(1)[0][0], 1),
                bold=sum("bold" in c["fontname"].lower() for c in characters) > len(characters) * 0.8,
                in_margin=line["bottom"] < page.height * _MARGIN or line["top"] > page.height * (1 - _MARGIN),
            )
        )
    return sorted(items, key=lambda item: item.top)


def _template(text: str) -> str:
    """'Page 3 of 9' and 'Page 4 of 9' must count as the same repeated footer."""
    return re.sub(r"\d+", "#", text)


def _running_header_texts(lines: list[_Line], page_count: int) -> set[str]:
    if page_count < 2:
        return set()
    counts = Counter(text for text, _ in {(_template(line.text), line.page) for line in lines if line.in_margin})
    return {text for text, pages in counts.items() if pages >= 2 and pages > page_count / 2}


def _build_blocks(items: list[_Line | _TableItem]) -> list[Block]:
    lines = [item for item in items if isinstance(item, _Line)]
    size_weights: Counter[float] = Counter()
    for line in lines:
        size_weights[line.size] += len(line.text)
    body_size = size_weights.most_common(1)[0][0] if size_weights else 0
    heading_sizes = sorted({line.size for line in lines if line.size > body_size * 1.08}, reverse=True)

    blocks: list[Block] = []
    previous: _Line | None = None  # The line directly above, unless a table sits in between.
    for item in items:
        if isinstance(item, _TableItem):
            blocks.append(Block("table", item.text, page=item.page, page_end=item.page))
            previous = None
            continue

        level = _heading_level(item, body_size, heading_sizes)
        if level:
            same_heading = previous and blocks[-1].kind == "heading" and blocks[-1].level == level
            if same_heading and _is_close(previous, item):  # A long heading wrapped onto a second line.
                blocks[-1].text += f" {item.text}"
            else:
                blocks.append(Block("heading", item.text, page=item.page, page_end=item.page, level=level))
        elif previous and blocks[-1].kind == "paragraph" and _continues(previous, item):
            separator = "\n" if _LIST_ITEM.match(item.text) else " "
            blocks[-1].text += separator + item.text
            blocks[-1].page_end = item.page
        else:
            blocks.append(Block("paragraph", item.text, page=item.page, page_end=item.page))
        previous = item
    return blocks


def _heading_level(line: _Line, body_size: float, heading_sizes: list[float]) -> int:
    """Return 1 or more for a heading (1 = biggest font), 0 for normal text."""
    if len(line.text) > 120:
        return 0
    if line.size in heading_sizes:
        return heading_sizes.index(line.size) + 1
    is_bold_label = line.bold and len(line.text) <= 80 and not line.text.endswith((".", ":", ","))
    if line.size >= body_size and is_bold_label and not _LIST_ITEM.match(line.text):
        return len(heading_sizes) + 1
    return 0


def _is_close(previous: _Line, current: _Line) -> bool:
    gap = current.top - previous.bottom
    return current.page == previous.page and gap < (previous.bottom - previous.top) * 0.8


def _continues(previous: _Line, current: _Line) -> bool:
    if current.page == previous.page:
        return _is_close(previous, current)
    # A sentence that runs over a page break: no full stop before it, lower case after it.
    return not previous.text.endswith((".", "!", "?", ":")) and current.text[:1].islower()
