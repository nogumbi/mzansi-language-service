"""Small text helpers shared by engines."""

from __future__ import annotations

from typing import Iterable

from ..domain import Entity, Token


def non_empty_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


class OffsetAligner:
    """Finds each piece of text in the original string, left to right.

    Engines may report offsets relative to a line or paragraph. Aligning on the
    original text gives absolute offsets that always satisfy
    ``text[start:end] == piece`` when the piece occurs unchanged.
    """

    def __init__(self, text: str) -> None:
        self._text = text
        self._cursor = 0

    def align(self, piece: str) -> tuple[int, int]:
        start = self._text.find(piece, self._cursor)
        if start == -1:
            # The engine normalised the text; keep a best effort position.
            start = min(self._cursor, len(self._text))
        end = start + len(piece)
        self._cursor = end
        return start, end


def entities_from_bio(text: str, tagged: Iterable[tuple[Token, str]]) -> list[Entity]:
    """Group BIO labelled tokens (B-PERS, I-PERS, OUT/O) into entity spans."""
    entities: list[Entity] = []
    label: str | None = None
    start = end = 0

    def flush() -> None:
        if label is not None:
            entities.append(Entity(text=text[start:end], label=label, start=start, end=end))

    for token, tag in tagged:
        prefix, _, kind = tag.partition("-")
        prefix = prefix.upper()
        if prefix == "B" or (prefix == "I" and kind != label):
            flush()
            label, start, end = kind, token.start, token.end
        elif prefix == "I":
            end = token.end
        else:
            flush()
            label = None
    flush()
    return entities
