"""HTTP routes. Thin: validate input, call the service, shape the output.

Routes are plain ``def`` functions so FastAPI runs the blocking engine calls in
its thread pool instead of on the event loop.
"""

from __future__ import annotations

from fastapi import APIRouter

from .. import __version__
from ..schemas import (
    AnalyseRequest,
    AnalyseResponse,
    ErrorResponse,
    HealthResponse,
    IdentifyRequest,
    IdentifyResponse,
    LanguageInfo,
    TaskInfo,
)
from .dependencies import EngineDep, ServiceDep

router = APIRouter()

_ERRORS = {
    400: {"model": ErrorResponse, "description": "Unsupported language, task or combination"},
    503: {"model": ErrorResponse, "description": "The language engine failed or is unavailable"},
}


@router.get("/health", response_model=HealthResponse, tags=["service"])
def health(engine: EngineDep) -> HealthResponse:
    return HealthResponse(version=__version__, engine=engine.health())


@router.get("/languages", response_model=list[LanguageInfo], tags=["discovery"])
def languages(service: ServiceDep) -> list[LanguageInfo]:
    """The supported languages with their full names and available tasks."""
    return [LanguageInfo.from_support(s) for s in service.languages()]


@router.get("/tasks", response_model=list[TaskInfo], tags=["discovery"])
def tasks(service: ServiceDep) -> list[TaskInfo]:
    """The registered analysis tasks and the languages each supports."""
    return [TaskInfo.from_support(s) for s in service.tasks()]


@router.post(
    "/identify-language", response_model=IdentifyResponse, responses=_ERRORS, tags=["analysis"]
)
def identify_language(request: IdentifyRequest, service: ServiceDep) -> IdentifyResponse:
    """Detect the language of each line and of the text as a whole."""
    return IdentifyResponse.from_domain(service.identify(request.text))


@router.post("/analyse", response_model=AnalyseResponse, responses=_ERRORS, tags=["analysis"])
def analyse(request: AnalyseRequest, service: ServiceDep) -> AnalyseResponse:
    """Run one or more tasks (for example tokenise, sentences, pos, entities) on the text."""
    result = service.analyse(request.text, request.language, request.tasks)
    return AnalyseResponse.from_domain(result)
