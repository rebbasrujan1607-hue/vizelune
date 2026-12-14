from contextlib import asynccontextmanager

from backend.app.database.base import Base
from backend.app.models import Attachment, GenerationJob  # noqa: F401 - register tables on Base.metadata


def build_lifespan(settings, engine):
    @asynccontextmanager
    async def lifespan(_app):
        settings.storage_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with engine.begin() as connection:
            Base.metadata.create_all(connection)
        yield
        engine.dispose()

    return lifespan
