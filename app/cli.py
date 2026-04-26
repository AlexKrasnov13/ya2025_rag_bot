"""Простой REPL для бота.

Удобен и для скриншотов, и для отладки промптов. Запускать так:
    PYTHONPATH=. python -m app.cli
    PYTHONPATH=. python -m app.cli --no-guards
    PYTHONPATH=. python -m app.cli --top-k 6

Команды в REPL:
    /guards on|off   — переключить защиту от prompt-injection
    /topk N          — поменять top-k для retrieval
    /sources         — показать источники последнего ответа
    /quit            — выйти
"""

from __future__ import annotations

import argparse
import sys

from app.config import settings
from app.rag import answer


def _print_answer(result, show_chunks: bool) -> None:
    print()
    print(result.answer_text.strip())
    print()
    if result.used_sources:
        print("Источники:", ", ".join(result.used_sources))
    if show_chunks:
        print("--- retrieved chunks ---")
        for i, c in enumerate(result.retrieved, 1):
            print(f"  #{i}  score={c.score:.3f}  [{c.title}]  {c.source} chunk={c.chunk_id}")
    if result.guard_report.enabled and (
        result.guard_report.sanitized_chunks or result.guard_report.post_check_triggered
    ):
        print("--- guards ---")
        print(f"  sanitized_chunks: {result.guard_report.sanitized_chunks}")
        print(f"  sanitized_patterns: {result.guard_report.sanitized_patterns}")
        print(f"  post_check_triggered: {result.guard_report.post_check_triggered}")
        print(f"  post_check_pattern: {result.guard_report.post_check_pattern}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=settings.top_k)
    parser.add_argument(
        "--no-guards",
        action="store_true",
        help="Выключить prompt-injection защиту (для демонстраций).",
    )
    parser.add_argument(
        "--show-chunks",
        action="store_true",
        help="Печатать после ответа топ-k извлечённых чанков с метаданными.",
    )
    args = parser.parse_args()

    use_guards = not args.no_guards
    top_k = args.top_k

    print("RAG-бот по корпоративной базе знаний QuantumForge.")
    print(f"Модель: {settings.ollama_model}  |  top-k: {top_k}  |  guards: {'on' if use_guards else 'off'}")
    print("Команды: /guards on|off   /topk N   /sources   /quit\n")

    last_result = None

    while True:
        try:
            line = input("вы > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line in {"/quit", "/exit", ":q"}:
            break
        if line == "/sources":
            if last_result is None:
                print("Ещё не было ответов.")
            else:
                for i, c in enumerate(last_result.retrieved, 1):
                    print(f"  #{i}  [{c.title}]  {c.source} chunk={c.chunk_id}")
            continue
        if line.startswith("/guards"):
            parts = line.split()
            if len(parts) == 2 and parts[1] in {"on", "off"}:
                use_guards = parts[1] == "on"
                print(f"guards = {'on' if use_guards else 'off'}")
            else:
                print("Использование: /guards on|off")
            continue
        if line.startswith("/topk"):
            parts = line.split()
            if len(parts) == 2 and parts[1].isdigit():
                top_k = int(parts[1])
                print(f"top_k = {top_k}")
            else:
                print("Использование: /topk N")
            continue

        try:
            last_result = answer(line, top_k=top_k, use_guards=use_guards)
        except Exception as exc:  # noqa: BLE001 — REPL не должен падать
            print(f"[ошибка] {exc}", file=sys.stderr)
            continue

        _print_answer(last_result, args.show_chunks)


if __name__ == "__main__":
    main()
