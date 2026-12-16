from pathlib import PurePath


def searchable_text(document_name: str, section_heading: str, content: str) -> str:
    """The text that is embedded, keyword-indexed and reranked for a chunk.

    A chunk saying "The limit is 20 days" is meaningless without its document and section, so
    both are put in front. All three stages must use this function to stay consistent.
    """
    title = PurePath(document_name).stem.replace("_", " ")
    header = f"{title} > {section_heading}" if section_heading else title
    return f"{header}\n{content}"
