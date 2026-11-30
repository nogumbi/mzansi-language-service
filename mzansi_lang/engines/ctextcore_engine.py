"""Adapter from the ctextcore package to the LanguageEngine interface.

This is the only module that imports ctextcore. It
* checks for Java up front so a missing runtime fails clearly at start up,
* starts the ctextcore Java server lazily, on the first real request,
* makes sure each model is present before use (see ``ModelCache``),
* turns ctextcore's JSON into domain objects (see ``ctextcore_parser``),
* turns any ctextcore failure into an ``EngineError``.
"""

from __future__ import annotations

import logging
import platform
import threading
from collections.abc import Callable, Collection, Mapping
from typing import Any

from ..domain import Capability, EngineError, Entity, LanguageGuess, Sentence, Token
from ..languages import DEFAULT_SUPPORT
from . import ctextcore_parser as parser
from .base import LanguageEngine
from .java import JavaInfo, check_java
from .model_cache import ModelCache
from .text_utils import non_empty_lines

logger = logging.getLogger(__name__)

# ctextcore's names for each capability.
TECH: Mapping[Capability, str] = {
    Capability.TOKENISE: "tok",
    Capability.SENTENCE_SPLIT: "sent",
    Capability.POS_TAG: "pos",
    Capability.NER: "ner",
    Capability.LANGUAGE_ID: "lid",
}

# CCore.process_text insists on a language even for language identification,
# and that language must have LID models installed. Any code works; the result
# does not depend on it.
LID_LANGUAGE = "zu"


class _CCoreModelStore:
    """ModelStore over a CCore instance."""

    def __init__(self, core: Callable[[], Any]) -> None:
        self._core = core

    def installed_languages(self, tech: str) -> Collection[str]:
        # CCore.get_available_languages(tech) is broken in ctextcore 1.0.1 (it
        # calls a client method that does not exist), so read the full map.
        return self._core().list_available_techs().get(tech) or []

    def download(self, tech: str, language: str) -> None:
        self._core().download_model(tech=tech, language=language)


def _default_core_factory(memory: str, port: int) -> Callable[[], Any]:
    def build() -> Any:
        from ctextcore.core import CCore  # imported lazily: optional at test time

        return CCore(be_quiet=True, memory=memory, port=port)

    return build


class CtextcoreEngine(LanguageEngine):
    name = "ctextcore"

    def __init__(
        self,
        *,
        memory: str = "4G",
        port: int = 8079,
        core_factory: Callable[[], Any] | None = None,
        java_check: Callable[[], JavaInfo] = check_java,
        support: Mapping[Capability, frozenset[str]] = DEFAULT_SUPPORT,
    ) -> None:
        self._java = java_check()  # fail fast with a clear message
        self._core_factory = core_factory or _default_core_factory(memory, port)
        self._core: Any = None
        self._support = dict(support)
        self._lock = threading.RLock()
        self._models = ModelCache(_CCoreModelStore(self._get_core))

    # LanguageEngine --------------------------------------------------------

    def supported_languages(self, capability: Capability) -> frozenset[str]:
        return self._support.get(capability, frozenset())

    def tokenise(self, text: str, language: str) -> list[Token]:
        return parser.parse_tokens(text, self._process(Capability.TOKENISE, text, language))

    def split_sentences(self, text: str, language: str) -> list[Sentence]:
        return parser.parse_sentences(text, self._process(Capability.SENTENCE_SPLIT, text, language))

    def tag(self, text: str, language: str) -> list[Token]:
        payload = self._process(Capability.POS_TAG, text, language)
        return parser.parse_tokens(text, payload, tag_key="pos")

    def recognise_entities(self, text: str, language: str) -> list[Entity]:
        return parser.parse_entities(text, self._process(Capability.NER, text, language))

    def identify(self, text: str) -> list[LanguageGuess]:
        lines = non_empty_lines(text)
        if not lines:
            return []
        # Send only non-empty lines so ctextcore returns exactly one label per line.
        payload = self._process(Capability.LANGUAGE_ID, "\n".join(lines), LID_LANGUAGE)
        return parser.parse_language_guesses(lines, payload)

    def health(self) -> dict[str, object]:
        return {
            "engine": self.name,
            "java_version": self._java.major_version,
            "server_started": self._core is not None,
            "models_ready": self._models.ready(),
        }

    # Internals -------------------------------------------------------------

    def _get_core(self) -> Any:
        with self._lock:
            if self._core is None:
                logger.info("Starting the ctextcore engine")
                self._core = self._core_factory()
            return self._core

    def _process(self, capability: Capability, text: str, language: str) -> Any:
        tech = TECH[capability]
        # The ctextcore client is not designed for concurrent use (it starts a
        # shared Java server on demand), so calls are serialised.
        with self._lock:
            try:
                self._models.ensure(tech, language)
                result = self._get_core().process_text(
                    text, language=language, tech=tech, output_format="json"
                )
            except EngineError:
                raise
            except Exception as exc:
                raise EngineError(self._failure_message(tech, language, exc)) from exc
        if result is None:
            raise EngineError(f"ctextcore returned no result for '{tech}' in '{language}'.")
        return result

    @staticmethod
    def _failure_message(tech: str, language: str, exc: Exception) -> str:
        message = f"ctextcore failed to run '{tech}' for '{language}': {str(exc).rstrip('.')}."
        if tech == "ner" and platform.system() == "Darwin" and platform.machine() == "arm64":
            message += (
                " ctextcore's entity recogniser needs an x86_64 native library, so it does not"
                " run on Apple Silicon. Use the Docker image (linux/amd64) for this task."
            )
        return message
