import csv
import json
from datetime import datetime, time
from io import StringIO
from zoneinfo import ZoneInfo

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, ValidationError

from src.algorithms.dependencies import creates_cycle
from src.schemas.sync import DatabaseId
from src.schemas.tag import TagName


class ImportTask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: DatabaseId | None = None
    title: str = Field(validation_alias=AliasChoices("title", "name"), min_length=1, max_length=200)
    description: str = ""
    priority: int = Field(default=0, ge=0, le=3)
    status: bool = False
    deadline: datetime | None = None
    tags: list[TagName] = Field(default_factory=list)
    dependency_ids: list[DatabaseId] = Field(default_factory=list)


def read_csv(text: str):
    header = text.partition("\n")[0]
    reader = csv.reader(StringIO(text, newline=""), delimiter=";" if ";" in header else ",", strict=True)
    fields = [name.strip() for name in next(reader, [])]
    if not fields or "" in fields or len(fields) != len(set(fields)):
        raise ValueError("Проверьте заголовок CSV. Имена столбцов должны быть уникальными.")
    if not ({"name", "title"} & set(fields)):
        raise ValueError("В заголовке CSV нужен столбец name или title.")
    if "name" in fields and "title" in fields:
        raise ValueError("Оставьте один столбец для названия, name или title.")
    for field in fields:
        if field != "name" and field not in ImportTask.model_fields:
            raise ValueError(f"Неизвестный столбец CSV «{field}».")
    for row in reader:
        if not row:
            continue
        if len(row) != len(fields):
            raise ValueError(f"Строка {reader.line_num} CSV. Число полей не совпадает с заголовком.")
        values = {k: v.strip() for k, v in zip(fields, row) if v.strip()}
        for key in ("tags", "dependency_ids"):
            if key in values:
                values[key] = [item.strip() for item in values[key].split("|")]
        yield values


def parse_deadline(value: str, zone: ZoneInfo) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Ожидается дата в формате ISO 8601.")
    dt = datetime.fromisoformat(value)
    if len(value) == 10:
        dt = datetime.combine(dt.date(), time(23, 59, 59))
    return dt if dt.tzinfo else dt.replace(tzinfo=zone)


def parse_tasks(data: bytes, extension: str, timezone: str) -> list[ImportTask]:
    zone = ZoneInfo(timezone)
    tasks = []
    by_id = {}
    try:
        text = data.decode("utf-8-sig")
        rows = json.loads(text) if extension == ".json" else read_csv(text)
        if extension == ".json" and not isinstance(rows, list):
            raise ValueError("В JSON нужен массив задач в квадратных скобках.")
        for number, row in enumerate(rows, 1):
            if number > 1000:
                raise ValueError("В одном файле допускается до 1000 задач.")
            if not isinstance(row, dict):
                raise ValueError(f"Запись {number}. Ожидается объект задачи.")
            if row.get("deadline") is not None:
                try:
                    row["deadline"] = parse_deadline(row["deadline"], zone)
                except ValueError:
                    raise ValueError(f"Запись {number}. Проверьте deadline, например 2027-01-15.") from None
            try:
                task = ImportTask.model_validate(row, strict=extension == ".json")
            except ValidationError as exc:
                field = exc.errors()[0]["loc"][0]
                raise ValueError(f"Запись {number}. Проверьте поле «{field}».") from exc
            if any("\x00" in s for s in [task.title, task.description, *task.tags]):
                raise ValueError(f"Запись {number}. Недопустимый символ в тексте.")
            if task.id is not None:
                if task.id in by_id:
                    raise ValueError(f"Запись {number}. ID {task.id} повторяется.")
                by_id[task.id] = task
            tasks.append(task)
    except UnicodeDecodeError:
        raise ValueError("Сохраните файл в кодировке UTF-8.") from None
    except RecursionError as exc:
        raise ValueError("Слишком много уровней вложенности в JSON.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Ошибка JSON в строке {exc.lineno}, столбце {exc.colno}.") from exc
    except csv.Error as exc:
        raise ValueError("Проверьте разделители и кавычки в CSV.") from exc

    if not tasks:
        raise ValueError("В файле нет задач.")
    graph = {key: task.dependency_ids for key, task in by_id.items()}
    for number, task in enumerate(tasks, 1):
        for key in task.dependency_ids:
            if key not in by_id:
                raise ValueError(f"Запись {number}. Задачи с ID {key} нет в файле.")
            if task.status and not by_id[key].status:
                raise ValueError(f"Запись {number}. Сначала нужно завершить задачу {key}.")
        if task.id is not None and creates_cycle(graph, task.id, task.dependency_ids):
            raise ValueError(f"Запись {number}. Зависимости образуют цикл.")
    return tasks
