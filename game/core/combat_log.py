"""Baldur's Gate style combat log.

Pure data so it can be asserted in tests; the UI module renders it.
The stream is sanitised on entry: diagnostic tags and debug/telemetry lines
never reach the visible history (they go to ``diagnostics``), verbose filler
markers are dropped, and multi-sentence lines are reduced to their first
terse sentence so every history entry matches the SPD 3.3.8 style.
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


def sanitize_log_text(text) -> str | None:
    """Return the compact history form of ``text`` or None to drop it.

    None means noise: diagnostic/debug/telemetry lines and verbose filler.
    Multi-sentence lines keep only the first terse sentence.
    """
    clean = str(text).strip()
    if not clean:
        return None
    upper = clean.upper()
    if clean.startswith("["):
        return None
    if upper.startswith("DEBUG") or upper.startswith("DIAG") or \
            upper.startswith("TELEMETRY"):
        return None
    low = clean.lower()
    if any(marker in low for marker in VERBOSE_MARKERS):
        return None
    endings = list(_SENTENCE_END.finditer(clean))
    if len(endings) > 1:
        clean = clean[:endings[0].end()].strip()
    if len(clean) > MAX_LOG_CHARS:
        cut = clean.rfind(" ", 0, MAX_LOG_CHARS - 1)
        if cut < 40:
            cut = MAX_LOG_CHARS - 1
        clean = clean[:cut].rstrip(" ,;:-") + "…"
    return clean or None


def is_log_noise(text) -> bool:
    """True for debug/diagnostic/telemetry lines that never enter history."""
    clean = str(text).strip()
    if not clean:
        return False
    if clean.startswith("["):
        return True
    upper = clean.upper()
    return (upper.startswith("DEBUG") or upper.startswith("DIAG")
            or upper.startswith("TELEMETRY"))


# Legacy category names stay valid; the new heal/item/status categories make
# the Hungarian dropdown groups exact without touching every call site.
CATEGORIES = ("combat", "damage", "magic", "boss", "loot", "warning",
              "break", "system", "heal", "item", "status")
CATEGORY_LABELS = {
    "all": "Mind",
    "combat": "Harc",
    "damage": "Sebzés",
    "magic": "Tárgyak",
    "boss": "Harc",
    "loot": "Tárgyak",
    "warning": "Harc",
    "break": "Harc",
    "system": "Rendszer/Átkelés",
    "heal": "Gyógyítás",
    "item": "Tárgyak",
    "status": "Állapot",
}

# Dropdown options: internal key + Hungarian label (in display order).
FILTER_OPTIONS = (
    ("all", "Mind"),
    ("combat", "Harc"),
    ("damage", "Sebzés"),
    ("heal", "Gyógyítás"),
    ("items", "Tárgyak"),
    ("status", "Állapot"),
    ("system", "Rendszer/Átkelés"),
)
FILTER_KEYS = tuple(key for key, _label in FILTER_OPTIONS)
FILTER_LABELS = {key: label for key, label in FILTER_OPTIONS}

_GROUP_BY_CATEGORY = {
    "combat": "combat", "boss": "combat", "break": "combat",
    "warning": "combat", "damage": "damage", "heal": "heal",
    "loot": "items", "item": "items", "status": "status",
    "system": "system",
}
_STATUS_WORDS = (
    " mp", "sietés", "láthatatlanság", "levitáció", "élőlény-látás",
    "rettegés", "álom", "kábult", "vakság", "gyökér", "mérgez", "égés",
    "nyálka", "pajzs", "aura", "támadás", "védelem", "sebezhetetlen",
    "fázis", "düh", "enkentre", "vérzés", "sántulás", "gyengülés",
)


def filter_group_for(category: str, text: str) -> str:
    """Map an entry to exactly one Hungarian dropdown filter group."""
    cat = str(category or "combat")
    if cat == "system":
        low = text.lower()
        if "gyógy" in low or ("+" in text and " hp" in low):
            return "heal"
        return "system"
    group = _GROUP_BY_CATEGORY.get(cat)
    if group is not None:
        return group
    # "magic" (potions, scrolls, abilities, blessings) and unknown categories.
    low = text.lower()
    if ("+" in text and " hp" in low) or "gyógy" in low or "harmatfiola:" in low:
        return "heal"
    if any(word in low for word in _STATUS_WORDS):
        return "status"
    return "items"


@dataclass
class LogEntry:
    text: str
    category: str = "combat"
    tick: float = 0.0
    group: str = "combat"


@dataclass
class CombatLog:
    entries: list[LogEntry] = field(default_factory=list)
    max_entries: int = 600
    # UI state (kept here so it survives redraws)
    filter: str = "all"
    scroll: int = 0
    unread: int = 0
    # Diagnostic/debug lines that were kept out of the history stream.
    diagnostics: list[str] = field(default_factory=list)
    _visible: list[LogEntry] = field(default_factory=list, repr=False,
                                     compare=False)

    def __post_init__(self) -> None:
        if self.filter not in FILTER_LABELS:
            self.filter = "all"
        # Existing entries (e.g. built directly in tests) populate the cache.
        if self.entries and not self._visible:
            self._rebuild_visible()

    def _rebuild_visible(self) -> None:
        """Rebuild the visible-entry cache once per filter change."""
        cache = self._visible
        cache.clear()
        if self.filter == "all":
            cache.extend(self.entries)
            return
        current = self.filter
        cache.extend(entry for entry in self.entries if entry.group == current)

    def add(self, text: str, category: str = "combat", tick: float = 0.0):
        raw = str(text)
        clean = sanitize_log_text(raw)
        if clean is None:
            if is_log_noise(raw):
                self.diagnostics.append(raw)
                if len(self.diagnostics) > 200:
                    del self.diagnostics[:-200]
            return None
        group = filter_group_for(category, clean)
        entry = LogEntry(text=clean, category=category, tick=tick, group=group)
        self.entries.append(entry)
        trimmed = False
        if len(self.entries) > self.max_entries:
            del self.entries[: len(self.entries) - self.max_entries]
            trimmed = True
            if self.unread > self.max_entries:
                self.unread = self.max_entries
        # Zero-allocation cache update: only append when the filter matches.
        if trimmed:
            self._rebuild_visible()
        elif self.filter in ("all", group):
            self._visible.append(entry)
        if self.scroll > 0:
            self.scroll += 1
        self.unread += 1
        return entry

    def visible(self) -> list[LogEntry]:
        """Filtered history; returns the cached list (no per-frame alloc)."""
        if self.filter not in FILTER_LABELS:
            self.filter = "all"
            self._rebuild_visible()
        return self._visible

    def filter_label(self) -> str:
        return FILTER_LABELS.get(self.filter, FILTER_LABELS["all"])

    def set_filter(self, key: str) -> str:
        if key not in FILTER_LABELS:
            key = "all"
        if key != self.filter:
            self.filter = key
            self.scroll = 0
            self._rebuild_visible()
        return self.filter

    def cycle_filter(self) -> str:
        index = FILTER_KEYS.index(self.filter) if self.filter in FILTER_KEYS else -1
        self.set_filter(FILTER_KEYS[(index + 1) % len(FILTER_KEYS)])
        return self.filter

    def scroll_by(self, amount: int) -> None:
        self.scroll = max(0, min(self.scroll + amount, max(0, len(self.visible()) - 1)))

    def clear(self) -> None:
        self.entries.clear()
        self._visible.clear()
        self.diagnostics.clear()
        self.scroll = 0
        self.unread = 0

    def style_violations(self):
        """Verbose or multi-clause entries that break the SPD log style."""
        return message_style_violations(self.entries)
