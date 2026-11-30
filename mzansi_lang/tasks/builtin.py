"""The built in tasks. Each one depends only on the protocol it uses."""

from __future__ import annotations

from ..domain import Capability, Entity, LanguageGuess, Sentence, Token
from ..engines.base import (
    EntityRecogniser,
    LanguageIdentifier,
    PosTagger,
    SentenceSplitter,
    Tokeniser,
)
from .base import Task
from .registry import default_registry


@default_registry.register
class TokeniseTask(Task):
    name = "tokenise"
    label = "Tokenisation"
    capability = Capability.TOKENISE

    def __init__(self, tokeniser: Tokeniser) -> None:
        self._tokeniser = tokeniser

    def run(self, text: str, language: str) -> list[Token]:
        return self._tokeniser.tokenise(text, language)


@default_registry.register
class SentenceSplitTask(Task):
    name = "sentences"
    label = "Sentence splitting"
    capability = Capability.SENTENCE_SPLIT

    def __init__(self, splitter: SentenceSplitter) -> None:
        self._splitter = splitter

    def run(self, text: str, language: str) -> list[Sentence]:
        return self._splitter.split_sentences(text, language)


@default_registry.register
class PosTagTask(Task):
    name = "pos"
    label = "Part of speech tagging"
    capability = Capability.POS_TAG

    def __init__(self, tagger: PosTagger) -> None:
        self._tagger = tagger

    def run(self, text: str, language: str) -> list[Token]:
        return self._tagger.tag(text, language)


@default_registry.register
class EntityRecognitionTask(Task):
    name = "entities"
    label = "Named entity recognition"
    capability = Capability.NER

    def __init__(self, recogniser: EntityRecogniser) -> None:
        self._recogniser = recogniser

    def run(self, text: str, language: str) -> list[Entity]:
        return self._recogniser.recognise_entities(text, language)


@default_registry.register
class LanguageIdentificationTask(Task):
    name = "language_id"
    label = "Language identification (per line)"
    capability = Capability.LANGUAGE_ID

    def __init__(self, identifier: LanguageIdentifier) -> None:
        self._identifier = identifier

    def run(self, text: str, language: str) -> list[LanguageGuess]:
        return self._identifier.identify(text)
