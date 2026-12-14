from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from src.algorithms.dependencies import creates_cycle
from src.db.base import Base
from src.db.board_categories import create_board_category, delete_board_category
from src.db.boards import create_board
from src.db.errors import DependencyError, SyncConflictError
from src.db.sync import current_usn, get_sync_changes
from src.db.tasks import create_task, delete_task, update_task
from src.db.users import create_user
from src.schemas import BoardCategoryCreate, BoardCreate, TaskCreate, TaskUpdate


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def setup(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.create_function("greatest", -1, lambda *xs: max((x for x in xs if x is not None), default=None))

    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as session:
        create_user(session, username="Tester", email="test@example.com", password_hash="test")
        yield session
    engine.dispose()


def category(db):
    board, _ = create_board(db, 1, BoardCreate(client_id=uuid4(), name=str(uuid4())))
    row, _ = create_board_category(db, 1, BoardCategoryCreate(
        client_id=uuid4(), board_id=board.id, name="Stage", position=0
    ))
    return row


def add(db, stage, *ids, status=False):
    task, _ = create_task(db, 1, TaskCreate(
        client_id=uuid4(), category_id=stage.id, title="Task", position=0,
        dependency_ids=list(ids), status=status
    ))
    return task


def edit(db, task, **changes):
    return update_task(db, task.id, TaskUpdate(**changes), owner_id=1, expected_usn=task.usn)


def test_dfs_shared_prerequisite_and_deep_cycle():
    assert not creates_cycle({2: [4], 3: [4]}, 1, [2, 3])
    assert creates_cycle({i: [i + 1] for i in range(1, 2000)}, 2000, [1])


def test_status_order_and_cycle(db):
    stage = category(db)
    a = add(db, stage)
    b = add(db, stage, a.id)
    c = add(db, stage, b.id)
    for ids in ([a.id], [c.id], [999]):
        with pytest.raises(DependencyError):
            edit(db, a, dependency_ids=ids)
    with pytest.raises(DependencyError):
        edit(db, c, status=True)
    with pytest.raises(DependencyError):
        add(db, stage, a.id, status=True)
    edit(db, a, status=True)
    edit(db, b, status=True)
    with pytest.raises(DependencyError):
        edit(db, a, status=False)
    other = add(db, stage)
    with pytest.raises(DependencyError):
        edit(db, b, dependency_ids=[other.id])
    edit(db, b, status=False, dependency_ids=[other.id])
    edit(db, a, status=False)


def test_replace_links_and_sync_deletion(db):
    stage = category(db)
    a, b, c = [add(db, stage) for _ in range(3)]
    old = c.usn
    edit(db, c, dependency_ids=[b.id, a.id, b.id])
    cursor = c.usn
    assert cursor > old
    edit(db, c, dependency_ids=[a.id, b.id])
    assert c.usn == cursor
    with pytest.raises(SyncConflictError):
        update_task(db, c.id, TaskUpdate(dependency_ids=[]), owner_id=1, expected_usn=old)
    delete_task(db, a.id, owner_id=1)
    delta = get_sync_changes(db, 1, since_usn=cursor)
    assert {t.id: t.dependency_ids for t in delta.tasks} == {a.id: [], c.id: [b.id]}
    edit(db, c, dependency_ids=[])
    edit(db, c, status=True)


def test_board_boundary_and_stage_deletion(db):
    first, other = category(db), category(db)
    second, _ = create_board_category(db, 1, BoardCategoryCreate(
        client_id=uuid4(), board_id=first.board_id, name="Next", position=1
    ))
    a = add(db, first)
    b = add(db, second)
    snapshot = current_usn(db, 1)
    edit(db, b, dependency_ids=[a.id])
    with pytest.raises(SyncConflictError):
        delete_board_category(db, first.id, owner_id=1, base_usn=snapshot)
    assert a.deleted_at is None and b.dependency_ids == [a.id]
    assert current_usn(db, 1) == snapshot + 1
    with pytest.raises(DependencyError):
        add(db, other, a.id)
    for task in (a, b):
        with pytest.raises(DependencyError):
            edit(db, task, category_id=other.id)
    snapshot = current_usn(db, 1)
    add(db, other)  # An unrelated change must not block deletion.
    delete_board_category(db, first.id, owner_id=1, base_usn=snapshot)
    assert b.dependency_ids == []
    edit(db, b, status=True)
