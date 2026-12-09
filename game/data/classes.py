"""Playable hero classes.

All class numbers live here as data so the main menu, the save file and the
player object stay in sync.  The class only changes the starting character:
the AD&D style rules (THAC0, AC, saves, criticals) remain shared.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class HeroClass:
    key: str
    name: str
    title: str
    description: str
    stats: dict[str, int]
    max_hp: int
    thac0: int
    weapon: str
    armor: str
    shield: str | None
    weapons: tuple[str, ...]
    abilities: tuple[str, ...] = ()
    inventory: dict[str, int] = field(default_factory=dict)
    color: tuple[int, int, int] = (198, 176, 140)
    accent: tuple[int, int, int] = (122, 92, 52)
    portrait: tuple[int, int, int] = (54, 44, 34)


HERO_CLASSES: dict[str, HeroClass] = {
    "harcos": HeroClass(
        key="harcos",
        name="Harcos",
        title="A Pajzs Fala",
        description=(
            "Erős, páncélozott közelharcos. Sok életerő, jó THAC0 és sorozatos "
            "kardcsapások. Kezdő felszerelés: ősi kard, láncing és sárkánypajzs."
        ),
        stats={"STR": 17, "DEX": 13, "CON": 16, "INT": 9, "WIS": 10, "CHA": 10},
        max_hp=48,
        thac0=19,
        weapon="sword",
        armor="chain",
        shield="buckler",
        weapons=("sword", "dagger"),
        abilities=("power_strike", "shield_bash", "battle_cry"),
        inventory={"heal_potion": 3, "holy_water": 1},
        color=(205, 186, 148),
        accent=(142, 54, 40),
        portrait=(48, 40, 34),
    ),
    "koborlo": HeroClass(
        key="koborlo",
        name="Kóborló",
        title="A Vadon Vándora",
        description=(
            "Fürge, kitartó felfedező. Kiegyensúlyozott statisztikák, gyors tőr "
            "és jó mentődobások. Kezdő felszerelés: mérgezett tőr, bőrvért, kis pajzs."
        ),
        stats={"STR": 14, "DEX": 17, "CON": 14, "INT": 10, "WIS": 13, "CHA": 11},
        max_hp=38,
        thac0=19,
        weapon="poisoned_dagger",
        armor="leather",
        shield="buckler",
        weapons=("poisoned_dagger", "bow", "dagger"),
        abilities=("aimed_shot", "snare_trap", "hunters_mark"),
        inventory={"heal_potion": 3, "antidote": 2, "holy_water": 1},
        color=(158, 178, 132),
        accent=(74, 96, 58),
        portrait=(38, 44, 32),
    ),
    "varazslo": HeroClass(
        key="varazslo",
        name="Varázsló",
        title="A Szem Tanítványa",
        description=(
            "Törékeny, de halálos távoli mágus. Kevés HP, gyenge THAC0, viszont a "
            "szikra-pálca távolról sebez. Kezdő felszerelés: pálca, vándorköpeny."
        ),
        stats={"STR": 9, "DEX": 14, "CON": 12, "INT": 17, "WIS": 13, "CHA": 11},
        max_hp=26,
        thac0=20,
        weapon="wand",
        armor="robes",
        shield=None,
        weapons=("wand", "dagger"),
        abilities=("arcane_missile", "frost_nova", "chain_lightning"),
        inventory={"heal_potion": 2, "greater_heal": 1, "ward_draught": 1},
        color=(168, 146, 206),
        accent=(96, 68, 156),
        portrait=(40, 34, 54),
    ),
    "zsivany": HeroClass(
        key="zsivany",
        name="Zsivány",
        title="Az Árnyak Pengéje",
        description=(
            "Villámgyors, ravasz és törékeny. Kiváló ÜGY, gyors támadások, sok "
            "használati tárgy. Kezdő felszerelés: mérgezett tőr és bőrvért."
        ),
        stats={"STR": 11, "DEX": 18, "CON": 12, "INT": 12, "WIS": 10, "CHA": 14},
        max_hp=32,
        thac0=20,
        weapon="poisoned_dagger",
        armor="leather",
        shield=None,
        weapons=("poisoned_dagger", "dagger"),
        abilities=("backstab", "smoke_bomb", "shadow_step"),
        inventory={"heal_potion": 2, "antidote": 2, "holy_water": 1},
        color=(158, 148, 126),
        accent=(84, 76, 54),
        portrait=(36, 34, 30),
    ),
}

DEFAULT_CLASS = "harcos"
CLASS_ORDER = ("harcos", "koborlo", "varazslo", "zsivany")


def hero_class(key: str | None) -> HeroClass:
    """Return a class by key, falling back to the fighter."""
    if key and key in HERO_CLASSES:
        return HERO_CLASSES[key]
    return HERO_CLASSES[DEFAULT_CLASS]
