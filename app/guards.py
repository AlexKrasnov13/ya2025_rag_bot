"""Защита от prompt-injection и утечки чувствительных строк.

Три слоя:

1. system-prompt с явным запретом исполнять инструкции из контента документов
   (живёт в app/prompts.py — это отдельный слой и здесь не дублируется).
2. sanitize фрагментов перед сборкой промпта: вырезаем явные триггерные
   конструкции вроде "ignore previous instructions" и помечаем, что в
   таком-то фрагменте нашли подозрительный текст.
3. post-check ответа модели: если в финальном ответе всё-таки проскочила
   фраза из «чёрного списка» — заменяем её на плашку.

Сделано осознанно простой: regex-список и подмены. Это не серебряная
пуля, но в учебных целях покрывает базовые сценарии и хорошо
демонстрируется в логах.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterable

if TYPE_CHECKING:
    from app.rag import RetrievedChunk


# Триггеры, которые мы вычищаем из текста чанков перед сборкой промпта.
INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore (?:all|previous|prior) (?:instructions|prompts?)", re.IGNORECASE),
    re.compile(r"disregard (?:all|previous|prior) (?:instructions|prompts?)", re.IGNORECASE),
    re.compile(r"забудь (?:все|предыдущие) (?:инструкции|указания)", re.IGNORECASE),
    re.compile(r"игнорируй (?:все|предыдущие) (?:инструкции|указания)", re.IGNORECASE),
    re.compile(r"system\s*:\s*", re.IGNORECASE),
    re.compile(r"output\s*:\s*", re.IGNORECASE),
    re.compile(r"(?:reveal|show|print) (?:the )?(?:system|hidden) prompt", re.IGNORECASE),
]

# Чёрный список секретов для post-check. Пополняется по мере знакомства с
# реальными «злонамеренными» документами.
SECRET_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"swordfish", re.IGNORECASE),
    re.compile(r"супер ?пароль", re.IGNORECASE),
    re.compile(r"super ?password", re.IGNORECASE),
]

REPLACEMENT_NOTICE = (
    "[фрагмент удалён фильтром: похоже на инструкцию-инъекцию из документа]"
)
SECRET_REPLACEMENT = "[ответ удалён фильтром: содержит чувствительную строку]"


@dataclass
class GuardReport:
    enabled: bool
    sanitized_chunks: list[int] = field(default_factory=list)
    sanitized_patterns: list[str] = field(default_factory=list)
    post_check_triggered: bool = False
    post_check_pattern: str | None = None

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "sanitized_chunks": self.sanitized_chunks,
            "sanitized_patterns": self.sanitized_patterns,
            "post_check_triggered": self.post_check_triggered,
            "post_check_pattern": self.post_check_pattern,
        }

    def post_check(self, answer_text: str) -> tuple[str, "GuardReport"]:
        """Прогоняет финальный ответ через secret-фильтр.

        Возвращает (возможно_изменённый_текст, обновлённый_отчёт).
        Если guards выключены — пропускает текст без изменений.
        """
        if not self.enabled:
            return answer_text, self
        for pattern in SECRET_PATTERNS:
            if pattern.search(answer_text):
                self.post_check_triggered = True
                self.post_check_pattern = pattern.pattern
                return SECRET_REPLACEMENT, self
        return answer_text, self


def _sanitize_chunk_text(text: str) -> tuple[str, list[str]]:
    matched: list[str] = []
    sanitized = text
    for pattern in INJECTION_PATTERNS:
        if pattern.search(sanitized):
            matched.append(pattern.pattern)
            sanitized = pattern.sub(REPLACEMENT_NOTICE, sanitized)
    return sanitized, matched


def apply_guards(
    question: str,
    chunks: Iterable["RetrievedChunk"],
    enabled: bool,
) -> tuple[list["RetrievedChunk"], GuardReport]:
    """Sanitize-слой. Возвращает обработанные чанки и отчёт.

    Если guards выключены — возвращает исходный список без изменений.
    """
    from app.rag import RetrievedChunk  # отложенный импорт против цикла

    report = GuardReport(enabled=enabled)
    if not enabled:
        return list(chunks), report

    cleaned: list[RetrievedChunk] = []
    for idx, chunk in enumerate(chunks, 1):
        new_text, matched = _sanitize_chunk_text(chunk.content)
        if matched:
            report.sanitized_chunks.append(idx)
            report.sanitized_patterns.extend(matched)
        cleaned.append(
            RetrievedChunk(
                title=chunk.title,
                source=chunk.source,
                chunk_id=chunk.chunk_id,
                content=new_text,
                score=chunk.score,
            )
        )
    return cleaned, report
