"""Split page texts into overlapping chunks that never cross page boundaries."""

import re
from dataclasses import dataclass

_PARAGRAPHS = re.compile(r"\n\s*\n")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


@dataclass(frozen=True)
class Chunk:
    page_number: int
    index: int
    text: str


def _hard_split(sentence, size):
    """Split a sentence longer than `size` by words (and very long words by characters)."""
    if len(sentence) <= size:
        return [sentence]
    pieces, current = [], ""
    for word in sentence.split():
        while len(word) > size:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:size])
            word = word[size:]
        candidate = f"{current} {word}" if current else word
        if len(candidate) > size:
            pieces.append(current)
            current = word
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def _units(text, size):
    """Yield (separator, sentence) pairs; the separator keeps paragraph breaks."""
    for paragraph in _PARAGRAPHS.split(text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        separator = "\n\n"
        for sentence in _SENTENCE_END.split(paragraph):
            sentence = sentence.strip()
            if not sentence:
                continue
            for piece in _hard_split(sentence, size):
                yield separator, piece
                separator = " "


def _render(units):
    return "".join(sep + text if i else text for i, (sep, text) in enumerate(units))


def split_text(text, size, overlap):
    """Greedy-pack sentences into chunks of at most `size` chars, repeating ~`overlap` chars."""
    chunks, current = [], []
    for unit in _units(text, size):
        if current and len(_render([*current, unit])) > size:
            chunks.append(_render(current))
            # Carry the last sentences of the previous chunk over, as long as they fit in `overlap`.
            tail = []
            for previous in reversed(current):
                if len(_render([previous, *tail])) > overlap:
                    break
                tail.insert(0, previous)
            current = tail if len(_render([*tail, unit])) <= size else []
        current.append(unit)
    if current:
        chunks.append(_render(current))
    return chunks


def chunk_pages(pages, size, overlap):
    """`pages[i]` is the text of page i+1. Returns chunks numbered across the whole document."""
    if overlap >= size:
        raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
    chunks = []
    for page_number, text in enumerate(pages, start=1):
        for piece in split_text(text, size, overlap):
            chunks.append(Chunk(page_number=page_number, index=len(chunks), text=piece))
    return chunks
