import pytest

from app.ingestion.chunker import chunk_blocks, split_sentences
from app.models import Block

SENTENCES = [f"This is complete sentence number {n} of the policy." for n in range(40)]


def test_long_paragraph_is_split_only_between_sentences():
    chunks = chunk_blocks([Block("paragraph", " ".join(SENTENCES))], 400, 100)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.content) <= 400
        assert chunk.content.startswith("This is") and chunk.content.endswith("policy.")


def test_neighbouring_chunks_overlap_by_whole_sentences():
    first, second, *_ = chunk_blocks([Block("paragraph", " ".join(SENTENCES))], 400, 100)
    shared = split_sentences(second.content)[0]
    assert shared in first.content


def test_no_text_is_lost():
    chunks = chunk_blocks([Block("paragraph", " ".join(SENTENCES))], 400, 100)
    text = " ".join(chunk.content for chunk in chunks)
    assert all(sentence in text for sentence in SENTENCES)


def test_sections_are_never_mixed():
    blocks = [
        Block("heading", "Policy", level=1),
        Block("heading", "Leave", level=2),
        Block("paragraph", "Leave text."),
        Block("heading", "Travel", level=2),
        Block("paragraph", "Travel text."),
    ]
    assert [(c.section_heading, c.content) for c in chunk_blocks(blocks, 400, 50)] == [
        ("Leave", "Leave text."),
        ("Travel", "Travel text."),
    ]


def test_every_part_of_a_long_table_repeats_the_header():
    rows = ["| Code | Meaning |"] + [f"| E-{n} | Explanation of error {n} |" for n in range(30)]
    chunks = chunk_blocks([Block("table", "\n".join(rows))], 300, 50)
    assert len(chunks) > 1
    assert all(chunk.content.startswith("| Code | Meaning |") and len(chunk.content) <= 300 for chunk in chunks)


def test_text_without_spaces_still_respects_the_limit():
    assert all(len(c.content) <= 100 for c in chunk_blocks([Block("paragraph", "x" * 950)], 100, 20))


def test_chunk_over_a_page_break_reports_both_pages():
    blocks = [Block("paragraph", "One.", page=1, page_end=1), Block("paragraph", "Two.", page=2, page_end=2)]
    chunk = chunk_blocks(blocks, 400, 0)[0]
    assert (chunk.page_number, chunk.page_end) == (1, 2)


def test_invalid_overlap_is_rejected():
    with pytest.raises(ValueError):
        chunk_blocks([], 100, 100)


def test_abbreviations_do_not_end_a_sentence():
    assert split_sentences("Use form No. 5 today. Then stop.") == ["Use form No. 5 today.", "Then stop."]
