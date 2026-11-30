"""Lazy, download once model management.

ctextcore models are large, so they are fetched only when a language and task
combination is first used, and at most once per process. This matters for more
than speed: when a model is missing, ``CCore.process_text`` stops and asks for
confirmation on stdin, which would hang a web server.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Collection
from typing import Protocol

from ..domain import EngineError

logger = logging.getLogger(__name__)


class ModelStore(Protocol):
    """Where models live. Implemented over ctextcore, and faked in tests."""

    def installed_languages(self, tech: str) -> Collection[str]: ...

    def download(self, tech: str, language: str) -> None: ...


class ModelCache:
    def __init__(self, store: ModelStore) -> None:
        self._store = store
        self._ready: set[tuple[str, str]] = set()
        self._locks: dict[tuple[str, str], threading.Lock] = {}
        self._guard = threading.Lock()

    def ensure(self, tech: str, language: str) -> None:
        key = (tech, language)
        if key in self._ready:
            return
        with self._lock_for(key):
            if key in self._ready:  # another request finished the download
                return
            if language not in self._store.installed_languages(tech):
                logger.info("Downloading ctextcore model tech=%s language=%s", tech, language)
                self._store.download(tech, language)
                if language not in self._store.installed_languages(tech):
                    raise EngineError(
                        f"The ctextcore model for '{tech}' in '{language}' could not be downloaded."
                    )
            self._ready.add(key)

    def ready(self) -> list[str]:
        return sorted(f"{tech}:{language}" for tech, language in self._ready)

    def _lock_for(self, key: tuple[str, str]) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())
