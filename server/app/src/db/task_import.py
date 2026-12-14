from uuid import uuid4

from sqlalchemy.orm import Session

from src.db.board_categories import get_board_category_by_id
from src.db.sync import lock_owner, version_records
from src.db.tags import list_tags_by_user_id
from src.models import Tag, Task, TaskDependency, TaskTag
from src.schemas.task_import import ImportTask


def import_tasks(
    db: Session, owner_id: int, board_id: int, category_id: int, rows: list[ImportTask]
) -> int | None:
    lock_owner(db, owner_id)
    category = get_board_category_by_id(db, category_id, owner_id=owner_id)
    if category is None or category.board_id != board_id:
        return None

    tags = {tag.name: tag for tag in list_tags_by_user_id(db, owner_id)}
    new_tags = []
    tasks = []
    for position, row in enumerate(rows):
        for name in row.tags:
            if name not in tags:
                tags[name] = Tag(name=name, user_id=owner_id, client_id=uuid4())
                new_tags.append(tags[name])
        tasks.append(Task(
            user_id=owner_id, client_id=uuid4(), category_id=category_id, position=position,
            title=row.title, description=row.description, priority=row.priority,
            status=row.status, deadline=row.deadline,
        ))

    # Assign USNs and obtain database IDs before linking records in the same transaction.
    records = [*new_tags, *tasks]
    with db.no_autoflush:
        db.add_all(records)
        version_records(db, owner_id, records)

    ids = {row.id: task.id for row, task in zip(rows, tasks) if row.id is not None}
    for row, task in zip(rows, tasks):
        for key in set(row.dependency_ids):
            db.add(TaskDependency(task_id=task.id, depends_on_id=ids[key]))
        for name in set(row.tags):
            db.add(TaskTag(task_id=task.id, tag_id=tags[name].id))
    return len(tasks)
