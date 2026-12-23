"""Baldur's Gate style combat log.

Pure data so it can be asserted in tests; the UI module renders it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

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
