import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker

from src.db import board_categories, boards, tags, task_tags, tasks
from src.db import sync
from src.db.base import Base
from src.db.errors import SyncConflictError
from src.db.users import create_user
from src.schemas import BoardCategoryCreate, BoardCreate, BoardUpdate, TagCreate, TaskCreate, TaskUpdate


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "requires TEST_DATABASE_URL (PostgreSQL)")
class SyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = create_engine(os.environ["TEST_DATABASE_URL"])
        cls.addClassCleanup(engine.dispose)
        cls.engine = engine
        cls.schema = f"test_sync_{uuid4().hex}"
        cls.sessions = sessionmaker(engine, autoflush=False, expire_on_commit=False)

    def setUp(self):
        with self.engine.begin() as connection:
            connection.execute(text(f"CREATE SCHEMA {self.schema}"))
            connection.execute(text(f"SET LOCAL search_path TO {self.schema}"))
            Base.metadata.create_all(connection)
        self.addCleanup(self.drop_schema)

    def drop_schema(self):
        with self.engine.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {self.schema} CASCADE"))

    def open_session(self):
        db = self.sessions()
        db.execute(text(f"SET LOCAL search_path TO {self.schema}"))
        return db

    def seed(self):
        with self.open_session() as db:
            owner = create_user(db, username="owner", email="owner@example.com", password_hash="hash")
            other = create_user(db, username="other", email="other@example.com", password_hash="hash")
            board = boards.create_board(db, owner.id, BoardCreate(client_id=uuid4(), name="Work"))
            category = board_categories.create_board_category(
                db, owner.id, BoardCategoryCreate(
                    client_id=uuid4(), board_id=board.id, name="Review", position=0,
                ),
            )
            task = tasks.create_task(db, owner.id, TaskCreate(
                client_id=uuid4(), category_id=category.id, title="Paper", position=0,
            ))
            tag = tags.create_tag(db, owner.id, TagCreate(client_id=uuid4(), name="First"))
            db.commit()
            return owner.id, other.id, board.id, task.id, tag.id

    def test_task_dependencies_reject_cycles_and_sync_removals(self):
        from src.db import task_dependencies

        owner, other, _, child, _ = self.seed()
        with self.open_session() as db:
            category_id = tasks.get_task_by_id(db, child, owner_id=owner).category_id
            parent = tasks.create_task(db, owner, TaskCreate(
                client_id=uuid4(), category_id=category_id, title="Prerequisite", position=1,
            )).id
            third = tasks.create_task(db, owner, TaskCreate(
                client_id=uuid4(), category_id=category_id, title="Third", position=2,
            )).id
            self.assertIsNone(task_dependencies.add_task_dependency(db, child, parent, owner_id=other))
            with self.assertRaises(SyncConflictError):
                task_dependencies.add_task_dependency(db, child, child, owner_id=owner)
            baseline = sync.current_usn(db, owner)
            first = task_dependencies.add_task_dependency(db, child, parent, owner_id=owner)
            self.assertIs(task_dependencies.add_task_dependency(db, child, parent, owner_id=owner), first)
            task_dependencies.add_task_dependency(db, parent, third, owner_id=owner)
            with self.assertRaises(SyncConflictError):
                task_dependencies.add_task_dependency(db, third, child, owner_id=owner)
            self.assertEqual(task_dependencies.list_task_dependencies(db, child, owner_id=owner), [parent])
            delta = sync.get_sync_changes(db, owner, since_usn=baseline)
            self.assertEqual(delta.next_usn, baseline + 2)
            self.assertEqual(delta.tasks[0].dependency_ids, [parent])
            self.assertTrue(task_dependencies.delete_task_dependency(db, parent, third, owner_id=owner))
            self.assertFalse(task_dependencies.delete_task_dependency(db, parent, third, owner_id=owner))
            baseline = sync.current_usn(db, owner)
            tasks.delete_task(db, parent, owner_id=owner)
            changed = {task.id: task for task in sync.get_sync_changes(db, owner, since_usn=baseline).tasks}
            self.assertEqual(changed[child].dependency_ids, [])
            self.assertIsNotNone(changed[parent].deleted_at)

    def test_pull_includes_tag_changes_deletions_and_only_owners_data(self):
        owner, other, board_id, task_id, tag_id = self.seed()
        with self.open_session() as db:
            initial = sync.get_sync_changes(db, owner, since_usn=0)
            self.assertEqual(initial.next_usn, 4)
            self.assertEqual([row.id for row in initial.boards], [board_id])
            self.assertEqual(initial.tasks[0].tag_ids, [])
        with self.open_session() as db:
            task_tags.add_task_tag(db, task_id, tag_id, owner_id=owner)
            boards.create_board(db, other, BoardCreate(client_id=uuid4(), name="Private"))
            db.commit()
        with self.open_session() as db:
            linked = sync.get_sync_changes(db, owner, since_usn=initial.next_usn)
            self.assertEqual(linked.next_usn, 5)
            self.assertEqual(linked.boards, [])
            self.assertEqual(linked.tasks[0].tag_ids, [tag_id])
        with self.open_session() as db:
            task_tags.delete_task_tag(db, task_id, tag_id, owner_id=owner)
            db.commit()
        with self.open_session() as db:
            unlinked = sync.get_sync_changes(db, owner, since_usn=linked.next_usn)
            self.assertEqual(unlinked.tasks[0].tag_ids, [])
        with self.open_session() as db:
            tasks.delete_task(db, task_id, owner_id=owner)
            db.commit()
        with self.open_session() as db:
            deleted = sync.get_sync_changes(db, owner, since_usn=unlinked.next_usn)
            self.assertEqual(deleted.tasks[0].id, task_id)
            self.assertIsNotNone(deleted.tasks[0].deleted_at)
            self.assertEqual(sync.get_sync_changes(db, owner, since_usn=deleted.next_usn).tasks, [])
            self.assertEqual(sync.get_sync_changes(db, other, since_usn=0).next_usn, 1)
            with self.assertRaises(SyncConflictError):
                sync.get_sync_changes(db, other, since_usn=deleted.next_usn)

    def test_stale_offline_update_and_delete_leave_the_new_version_intact(self):
        owner, _, _, task_id, _ = self.seed()
        with self.open_session() as db:
            tasks.update_task(db, task_id, TaskUpdate(title="Online"), owner_id=owner, expected_usn=3)
            db.commit()
        with self.open_session() as db:
            with self.assertRaises(SyncConflictError):
                tasks.update_task(db, task_id, TaskUpdate(title="Offline"), owner_id=owner, expected_usn=3)
            with self.assertRaises(SyncConflictError):
                tasks.delete_task(db, task_id, owner_id=owner, expected_usn=3)
            task = tasks.get_task_by_id(db, task_id, owner_id=owner)
            self.assertEqual((task.title, task.usn), ("Online", 5))

    def test_pending_marker_is_not_a_server_version_or_cursor(self):
        owner, _, _, task_id, _ = self.seed()
        with self.open_session() as db:
            with self.assertRaises(SyncConflictError):
                sync.get_sync_changes(db, owner, since_usn=-1)
            with self.assertRaises(SyncConflictError):
                tasks.update_task(db, task_id, TaskUpdate(title="Offline"), owner_id=owner, expected_usn=-1)
            with self.assertRaises(IntegrityError), db.begin_nested():
                db.execute(text("UPDATE tasks SET usn = -1 WHERE id = :id"), {"id": task_id})

    def test_stale_cascade_does_not_delete_a_task_edited_on_another_device(self):
        owner, _, board_id, task_id, _ = self.seed()
        with self.open_session() as db:
            tasks.update_task(db, task_id, TaskUpdate(title="Online"), owner_id=owner, expected_usn=3)
            db.commit()
        with self.open_session() as db:
            task = tasks.get_task_by_id(db, task_id, owner_id=owner)
            with self.assertRaisesRegex(SyncConflictError, "base_usn"):
                boards.delete_board(db, board_id, owner_id=owner, expected_usn=1)
            with self.assertRaisesRegex(SyncConflictError, "base_usn"):
                board_categories.delete_board_category(
                    db, task.category_id, owner_id=owner, expected_usn=2, base_usn=None,
                )
            with self.assertRaises(SyncConflictError):
                boards.delete_board(db, board_id, owner_id=owner, expected_usn=1, base_usn=4)
            with self.assertRaises(SyncConflictError):
                board_categories.delete_board_category(
                    db, task.category_id, owner_id=owner, expected_usn=2, base_usn=4,
                )
            changes = sync.get_sync_changes(db, owner, since_usn=4)
            self.assertEqual(changes.next_usn, 5)
            self.assertIsNone(changes.tasks[0].deleted_at)
            self.assertEqual(changes.tasks[0].title, "Online")
            board = boards.delete_board(db, board_id, owner_id=owner, expected_usn=1, base_usn=5)
            self.assertIsNotNone(board.deleted_at)

    def test_deleting_a_tag_also_publishes_the_new_task_membership(self):
        owner, _, _, task_id, tag_id = self.seed()
        with self.open_session() as db:
            with self.assertRaises(SyncConflictError):
                task_tags.add_task_tag(db, task_id, tag_id, owner_id=owner, expected_usn=2)
            task_tags.add_task_tag(db, task_id, tag_id, owner_id=owner, expected_usn=3)
            db.commit()
        with self.open_session() as db:
            tags.delete_tag(db, tag_id, owner_id=owner, expected_usn=4)
            db.commit()
        with self.open_session() as db:
            changes = sync.get_sync_changes(db, owner, since_usn=5)
            self.assertEqual(changes.tasks[0].tag_ids, [])
            self.assertEqual(changes.tags[0].id, tag_id)
            self.assertIsNotNone(changes.tags[0].deleted_at)

    def test_writer_cannot_advance_usn_during_pull(self):
        owner, _, board_id, _, _ = self.seed()

        def attempt_write():
            with self.open_session() as db:
                db.execute(text("SET LOCAL lock_timeout = '250ms'"))
                boards.update_board(db, board_id, BoardUpdate(name="New"), owner_id=owner)
                db.commit()

        def check_between_reads(conn, cursor, statement, params, context, executemany):
            if "FROM boards" not in statement or "boards.deleted_at" not in statement:
                return
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(attempt_write)
                with self.assertRaises(OperationalError) as error:
                    future.result(timeout=5)
                self.assertEqual(error.exception.orig.sqlstate, "55P03")

        with self.open_session() as db:
            connection = db.connection()
            event.listen(connection, "after_cursor_execute", check_between_reads, once=False)
            try:
                result = sync.get_sync_changes(db, owner, since_usn=0)
            finally:
                event.remove(connection, "after_cursor_execute", check_between_reads)
            self.assertEqual(result.next_usn, 4)
            self.assertEqual(result.boards[0].name, "Work")

        attempt_write()
        with self.open_session() as db:
            result = sync.get_sync_changes(db, owner, since_usn=4)
            self.assertEqual(result.next_usn, 5)
            self.assertEqual(result.boards[0].name, "New")
