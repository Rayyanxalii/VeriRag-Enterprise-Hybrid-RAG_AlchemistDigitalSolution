"""Helpers shared by several parsers."""

from pathlib import Path


def read_text_file(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Older Windows editors save in cp1252. "replace" keeps odd bytes from failing the upload.
        return data.decode("cp1252", errors="replace")


def rows_to_table_text(rows: list[list[str | None]]) -> str:
    """Render a table as pipe-separated rows. The first row is treated as the header."""
    lines = []
    for row in rows:
        cells = [" ".join((cell or "").split()) for cell in row]
        if any(cells):
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)
