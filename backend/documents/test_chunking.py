import pytest

from documents.chunking import chunk_pages, split_text


def sentences(count, words=8):
    return [f"Sentence {i} " + " ".join(["word"] * words) + "." for i in range(count)]


def test_short_page_is_one_chunk():
    chunks = chunk_pages(["Returns are accepted within 30 days."], size=200, overlap=50)

    assert [(c.page_number, c.index, c.text) for c in chunks] == [(1, 0, "Returns are accepted within 30 days.")]


def test_long_text_is_split_within_size_with_overlap():
    text = " ".join(sentences(30))

    chunks = split_text(text, size=200, overlap=60)

    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)
    for previous, current in zip(chunks, chunks[1:], strict=False):
        last_sentence = previous.rsplit(". ", 1)[-1]
        assert current.startswith(last_sentence)  # the tail is repeated for context


def test_every_sentence_is_kept():
    parts = sentences(25)

    chunks = split_text(" ".join(parts), size=180, overlap=0)

    assert " ".join(chunks) == " ".join(parts)


def test_chunks_never_cross_pages_and_are_numbered_across_document():
    pages = [" ".join(sentences(6)), "", "Short last page."]

    chunks = chunk_pages(pages, size=150, overlap=30)

    assert {c.page_number for c in chunks} == {1, 3}
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert chunks[-1].text == "Short last page."
    assert all("Short last page" not in c.text for c in chunks if c.page_number == 1)


def test_paragraph_breaks_are_preserved():
    chunks = split_text("Title line\n\nFirst paragraph. Second sentence.", size=500, overlap=50)

    assert chunks == ["Title line\n\nFirst paragraph. Second sentence."]


def test_very_long_sentence_and_word_are_hard_split():
    text = "start " + "x" * 250 + " " + " ".join(["word"] * 60)

    chunks = split_text(text, size=100, overlap=0)

    assert all(0 < len(chunk) <= 100 for chunk in chunks)
    assert "".join(chunks).count("x") == 250


def test_overlap_must_be_smaller_than_size():
    with pytest.raises(ValueError):
        chunk_pages(["text"], size=100, overlap=100)
