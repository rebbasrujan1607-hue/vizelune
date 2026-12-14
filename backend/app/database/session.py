from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import sessionmaker


def create_database(database_url: str) -> tuple[Engine, sessionmaker]:
    if not database_url.startswith("sqlite"):
        raise ValueError("Vizelune Phase 2 supports SQLite only.")
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)

    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine, sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
