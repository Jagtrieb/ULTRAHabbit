# ULTRAHabbit
Приложение для отслеживания привычек.

## Возможности
- Добавление привычек, которые вы бы хотели привить или бросить
- Удаление привычек
- Редактирование привычек
- Синхронизация с облаком через Rest API
- Ведение статистики и отслеживание личного прогресса
- Расстановка приоритетов привычек

## Стек
### Серверная часть
- Python 3.XX
- SQLAlchemy
- Pydantic, pydantic-settings
- Alembic
- FastAPI
- PostgreSQL
- PyJWT + pwdlib/Argon2
- pytest + httpx
- Docker Compose

### Клиентская часть
#### IOS-приложение
- Swift
- SwiftUI
- URLSession + Codable
- SwiftData
- Keychain
- UserNotifications 