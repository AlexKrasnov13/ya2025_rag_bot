"""FastAPI-обёртка над RAG-пайплайном.

Эндпоинты:
    GET  /health         — статус
    POST /ask            — задать вопрос боту

Запуск:
    uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.config import settings
from app.rag import answer

app = FastAPI(
    title="QuantumForge KB Assistant",
    description="RAG-бот по корпоративной базе знаний (учебный проект).",
    version="0.1.0",
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    guards: bool | None = Field(default=None, description="Включить защиту от инъекций.")


class RetrievedItem(BaseModel):
    title: str
    source: str
    chunk_id: int | str
    score: float


class AskResponse(BaseModel):
    question: str
    answer: str
    sources: list[str]
    retrieved: list[RetrievedItem]
    guards: dict


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model": settings.ollama_model,
        "embedding_model": settings.embedding_model,
        "guards_enabled_default": settings.guards_enabled,
    }


@app.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest) -> AskResponse:
    result = answer(
        question=payload.question,
        top_k=payload.top_k,
        use_guards=payload.guards,
    )
    return AskResponse(
        question=result.question,
        answer=result.answer_text,
        sources=result.used_sources,
        retrieved=[
            RetrievedItem(
                title=c.title,
                source=c.source,
                chunk_id=c.chunk_id,
                score=c.score,
            )
            for c in result.retrieved
        ],
        guards=result.guard_report.to_dict(),
    )
