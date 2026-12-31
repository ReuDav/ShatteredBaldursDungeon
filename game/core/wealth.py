"""The ring of wealth: now and then a kill or a chest gives something more.

The extra find comes with a turning flare whose colour tells how good it is,
as in the original: green, blue, purple and gold.
"""

from __future__ import annotations

from game.core import jewels
from game.data.items import GEAR_POOLS, gear_drop, item_display_name, split_upgrade
from game.data.plants import SEED_KEYS
from game.data.wands import WAND_KEYS

#: Chance of an extra find for each 100% more wealth.
KILL, CHEST = 0.16, 0.40
FLARE_SECONDS = 3.0
#: share, name and colour of the four grades
GRADES = ((0.60, "Szerencsés lelet", (70, 240, 90)), (0.25, "Értékes lelet", (60, 170, 255)),
          (0.11, "Ritka lelet", (184, 84, 255)), (0.04, "Kivételes lelet", (255, 178, 40)))
_TREATS = (
    ("heal_potion", "small_heal", "bread", "meat", "antidote", *sorted(SEED_KEYS)[:6]),
    ("greater_heal", "haste", "mind_vision", "invisibility", "identify", "magic_mapping", "teleportation", "recharging"),
    ("holy_water", "ward_draught", "experience", "remove_curse", "enchantment", "mirror_image"),
)


#: Never, at any level of the ring: whatever raises gear or strength for good.
FORBIDDEN = frozenset(("upgrade_scroll", "strength_potion", "might"))


def _pick(rng, grade: int, zone: str) -> str:
    if grade < 3:
        return rng.choice(_TREATS[grade])
    if rng.random() < 0.3:
        return rng.choice(sorted(WAND_KEYS))
    return gear_drop(rng.choice(GEAR_POOLS.get(zone, GEAR_POOLS["sewers"])), rng)
    return key


def bonus_find(engine, x: float, y: float, chance: float) -> str | None:
    """Roll for an extra find at a spot; shows the flare and names it."""
    more = jewels.wealth(engine.player) - 1.0
    if more <= 0.0 or engine.rng.random() >= min(0.75, chance * more):
        return None
    roll, grade = engine.rng.random(), 0
    while grade < 3 and roll >= GRADES[grade][0]:
        roll -= GRADES[grade][0]
        grade += 1
    key = _pick(engine.rng, grade, engine.level.zone.key)
    if split_upgrade(key)[0] in FORBIDDEN:
        key = "greater_heal"
    _share, name, color = GRADES[grade]
    engine.add_fx("wealth_flare", x, y, FLARE_SECONDS, color, grade=grade)
    engine.add_floating(x, y - 44, name.upper(), color)
    engine.log.add(f"Gazdagság gyűrűje – {name.lower()}: {item_display_name(key, engine.player)}.", "loot")
    return key


__all__ = ["CHEST", "FORBIDDEN", "FLARE_SECONDS", "GRADES", "KILL", "bonus_find"]
