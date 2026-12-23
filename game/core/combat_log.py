"""Baldur's Gate style combat log.

Pure data so it can be asserted in tests; the UI module renders it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# SPD 3.3.8 log style: one short telegraphic line, no explanatory prose.
MAX_LOG_CHARS = 100
_SENTENCE_END = re.compile(r"(?<![!?])[.!?](?=\s+[A-ZÁÉÍÓÖŐÚÜŰ]|$)")
VERBOSE_MARKERS = (
    "azaz", "vagyis", "továbbá", "valamint", "azonban", "ugyanakkor",
    "eközben", "emiatt", "ezért", "ennélfogva", "minden példánya",
    "ennek minden", "figyeld", "ne felejtsd",
    "lehetőséged", "szükséges", "érdemes", "figyelembe véve",
)


def message_style_violations(entries, max_chars: int = MAX_LOG_CHARS):
    """Return (reason, text) pairs for verbose or multi-clause log lines."""
    bad = []
    for entry in entries:
        text = getattr(entry, "text", str(entry))
        if text.startswith("["):
            continue
        if len(text) > max_chars:
            bad.append(("hosszú", text))
            continue
        low = text.lower()
        marker = next((m for m in VERBOSE_MARKERS if m in low), None)
        if marker is not None:
            bad.append((f"bőbeszédű:{marker}", text))
            continue
        if len(_SENTENCE_END.findall(text)) > 1:
            bad.append(("több mondat", text))
    return bad


CATEGORIES = ("combat", "damage", "magic", "boss", "loot", "warning",
              "break", "system")
CATEGORY_LABELS = {
    "all": "Mind",
    "combat": "Harc",
    "damage": "Sebzés",
    "magic": "Mágia",
    "boss": "Boss",
    "loot": "Zsákmány",
    "warning": "Figyelem",
    "break": "Törés",
    "system": "Rendszer",
}


@dataclass
class LogEntry:
    text: str
    category: str = "combat"
    tick: float = 0.0


@dataclass
class CombatLog:
    entries: list[LogEntry] = field(default_factory=list)
    max_entries: int = 600
    # UI state (kept here so it survives redraws)
    filter: str = "all"
    scroll: int = 0
    unread: int = 0

    def add(self, text: str, category: str = "combat", tick: float = 0.0) -> LogEntry:
        entry = LogEntry(text=text, category=category, tick=tick)
        self.entries.append(entry)
        if len(self.entries) > self.max_entries:
            del self.entries[: len(self.entries) - self.max_entries]
        if self.scroll > 0:
            self.scroll += 1
        self.unread += 1
        return entry

    def visible(self) -> list[LogEntry]:
        if self.filter == "all":
            return self.entries
        return [entry for entry in self.entries if entry.category == self.filter]

    def cycle_filter(self) -> str:
        order = ("all",) + CATEGORIES
        self.filter = order[(order.index(self.filter) + 1) % len(order)]
        self.scroll = 0
        return self.filter

    def scroll_by(self, amount: int) -> None:
        self.scroll = max(0, min(self.scroll + amount, max(0, len(self.visible()) - 1)))

    def clear(self) -> None:
        self.entries.clear()
        self.scroll = 0
        self.unread = 0

    def style_violations(self):
        """Verbose or multi-clause entries that break the SPD log style."""
        return message_style_violations(self.entries)
