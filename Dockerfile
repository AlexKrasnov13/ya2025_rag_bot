# Образ для FastAPI-бота. Ollama едет отдельным контейнером в docker-compose.
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/root/.cache/huggingface \
    PYTHONPATH=/app

# Минимум системных пакетов: curl нужен для entrypoint (опрос ollama),
# build-essential — на случай, если pip потянет что-то с C-сборкой.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       curl \
       build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
# CPU-only сборка torch заметно меньше (~150 MB против ~1 GB с CUDA-runtime).
# extra-index-url берёт CPU-wheel, если он доступен под платформу образа,
# и тихо фолбэчится на pypi, если нет (например, на arm64 без CPU-wheel).
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

# Только то, что нужно в рантайме.
COPY app ./app
COPY scripts ./scripts
COPY knowledge_base ./knowledge_base
COPY terms_map.json ./
COPY entrypoint.sh ./

RUN chmod +x entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
