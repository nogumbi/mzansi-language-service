"""Maps domain errors to HTTP responses with a consistent JSON body."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ..domain import ClientError, EngineError, LanguageServiceError

logger = logging.getLogger(__name__)


def _body(error: LanguageServiceError) -> dict[str, dict[str, str]]:
    return {"error": {"code": error.code, "message": str(error)}}


async def _client_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ClientError)
    return JSONResponse(status_code=400, content=_body(exc))


async def _engine_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, EngineError)
    logger.warning("Engine error: %s", exc)
    return JSONResponse(status_code=503, content=_body(exc))


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ClientError, _client_error)
    app.add_exception_handler(EngineError, _engine_error)
