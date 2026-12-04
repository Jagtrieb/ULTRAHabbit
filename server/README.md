# ULTRAHabbit REST API

FastAPI использует существующие модели `User`, `Habit` и `Checkin` из ветки DataBase через SQLAlchemy. Основная база: PostgreSQL. iOS-клиент обращается к API, а не к PostgreSQL напрямую.

## Локальный запуск на Windows

Нужны Python 3.11+ и доступ к PostgreSQL. Если команда уже подняла базу, возьмите у команды строку подключения и не создавайте вторую. Для пустой локальной базы можно воспользоваться приведённой ниже командой Docker (требуется запущенный Docker Desktop).

Из корня репозитория в PowerShell:

```powershell
Copy-Item server/.env.example server/.env
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

Запишите результат в `JWT_SECRET`, а адрес и учётные данные базы в `DATABASE_URL` в `server/.env`. Не добавляйте `.env` в Git. Если пароль содержит спецсимволы, закодируйте их в URL.

Необязательно, только если нужна новая локальная база для разработки: подставьте свой пароль вместо `YOUR_DB_PASSWORD` и используйте его же в `DATABASE_URL`.

```powershell
docker run --name ultrahabbit-db -e POSTGRES_USER=habit_app -e POSTGRES_PASSWORD=YOUR_DB_PASSWORD -e POSTGRES_DB=habit_tracker -p 127.0.0.1:5432:5432 -d postgres:16
```

```powershell
cd server/app
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Только для пустой локальной базы: создаёт таблицы, но не мигрирует существующие.
.\.venv\Scripts\python.exe -m src.init_db
.\.venv\Scripts\python.exe -m uvicorn src.main:app --reload
```

Swagger: http://127.0.0.1:8000/docs. Готовность базы: `GET /health`.

## Проверка вручную

1. `POST /auth/register`: JSON с `username`, `email`, `password`, `timezone` (например, `Europe/Moscow`).
2. `POST /auth/login`: JSON с `email` и `password`. Скопируйте `access_token` в Swagger через **Authorize** либо передайте `Authorization: Bearer <token>`. Токен действует один час.
3. `POST /habits`: передайте `client_id` (UUID), `title`, `type` (`positive`/`negative`) и `started_at` (ISO 8601 с часовым поясом).
4. `POST /habits/{habit_id}/checkins`: передайте новый `client_id`, `value`, `occurred_at` с часовым поясом и `local_date` (`YYYY-MM-DD`).
5. `GET /habits/{habit_id}/stats`: число отметок и сумма `value`; при необходимости добавьте `from_date` и `to_date` (границы включительно).

Повтор одной и той же операции создания с прежним UUID не создаёт дубликат: API вернёт существующую запись с HTTP 200. Правки отправляйте через PATCH. Чужие привычки и отметки недоступны. Списки поддерживают `limit` и `offset`.

## Тесты

В `server/app`: установите `requirements-dev.txt`, затем запустите `python -m pytest -q`. По умолчанию тесты идут на временной SQLite. Для проверки на PostgreSQL задайте `TEST_DATABASE_URL` с адресом отдельной тестовой базы; тесты создают и удаляют собственную временную схему. Для общего развёртывания используйте HTTPS и миграции команды, а не `src.init_db`.
