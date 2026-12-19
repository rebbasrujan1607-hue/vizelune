from contextlib import asynccontextmanager

from backend.app.database.base import Base
from backend.app.models import Attachment, GenerationJob, GenerationOutput  # noqa: F401


def build_lifespan(settings, engine):
    @asynccontextmanager
    async def lifespan(app):
        settings.storage_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with engine.begin() as connection:
            Base.metadata.create_all(connection)
        if settings.generation_enabled:
            from backend.app.generation.manager import JobManager
            app.state.jobs = JobManager(app.state.session_factory, settings)
            await app.state.jobs.start()
        try:
            yield
        finally:
            if settings.generation_enabled:
                await app.state.jobs.stop()
            engine.dispose()

    return lifespan
