"""Application factory: wires configuration, engine, registry and routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from . import __version__
from .api.errors import register_error_handlers
from .api.routes import router
from .config import Settings
from .engines.base import LanguageEngine
from .engines.factory import build_engine
from .tasks import TaskRegistry, default_registry

STATIC_DIR = Path(__file__).parent / "static"


def create_app(
    settings: Settings | None = None,
    engine: LanguageEngine | None = None,
    registry: TaskRegistry | None = None,
) -> FastAPI:
    """Build the app. Raises JavaNotAvailableError early if ctextcore cannot run."""
    settings = settings or Settings.from_env()

    app = FastAPI(
        title="Mzansi Language Service",
        version=__version__,
        description="Language technology for South African languages, built on ctextcore.",
    )
    app.state.engine = engine or build_engine(settings)
    app.state.registry = registry or default_registry

    app.include_router(router)
    register_error_handlers(app)

    @app.get("/", include_in_schema=False)
    def demo_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app
