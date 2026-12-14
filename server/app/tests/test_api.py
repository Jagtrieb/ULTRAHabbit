import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")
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
            conn.create_function("greatest", -1, lambda *xs: max((x for x in xs if x is not None), default=None))

    def get_test_db():
        with Session(engine, autoflush=False, expire_on_commit=False) as session:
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
    assert response.status_code == 204, response.text
    assert client.get("/users/me").json()["username"] == name


def create(client, path, **fields):
    response = client.post(path, json={"client_id": str(uuid4()), **fields})
    assert response.status_code == 201, response.text
    return response.json()


def test_health(client, monkeypatch):
    assert client.get("/health").json() == {"status": "ok"}

    def unavailable(*args, **kwargs):
        raise SQLAlchemyError()

    monkeypatch.setattr(Session, "execute", unavailable)
    assert client.get("/health").status_code == 503


def test_board_retry_and_separate_accounts(client):
    assert client.get("/board").status_code == 401
    account(client, "alice")
    board = create(client, "/board", name=" Work ")
    retry = client.post("/board", json={"client_id": board["client_id"], "name": "Work"})
    assert retry.status_code == 200 and retry.json()["id"] == board["id"]
    path = f"/board/{board['id']}"
    with TestClient(app) as other:
        account(other, "bob")
        assert other.get("/board").json() == []
        assert other.get(path + "/content").status_code == 404
        assert other.patch(path + "?expected_usn=1", json={"name": "Other"}).status_code == 404
        assert other.delete(path + "?expected_usn=1&base_usn=1").status_code == 404
    assert client.get(path).json()["name"] == "Work"
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/users/me").status_code == 401


def test_task_tags_and_hidden_prerequisite(client):
    account(client, "alice")
    board = create(client, "/board", name="Work")
    stage = create(client, "/category", board_id=board["id"], name="Drafts", position=0)
    first = create(client, "/task", category_id=stage["id"], title="Draft", position=0)
    last = create(client, "/task", category_id=stage["id"], title="Publish", position=1,
                  dependency_ids=[first["id"]])
    tag = create(client, "/tag", name=" Press ")
    path = f"/task/{last['id']}"
    response = client.put(path + "/tags", params={"expected_usn": last["usn"]}, json={"tag_ids": [tag["id"]]})
    assert response.status_code == 204

    content = f"/board/{board['id']}/content?search=Publish"
    view = client.get(content).json()
    assert [task["id"] for task in view["tasks"]] == [last["id"]]
    assert view["tasks"][0]["tag_ids"] == [tag["id"]]
    assert view["blocked_task_ids"] == [last["id"]]
    version = {"expected_usn": view["tasks"][0]["usn"]}
    assert client.patch(path, params=version, json={"status": True}).status_code == 409
    assert client.patch(path, params=version, json={"title": "   "}).status_code == 422
    response = client.patch(f"/task/{first['id']}", params={"expected_usn": first["usn"]}, json={"status": True})
    assert response.status_code == 200
    assert client.get(content).json()["blocked_task_ids"] == []
    assert client.delete(path, params=version).status_code == 204
    assert client.get(content).json()["tasks"] == []


def test_subtask_creation_and_retry(client):
    account(client, "alice")
    board = create(client, "/board", name="Work")
    stage = create(client, "/category", board_id=board["id"], name="Drafts", position=0)
    parent = create(client, "/task", category_id=stage["id"], title="Publish", position=0)
    path = f"/task/{parent['id']}"
    url = f"{path}/subtasks?expected_usn={parent['usn']}"
    body = {"client_id": str(uuid4()), "title": "Proofread"}
    response = client.post(url, json=body)
    assert response.status_code == 201, response.text
    child = response.json()["child"]
    parent = response.json()["parent"]
    assert child["category_id"] == stage["id"]
    assert parent["dependency_ids"] == [child["id"]]
    assert parent["usn"] > child["usn"]
    assert client.post(url, json=body).status_code == 200
    assert client.post(url, json={**body, "client_id": str(uuid4())}).status_code == 409
    assert len(client.get("/task").json()) == 2

    version = {"expected_usn": parent["usn"]}
    assert client.patch(path, params=version, json={"status": True}).status_code == 409
    clear_and_finish = {"status": True, "dependency_ids": []}
    assert client.patch(path, params=version, json=clear_and_finish).status_code == 409
    unchanged = client.get(path).json()
    assert not unchanged["status"] and unchanged["dependency_ids"] == [child["id"]]
    child_path = f"/task/{child['id']}?expected_usn={child['usn']}"
    assert client.patch(child_path, json={"dependency_ids": [parent["id"]]}).status_code == 409
    assert client.patch(child_path, json={"status": True}).status_code == 200
    done = client.patch(path, params=version, json={"status": True})
    assert done.status_code == 200
    url = f"{path}/subtasks?expected_usn={done.json()['usn']}"
    assert client.post(url, json={**body, "client_id": str(uuid4())}).status_code == 409
    assert len(client.get("/task").json()) == 2
