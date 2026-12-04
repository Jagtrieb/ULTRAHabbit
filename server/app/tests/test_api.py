import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-123456789")
from src.db.base import Base
from src.db.session import get_db
from src.main import app


@pytest.fixture
def client():
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        engine = create_engine(url)
        assert engine.dialect.name == "postgresql", "TEST_DATABASE_URL must be PostgreSQL"
        schema = f"test_ultrahabbit_{uuid4().hex}"

        @event.listens_for(engine, "connect")
        def set_search_path(conn, _):
            old = conn.autocommit
            conn.autocommit = True
            try:
                conn.execute(f'SET search_path TO "{schema}"')
            finally:
                conn.autocommit = old

        with engine.begin() as conn:
            conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                               poolclass=StaticPool)

        @event.listens_for(engine, "connect")
        def enforce_foreign_keys(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")

    def get_test_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    try:
        Base.metadata.create_all(engine)
        app.dependency_overrides[get_db] = get_test_db
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        if url:
            with engine.begin() as conn:
                conn.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        engine.dispose()


def account(client, name):
    payload = {"username": name, "email": f"{name}@example.com",
               "password": "test-password-123", "timezone": "Europe/Moscow"}
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201, response.text
    assert "password_hash" not in response.json()
    response = client.post("/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_habit(client, headers):
    body = {"client_id": str(uuid4()), "title": "Read", "type": "positive",
            "target_value": 20, "started_at": "2026-12-01T10:00:00+03:00"}
    res = client.post("/habits", json=body, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()["id"], body


def test_auth_and_habit_crud(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/habits").status_code == 401
    assert client.get("/users/me", headers={"Authorization": "Bearer invalid"}).status_code == 401
    headers = account(client, "alice")
    assert client.get("/users/me", headers=headers).json()["username"] == "alice"
    assert client.post("/auth/login", json={"email": "alice@example.com", "password": "wrong-pass"}).status_code == 401
    habit_id, body = create_habit(client, headers)
    retry = client.post("/habits", json=body, headers=headers)
    assert retry.status_code == 200 and retry.json()["id"] == habit_id
    path = f"/habits/{habit_id}"
    assert client.get(path, headers=headers).json()["title"] == "Read"
    res = client.patch(path, json={"priority": 5, "is_pinned": True, "target_value": None}, headers=headers)
    assert res.status_code == 200 and res.json()["priority"] == 5 and res.json()["target_value"] is None
    assert client.patch(path, json={"title": None}, headers=headers).status_code == 422
    assert client.delete(path, headers=headers).status_code == 204
    assert client.get("/habits", headers=headers).json() == []


def test_checkins_stats_and_owner_isolation(client):
    alice, bob = account(client, "alice"), account(client, "bob")
    habit_id, _ = create_habit(client, alice)
    path = f"/habits/{habit_id}"
    check = {"client_id": str(uuid4()), "value": 12, "occurred_at": "2026-12-03T08:00:00Z",
             "local_date": "2026-12-03"}
    assert client.get(path, headers=bob).status_code == 404
    assert client.patch(path, json={"title": "Other"}, headers=bob).status_code == 404
    assert client.delete(path, headers=bob).status_code == 404
    assert client.post(path + "/checkins", json=check, headers=bob).status_code == 404
    response = client.post(path + "/checkins", json=check, headers=alice)
    assert response.status_code == 201, response.text
    checkin_id = response.json()["id"]
    retry = client.post(path + "/checkins", json=check, headers=alice)
    assert retry.status_code == 200 and retry.json()["id"] == checkin_id
    other = {**check, "client_id": str(uuid4()), "value": 3}
    assert client.post(path + "/checkins", json=other, headers=alice).status_code == 201
    assert client.get(path + "/checkins?limit=1", headers=alice).json()[0]["value"] == 3
    assert client.get(path + "/stats", headers=bob).status_code == 404
    assert client.get(path + "/stats?from_date=2026-12-03&to_date=2026-12-03", headers=alice).json() == {
        "checkin_count": 2, "total_value": 15,
    }
    assert client.get(path + "/stats?from_date=2026-12-04", headers=alice).json()["total_value"] == 0
    assert client.delete(f"{path}/checkins/{checkin_id}", headers=alice).status_code == 204
    assert client.delete(path, headers=alice).status_code == 204
