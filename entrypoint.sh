#!/usr/bin/env bash
set -euo pipefail

echo "[entrypoint] Стартую RAG-бота."
echo "[entrypoint] OLLAMA_BASE_URL=${OLLAMA_BASE_URL:-http://localhost:11434}"
echo "[entrypoint] OLLAMA_MODEL=${OLLAMA_MODEL:-qwen2.5:7b-instruct}"

# 1. Ждём, пока Ollama поднимется. В compose стоит depends_on, но
#    healthcheck я в нём не настраивал — поэтому ждём руками.
echo "[entrypoint] Жду Ollama..."
for i in $(seq 1 60); do
    if curl -sf "${OLLAMA_BASE_URL}/api/version" >/dev/null; then
        echo "[entrypoint] Ollama отвечает."
        break
    fi
    sleep 2
    if [ "$i" -eq 60 ]; then
        echo "[entrypoint] Ollama не поднялась за 120 секунд, выхожу." >&2
        exit 1
    fi
done

# 2. Если нужной модели ещё нет — тянем её.
if curl -sf "${OLLAMA_BASE_URL}/api/tags" | grep -q "\"${OLLAMA_MODEL}\""; then
    echo "[entrypoint] Модель ${OLLAMA_MODEL} уже на месте."
else
    echo "[entrypoint] Скачиваю модель ${OLLAMA_MODEL} (это надолго)..."
    curl -fsS -X POST "${OLLAMA_BASE_URL}/api/pull" \
        -d "{\"name\": \"${OLLAMA_MODEL}\"}" \
        | tail -n 3
fi

# 3. Если индекса нет в volume — собираем. На повторных запусках
#    индекс уже лежит и шаг пропускается.
if [ ! -f /app/app/index/index.faiss ]; then
    echo "[entrypoint] FAISS-индекс не найден, собираю из knowledge_base/..."
    python scripts/build_index.py
else
    echo "[entrypoint] FAISS-индекс уже собран, пропускаю."
fi

# 4. Поднимаем API.
echo "[entrypoint] Запускаю uvicorn на ${API_HOST:-0.0.0.0}:${API_PORT:-8000}."
exec uvicorn app.main:app \
    --host "${API_HOST:-0.0.0.0}" \
    --port "${API_PORT:-8000}"
