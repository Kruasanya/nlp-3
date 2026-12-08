# BMW QA-ассистент

Учебный проект по заданию из `task.md`. Тема: BMW 1-й–5-й серий с 2018 года по дату сбора материалов.

**Корпус: 634 страницы и 557 фрагментов. Подготовлены два варианта бенчмарка:** [balanced-v1](benchmark/balanced_v1/README.md) — 131 dev / 50 новых test, все пять серий в обеих частях; [v2](benchmark/v2/README.md) — прежний вариант с 81 dev / 50 test и отложенными семействами публикаций. Для дальнейшей настройки используется balanced-v1. В каждом его тестовом датасете по два основных вопроса на каждую серию. Исходный RAG и его пилот сохранены; реальные тестовые прогоны новых вариантов не выполнялись.

## Документы проекта

- [Ближайшие работы](plans.md)
- [Диагностический прогон и ошибки первого RAG](experiments/pilot_vector_v1/REPORT.md)
- [План](PLAN.md)
- [Журнал работ](WORK_LOG.md)
- [Принятые решения по данным](docs/DATA_REQUIREMENTS.md)
- [Описание домена и фактического покрытия](docs/DOMAIN.md)
- [Реестр источников](docs/SOURCE_REGISTRY.md)
- [Отчёт о проверке данных](docs/DATA_QUALITY.md)
- [Второй вариант: все пять серий в dev и test](benchmark/balanced_v1/README.md)
- [50 новых тестовых вопросов с эталонами](benchmark/balanced_v1/test/questions.md)
- [Правила оценки второго варианта](benchmark/balanced_v1/EVALUATION.md)
- [Первый вариант v2: отложенные публикации](benchmark/v2/README.md)
- [Проверка всех вопросов и разделение](benchmark/v2/REVIEW_REPORT.md)
- [Исходный пилот v1](benchmark/README.md)
- [Метрики и протокол оценки v2](benchmark/v2/EVALUATION.md)
- [Архитектура первого RAG](docs/RAG_ARCHITECTURE.md)
- [Команды для согласования запуска](docs/RAG_RUNBOOK.md)
- [Результат первого офлайн-запуска](docs/RAG_OFFLINE_CHECK.md)
- [Результат построения индекса](docs/VECTOR_INDEX_BUILD.md)
- [Проверка одного поискового запроса](docs/SEARCH_SMOKE_CHECK.md)
- [Первый полный ответ RAG](docs/RAG_ANSWER_SMOKE_CHECK.md)
- [Запуск интерфейса Streamlit](docs/STREAMLIT_START.md)

## Первый RAG — подготовленный код

- `bmw_qa/` — конфигурация, локальный клиент Ollama, индекс, поиск, генерация и CLI.
- `configs/rag_vector.json` — стартовые параметры Qwen3-8B / BGE-M3.
- `app.py` — Streamlit-форма, ответ, подтверждающие фрагменты и PDF.
- `tests/` — 38 офлайн-тестов RAG, обоих вариантов разделения, продолжения прогонов и подсчёта метрик, успешно выполнены.
- `requirements-rag.txt` — установленные зависимости; точный снимок — `requirements-rag.lock.txt`.

Индекс создан в `indexes/vector/`; диагностический прогон выявил потери подтверждений при сборке контекста, ошибку сравнения и пропущенное уточнение. Качество на независимом тесте пока неизвестно. Импорт пакета не запускает моделей, индексации или фоновых задач. Следующие команды запуска приведены отдельно в runbook и требуют согласования.

## Где лежат данные

| Путь | Содержимое |
| --- | --- |
| `data/sources.json` | Исходный список статей BMW и метаданные |
| `data/source_pages/` | Оригинальный HTML |
| `data/raw/official/` | Оригинальные PDF BMW |
| `data/raw/generated/` | PDF, созданные из HTML; часть хранится только как альтернативная копия |
| `data/manifest.json` | Все принятые и альтернативные представления, хеши, решения о включении, ошибки загрузки |
| `data/registry.json` | Документы, включённые в корпус, и показатели извлечения |
| `data/processed/articles/` | Основной текст HTML-статей и таблицы |
| `data/processed/ocr/` | Результаты локального OCR с координатами и уверенностью распознавания |
| `data/processed/text/` | Текст по документам; страницы разделены символом form feed |
| `data/processed/pages.jsonl` | Страницы с источниками, метаданными, способом извлечения и текстом |
| `data/processed/chunks.jsonl` | Фрагменты для последующего поиска со ссылками на родительские страницы |
| `data/processed/stats.json` | Итоговые счётчики |

Наличие файла в `data/raw/generated` не означает, что он включён в поиск: проверять `included` в manifest. Оригинальные документы сохраняются без изменения. Номера страниц в данных — физические номера PDF от 1.

## Воспроизведение этапа данных

Нужны Python 3.9+, Poppler (`pdfinfo`, `pdftotext`, `pdftoppm`). Для HTML и генерации PDF:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-data.txt
.venv/bin/python scripts/collect_corpus.py
python3 scripts/prepare_corpus.py
```

Для PDF без текстового слоя на macOS нужен Swift / Command Line Tools. OCR выполняется локально через Apple Vision, без внешнего API:

```bash
python3 scripts/run_ocr.py
python3 scripts/prepare_corpus.py
python3 scripts/audit_data.py
```

При отсутствии сетевого доступа HTML-PDF и manifest можно пересобрать из имеющихся файлов:

```bash
.venv/bin/python scripts/collect_corpus.py --offline
python3 scripts/prepare_corpus.py
python3 scripts/audit_data.py
```

Коллектор использует четыре потока и пропускает уже загруженные файлы. Сбой отдельного вложения записывается в manifest; такой файл не включается в корпус. На Linux для генерации HTML-PDF нужен DejaVu Sans; при необходимости указать каталог шрифтов через `BMW_FONT_DIR`. OCR-скрипт рассчитан на macOS; сохранённые результаты OCR можно использовать на любой платформе.

OCR-таблицы с непроверенной структурой сохранены для дальнейшей работы, но исключены из основного набора фрагментов для поиска. Это отражено в `retrieval_eligible` и `quality_flags`; подробности — в отчёте о качестве.

## Воспроизводимая оценка

Доступны `benchmark/v2/` и `benchmark/balanced_v1/`; вариант выбирается параметром `--benchmark`. Для подготовки новых dev-экспериментов используется balanced-v1. 28 проверок исходного v2 сохранены, второй вариант проходит 29 проверок. Корпус и исходный пилот остаются неизменными. Новый код не изменяет первый RAG и не запускает модели при импорте.

- `scripts/build_benchmark_v2.py` — воспроизводимая сборка версии с защитой от перезаписи отличающихся данных.
- `scripts/validate_benchmark_v2.py` — целостность, источники, числовые эталоны, арифметика, dev/test и вспомогательный поиск для новых отказов.
- `scripts/run_evaluation.py` — общий запуск вопросов с сохранением результатов и продолжением после сбоя; пока зарегистрирован векторный RAG.
- `scripts/score_evaluation.py` — отдельные пакеты проверки и подсчёт метрик; пустые вердикты не создают оценок качества.
- `scripts/freeze_evaluation_systems.py` — фиксация финальных конфигураций перед test, без генерации и загрузки весов.

План запуска без моделей:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/run_evaluation.py --split test --dry-run
```

Тест покрывает отложенные материалы 1-й и 5-й серий, а не все пять серий. Подробные ограничения, команды и правила содержательной оценки — в `benchmark/v2/EVALUATION.md`. Реальные прогоны по v2 и LLM-судья на этапе подготовки не запускались.

## Выбор второго варианта

Для обычного сравнения систем в одной предметной области используйте balanced-v1. Все 131 предыдущий вопрос сохранены в dev; test состоит из 50 новых вопросов по всем пяти сериям. Разделены целевые факты, а общие PDF/публикации допускаются.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/validate_balanced_benchmark.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/run_evaluation.py --benchmark balanced_v1 --split test --dry-run
```

Существующий v2 доступен через --benchmark v2; это также прежнее значение по умолчанию для совместимости. После настройки на dev balanced-v1 его бывшие тестовые вопросы v2 нельзя использовать как независимый тест той же системы. Подробности: benchmark/balanced_v1/REVIEW_REPORT.md.
