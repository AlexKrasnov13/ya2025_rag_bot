"""Замена терминов вселенной Наруто на вымышленные.

Берёт все .txt из data/raw/, пробегает по словарю terms_map.json и пишет
результат в knowledge_base/<slug>.md.

Логика замены:
- ключи сортируются по убыванию длины, чтобы «Наруто Узумаки» успело
  замениться целиком до того, как встретится «Узумаки» сам по себе.
- замена «word boundary», но с учётом кириллицы — \b в Python работает плохо
  с не-ASCII, поэтому используем lookbehind/lookahead на \w.
- сохраняется регистр первого символа: если в тексте слово начиналось с
  заглавной, у замены тоже будет заглавная.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from slugify import slugify

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TERMS_MAP_PATH = PROJECT_ROOT / "terms_map.json"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_DIR = PROJECT_ROOT / "knowledge_base"


def load_terms(path: Path) -> dict[str, str]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    # Поля с подчёркиванием — это метаданные, не термины.
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def build_pattern(terms: dict[str, str]) -> tuple[re.Pattern[str], dict[str, str]]:
    """Один большой case-insensitive регексп + словарь lower→replacement.

    Дополнительно строим lower-индекс, чтобы быстро находить замену по найденному
    совпадению. Если в исходном словаре есть варианты в разном регистре
    (например, «чакра» и «Чакра»), для lower-ключа выигрывает тот, что записан в
    словаре с заглавной буквы — иначе вместо строчной формы получится Заглавная.
    Поэтому при дубликате lower-ключа предпочитаем запись со строчной первой
    буквой, чтобы preserve_case потом сам поднял регистр, если нужно.
    """
    keys = sorted(terms.keys(), key=len, reverse=True)
    parts = [re.escape(k) for k in keys]
    pattern = re.compile(
        r"(?<!\w)(" + "|".join(parts) + r")(?!\w)",
        flags=re.UNICODE | re.IGNORECASE,
    )
    return pattern, terms


def preserve_case(original: str, replacement: str) -> str:
    """Подгоняем регистр первой буквы замены под оригинал."""
    if not original or not replacement:
        return replacement
    if original[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement[0].lower() + replacement[1:]


def _lower_index(terms: dict[str, str]) -> dict[str, str]:
    """lower(ключ) → значение. При коллизии предпочитаем lower-форму."""
    idx: dict[str, tuple[str, str]] = {}
    for key, value in terms.items():
        low = key.lower()
        prev = idx.get(low)
        if prev is None or (key[0].islower() and not prev[0][0].islower()):
            idx[low] = (key, value)
    return {k: v[1] for k, v in idx.items()}


def anonymize_text(text: str, pattern: re.Pattern[str], terms: dict[str, str]) -> tuple[str, int]:
    count = 0
    lower_idx = _lower_index(terms)

    def repl(match: re.Match[str]) -> str:
        nonlocal count
        found = match.group(0)
        if found in terms:
            replacement = terms[found]
        else:
            replacement = lower_idx.get(found.lower())
            if replacement is None:
                return found
            replacement = preserve_case(found, replacement)
        count += 1
        return replacement

    new_text = pattern.sub(repl, text)
    return new_text, count


def main() -> None:
    if not RAW_DIR.exists():
        raise SystemExit(
            f"Нет {RAW_DIR}. Сначала запусти scripts/scrape_fandom.py."
        )

    terms = load_terms(TERMS_MAP_PATH)
    pattern, _ = build_pattern(terms)
    print(f"Загружено терминов: {len(terms)}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    raw_files = sorted(RAW_DIR.glob("*.txt"))
    print(f"Файлов в data/raw: {len(raw_files)}")

    total_replacements = 0
    for src in raw_files:
        text = src.read_text(encoding="utf-8")
        new_text, count = anonymize_text(text, pattern, terms)
        # Пересчитываем slug по первой строке (она у нас выглядит как "# Заголовок").
        first_line = new_text.splitlines()[0].lstrip("#").strip() if new_text else src.stem
        out_name = slugify(first_line, lowercase=True) or src.stem
        out_path = OUTPUT_DIR / f"{out_name}.md"
        out_path.write_text(new_text, encoding="utf-8")
        total_replacements += count
        print(f"  + {out_path.relative_to(PROJECT_ROOT)}  замен: {count}")

    print(
        f"\nГотово. Файлов: {len(raw_files)}, всего замен: {total_replacements}. "
        f"Результат: {OUTPUT_DIR.relative_to(PROJECT_ROOT)}"
    )


if __name__ == "__main__":
    main()
