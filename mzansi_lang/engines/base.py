"""Engine abstractions.

Interface segregation: each capability has its own small protocol, so a
consumer (for example a task) asks only for what it uses.

Liskov substitution: ``LanguageEngine`` combines the protocols into one
abstract base class. Every concrete engine (``CtextcoreEngine``, ``FakeEngine``)
honours the same contract, which ``tests/engine_contract.py`` checks.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable

from ..domain import Capability, Entity, LanguageGuess, Sentence, Token


@runtime_checkable
class Tokeniser(Protocol):
    def tokenise(self, text: str, language: str) -> list[Token]: ...


@runtime_checkable
class SentenceSplitter(Protocol):
    def split_sentences(self, text: str, language: str) -> list[Sentence]: ...


@runtime_checkable
class PosTagger(Protocol):
    def tag(self, text: str, language: str) -> list[Token]: ...


@runtime_checkable
class EntityRecogniser(Protocol):
    def recognise_entities(self, text: str, language: str) -> list[Entity]: ...


@runtime_checkable
class LanguageIdentifier(Protocol):
    def identify(self, text: str) -> list[LanguageGuess]: ...


@runtime_checkable
class CapabilityProvider(Protocol):
    def supported_languages(self, capability: Capability) -> frozenset[str]: ...


class LanguageEngine(ABC):
    """A complete language technology backend.

    Contract shared by all implementations:

    * Offsets (``start``/``end``) are character positions in the original text,
      so ``text[start:end]`` gives back the token, sentence or entity.
    * ``identify`` returns one guess per non-empty line, in order.
    * Callers only pass languages listed by ``supported_languages`` for the
      capability; the service layer enforces this before calling the engine.
    * Failures of the backend are raised as ``EngineError``.
    """

    name: str = "abstract"

    @abstractmethod
    def supported_languages(self, capability: Capability) -> frozenset[str]: ...

    @abstractmethod
    def tokenise(self, text: str, language: str) -> list[Token]: ...

    @abstractmethod
    def split_sentences(self, text: str, language: str) -> list[Sentence]: ...

    @abstractmethod
    def tag(self, text: str, language: str) -> list[Token]: ...

    @abstractmethod
    def recognise_entities(self, text: str, language: str) -> list[Entity]: ...

    @abstractmethod
    def identify(self, text: str) -> list[LanguageGuess]: ...

    def health(self) -> dict[str, object]:
        """Cheap status information. Must not start heavy resources."""
        return {"engine": self.name}
