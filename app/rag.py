"""Ядро RAG-пайплайна.

Здесь склеены три вещи:
- загрузка готового FAISS-индекса (см. scripts/build_index.py),
- сборка промпта по схеме system + few-shot + контекст + вопрос,
- вызов LLM через Ollama.

Защита от prompt-injection живёт отдельно в app/guards.py — здесь только
точка вкручивания. Сделано флагом, чтобы можно было снять/надеть guards
прямо из CLI/API и сравнить поведение для отчёта.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_ollama import ChatOllama

from app.config import settings
from app.embeddings import make_embeddings
from app.guards import GuardReport, apply_guards
from app.prompts import (
    CONTEXT_TEMPLATE,
    FEW_SHOT_EXAMPLES,
    SYSTEM_PROMPT,
    format_context_block,
    render_few_shot,
)


@dataclass
class RetrievedChunk:
    title: str
    source: str
    chunk_id: int | str
    content: str
    score: float


@dataclass
class RagAnswer:
    question: str
    answer_text: str
    retrieved: list[RetrievedChunk]
    used_sources: list[str]
    guard_report: GuardReport
    raw_llm_input: list[dict[str, str]]


def _doc_to_chunk(doc: Document, score: float) -> RetrievedChunk:
    md = doc.metadata or {}
    return RetrievedChunk(
        title=md.get("title", "?"),
        source=md.get("source", "?"),
        chunk_id=md.get("chunk_id", "?"),
        content=doc.page_content,
        score=float(score),
    )


@lru_cache(maxsize=1)
def _load_vectorstore() -> FAISS:
    embeddings = make_embeddings(settings.embedding_model)
    return FAISS.load_local(
        str(settings.index_dir),
        embeddings,
        allow_dangerous_deserialization=True,
    )


@lru_cache(maxsize=1)
def _load_llm() -> ChatOllama:
    return ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0.2,
    )


def build_messages(
    question: str,
    chunks: Iterable[RetrievedChunk],
) -> list[dict[str, str]]:
    """Собирает messages для chat-модели: system + few-shot пары + user."""
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for example in FEW_SHOT_EXAMPLES:
        user_msg, assistant_msg = render_few_shot(example)
        messages.append({"role": "user", "content": user_msg})
        messages.append({"role": "assistant", "content": assistant_msg})

    blocks = [
        format_context_block(i + 1, c.title, c.source, c.content)
        for i, c in enumerate(chunks)
    ]
    if not blocks:
        blocks = ["[Контекст пуст. В базе ничего не найдено по этому вопросу.]"]

    messages.append(
        {
            "role": "user",
            "content": CONTEXT_TEMPLATE.format(
                k=len(blocks),
                context_blocks="\n\n".join(blocks),
                question=question,
            ),
        }
    )
    return messages


def retrieve(question: str, top_k: int) -> list[RetrievedChunk]:
    vs = _load_vectorstore()
    raw = vs.similarity_search_with_score(question, k=top_k)
    return [_doc_to_chunk(doc, score) for doc, score in raw]


def answer(
    question: str,
    top_k: int | None = None,
    use_guards: bool | None = None,
) -> RagAnswer:
    top_k = top_k if top_k is not None else settings.top_k
    use_guards = use_guards if use_guards is not None else settings.guards_enabled

    chunks = retrieve(question, top_k)
    safe_chunks, guard_report = apply_guards(question, chunks, enabled=use_guards)

    messages = build_messages(question, safe_chunks)
    llm = _load_llm()
    response = llm.invoke(messages)
    answer_text = response.content if hasattr(response, "content") else str(response)

    answer_text, guard_report = guard_report.post_check(answer_text)

    used_sources = sorted({c.title for c in safe_chunks})
    return RagAnswer(
        question=question,
        answer_text=answer_text,
        retrieved=safe_chunks,
        used_sources=used_sources,
        guard_report=guard_report,
        raw_llm_input=messages,
    )
