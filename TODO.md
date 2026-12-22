# TODO — Socials

Последняя актуализация: 2026-12-22. Backlog синхронизирован с Jira roadmap Socials 2027 (эпики MAIN-850—MAIN-853).

Обозначения:
- [x] реализовано в коде и/или проверено тестами;
- [ ] не реализовано; ссылка ведёт на запланированную задачу Jira;
- [!] риск, который необходимо закрыть до публичного запуска.

Важно: наличие задачи в Jira означает план работ, а не реализацию. Чекбоксы отмечаются только после изменения кода и проверки результата.

## 1. Реализовано: MVP

- [x] Базовое приложение на aiohttp.
- [x] PostgreSQL и asyncpg connection pool.
- [x] Начальная SQL-схема пользователей, постов, друзей и сообщений.
- [x] Регистрация, вход, выход и сессии с шифрованием cookie.
- [x] Хеширование паролей через scrypt.
- [x] Профиль и загрузка аватара.
- [x] Создание текстовых постов и персональная стена.
- [x] Каталог пользователей, поиск и добавление друзей.
- [x] Личные сообщения: Inbox и Outbox.
- [x] HTTP handlers и централизованная регистрация routes.
- [x] Общий Jinja2 base template.
- [x] Адаптивный UI на Bulma.
- [x] Unit- и PostgreSQL integration-тесты в GitHub Actions.
- [x] Android/Termux bootstrap-скрипт и опциональный ярлык Termux:Widget (PR #14).

## 2. Roadmap 2027 — задачи, синхронизированные с Jira

### Q1 — Безопасность и техническая надёжность (эпик MAIN-850)

- [ ] CSRF-защита, безопасные cookie flags и POST-only logout — [MAIN-854](https://homedd.atlassian.net/browse/MAIN-854).
- [ ] Rate limiting для auth и чувствительных операций — [MAIN-855](https://homedd.atlassian.net/browse/MAIN-855).
- [ ] Единая конфигурация, .env.example, версионируемые миграции и runtime-тесты PostgreSQL — [MAIN-856](https://homedd.atlassian.net/browse/MAIN-856).
- [ ] Валидация пользовательского ввода и whitelist динамических SQL identifiers в legacy UserCollection — [MAIN-866](https://homedd.atlassian.net/browse/MAIN-866).
- [ ] Security headers и тесты изоляции данных между пользователями — [MAIN-867](https://homedd.atlassian.net/browse/MAIN-867).
- [ ] Закрепить зависимости, добавить lint/format и статические проверки CI — [MAIN-868](https://homedd.atlassian.net/browse/MAIN-868).
- [ ] Проверить Termux bootstrap на физическом Nothing Phone 3a — [MAIN-869](https://homedd.atlassian.net/browse/MAIN-869).

### Q2 — Полноценная социальная лента (эпик MAIN-851)

- [ ] Комментарии к постам — [MAIN-857](https://homedd.atlassian.net/browse/MAIN-857).
- [ ] Реакции на посты и комментарии — [MAIN-858](https://homedd.atlassian.net/browse/MAIN-858).
- [ ] Лента друзей, стабильная сортировка и пагинация — [MAIN-859](https://homedd.atlassian.net/browse/MAIN-859).
- [ ] Редактирование и удаление собственных постов — [MAIN-870](https://homedd.atlassian.net/browse/MAIN-870).
- [ ] Двусторонние дружеские запросы, принятие/отклонение и удаление из друзей — [MAIN-871](https://homedd.atlassian.net/browse/MAIN-871).
- [ ] Непрочитанные сообщения, удаление и пагинация Inbox/Outbox — [MAIN-872](https://homedd.atlassian.net/browse/MAIN-872).
- [ ] Восстановление пароля и подтверждение email — [MAIN-879](https://homedd.atlassian.net/browse/MAIN-879).

### Q3 — Мобильный UX и медиа (эпик MAIN-852)

- [ ] Mobile-first аудит и адаптация основных страниц — [MAIN-860](https://homedd.atlassian.net/browse/MAIN-860).
- [ ] PWA manifest, service worker и установка на телефон — [MAIN-861](https://homedd.atlassian.net/browse/MAIN-861).
- [ ] Безопасная декодировка/перекодировка аватаров и лимиты размера/пикселей — [MAIN-862](https://homedd.atlassian.net/browse/MAIN-862).
- [ ] Редактирование профиля и управление данными аккаунта — [MAIN-873](https://homedd.atlassian.net/browse/MAIN-873).
- [ ] API contract / OpenAPI для реально существующих endpoints — [MAIN-874](https://homedd.atlassian.net/browse/MAIN-874).
- [ ] Полные HTTP integration tests основных пользовательских сценариев — [MAIN-875](https://homedd.atlassian.net/browse/MAIN-875).

### Q4 — Публичный запуск и эксплуатация (эпик MAIN-853)

- [ ] Dockerfile приложения, production Compose, reverse proxy и rollback — [MAIN-863](https://homedd.atlassian.net/browse/MAIN-863).
- [ ] Структурные логи, health/readiness, метрики — [MAIN-864](https://homedd.atlassian.net/browse/MAIN-864).
- [ ] Backup/restore, политика хранения и удаления данных, базовая модерация — [MAIN-865](https://homedd.atlassian.net/browse/MAIN-865).
- [ ] Раздельные staging/production окружения и секреты — [MAIN-876](https://homedd.atlassian.net/browse/MAIN-876).
- [ ] Алерты, сбор ошибок и runbook диагностики — [MAIN-877](https://homedd.atlassian.net/browse/MAIN-877).
- [ ] Архитектурная документация, ADR, модель данных и пользовательские правила — [MAIN-878](https://homedd.atlassian.net/browse/MAIN-878).
- [ ] Блокировки пользователей и workflow жалоб — [MAIN-880](https://homedd.atlassian.net/browse/MAIN-880).

## 3. Известные риски и ограничения

- [!] CSRF-защита не обнаружена в просмотренных HTML POST handlers; до её реализации не публиковать приложение в интернете.
- [!] /logout пока принимает GET и POST; GET необходимо убрать после внедрения CSRF.
- [!] Cookie flags, HTTPS reverse proxy и production security headers требуют отдельной настройки и проверки.
- [!] Legacy UserCollection строит динамические имена SQL-полей из kwargs без whitelist; необходимо закрыть этот путь.
- [!] Проверка аватаров пока не выполняет полноценную серверную декодировку/перекодировку и не ограничивает число пикселей.
- [!] Конфигурация приложения и Compose исторически имеет разные DB defaults; привести их к одному контракту в MAIN-856.
- [!] Нет версионируемых миграций; schema.sql применяется при старте.
- [!] Нет Dockerfile приложения; Compose пока запускает только PostgreSQL.
- [!] Bulma и Inter загружаются с CDN; интерфейс зависит от внешней сети.
- [!] Termux script пока не прошёл подтверждённую end-to-end проверку на физическом Android; наличие успешного CI не доказывает совместимость нативных пакетов.

Положительные проверки:
- [x] Пароли хешируются scrypt с солью; сравнение выполняется через compare_digest.
- [x] SQL в основных моделях использует позиционные параметры asyncpg.
- [x] Секрет сессии-заглушка отклоняется в production.
- [x] Для загрузки аватара есть лимит размера, случайное имя файла и базовая проверка сигнатуры.
- [x] CI workflow использует Python 3.11 и PostgreSQL 16.

## 4. Отложено за пределы roadmap 2027

Эти пункты не потеряны, но не включены в обязательный объём 2027 года:

- [ ] WebSocket/realtime сообщения и push/in-app notifications — вернуться после завершения базовой ленты и оценки реальной потребности.
- [ ] Kubernetes manifests/Helm — только если появится масштаб/операционная необходимость после стабильного Docker deployment.
- [ ] Разделение handler/service/persistence слоёв — проводить точечно при росте сложности, не делать большой рефакторинг ради архитектурного шаблона.
- [ ] Переход на FastAPI — не планировать без конкретной причины; текущий aiohttp стек остаётся основным.
- [ ] MkDocs/отдельный docs site — рассмотреть после стабилизации архитектурной документации.
- [ ] Уход от CDN к локальной статике — отдельное улучшение, если автономность/приватность/надёжность интерфейса станет приоритетом.

## 5. Как поддерживать синхронизацию

- Jira — источник планирования, сроков, приоритетов и статусов выполнения.
- Этот TODO — обзорный backlog и карта соответствия задачам Jira.
- Не отмечать пункт [x] до фактической реализации и проверки.
- При изменении scope сначала обновить Jira, затем синхронизировать этот файл.
- Текущий roadmap не означает, что все задачи уже включены в спринты или начаты.
