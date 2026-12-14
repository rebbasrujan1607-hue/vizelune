from fastapi import FastAPI

from backend.app.api.errors import api_error_handler, request_validation_error_handler, unhandled_error_handler
from backend.app.api.jobs import router as jobs_router
from backend.app.core.body_limit import RequestBodyLimitMiddleware
from backend.app.core.config import Settings
from backend.app.core.errors import APIError
from backend.app.core.lifespan import build_lifespan
from backend.app.database.session import create_database
from fastapi.exceptions import RequestValidationError


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_environment()
    engine, session_factory = create_database(app_settings.database_url)
    app = FastAPI(
        title="Vizelune",
        version="0.2.0",
        lifespan=build_lifespan(app_settings, engine),
        debug=False,
    )
    app.state.settings = app_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.add_middleware(RequestBodyLimitMiddleware, max_bytes=app_settings.max_request_body_bytes)
    app.add_exception_handler(APIError, api_error_handler)
    app.add_exception_handler(RequestValidationError, request_validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
    app.include_router(jobs_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "vizelune"}

    return app


app = create_app()
