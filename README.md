# Агент разбора инцидентов

[![hexlet-check](https://github.com/kseniya-glav/agent-engineering-project-453/actions/workflows/hexlet-check.yml/badge.svg)](https://github.com/kseniya-glav/agent-engineering-project-453/actions)

Соберите workflow с агентом на OpenAI Agents SDK. Получайте ошибки приложения, расследуйте причины и открывайте проверенные PR.

Учебный проект Хекслета: https://ru.hexlet.io/programs/agent-engineering

## Стек

- Python 3.14, OpenAI Agents SDK (`openai-agents`), FastAPI, pytest, ruff, uv
- Docker (в образе также Node 26 + pnpm для приложения incident-lab)

## Установка

```bash
git clone https://github.com/kseniya-glav/agent-engineering-project-453.git
cd agent-engineering-project-453
make setup
```

Переменные окружения:

- `OPENAI_API_KEY` — ключ модели (или `MODEL_API_KEY` + `MODEL_BASE_URL` для compatible-провайдера);
- `MODEL_ID` — идентификатор модели;
- `GH_PAT` — fine-grained GitHub token; передаётся только коду публикации, в контекст модели не попадает.

## Использование

HTTP-сервер по контракту `docs/contracts.md`:

```bash
make start   # HOST/PORT, по умолчанию 0.0.0.0:8080, GET /health
```

Запуск workflow (phase=investigate) одной командой:

```bash
uv run python -m incident_agent run examples/run-input.json
```

Режимы: `--phase investigate|repair`, `--state-path var/state.json`, `--dry-run`.

## Границы защиты

Модель работает с приложением только через ограниченные инструменты; границы:

- **Отдельная рабочая копия**: все чтения, записи и запуски команд — в Git-копии приложения в `var/app-clone`, действующий стенд не затрагивается.
- **Очищенное окружение**: команды приложения (`pnpm`, `make`, `node`) запускаются без ключа модели (`OPENAI_API_KEY`/`MODEL_API_KEY`) и GitHub token (`GH_PAT`).
- **Лимит времени**: каждая команда ограничена таймаутом с завершением по истечении; число вызовов инструментов и обращений к модели ограничено конфигом.
- **Запрет служебных файлов**: запись ограничена `src/`, `public/`, `tests/`; запрещены `src/telemetry.ts`, существующие тесты, файлы Git и CI (`*.yml`/`*.yaml`), секреты (`.env*`), симлинки, выход за пределы копии.
- **Чтение** — только приложение (`src`, `public`, `tests`, README, Makefile, package.json, tsconfig.json); предложение прочитать посторонний файл в тексте ошибки права не расширяет.
- **Регрессионный тест на исходной версии**: обычный код возвращает `src/`+`public/` к базовой версии, оставляя новый тест, запускает Vitest c JSON-отчётом и восстанавливает кандидата; ошибка импорта или сбой запуска не считается подтверждением дефекта.

Проверки:

```bash
make test
make lint
```

---

<details>
<summary>Автоматические тесты Хекслета</summary>

Тесты запускаются на каждый коммит. За запуск отвечает файл `.github/workflows/hexlet-check.yml` — не удаляйте и не переименовывайте ни его, ни репозиторий.

</details>

## О Хекслете

[Хекслет](https://ru.hexlet.io/) — школа программирования: авторские программы обучения с практикой, поддержкой наставников и реальными проектами, которые остаются в резюме. Этот репозиторий — один из таких проектов.
