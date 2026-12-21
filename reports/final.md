# Финальный отчёт: полный проход workflow

> Событие приложения → ingest → investigate (issue) → repair (регрессионный тест,
> исправление, проверки) → публикация ветки и PR → CI.
> Прогон выполнен со скриптовой моделью (`provider=scripted`) и подставным GitHub;
> команда живого прогона с настоящей моделью — в README (раздел «Использование»).

## Что было исправлено

- **Дефект**: клиентская функция `searchUrl` в `public/api.js` строит URL с
  параметром `query=`, а сервер (`src/search.ts`) читает `q` — любой поиск падает
  с 500 `Missing required search parameter q`.
- **Исправление**: `searchUrl` строит `/api/search?q=...`; регрессионный тест
  `tests/regression-search.test.ts` связывает клиентское формирование URL с
  серверной обработкой и проверяет содержимое результата.
- **Incident key**: `0b2543149e669d747a57df23` (маршрут `/api/search`, тип `Error`,
  файл `src/search.ts`, функция `searchProducts`).

## Команды повторения

```bash
# 1. Стенд приложения (отдельный репозиторий) и подставной GitHub
cd ~/incident-lab-app && make up && RELEASE=$(git rev-parse HEAD) RUN_ID=attempt-01 make traffic
npx @hexlet/agent-engineering-incident-agent-server start --repo ~/incident-lab-app
#    -> адрес вида http://127.0.0.1:8090 подставить в github.apiBase

# 2. Полный проход агентом (investigate + repair + публикация)
cd ~/agent-engineering-project-453
export OPENAI_API_KEY=sk-...            # настоящая модель
export GH_PAT=github_pat_...            # только код публикации
uv run python -m incident_agent run examples/run-input.json --phase repair --state-path var/state.json

# 3. Дочитать результат CI позже, без вызова модели
uv run python -m incident_agent run examples/run-input.json --phase ci --state-path var/state.json

# 4. Тесты механики (scripted-модель + подставной GitHub)
make test
```

## Версии и SHA (прогон от 2026-12-22)

| Элемент | Значение |
| --- | --- |
| База приложения (baseSha) | `ef1cf9c5db7a066d46550cb0d8c0a08ac03fdc3b` |
| Дерево проверенного коммита (treeSha) | `8a196aea081c57215b6db463a61b07978e778ee3` |
| Опубликованный коммит | `27907416c4e80d2149dfc6a6b45b07c9d905aafb` |
| Ветка | `fix/0b2543149e66` |
| Issue | https://github.com/kseniya-glav/incident-lab/issues/5 |
| PR | https://github.com/kseniya-glav/incident-lab/pull/27 |
| CI | https://github.com/kseniya-glav/incident-lab/actions/runs/1 — `success` |
| Стоп | `PR_OPENED` |

Локальный проверенный коммит и опубликованный — одно и то же дерево (`treeSha`
совпадает, перенесено через Git Database API: blobs → tree → commit → ref).

## Журнал действий прохода

1. **ingest**: событие события поиска (`/api/search`) сгруппировано по ключу
   инцидента; evidence `event:d4813ffc...`.
2. **investigate** (scripted): `read_file src/search.ts`, `read_file public/api.js`
   → отчёт с фактами и гипотезой; свидетельства `source:src/search.ts:1-80:de427fdd371f`,
   `source:public/api.js:1-80:63edf61bf7e1`.
3. **repair, попытка 1**: `write_file tests/regression-search.test.ts`,
   `write_file public/api.js` (патч `q=`).
   - Регрессия на исходной версии: `failedOnBase=true`, `failedTests=1`,
     `runtimeErrors=0` (настоящая AssertionError Vitest, не ошибка импорта).
   - `make test` → 8 passed; `make lint` → passed.
   - Проверка поведения: чистый `DATA_DIR`, контрольные (каталог/корзина/промокод)
     и целевые (три запроса через `searchUrl` кандидата) — `passed=true`,
     `errors=0`, `successes=3`, `controlsPassed=true`.
4. **Публикация**: локальный коммит кандидата → blobs/tree/commit/ref в GitHub
   → PR #27 с `Closes #5`, `treeSha`, `baseSha`, разделами «Риски»,
   «Границы проверки», «Как отменить изменение».
5. **CI**: check-runs опубликованного коммита — `success` → стоп `PR_OPENED`.

## Разобранный отказ

**Сценарий**: попытка исправления, где модель записывает неформатированный тест
(одинарные кавычки — линтер приложения требует oxfmt-стиль с двойными).

- Регрессия на исходной версии проходит (`failedOnBase=true`), `make test`
  зелёный, но `make lint` падает: `Format issues found in tests/regression-search.test.ts`.
- Обычный код не публикует такой кандидат: статус `CHECKS_FAILED` после
  исчерпания попыток, а при наличии бюджета вывод линтера возвращается агенту
  через `initial_message` следующей попытки (`initial_message` содержит
  «make test / make lint failed with output: … Format issues found …»).
- Проверено тестами: `test_repair_retry_after_verification_feedback` (feedback
  → вторая попытка → `VERIFIED_LOCAL`) и
  `test_repair_checks_never_fixed_fails_with_journal` (3 неудачных попытки →
  `CHECKS_FAILED` с журналом `repair.attempts`, публикации нет).

## Повтор

Повторный проход с теми же входами использует те же issue (#5) и PR #27: поиск
по ключу инцидента и по head-ветке перед созданием; после потери ответа
(fault `POST /pulls` → 502) состояние GitHub сверяется и дубль не создаётся
(тест `test_lost_pr_response_recovers`).

## Ограничения этого прогона

- Модель скриптовая (`provider=scripted`): решения модели заданы сценарием, всё
  остальное (Git, Vitest, сервер, GitHub API) — настоящее. Живой прогон
  выполняется той же командой с `OPENAI_API_KEY`.
- Подставной GitHub хранит состояние в памяти: SHA/ссылки выше валидны для
  текущего экземпляра сервера.
- Слияние PR и наблюдение после выкладки — вне этого проекта.
