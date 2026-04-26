"""Сборка FAISS-индекса из knowledge_base/.

- Читает все *.md из knowledge_base/.
- Режет на чанки RecursiveCharacterTextSplitter-ом
  (по умолчанию ~800 символов с overlap 100).
- Считает эмбеддинги multilingual-e5 локально.
- Сохраняет FAISS-индекс в app/index/ в LangChain-овском формате
  (faiss + .pkl с docstore и метаданными).

После сборки печатает сводку: число документов, чанков, время.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings
from app.embeddings import make_embeddings


def load_documents(kb_dir: Path) -> list[Document]:
    docs: list[Document] = []
    for path in sorted(kb_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            continue
        # Заголовок — первая непустая строка без markdown-префикса.
        title = ""
        for line in text.splitlines():
            line = line.strip()
            if line:
                title = line.lstrip("#").strip()
                break
        docs.append(
            Document(
                page_content=text,
                metadata={
                    "source": str(path.relative_to(kb_dir.parent)),
                    "title": title,
                    "filename": path.name,
                },
            )
        )
    return docs


def split_documents(docs: list[Document], chunk_size: int, overlap: int) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        keep_separator=False,
    )
    chunks = splitter.split_documents(docs)
    # Дополним метаданные: chunk_id, position внутри документа.
    counts: dict[str, int] = {}
    for chunk in chunks:
        src = chunk.metadata.get("source", "?")
        idx = counts.get(src, 0)
        chunk.metadata["chunk_id"] = idx
        counts[src] = idx + 1
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-size", type=int, default=settings.chunk_size)
    parser.add_argument("--overlap", type=int, default=settings.chunk_overlap)
    parser.add_argument("--model", default=settings.embedding_model)
    parser.add_argument("--out", type=Path, default=settings.index_dir)
    args = parser.parse_args()

    kb_dir = settings.knowledge_base_dir
    docs = load_documents(kb_dir)
    if not docs:
        raise SystemExit(f"В {kb_dir} нет .md-файлов. Сначала отрабатывает Задание 2.")
    print(f"Документов:   {len(docs)}")

    t0 = time.perf_counter()
    chunks = split_documents(docs, args.chunk_size, args.overlap)
    t_split = time.perf_counter() - t0
    print(f"Чанков:       {len(chunks)}  (chunk_size={args.chunk_size}, overlap={args.overlap}, {t_split:.2f}s)")

    print(f"Эмбеддер:     {args.model}")
    t0 = time.perf_counter()
    embeddings = make_embeddings(args.model)
    vs = FAISS.from_documents(chunks, embeddings)
    t_embed = time.perf_counter() - t0
    print(f"Индексация:   {t_embed:.1f}s  ({len(chunks) / max(t_embed, 1e-6):.1f} чанков/с)")

    args.out.mkdir(parents=True, exist_ok=True)
    vs.save_local(str(args.out))
    print(f"Сохранено в:  {args.out.relative_to(settings.project_root)}")


if __name__ == "__main__":
    main()
