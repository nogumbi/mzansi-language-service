"""Chooses the concrete engine from configuration.

This is the one place that knows about concrete engines. Adding an engine
means adding an entry to ``ENGINE_BUILDERS``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from ..config import Settings
from .base import LanguageEngine
from .ctextcore_engine import CtextcoreEngine
from .fake import FakeEngine

ENGINE_BUILDERS: Mapping[str, Callable[[Settings], LanguageEngine]] = {
    "ctextcore": lambda s: CtextcoreEngine(memory=s.ctextcore_memory, port=s.ctextcore_port),
    "fake": lambda s: FakeEngine(),
}


def build_engine(settings: Settings) -> LanguageEngine:
    try:
        builder = ENGINE_BUILDERS[settings.engine]
    except KeyError:
        options = ", ".join(sorted(ENGINE_BUILDERS))
        raise ValueError(f"Unknown engine '{settings.engine}'. Choose one of: {options}.") from None
    return builder(settings)
