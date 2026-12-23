import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    """A test client with a fresh, empty database for every test.

    Uses in-memory SQLite by default; set TEST_DATABASE_URL to run against PostgreSQL (as CI does).
    """
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        engine = create_engine(url)
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def register_and_login(client, email="alice@example.com", name="Alice", password="password123"):
    client.post("/auth/register", json={"email": email, "name": name, "password": password})
    res = client.post("/auth/login", data={"username": email, "password": password})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture()
def alice(client):
    return register_and_login(client)


@pytest.fixture()
def bob(client):
    return register_and_login(client, "bob@example.com", "Bob")


@pytest.fixture()
def project(client, alice):
    return client.post("/projects", json={"name": "Launch"}, headers=alice).json()
