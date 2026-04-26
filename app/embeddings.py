"""Обёртка над multilingual-e5 для LangChain.

E5-семейству моделей нужны префиксы:
    passage: <document text>   — при индексации
    query:   <user question>   — при поиске
Без них качество retrieval заметно ниже, поэтому переопределяем оба
метода базового класса HuggingFaceEmbeddings.
"""

from __future__ import annotations

from langchain_community.embeddings import HuggingFaceEmbeddings


class E5Embeddings(HuggingFaceEmbeddings):
    """multilingual-e5 c автоматическим добавлением префиксов passage:/query:."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        prefixed = [f"passage: {t}" for t in texts]
        return super().embed_documents(prefixed)

    def embed_query(self, text: str) -> list[float]:
        return super().embed_query(f"query: {text}")


def make_embeddings(model_name: str) -> E5Embeddings:
    """Фабрика, чтобы скрыть детали инициализации в одном месте."""
    return E5Embeddings(
        model_name=model_name,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
