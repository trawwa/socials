# Socials

Небольшая веб-социальная сеть на Python, aiohttp и PostgreSQL. Проект сейчас представляет собой учебный MVP с серверным рендерингом HTML, авторизацией по сессии и базовыми социальными функциями.

> **Статус:** основные сценарии MVP реализованы и покрыты unit/integration-тестами. Проект пока не готов к публичному production-развёртыванию: отсутствуют контейнер приложения, CSRF-защита, полноценные миграции и production hardening.

## Возможности

- Регистрация пользователей и вход по email/паролю.
- Хеширование паролей с помощью scrypt.
- Зашифрованные cookie-сессии.
- Профиль пользователя и загрузка аватара (JPEG, PNG, GIF, WebP; до 5 MiB).
- Публикация текстовых постов и персональная стена (последние 20 записей).
- Каталог пользователей, поиск и добавление друзей.
- Личные сообщения: Inbox и Outbox.
- Адаптивный интерфейс на Bulma и шаблонах Jinja2.

## Стек

- Python 3.11 (версия, используемая в CI).
- aiohttp, aiohttp-session, aiohttp-jinja2, Jinja2.
- PostgreSQL 16, asyncpg.
- Bulma 1.0.4 и Inter подключаются из CDN.

## Структура репозитория

```text
.
├── app/server_aiohttp/
│   ├── handlers/       # HTTP views
│   └── routes/         # регистрация маршрутов
├── config/             # настройки приложения из переменных окружения
├── models/             # модели и schema.sql
├── static/             # статика и загруженные аватары
├── templates/          # Jinja2 templates
├── tests/              # unit и integration tests
├── utils/              # PostgreSQL pool и session storage
├── docker-compose.yml  # PostgreSQL для локальной разработки
├── main.py             # точка входа приложения
└── requirements.txt
```

## Требования

- Python 3.11 рекомендуется (именно он используется в GitHub Actions).
- Docker Engine и Docker Compose plugin — для запуска PostgreSQL контейнера.
- Git.

## Быстрый запуск локально

### 1. Получить код

```bash
git clone https://github.com/trawwa/socials.git
cd socials
```

### 2. Запустить PostgreSQL

Compose поднимает только базу данных, не веб-приложение:

```bash
docker compose up -d postgres
```

По умолчанию контейнер использует:
- БД: `social_network`
- Пользователь: `postgres`
- Пароль: `postgres`
- Порт хоста: `5432`

### 3. Создать виртуальное окружение и установить зависимости

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Настроить переменные окружения

Приложение читает переменные из окружения и из локального `.env` (если он создан). Для соответствия значениям PostgreSQL из Compose задайте:

```dotenv
ENVIRONMENT=development
DEBUG=true
HOST=127.0.0.1
PORT=8000

DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=social_network
DB_USER=postgres
DB_PASSWORD=postgres
DB_POOL_MIN=1
DB_POOL_MAX=4

SECRET_KEY=replace-with-a-long-random-secret
```

Сгенерировать случайный секрет можно так:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Не используйте приведённый пароль PostgreSQL и development-настройки в публичном окружении. Не коммитьте `.env` и реальные секреты.

### 5. Запустить приложение

```bash
python main.py
```

Откройте http://127.0.0.1:8000.

При старте приложение подключается к PostgreSQL и выполняет `models/schema.sql`. Сейчас это идемпотентная начальная схема, а не версионируемые миграции. Не рассчитывайте на неё как на механизм обновления уже существующей схемы между версиями.

### 6. Остановить PostgreSQL

```bash
docker compose down
```

Чтобы удалить также volume с данными (необратимо):

```bash
docker compose down -v
```

## Запуск на Android (Termux)

Проект можно запустить непосредственно на Android — без ПК и Docker. Для этого используется PostgreSQL и Python внутри Termux.

1. Установи Termux из F-Droid или официальных GitHub Releases: [termux/termux-app](https://github.com/termux/termux-app). Не смешивай сборки Termux и его дополнений из разных источников.
2. Открой Termux и выполни:

```bash
pkg install git -y
git clone https://github.com/trawwa/socials.git
cd socials
bash scripts/termux-socials.sh
```

При первом запуске скрипт автоматически обновит пакеты, установит Python, PostgreSQL и системные зависимости, создаст виртуальное окружение, установит Python-библиотеки, инициализирует локальную БД и сгенерирует секрет сессии. Затем запустит приложение и откроет браузер по адресу http://127.0.0.1:8000. Первый запуск может занять несколько минут из-за установки и сборки зависимостей.

**Запуск с иконки на домашнем экране (опционально):**

1. Установи дополнение [Termux:Widget](https://github.com/termux/termux-widget) из того же источника, что и Termux.
2. Один раз выполни из каталога проекта:

```bash
bash scripts/termux-socials.sh --install-widget
```

3. Добавь виджет Termux:Widget на домашний экран и выбери ярлык **Socials**. После этого запуск — одним нажатием.

Остановка сервера: нажми Ctrl+C в Termux. PostgreSQL и данные БД сохраняются между запусками. База хранится в приватном каталоге Termux; удаление данных приложения Termux может удалить и базу.

**Ограничения:** сервер привязан только к `127.0.0.1` и доступен браузеру на этом же телефоне. Это локальная dev-среда, не публичный хостинг. Скрипт рассчитан на актуальный Termux; установка нативных Python-зависимостей может зависеть от архитектуры и версии Python на устройстве. Проверка на физическом Android-устройстве ещё требуется.

## Тесты

Полный набор unit- и integration-тестов (PostgreSQL-тесты включаются только при `TEST_POSTGRES=1`):

```bash
TEST_POSTGRES=1 python -m unittest discover -s tests -v
```

Windows PowerShell:

```powershell
$env:TEST_POSTGRES = "1"
python -m unittest discover -s tests -v
```

Перед запуском integration-тестов поднимите PostgreSQL и задайте те же переменные `DB_*`, что указаны выше. Без `TEST_POSTGRES=1` тесты, требующие реальную БД, будут пропущены. CI использует PostgreSQL 16, Python 3.11 и включает этот флаг.

## Основные маршруты

| Метод | Путь | Назначение |
|---|---|---|
| GET/POST | `/signup` | Регистрация |
| GET/POST | `/login` | Вход |
| GET/POST | `/logout` | Выход (POST предпочтителен; GET пока также включён) |
| GET | `/` | Главная и персональная стена |
| GET | `/profile` | Профиль текущего пользователя |
| POST | `/profile/avatar` | Загрузка аватара |
| POST | `/posts` | Создание поста |
| GET/POST | `/friends` | Каталог/поиск и добавление друзей |
| GET/POST | `/messages` | Inbox/Outbox и отправка сообщений |

Большинство социальных маршрутов требуют активной сессии. Формы используют серверный HTML, а не отдельный публичный JSON API.

## Конфигурация

| Переменная | Назначение | Значение по умолчанию в приложении |
|---|---|---|
| `APP_NAME` | Имя приложения | `MyApp` |
| `DEBUG` | Флаг отладки | `false` |
| `ENVIRONMENT` | Окружение; в production запрещён placeholder secret | `production` |
| `HOST` | Адрес bind | `0.0.0.0` |
| `PORT` | Порт HTTP | `8000` |
| `DB_HOST` | PostgreSQL host | `localhost` |
| `DB_PORT` | PostgreSQL port | `5432` |
| `DB_NAME` | Имя БД | `myapp` |
| `DB_USER` | Пользователь БД | `postgres` |
| `DB_PASSWORD` | Пароль БД | пустая строка |
| `DB_POOL_MIN` | Минимум соединений | `5` |
| `DB_POOL_MAX` | Максимум соединений | `10` |
| `SECRET_KEY` | Секрет для шифрования сессий | небезопасный placeholder; production запуск с ним завершится ошибкой |

Обратите внимание: значения приложения по умолчанию для БД отличаются от значений PostgreSQL в `docker-compose.yml`. Для локального запуска явно задайте `DB_NAME`, `DB_USER` и `DB_PASSWORD`.

## Текущие ограничения и безопасность

- Нет Dockerfile и контейнера приложения; Compose поднимает только PostgreSQL.
- Нет CSRF-токенов/проверки Origin для изменяющих состояние HTML-форм. Не публикуйте приложение в интернет до реализации защиты.
- `/logout` принимает GET и POST; безопаснее оставить только POST после добавления CSRF-защиты.
- Secure cookie / HTTPS reverse proxy / HSTS и production headers требуют отдельной настройки и проверки.
- Схема БД применяется при старте через `CREATE TABLE IF NOT EXISTS`; версионирования миграций нет.
- Аватары проверяются по MIME и сигнатуре, но серверная декодировка/перекодировка изображения и лимиты размеров в пикселях не реализованы.
- Bulma и Inter загружаются с CDN; без внешнего доступа оформление может деградировать.
- Rate limiting, аудит действий, восстановление пароля, подтверждение email, блокировки пользователей и модерация пока не реализованы.

См. [TODO.md](TODO.md) — актуальный backlog и порядок следующих работ.

## Вклад в проект

1. Создайте отдельную feature-ветку.
2. Добавьте или обновите тесты для поведения, которое меняете.
3. Запустите `python -m unittest discover -s tests -v`.
4. Откройте Pull Request в `main` и дождитесь прохождения GitHub Actions.

## Лицензия

См. [LICENSE](LICENSE).
