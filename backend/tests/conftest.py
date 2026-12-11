import sys
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import Base


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        yield session
    engine.dispose()


@pytest.fixture
def api_client(db_session, monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.database import get_db
    from app.main import app

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    @asynccontextmanager
    async def no_external_lifespan(_app):
        yield

    monkeypatch.setattr(app.router, "lifespan_context", no_external_lifespan)
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
