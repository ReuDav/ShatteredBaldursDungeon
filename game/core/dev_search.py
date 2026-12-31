"""Finding things by name for the command tab: anywhere in the name.

Accents and capitals do not count.  Better matches come first: the whole name,
its beginning, the beginning of one of its words, then any part of it; several
words may stand in any order.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache


@lru_cache(maxsize=8192)
def plain(text: str) -> str:
    """Small letters without accents; underscores count as spaces."""
    flat = unicodedata.normalize("NFKD", str(text)).replace("_", " ").lower()
    return " ".join("".join(c for c in flat if not unicodedata.combining(c)).split())


def rank(query: str, label: str) -> int | None:
    """0 is best; ``None`` when the label does not match."""
    query, label = plain(query), plain(label)
    if not query:
        return 3
    if label == query:
        return 0
    if label.startswith(query):
        return 1
    if " " + query in label:
        return 2
    if query in label:
        return 3
    return 4 if all(word in label for word in query.split()) else None


def search(query: str, entries) -> list[tuple[int, str, str]]:
    """``entries`` = [(key, (label, ...))]; returns (rank, shown label, key).

    Every key is listed once, under the first of its labels that matches best.
    """
    found = []
    for order, (key, labels) in enumerate(entries):
        best = None
        for label in labels:
            place = rank(query, label)
            if place is not None and (best is None or place < best[0]):
                best = (place, label)
        if best is not None:
            found.append((best[0], order, best[1], key))
    found.sort()
    shown = [label for _place, _order, label, _key in found]
    return [(place, label if shown.count(label) == 1 else key, key)
            for place, _order, label, key in found]


def pick(query: str, entries) -> tuple[str | None, list[str]]:
    """The one key that is meant, or ``None`` and the names it could be."""
    found = search(query, entries)
    if not found or not plain(query):
        return None, []
    best = [(label, key) for place, label, key in found if place == found[0][0]]
    if len(best) == 1:
        return best[0][1], []
    return None, [label for _place, label, _key in found]


__all__ = ["plain", "rank", "search", "pick"]
