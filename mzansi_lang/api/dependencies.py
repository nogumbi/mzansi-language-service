"""FastAPI dependencies.

Dependency inversion: routes ask for a ``LanguageService``; how it is built,
and which engine it uses, is decided here from what ``create_app`` stored on
``app.state``. Tests can swap any of these with ``app.dependency_overrides``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from ..engines.base import LanguageEngine
from ..service import LanguageService
from ..tasks import TaskRegistry


def get_engine(request: Request) -> LanguageEngine:
    return request.app.state.engine


def get_registry(request: Request) -> TaskRegistry:
    return request.app.state.registry


def get_service(
    engine: Annotated[LanguageEngine, Depends(get_engine)],
    registry: Annotated[TaskRegistry, Depends(get_registry)],
) -> LanguageService:
    return LanguageService(engine, registry)


ServiceDep = Annotated[LanguageService, Depends(get_service)]
EngineDep = Annotated[LanguageEngine, Depends(get_engine)]
