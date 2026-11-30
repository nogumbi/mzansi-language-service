"""A fast, deterministic engine for tests and for trying the API without Java.

The rules here are deliberately simple. The point is to honour exactly the
same contract as ``CtextcoreEngine`` so the two are interchangeable.
"""

from __future__ import annotations

import re
from typing import Mapping

from ..domain import Capability, Entity, LanguageGuess, Sentence, Token
from ..languages import DEFAULT_SUPPORT, get_language
from .base import LanguageEngine
from .text_utils import entities_from_bio, non_empty_lines

_TOKEN_RE = re.compile(r"\w+(?:[-']\w+)*|[^\w\s]")
_SENTENCE_RE = re.compile(r"[^\s.!?][^.!?\n]*[.!?]*")

# A few very common words per language, enough for a toy identifier.
DEFAULT_LEXICON: Mapping[str, frozenset[str]] = {
    "zu": frozenset({"ngiyabonga", "sawubona", "kakhulu", "ukuthi", "futhi", "ngoba", "yini"}),
    "xh": frozenset({"enkosi", "molo", "ndiyabulela", "kwaye", "ukuba", "nceda"}),
    "tn": frozenset({"dumela", "leboga", "thata", "mme", "gape", "jaanong"}),
    "st": frozenset({"dumela", "leboha", "haholo", "hore", "empa", "kapa"}),
    "nso": frozenset({"thobela", "kudu", "gomme", "ka", "gore", "eupša"}),
    "af": frozenset({"die", "en", "nie", "het", "dankie", "baie", "van"}),
    "en": frozenset({"the", "and", "is", "of", "thank", "you", "very"}),
    "ve": frozenset({"ndaa", "livhuwa", "maanda", "nahone", "uri"}),
    "ts": frozenset({"ndza", "khensa", "swinene", "kambe", "leswaku"}),
    "ss": frozenset({"sawubona", "ngiyabonga", "khulu", "kepha", "kutsi"}),
    "nr": frozenset({"lotjhani", "ngiyathokoza", "khulu", "begodu", "bona"}),
}


class FakeEngine(LanguageEngine):
    name = "fake"

    def __init__(
        self,
        support: Mapping[Capability, frozenset[str]] | None = None,
        lexicon: Mapping[str, frozenset[str]] | None = None,
    ) -> None:
        self._support = dict(DEFAULT_SUPPORT if support is None else support)
        self._lexicon = DEFAULT_LEXICON if lexicon is None else lexicon
        self.calls: list[tuple[str, str | None]] = []

    def supported_languages(self, capability: Capability) -> frozenset[str]:
        return self._support.get(capability, frozenset())

    def tokenise(self, text: str, language: str) -> list[Token]:
        self.calls.append(("tokenise", language))
        return [Token(m.group(), m.start(), m.end()) for m in _TOKEN_RE.finditer(text)]

    def split_sentences(self, text: str, language: str) -> list[Sentence]:
        self.calls.append(("split_sentences", language))
        sentences = []
        for match in _SENTENCE_RE.finditer(text):
            piece = match.group().rstrip()
            if piece:
                sentences.append(Sentence(piece, match.start(), match.start() + len(piece)))
        return sentences

    def tag(self, text: str, language: str) -> list[Token]:
        self.calls.append(("tag", language))
        return [
            Token(t.text, t.start, t.end, pos=self._pos_for(t.text))
            for t in _plain_tokens(text)
        ]

    def recognise_entities(self, text: str, language: str) -> list[Entity]:
        self.calls.append(("recognise_entities", language))
        tagged = []
        previous: Token | None = None
        for token in _plain_tokens(text):
            sentence_start = previous is None or previous.text in ".!?"
            if token.text[:1].isupper() and not sentence_start:
                continuing = previous is not None and previous.text[:1].isupper()
                tagged.append((token, "I-MISC" if continuing else "B-MISC"))
            else:
                tagged.append((token, "OUT"))
            previous = token
        return entities_from_bio(text, tagged)

    def identify(self, text: str) -> list[LanguageGuess]:
        self.calls.append(("identify", None))
        return [self._identify_line(line) for line in non_empty_lines(text)]

    def health(self) -> dict[str, object]:
        return {"engine": self.name, "ready": True}

    # Helpers ---------------------------------------------------------------

    def _identify_line(self, line: str) -> LanguageGuess:
        words = {m.group().lower() for m in _TOKEN_RE.finditer(line)}
        scores = {code: len(words & lexicon) for code, lexicon in self._lexicon.items()}
        best = max(scores, key=lambda code: scores[code], default=None)
        if best is None or scores[best] == 0:
            return LanguageGuess(text=line, code=None, name="Unsure")
        language = get_language(best)
        return LanguageGuess(text=line, code=best, name=language.name if language else best)

    @staticmethod
    def _pos_for(word: str) -> str:
        if not word[0].isalnum():
            return "PUNC"
        if word.isdigit():
            return "NUM"
        if word[0].isupper():
            return "NPP"
        return "X"


def _plain_tokens(text: str) -> list[Token]:
    return [Token(m.group(), m.start(), m.end()) for m in _TOKEN_RE.finditer(text)]
