# Сервис бронирования переговорных комнат

Учебный backend-сервис на FastAPI и PostgreSQL. Сотрудники могут смотреть переговорки, создавать и отменять брони. Администратор может добавлять переговорки и оборудование.

## Что умеет сервис

- вход по логину и паролю;
- роли `employee` и `admin`;
- просмотр и создание переговорок;
- создание брони со статусом `pending`;
- подтверждение и отмена брони;
- автоматическая отмена неподтверждённых броней через 15 минут;
- проверка рабочих дней через сервис производственного календаря;
- поиск свободных интервалов;
- защита от пересечения броней на уровне PostgreSQL;
- идемпотентное создание брони;
- оборудование переговорок: проектор, доска и видеоконференцсвязь;
- фильтр переговорок по типу оборудования.

## Технологии

- Python 3.12
- FastAPI
- PostgreSQL 17
- SQLAlchemy 2 и asyncpg
- Alembic
- Pydantic
- HTTPX
- Docker Compose
- Pytest

## Запуск

Нужен установленный Docker с Compose.

1. Скопируй пример переменных окружения:

   ```bash
   cp .env.example .env
   ```

2. Собери и запусти сервисы:

   ```bash
   docker compose up --build -d
   ```

Compose запускает PostgreSQL, локальную заглушку производственного календаря и backend. По умолчанию backend обращается именно к `http://calendar:9000`. При старте backend автоматически применяет миграции и создаёт демонстрационных пользователей.

3. Проверь состояние:

   ```bash
   docker compose ps
   ```

4. Открой документацию API:

   - Swagger UI: http://localhost:8000/docs
   - Health: http://localhost:8000/api/v1/health
   - Заглушка календаря: http://localhost:9000/control/mode

Остановить сервисы:

```bash
docker compose down
```

Удалить также данные базы:

```bash
docker compose down -v
```

## Демонстрационные пользователи

| Логин | Пароль | Роль |
|---|---|---|
| `alice` | `alice-secret` | employee |
| `bob` | `bob-secret` | employee |
| `admin` | `admin-secret` | admin |

Токен выдаётся запросом `POST /api/v1/auth/token`. В Swagger можно нажать Authorize и вставить полученный токен.

## Примеры запросов

Получить токен:

```bash
curl -X POST http://localhost:8000/api/v1/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"alice-secret"}'
```

Создать бронь (подставь `access_token` и существующий `resource_id`):

```bash
curl -X POST http://localhost:8000/api/v1/bookings \
  -H 'Authorization: Bearer access_token' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: 7c9e6679-7425-40de-944b-e07fc1f90ae7' \
  -d '{"resource_id":1,"starts_at":"2027-01-11T10:00:00+03:00","ends_at":"2027-01-11T11:00:00+03:00"}'
```

Добавить проектор (только администратор):

```bash
curl -X POST http://localhost:8000/api/v1/equipment \
  -H 'Authorization: Bearer admin_token' \
  -H 'Content-Type: application/json' \
  -d '{"resource_id":1,"kind":"projector"}'
```

## Тестирование

Приёмочные тесты используют HTTP и не импортируют внутренние классы приложения. Поэтому сначала запусти сервисы:

```bash
docker compose up --build -d
```

Установи зависимости в виртуальное окружение и запусти тесты:

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest tests/acceptance -v

# Отдельно можно запустить unit-тесты без работающей базы:
python -m pytest tests/unit -v
```

Тесты проверяют контракт API, бизнес-правила, конкуренцию, идемпотентность, поведение при отказе календаря и индивидуальное расширение с оборудованием.

## Структура проекта

```text
app/
  routers/       HTTP-эндпоинты
  services/      бизнес-логика
  repositories/  запросы к базе данных
  models.py      таблицы SQLAlchemy
  schemas.py     модели входных и выходных данных
  main.py        создание FastAPI-приложения
migrations/      миграции Alembic
stub_calendar/   локальная заглушка производственного календаря
tests/           приёмочные и дополнительные тесты
openapi.yaml     контракт API
compose.yaml     запуск PostgreSQL, календаря и backend
```

Подробности принятых решений находятся в `DECISIONS.md`.
