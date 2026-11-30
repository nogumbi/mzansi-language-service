"""Engine independent domain types and errors.

Everything in this module is plain Python, so the service layer and the tasks
never depend on FastAPI, Pydantic or ctextcore.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Capability(StrEnum):
    """A single language technology an engine can offer."""

    TOKENISE = "tokenise"
    SENTENCE_SPLIT = "sentence_split"
    POS_TAG = "pos_tag"
    NER = "ner"
    LANGUAGE_ID = "language_id"


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    start: int
    end: int
    pos: str | None = None


@dataclass(frozen=True, slots=True)
class Sentence:
    text: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Entity:
    text: str
    label: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class LanguageGuess:
    """The language detected for one line of text. ``code`` is None when unsure."""

    text: str
    code: str | None
    name: str


# Errors -----------------------------------------------------------------------


class LanguageServiceError(Exception):
    """Base class for errors the API turns into clear HTTP responses."""

    code = "language_service_error"


class ClientError(LanguageServiceError):
    """The request cannot be served as asked (maps to HTTP 400)."""


class UnsupportedLanguageError(ClientError):
    code = "unsupported_language"


class UnknownTaskError(ClientError):
    code = "unknown_task"


class UnsupportedTaskLanguageError(ClientError):
    code = "unsupported_task_language"


class LanguageNotDetectedError(ClientError):
    code = "language_not_detected"


class EngineError(LanguageServiceError):
    """The underlying engine failed or is unavailable (maps to HTTP 503)."""

    code = "engine_unavailable"


class JavaNotAvailableError(EngineError):
    code = "java_not_available"
