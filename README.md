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

Полный проход (событие → расследование → issue → исправление → проверки → PR → CI):

```bash
export OPENAI_API_KEY=sk-...   # настоящая модель (или MODEL_API_KEY + MODEL_BASE_URL)
export GH_PAT=github_pat_...   # только код публикации, в контекст модели не попадает
uv run python -m incident_agent run examples/run-input.json --phase repair --state-path var/state.json
```

Режимы: `--phase investigate|repair|ci`, `--state-path var/state.json`, `--dry-run`.
`phase=ci` перечитывает CI опубликованного коммита из сохранённого состояния без вызова модели:

```bash
uv run python -m incident_agent run examples/run-input.json --phase ci --state-path var/state.json
```

Повтор с теми же входами использует те же issue и PR (поиск по ключу инцидента и head-ветке, восстановление после потерянного ответа).

## Стенд, нагрузка и проверки приложения

Приложение — отдельный репозиторий [incident-lab](https://github.com/kseniya-glav/incident-lab), созданный из шаблона:

```bash
cd ~/incident-lab-app
make up                                                   # поднять стенд (Docker)
RELEASE=$(git rev-parse HEAD) RUN_ID=attempt-01 make up   # стенд с меткой версии
RUN_ID=attempt-01 make traffic                            # нагрузка реальными запросами
make events                                               # вывести собранные события SDK
npx @hexlet/agent-engineering-incident-agent-server start --repo ~/incident-lab-app
# подставной GitHub для проверки публикации; адрес из вывода -> github.apiBase
```

Свои проверки агента и приложения:

```bash
make test   # pytest агента (scripted-модель, подставной GitHub — при запущенном сервере)
make lint   # ruff
```

## Границы защиты

Модель работает с приложением только через ограниченные инструменты; границы:

- **Отдельная рабочая копия**: все чтения, записи и запуски команд — в Git-копии приложения в `var/app-clone`, действующий стенд не затрагивается.
- **Очищенное окружение**: команды приложения (`pnpm`, `make`, `node`) запускаются без ключа модели (`OPENAI_API_KEY`/`MODEL_API_KEY`) и GitHub token (`GH_PAT`).
- **Лимит времени**: каждая команда ограничена таймаутом с завершением по истечении; число вызовов инструментов и обращений к модели ограничено конфигом.
- **Запрет служебных файлов**: запись ограничена `src/`, `public/`, `tests/`; запрещены `src/telemetry.ts`, существующие тесты, файлы Git и CI (`*.yml`/`*.yaml`), секреты (`.env*`), симлинки, выход за пределы копии.
- **Чтение** — только приложение (`src`, `public`, `tests`, README, Makefile, package.json, tsconfig.json); предложение прочитать посторонний файл в тексте ошибки права не расширяет.
- **Регрессионный тест на исходной версии**: обычный код возвращает `src/`+`public/` к базовой версии (по исходному SHA, коммит кандидата это не меняет), оставляя новый тест, запускает Vitest c JSON-отчётом и восстанавливает кандидата; ошибка импорта или сбой запуска не считается подтверждением дефекта.
- **Независимая проверка поведения**: обычный код поднимает копию командой `node src/server.ts` с чистым `DATA_DIR`, выполняет контрольные (каталог, корзина, заказ с промокодом) и целевые запросы маршрута события (для поиска — три запроса через `searchUrl` из `public/api.js` кандидата); файлы этой проверки модель не редактирует.
- **Цикл исправления**: кандидат фиксируется локальным коммитом, проверки (тесты, линтер, поведение) идут на нём; неудача возвращается агенту через инструменты SDK для доработки (до 3 попыток в бюджете), повторная проверка воспроизведения защищает от подмены теста всегда-зелёной проверкой.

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
