# Проектная работа: RAG-бот для QuantumForge Software

> Студент: Krasnov A.
> Ветка: `rag` → PR в `master`

## Кейс компании

QuantumForge Software — финско-эстонская SaaS-компания (Digital Twin для промышленности).
Проблема: разрозненная база знаний (≈18k MD, ≈3k Confluence, ≈250 PDF), сотрудники
тратят до 4 ч/нед на поиск. Цель — RAG-бот для быстрых, точных и безопасных ответов
на основе корпоративной базы.

---

## Задание 1. Исследование моделей и инфраструктуры

См. [`docs/research.md`](docs/research.md).

**Краткий вывод:**

- LLM: локальная Ollama (`qwen2.5:7b-instruct` / `saiga`) — конфиденциальность + бесплатно.
- Эмбеддинги: `intfloat/multilingual-e5-base` (локально, ru/en, 768d).
- Векторная БД: **FAISS** (in-process, без сетевых вызовов, простота поддержки).

---

## Задание 2. Подготовка базы знаний

- Источник: [ru.naruto.fandom.com](https://naruto.fandom.com/ru/wiki/) (русскоязычный фандом).
- Скрипты: [`scripts/scrape_fandom.py`](scripts/scrape_fandom.py),
  [`scripts/anonymize.py`](scripts/anonymize.py).
- Словарь замен: [`terms_map.json`](terms_map.json).
- Папка с корпусом: [`knowledge_base/`](knowledge_base/) — 30+ документов.

_Заполняется по итогам шага._

---

## Задание 3. Векторный индекс

- Модель эмбеддингов: `intfloat/multilingual-e5-base` (768d, MIT, HuggingFace).
- Чанкинг: `RecursiveCharacterTextSplitter`, 800 символов / 100 overlap.
- Индекс: FAISS `IndexFlatIP` (cosine), сохраняется в `app/index/`.
- Скрипт: [`scripts/build_index.py`](scripts/build_index.py).

_Метрики (число чанков, время) — после прогона._

---

## Задание 4. RAG-пайплайн

- Модуль: [`app/rag.py`](app/rag.py).
- Few-shot: примеры из реальной базы.
- Chain-of-Thought: system-prompt с явным указанием на пошаговое размышление.
- Интерфейсы: FastAPI (`POST /ask`) + CLI REPL.

---

## Задание 5. Защита и демонстрация

- Слои защиты: pre-prompt, sanitize чанков, post-check.
- Provoking-файл: `knowledge_base/_evil.md`.
- 10 диалогов: `screenshots/` (5 успешных + 5 «не знаю»/отфильтрованных).

---

## Запуск

```bash
docker compose up --build
```

Подробнее — в [README.md](README.md).