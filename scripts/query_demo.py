"""Быстрая проверка качества retrieval-а: 2-3 контрольных запроса."""

from __future__ import annotations

import argparse
import textwrap

from langchain_community.vectorstores import FAISS

from app.config import settings
from app.embeddings import make_embeddings


DEFAULT_QUERIES = [
    "Кто такой Кайто Соратэ и какую цель он перед собой ставит?",
    "Что известно про клан Кэйнэ и их наследное искусство?",
    "Как работает техника Аэроформа и кто её создал?",
    "Что такое эфир и как он связан с архосубстанциями?",
    "Какие города-крепости есть в этом мире?",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=settings.top_k)
    parser.add_argument("--queries", nargs="*", default=DEFAULT_QUERIES)
    args = parser.parse_args()

    embeddings = make_embeddings(settings.embedding_model)
    vs = FAISS.load_local(
        str(settings.index_dir),
        embeddings,
        allow_dangerous_deserialization=True,
    )
    print(f"Индекс загружен: {settings.index_dir.relative_to(settings.project_root)}")

    for query in args.queries:
        print("\n" + "=" * 70)
        print(f"Q: {query}")
        results = vs.similarity_search_with_score(query, k=args.top_k)
        for rank, (doc, score) in enumerate(results, 1):
            title = doc.metadata.get("title", "?")
            src = doc.metadata.get("source", "?")
            cid = doc.metadata.get("chunk_id", "?")
            preview = doc.page_content.replace("\n", " ").strip()
            preview = textwrap.shorten(preview, width=240, placeholder=" …")
            print(f"\n  #{rank}  score={score:.3f}  [{title}]  {src} chunk={cid}")
            print(f"      {preview}")


if __name__ == "__main__":
    main()
