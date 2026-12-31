"""What things weigh, in pounds, and how much a hero can carry."""

from __future__ import annotations

from game.data.items import (ARMORS, CONSUMABLES, KEYS, SHIELDS, WEAPONS, is_helm,
                             is_scroll, is_thrown_weapon, split_upgrade, weapon_is_two_handed)

#: Pounds for each strength from 3 upwards (16 -> 120, as in the old rules).
_CAPACITY = (20, 25, 30, 38, 46, 56, 68, 80, 85, 90, 95, 100, 110, 120, 140, 170, 200)
OVER_SLOW, CRUSHED_SLOW = 0.75, 0.50
CRUSHED = 1.25                  # share of the limit from which it gets worse

_WEAPONS = {
    "dagger": 1, "poisoned_dagger": 1, "dirk": 1, "knuckleduster": 1, "wand": 1, "sling": 1, "whip": 2,
    "worn_shortsword": 3, "shortsword": 3, "wakizashi": 3, "sai": 2, "sickle": 3, "ninjato": 4,
    "cudgel": 3, "club": 3, "rapier": 4, "scimitar": 4, "sword": 5, "katana": 5, "longsword": 5,
    "runic_blade": 5, "assassins_blade": 4, "mage_staff": 4, "quarterstaff": 4, "hand_axe": 5,
    "light_hammer": 5, "spear": 5, "bastard_sword": 8, "mace": 8, "pickaxe": 8, "battle_axe": 7,
    "morning_star": 10, "flail": 10, "broadsword": 10, "stone_gauntlet": 8, "glaive": 10,
    "war_scythe": 10, "greatsword": 12, "greataxe": 14, "war_hammer": 16, "bow": 3, "shortbow": 2,
    "longbow": 4, "composite_longbow": 5, "light_crossbow": 6, "crossbow": 8, "heavy_crossbow": 12,
}
_THROWN = {"javelin": 2, "trident": 3, "throwing_spear": 2, "fishing_spear": 2, "throwing_hammer": 3,
           "throwing_club": 2, "tomahawk": 2, "heavy_boomerang": 2, "bolas": 1, "force_cube": 3,
           "boomerang": 1, "throwing_stone": 0.5}
_ARMORS = {"none": 0, "cloth": 3, "robes": 4, "leather": 10, "studded": 13, "hide": 15, "chain": 20,
           "scale": 24, "splint": 26, "plate": 32, "full_plate": 40, "epic_armor": 36}
_SHIELDS = {"buckler": 2, "small_shield": 3, "round_shield": 5, "medium_shield": 6, "kite": 8,
            "large_shield": 10, "greatshield": 14, "epic_shield": 12}
#: They decide a run: nobody should have to leave them behind.
_FREE = frozenset(("amulet", "ankh", "tengu_mask", "dew_vial", "upgrade_scroll", "strength_potion"))
_FOOD = {"ration": 1.0, "meat": 1.0, "bread": 0.5, "fruit": 0.2}


def item_weight(key: str) -> float:
    base = split_upgrade(key)[0]
    if base in _FREE or base in KEYS:
        return 0.0
    if base in WEAPONS:
        if is_thrown_weapon(base):
            return float(_THROWN.get(base, 0.3))
        return float(_WEAPONS.get(base, 12 if weapon_is_two_handed(base) else 5))
    if base in ARMORS:
        return 3.0 if is_helm(base) else float(_ARMORS.get(base, 20))
    if base in SHIELDS:
        return float(_SHIELDS.get(base, 6))
    kind = getattr(CONSUMABLES.get(base), "kind", "")
    if kind == "food":
        return _FOOD.get(base, 0.5)
    if kind in ("seed", "ring", "necklace") or is_scroll(base):
        return 0.1
    return 1.0 if kind == "wand" else 0.5


def capacity(strength: int) -> int:
    index = max(0, int(strength) - 3)
    return _CAPACITY[index] if index < len(_CAPACITY) else 200 + 20 * (index - len(_CAPACITY) + 1)


def load_of(player) -> float:
    return sum(item_weight(key) * count for key, count in player.inventory.items() if count > 0)


def burden(player) -> int:
    """0 free, 1 overloaded, 2 crushed by the weight."""
    if getattr(player, "godmode", False):
        return 0
    share = load_of(player) / max(1, capacity(player.strength))
    return 0 if share <= 1.0 else 1 if share <= CRUSHED else 2


def speed_share(player) -> float:
    return (1.0, OVER_SLOW, CRUSHED_SLOW)[burden(player)]


def pounds(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".").replace(".", ",")


__all__ = ["CRUSHED", "burden", "capacity", "item_weight", "load_of", "pounds", "speed_share"]
