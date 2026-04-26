"""Скачивание страниц с ru.naruto.fandom.com и приведение к чистому тексту.

Берёт список страниц из scripts/pages.txt, дёргает MediaWiki API
(action=parse, prop=text), вытаскивает из HTML основной контент и складывает в
data/raw/<slug>.txt — по одному файлу на сущность. Анонимизация будет
отдельным шагом (scripts/anonymize.py).
"""

from __future__ import annotations

import argparse
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from slugify import slugify  # python-slugify, см. requirements.txt

API_URL = "https://naruto.fandom.com/ru/api.php"
USER_AGENT = "ya2025-rag-bot/0.1 (educational project; akrasnov@qvalon.com)"

# Что выкидываем из HTML до извлечения текста.
REMOVE_SELECTORS = [
    ".portable-infobox",
    ".navbox",
    ".references",
    ".reference",
    ".mw-editsection",
    ".toc",
    ".thumbcaption",
    ".gallery",
    "table.wikitable.navbox",
    ".sister-projects",
    ".mw-empty-elt",
    "script",
    "style",
    "sup.reference",
    "div.printfooter",
    ".noprint",
    ".mw-references-wrap",
    ".citation",
    ".sources",
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PAGES_FILE = PROJECT_ROOT / "scripts" / "pages.txt"
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"


def load_page_list(path: Path) -> list[str]:
    titles: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        titles.append(line)
    return titles


def fetch_page_html(session: requests.Session, title: str) -> tuple[str, str] | None:
    """Возвращает (canonical_title, html) или None, если страница не нашлась."""
    params = {
        "action": "parse",
        "page": title,
        "prop": "text|displaytitle",
        "redirects": 1,
        "formatversion": 2,
        "format": "json",
    }
    resp = session.get(API_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        print(f"  ! API error для '{title}': {data['error'].get('info')}")
        return None
    parse = data.get("parse")
    if not parse:
        return None
    canonical = parse.get("title", title)
    html = parse.get("text", "")
    return canonical, html


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    for selector in REMOVE_SELECTORS:
        for node in soup.select(selector):
            node.decompose()

    # Убираем «См. также», «Ссылки», «Примечания», «Источники» и хвост категорий.
    for h in soup.find_all(["h2", "h3"]):
        title_text = h.get_text(" ", strip=True).lower()
        if any(
            kw in title_text
            for kw in ("см. также", "ссылки", "примечания", "источники", "галерея")
        ):
            # Убиваем и сам заголовок, и всё, что после него до следующего того же уровня.
            level = h.name
            for sibling in list(h.find_next_siblings()):
                if sibling.name == level:
                    break
                sibling.decompose()
            h.decompose()

    text = soup.get_text("\n", strip=True)

    # Сжимаем подряд идущие пустые строки.
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Убираем «[1]», «[править | править код]» и тому подобное.
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\[править[^\]]*\]", "", text)
    return text.strip()


def write_page(title: str, text: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = slugify(title, lowercase=True) or "page"
    out_path = OUTPUT_DIR / f"{slug}.txt"
    header = f"# {title}\n\nИсточник: ru.naruto.fandom.com\n\n"
    out_path.write_text(header + text + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pages-file",
        type=Path,
        default=PAGES_FILE,
        help="Файл со списком названий страниц (по одной на строку).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.7,
        help="Пауза между запросами к API, секунды (вежливость к серверу).",
    )
    args = parser.parse_args()

    titles = load_page_list(args.pages_file)
    print(f"Будет скачано страниц: {len(titles)}")

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    ok = 0
    for i, title in enumerate(titles, 1):
        print(f"[{i}/{len(titles)}] {title}")
        result = fetch_page_html(session, title)
        if not result:
            print("  - пропустил")
            continue
        canonical, html = result
        text = html_to_text(html)
        if len(text) < 200:
            print(f"  - текст слишком короткий ({len(text)} символов), пропускаю")
            continue
        path = write_page(canonical, text)
        ok += 1
        print(f"  + {path.relative_to(PROJECT_ROOT)} ({len(text)} симв.)")
        time.sleep(args.delay)

    print(f"\nГотово: {ok}/{len(titles)} страниц сохранено в {OUTPUT_DIR.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
