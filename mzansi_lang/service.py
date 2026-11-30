"""Service layer: validation and orchestration.

Dependency inversion: the service receives a ``LanguageEngine`` and a
``TaskRegistry``. It never imports a concrete engine or a concrete task.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable

from .domain import (
    LanguageGuess,
    LanguageNotDetectedError,
    UnsupportedLanguageError,
    UnsupportedTaskLanguageError,
)
from .engines.base import LanguageEngine
from .languages import LANGUAGES, Language, get_language
from .tasks import TaskRegistry, default_registry

AUTO_DETECT = "auto"


@dataclass(frozen=True, slots=True)
class LanguageSupport:
    language: Language
    tasks: list[str]


@dataclass(frozen=True, slots=True)
class TaskSupport:
    name: str
    label: str
    languages: list[str]


@dataclass(frozen=True, slots=True)
class Identification:
    language: Language | None
    lines: list[LanguageGuess]


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    language: Language
    detected: bool
    results: dict[str, list[Any]]


class LanguageService:
    def __init__(self, engine: LanguageEngine, registry: TaskRegistry = default_registry) -> None:
        self._engine = engine
        self._registry = registry

    # Discovery -------------------------------------------------------------

    def languages(self) -> list[LanguageSupport]:
        return [
            LanguageSupport(
                language=lang,
                tasks=[t.name for t in self._registry if lang.code in self._languages_for(t)],
            )
            for lang in LANGUAGES
        ]

    def tasks(self) -> list[TaskSupport]:
        order = [lang.code for lang in LANGUAGES]
        return [
            TaskSupport(
                name=t.name,
                label=t.label,
                languages=[code for code in order if code in self._languages_for(t)],
            )
            for t in self._registry
        ]

    # Operations ------------------------------------------------------------

    def identify(self, text: str) -> Identification:
        guesses = self._engine.identify(text)
        # Weight each line's vote by its length so one short line does not
        # outvote a long paragraph.
        votes: Counter[str] = Counter()
        for guess in guesses:
            if guess.code:
                votes[guess.code] += len(guess.text)
        best = votes.most_common(1)[0][0] if votes else None
        return Identification(language=get_language(best) if best else None, lines=guesses)

    def analyse(self, text: str, language: str, task_names: Iterable[str]) -> AnalysisResult:
        names = list(dict.fromkeys(task_names))  # de-duplicate, keep order
        task_classes = [self._registry.get(name) for name in names]

        detected = language.strip().lower() == AUTO_DETECT
        lang = self._detect(text) if detected else self._known_language(language)

        for task_cls in task_classes:
            supported = self._languages_for(task_cls)
            if lang.code not in supported:
                listed = ", ".join(sorted(supported)) or "none"
                how = "detected language" if detected else "language"
                raise UnsupportedTaskLanguageError(
                    f"Task '{task_cls.name}' is not available for the {how} "
                    f"{lang.name} ({lang.code}). Supported languages: {listed}."
                )

        results = {
            name: self._registry.create(name, self._engine).run(text, lang.code) for name in names
        }
        return AnalysisResult(language=lang, detected=detected, results=results)

    # Helpers ---------------------------------------------------------------

    def _languages_for(self, task_cls: Any) -> frozenset[str]:
        return self._engine.supported_languages(task_cls.capability)

    @staticmethod
    def _known_language(code: str) -> Language:
        lang = get_language(code)
        if lang is None:
            known = ", ".join(l.code for l in LANGUAGES)
            raise UnsupportedLanguageError(
                f"Unsupported language '{code}'. Use one of: {known}, or '{AUTO_DETECT}'."
            )
        return lang

    def _detect(self, text: str) -> Language:
        identification = self.identify(text)
        if identification.language is None:
            raise LanguageNotDetectedError(
                "Could not detect the language of the text. Please choose a language."
            )
        return identification.language
