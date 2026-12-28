"""The hero's almanac: what was found, on which floor, and what is complete.

Potions and scrolls are learnt anew in every run, so their pages live on the
hero and in the save slot.  Weapons and armour stay in the almanac for good
(``almanac.json`` next to the settings).
"""

from __future__ import annotations

import json

from game.data.items import (ARMORS, GEAR_POOLS, KEYS, POTION_KEYS, SCROLL_KEYS, SHIELDS,
                             WEAPONS, split_upgrade)
from game.paths import settings_path

CHECK_SECONDS = 0.4


def _obtainable() -> set[str]:
    from game.data.classes import HERO_CLASSES
    found = {split_upgrade(key)[0] for pool in GEAR_POOLS.values() for key in pool}
    for entry in HERO_CLASSES.values():
        found.update(split_upgrade(key)[0] for key in
                     (entry.weapon, entry.armor, getattr(entry, "shield", None)) if key)
    return found


_REAL = _obtainable()
#: Page -> every item that belongs on it, in the order of the item tables.
PAGES: dict[str, tuple[str, ...]] = {
    "weapons": tuple(sorted((key for key in WEAPONS if key in _REAL),
                            key=lambda key: (WEAPONS[key].tier, WEAPONS[key].name))),
    "armors": tuple(sorted((key for key in (*ARMORS, *SHIELDS) if key in _REAL),
                           key=lambda key: ((ARMORS.get(key) or SHIELDS.get(key)).tier,
                                            (ARMORS.get(key) or SHIELDS.get(key)).name))),
    "potions": tuple(POTION_KEYS),
    "scrolls": tuple(SCROLL_KEYS),
}
TITLES = {"weapons": "Fegyverek", "armors": "Páncélok", "potions": "Italok",
          "scrolls": "Tekercsek", "floors": "Szintek"}
#: These survive the hero.
LASTING = ("weapons", "armors")

COMPLETE = {
    "weapons": ("A fegyvermester polca", "Nincs penge, bot vagy íj a mélyben, amelyet ne "
                "tartottál volna a kezedben. Ha a kovácsok tudnák, mi mindent láttál, tőled "
                "kérnének tanácsot."),
    "armors": ("A vándor vértterme", "Vászontól a lemezvértig minden védelmet megismertél, "
               "amit ember vagy törp valaha magára öltött. A horpadások mind mesélnek, és te "
               "már érted a nyelvüket."),
    "potions": ("Minden üveg felirata", "Az utolsó ismeretlen ital is megadta magát. Színről, "
                "szagról és a gyomrod emlékeiről már csukott szemmel is felismered "
                "valamennyit. Ezen az úton nem ér több meglepetés, legalábbis üvegből nem."),
    "scrolls": ("A rúnák olvasója", "Nincs többé néma pergamen: minden rúna megszólalt a "
                "hangodon. A következő vándornak megint idegenek lesznek, de ezt az utat te "
                "már végigolvastad."),
}


class Almanac:
    """The lasting half: weapons and armour of every run."""

    def __init__(self) -> None:
        self.found: dict[str, int] = {}     # item -> floor of the first find
        self.done: set[str] = set()
        self.load()

    @staticmethod
    def path():
        return settings_path().with_name("almanac.json")

    def load(self) -> None:
        try:
            data = json.loads(self.path().read_text(encoding="utf-8"))
            self.found = {str(key): max(1, min(26, int(floor)))
                          for key, floor in dict(data.get("found", {})).items()
                          if key in _REAL}
            self.done = {str(key) for key in data.get("done", ()) if key in LASTING}
        except (OSError, ValueError, TypeError, AttributeError):
            self.found, self.done = {}, set()

    def save(self) -> None:
        try:
            self.path().write_text(json.dumps(
                {"found": self.found, "done": sorted(self.done)}, ensure_ascii=False,
                indent=1), encoding="utf-8")
        except OSError:
            pass                            # never worth crashing a run

    # ------------------------------------------------------------------
    def known(self, player, page: str) -> dict[str, int]:
        """Items ticked off on a page, with the floor they were found on."""
        if page in LASTING:
            return {key: player.found_on.get(key, self.found.get(key, 0))
                    for key in PAGES[page] if key in player.found_on or key in self.found}
        learnt = player.identified_potions if page == "potions" else player.identified_scrolls
        return {key: player.learnt_on.get(key, 1) for key in PAGES[page] if key in learnt}

    def progress(self, player, page: str) -> tuple[int, int]:
        return len(self.known(player, page)), len(PAGES[page])

    def note(self, player, floor: int) -> list[str]:
        """Write down whatever is new; returns the pages completed just now."""
        changed = False
        for key, count in player.inventory.items():
            base = split_upgrade(key)[0]
            if count <= 0 or base in player.found_on:
                continue
            player.found_on[base] = floor
            if base in _REAL and base not in self.found:
                self.found[base] = floor
                changed = True
        for base in player.identified_potions | player.identified_scrolls:
            player.learnt_on.setdefault(base, floor)
        fresh = []
        for page in PAGES:
            finished = self.done if page in LASTING else player.almanac_done
            have, total = self.progress(player, page)
            if page not in finished and have >= total:
                finished.add(page)
                changed = changed or page in LASTING
                fresh.append(page)
        if changed:
            self.save()
        return fresh


def by_floor(player) -> list[tuple[int, list[str]]]:
    """This run's finds, floor by floor (what is not a treasure is left out)."""
    floors: dict[int, list[str]] = {}
    for base, floor in player.found_on.items():
        if base == "dew_vial":
            continue
        floors.setdefault(floor, []).append(base)

    def order(base: str):
        kinds = (WEAPONS, ARMORS, SHIELDS, KEYS)
        # Bottles and scrolls keep the order of finding: the alphabet would
        # hint at what is still unknown.
        kind = next((n for n, table in enumerate(kinds) if base in table), 9)
        return kind, base if kind < 9 else ""

    return [(floor, sorted(floors[floor], key=order)) for floor in sorted(floors)]
