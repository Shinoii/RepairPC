# Repair PC

Сервис для управления заявками на ремонт, диагностику и сборку компьютеров: веб-приложение для администраторов и менеджеров, Telegram-бот для исполнителей, карта с геолокацией исполнителей.

Документация по архитектуре и правилам разработки — в [`AGENTS.md`](AGENTS.md) и [`frontend/AGENTS.md`](frontend/AGENTS.md).

## Структура репозитория

```
backend/          Django + Django REST Framework, модули в backend/apps
frontend/         Vue 3 + TypeScript + Vite + PrimeVue
infrastructure/   Dockerfile'ы и конфигурация Nginx
.github/          GitHub Actions
docker-compose.yml
.env.example
```

Этап 1 содержит каркас проекта, конфигурацию окружений, общий API-слой (конверты ответов, ошибки, пагинация, сессионная аутентификация), OpenAPI, базовый layout фронтенда с дизайн-токенами и health-проверку.

Этап 2 добавляет пользователей, роли, сессионную авторизацию и привязку Telegram: API входа/выхода/текущего пользователя, управление пользователями для администратора, одноразовые Telegram-приглашения и раздел «Пользователи» во фронтенде. Восстановление пароля по email пока только спроектировано в [`docs/password-reset.md`](docs/password-reset.md). Бизнес-модули заявок, назначений и геолокации добавляются на следующих этапах.

## Требования

- Docker и Docker Compose
- Для локальной разработки без контейнеров: Python 3.14, [uv](https://docs.astral.sh/uv/), Node.js 22, npm
- PostgreSQL 18 (в Docker Compose используется `postgres:18-alpine`)

## Быстрый запуск в Docker

```bash
cp .env.example .env
# Для PowerShell: Copy-Item .env.example .env
```

Замените `DJANGO_SECRET_KEY` в `.env` на случайное значение длиной не менее 32 символов. Для локального HTTP-запуска оставьте `DJANGO_SECURE_COOKIES=false`; в production за HTTPS установите `true`.

```bash
docker compose up --build
```

После запуска:

- веб-приложение и API на одном origin: <http://localhost:8080>
- health-проверка: <http://localhost:8080/api/v1/health/>
- Swagger UI: <http://localhost:8080/api/v1/docs/>
- OpenAPI-схема: <http://localhost:8080/api/v1/schema/>
- Django admin: <http://localhost:8080/admin/>

При старте контейнер `backend` применяет миграции и собирает статику в общий volume, который отдаёт Nginx. PostgreSQL хранит данные в volume `postgres_data`.

Создать суперпользователя для Django admin:

```bash
docker compose exec backend python manage.py createsuperuser
```

Первый администратор создаётся через `createsuperuser` (ему проставляется роль `admin`). Дальше администратор входит во фронтенд на `/login` и управляет сотрудниками в разделе «Пользователи».

Для генерации Telegram-приглашений задайте в `.env` имя бота без `@` (`TELEGRAM_BOT_USERNAME`) и при необходимости срок жизни ссылки в часах (`TELEGRAM_INVITE_TTL_HOURS`, по умолчанию `24`). Ссылка вида `https://t.me/<bot>?start=<token>` одноразовая; в БД хранится только SHA-256 хеш токена. Погашение приглашения (`start`-payload от Telegram) выполняет серверная интеграция бота на следующем этапе; слой `apps.users.application.telegram` уже предоставляет атомарную операцию привязки.

Остановить стек:

```bash
docker compose down
```

## Локальная разработка

### Backend

Поднимите PostgreSQL (можно только сервис `db` из Compose):

```bash
docker compose up -d db
```

Параметры подключения к локальной БД должны совпадать с `.env` (по умолчанию `POSTGRES_HOST=db`; для запуска на хосте используйте `POSTGRES_HOST=localhost` и опубликованный порт 5432). В `.env.example` порт базы наружу не проброшен — для локального запуска без Docker поднимите PostgreSQL самостоятельно или добавьте проброс порта в `docker-compose.yml`.

```bash
cd backend
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

По умолчанию `manage.py` использует `config.settings.local`. Для production-настроек задайте `DJANGO_SETTINGS_MODULE=config.settings.production` и переменные окружения из `.env.example`.

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

Dev-сервер Vite доступен на <http://localhost:5173> и проксирует `/api` и `/admin` на `http://localhost:8000`.

## Проверки качества

### Backend

```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy apps common config tests
uv run pytest
uv run python manage.py makemigrations --check --dry-run
```

Тесты используют PostgreSQL (`config.settings.test` читает `POSTGRES_*` из окружения). В CI поднимается сервис `postgres:18-alpine`.

### Frontend

```bash
cd frontend
npm run type-check
npm run test:run
npm run build
npm run test:e2e   # требует установленных браузеров Playwright: npx playwright install chromium
```

## Переменные окружения

| Переменная | Назначение | По умолчанию |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Модуль настроек Django | `config.settings.local` для `manage.py`, `config.settings.production` в Docker |
| `DJANGO_SECRET_KEY` | Секретный ключ Django (в production обязателен, от 32 символов) | — |
| `DJANGO_DEBUG` | Режим отладки | `true` в local, `false` в production |
| `DJANGO_ALLOWED_HOSTS` | Разрешённые Host через запятую | `localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Доверенные origin для CSRF через запятую | пусто |
| `DJANGO_SECURE_COOKIES` | Флаги `Secure` для session/CSRF cookie | `true` в production, `false` в local |
| `COMPANY_TIMEZONE` | Часовой пояс компании для отображения дат | `Europe/Moscow` |
| `TELEGRAM_BOT_USERNAME` | Имя Telegram-бота для диплинков без `@` | пусто |
| `TELEGRAM_INVITE_TTL_HOURS` | Срок жизни Telegram-приглашения, часы (целое > 0) | `24` |
| `POSTGRES_DB` | Имя базы данных | `repair_pc` |
| `POSTGRES_USER` | Пользователь PostgreSQL | `repair_pc` |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | пусто |
| `POSTGRES_HOST` | Хост PostgreSQL | `localhost` (в Compose — `db`) |
| `POSTGRES_PORT` | Порт PostgreSQL | `5432` |
| `DB_CONN_MAX_AGE` | Время жизни соединения с БД, сек | `60` |
| `DJANGO_LOG_LEVEL` | Уровень логирования | `INFO` |
| `VITE_COMPANY_TIMEZONE` | Необязательный часовой пояс отображения дат на фронтенде (подставляется при сборке Vite) | `Europe/Moscow` |

Секреты в репозиторий не коммитятся; `.env` добавлен в `.gitignore`.

## API этапа 2

Все маршруты имеют префикс `/api/v1/` и возвращают данные в конверте `{"data": ...}` (кроме ответов `204`). Изменяющие запросы требуют CSRF-cookie и заголовок `X-CSRFToken`.

| Метод и маршрут | Доступ | Назначение |
|---|---|---|
| `GET /auth/csrf/` | без аутентификации | Выдаёт CSRF-cookie (`204`) |
| `POST /auth/login/` | без аутентификации | Вход по email и паролю, создаёт сессию |
| `POST /auth/logout/` | аутентифицированный | Выход, завершает сессию (`204`) |
| `GET /auth/me/` | аутентифицированный | Текущий пользователь и его роль |
| `GET /users/` | `admin` | Список пользователей: `page`, `page_size`, `search`, `role`, `is_active`, `ordering` |
| `POST /users/` | `admin` | Создание пользователя |
| `GET /users/{id}/` | `admin` | Карточка пользователя |
| `PATCH /users/{id}/` | `admin` | Изменение ФИО, роли и активности; последний активный администратор защищён ответом `409` |
| `POST /users/{id}/telegram-invite/` | `admin` | Новая одноразовая ссылка приглашения Telegram; предыдущие активные ссылки отзываются |
| `DELETE /users/{id}/telegram-link/` | `admin` | Отвязка Telegram (`204`) |

Для Telegram-приглашений используется `TELEGRAM_BOT_USERNAME` и `TELEGRAM_INVITE_TTL_HOURS`. Если имя бота не задано, генерация ссылки возвращает `503` с кодом `telegram_not_configured`. Сырой токен возвращается только в ответе на создание приглашения и не сохраняется в БД.

## Принятые технические решения этапа 2

- Роли пользователей: `admin`, `manager`, `executor`. Управление пользователями и Telegram-приглашения доступны только роли `admin`; проверка прав выполняется на сервере (`IsAdminRole`).
- Сессионная аутентификация и CSRF сохраняют подход этапа 1: cookie `sessionid` — `HttpOnly`, `SameSite=Lax`, `Secure` по настройке `DJANGO_SECURE_COOKIES`; CSRF-cookie доступна фронтенду для заголовка `X-CSRFToken`.
- Нельзя снять роль администратора или заблокировать последнего активного администратора: операция выполняется в транзакции с `select_for_update` и возвращает `409` с кодом `last_admin_protected`.
- Telegram-приглашение — случайный токен `secrets.token_urlsafe(32)`; в БД хранится только SHA-256 хеш (`TelegramInvite.token_hash`). При создании нового приглашения прежние активные отзываются. Погашение и привязка `telegram_id` выполняются атомарно в транзакции с блокировкой строк; уникальность Telegram ID обеспечивается ограничением БД. Конфликт ID не расходует приглашение.
- Восстановление пароля по email на этом этапе не реализовано; проектирование модели и сценария — в [`docs/password-reset.md`](docs/password-reset.md).
- Фронтенд: Pinia-стор аутентификации, guard'ы Vue Router (`requiresAuth`, `requiresAdmin`), меню по ролям, страница `/users` с серверной пагинацией, фильтрами, диалогами создания/редактирования, генерацией ссылки-приглашения и подтверждаемой отвязкой Telegram.

## Принятые технические решения этапа 1

- API под префиксом `/api/v1/`, успешные ответы в конверте `{"data": ...}`, списки — с `meta.pagination`, ошибки — в `{"error": {"code", "message", "details"}}`.
- Аутентификация — Django Session Authentication с CSRF. Кастомная реализация Session Authentication возвращает `401` (с `WWW-Authenticate: Session`) для анонимных запросов вместо стандартного `403` DRF; ошибки и пагинация централизованы в `backend/common/api/`.
- Время хранится и передаётся в UTC (`USE_TZ=True`, `TIME_ZONE=UTC`); `COMPANY_TIMEZONE` зарезервирован для отображения на фронтенде и в боте.
- Кастомная модель пользователя `users.User` с ролями `admin` / `manager` / `executor` создана до первой миграции; слой `infrastructure` содержит модели и миграции, `domain` — правила и перечисления.
- Слои и границы модулей: `backend/apps/<module>/{domain,application,infrastructure,presentation}`; другие модули обращаются только к публичному интерфейсу модуля.
- Внешний вид: дизайн-токены из `frontend/AGENTS.md` в `frontend/src/styles/main.css`, шрифты DM Sans / Manrope, PrimeVue с кастомным preset, иконки `lucide-vue-next`.
- TypeScript зафиксирован на `~6.0.3`: актуальная на момент этапа версия `vue-tsc` несовместима с TypeScript 7. PrimeVue зафиксирован на ветке 4.x (MIT) из-за смены лицензирования в 5.x.
- Бэкенд-зависимости ставятся через `uv` и зафиксированы в `backend/uv.lock`; фронтенд — через `npm ci` по `frontend/package-lock.json`.

## CI

`.github/workflows/ci.yml` выполняет для backend ruff, mypy, pytest против PostgreSQL 18 и проверку миграций, для frontend — type-check, Vitest и production-сборку, а также сборку Docker-образов.
