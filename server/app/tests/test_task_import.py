from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from src.db.base import Base
from src.db.users import create_user
from src.schemas.task_import import parse_tasks


EXAMPLES = Path(__file__).resolve().parents[3] / "frontend/public/examples"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    from src.main import app
    from src.routers.dependencies import current_user, get_db

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def setup(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.create_function("greatest", -1, lambda *xs: max((x for x in xs if x is not None), default=None))

    def session():
        with Session(engine, expire_on_commit=False, autoflush=False) as db:
            yield db

    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        user = create_user(db, username="Tester", email="test@example.com", password_hash="test")
        db.commit()
    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    monkeypatch.setitem(app.dependency_overrides, current_user, lambda: user)
    with TestClient(app) as api:
        api.post("/board", json={"client_id": str(uuid4()), "name": "Board"}).raise_for_status()
        api.post("/category", json={"client_id": str(uuid4()), "board_id": 1,
                                    "name": "Stage", "position": 0}).raise_for_status()
        yield api
    engine.dispose()


def test_import_both_examples(client):
    for name in ("tasks.json", "tasks.csv"):
        response = client.post("/board/1/import?category_id=1", files={"file": (name, (EXAMPLES / name).read_bytes())})
        assert response.status_code == 201, response.text
        assert response.json() == {"imported": 5}
    content = client.get("/board/1/content").json()
    tasks = content["tasks"]
    assert len(tasks) == 10
    assert len({t["usn"] for t in tasks}) == 10
    assert tasks[0]["dependency_ids"] == [tasks[1]["id"], tasks[2]["id"]]
    assert tasks[5]["dependency_ids"] == [tasks[6]["id"], tasks[7]["id"]]
    assert tasks[5]["description"] == "Проверить тему, адресатов и ссылки."
    assert tasks[2]["status"] and tasks[2]["deadline"] is None
    assert len(set(tasks[0]["tag_ids"]) & set(tasks[5]["tag_ids"])) == 1
    assert client.patch(f"/task/{tasks[0]['id']}?expected_usn={tasks[0]['usn']}", json={"status": True}).status_code == 409


def test_import_is_atomic_and_scoped(client):
    before = client.get("/board/1/content").json()
    url = "/board/1/import?category_id=1"
    bad = b"name,priority,tags\nGood,1,new\nBad,9,broken"
    response = client.post(url, files={"file": ("bad.csv", bad)})
    assert response.status_code == 422
    assert "2" in response.json()["detail"]["import"]
    valid = {"file": ("tasks.csv", b"title\nNew")}
    assert client.post("/board/2/import?category_id=1", files=valid).status_code == 404
    assert client.post(url, files={"file": ("huge.json", b"x" * 1_000_001)}).status_code == 413
    assert client.post(url, files={"file": ("bad.txt", b"[]")}).status_code == 415
    assert client.get("/board/1/content").json() == before


@pytest.mark.parametrize("data", [
    b"[]", b"{}", b"[", b"\xff", b'[{"name":" "}]', b'[{"name":"a","deadline":"2027-02-29"}]',
    b'[{"name":"a","id":1},{"name":"b","id":1}]',
    b'[{"name":"a","dependency_ids":[100]}]',
    b'[{"name":"a","id":1,"dependency_ids":[2]},{"name":"b","id":2,"dependency_ids":[1]}]',
    b'[{"name":"a","status":true,"dependency_ids":[2]},{"id":2,"name":"b"}]',
])
def test_invalid_json(data):
    with pytest.raises(ValueError):
        parse_tasks(data, ".json", "UTC")


@pytest.mark.parametrize("data", [
    b"name,title\nA,B", b"name,priority,priority\nA,2,1",
    b"name,bad\nA,", b"name,priority\nA,1,2", b"name\n" + b"A\n" * 1001,
])
def test_invalid_csv(data):
    with pytest.raises(ValueError):
        parse_tasks(data, ".csv", "UTC")


def test_csv_utf8_bom_and_local_deadline():
    rows = parse_tasks("title;deadline;status\nТест;2027-01-01;0".encode("utf-8-sig"), ".csv", "Europe/Moscow")
    assert rows[0].deadline.isoformat() == "2027-01-01T23:59:59+03:00"
    assert not rows[0].status
    assert rows[0].title == "Тест"
