"""Translates ctextcore JSON output into domain objects.

ctextcore's JSON shape varies with the input: ``p``, ``sent`` and ``tokens``
are each a dict when there is one item, a list when there are several, and may
be missing for blank lines. Offsets are relative to each line. This module
hides all of that and returns tokens with absolute offsets.
"""

from __future__ import annotations

from typing import Any, Iterator

from ..domain import EngineError, Entity, LanguageGuess, Sentence, Token
from ..languages import language_from_label
from .text_utils import OffsetAligner, entities_from_bio


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _sentences(payload: Any) -> Iterator[list[dict[str, Any]]]:
    for document in _as_list(payload):
        doc = document.get("doc", {}) if isinstance(document, dict) else {}
        for paragraph in _as_list(doc.get("p")):
            for sentence in _as_list(paragraph.get("sent")):
                tokens = _as_list(sentence.get("tokens"))
                if tokens:
                    yield tokens


def parse_tokens(text: str, payload: Any, tag_key: str | None = None) -> list[Token]:
    aligner = OffsetAligner(text)
    tokens = []
    for sentence in _sentences(payload):
        for raw in sentence:
            piece = str(raw["text"])
            start, end = aligner.align(piece)
            tokens.append(Token(piece, start, end, pos=raw.get(tag_key) if tag_key else None))
    return tokens


def parse_sentences(text: str, payload: Any) -> list[Sentence]:
    aligner = OffsetAligner(text)
    sentences = []
    for sentence in _sentences(payload):
        spans = [aligner.align(str(raw["text"])) for raw in sentence]
        start, end = spans[0][0], spans[-1][1]
        sentences.append(Sentence(text[start:end], start, end))
    return sentences


def parse_entities(text: str, payload: Any) -> list[Entity]:
    aligner = OffsetAligner(text)
    tagged = []
    for sentence in _sentences(payload):
        for raw in sentence:
            piece = str(raw["text"])
            start, end = aligner.align(piece)
            tagged.append((Token(piece, start, end), str(raw.get("ner", "OUT"))))
    return entities_from_bio(text, tagged)


def parse_language_guesses(lines: list[str], payload: Any) -> list[LanguageGuess]:
    """ctextcore returns one label per line, for example [["isiZulu"], ["Unsure"]]."""
    labels = []
    for item in _as_list(payload):
        while isinstance(item, list):
            item = item[0] if item else "Unsure"
        labels.append(str(item))
    if len(labels) != len(lines):
        raise EngineError(
            f"ctextcore returned {len(labels)} language labels for {len(lines)} lines."
        )
    guesses = []
    for line, label in zip(lines, labels):
        language = language_from_label(label)
        guesses.append(
            LanguageGuess(
                text=line,
                code=language.code if language else None,
                name=language.name if language else label,
            )
        )
    return guesses
