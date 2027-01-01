"""What the crown of the dwarf king offers: one of three powers per class.

As in the original, the crown turns the armour the hero wears into his heroic
armour.  It keeps everything it was (protection, level, enchantment, even a
curse) and carries the power; only the serial in its key becomes ``hero``.
The rules live in :mod:`game.core.crown_powers`.
"""

from __future__ import annotations

from game.data.abilities import ABILITIES, Ability
from game.data.classes import base_class_key

KEY = "kings_crown"
#: The serial of the one armour the crown has touched.
TAG = "hero"
COOLDOWN = 45.0


def _power(key: str, name: str, icon: str, text: str, **more) -> Ability:
    return Ability(key=key, name=name, icon=icon, kind=key, description=text, cooldown=COOLDOWN, **more)


POWERS: dict[str, tuple[Ability, ...]] = {
    "harcos": (
        _power("crown_leap", "Királyi ugrás", "step",
               "6 mezőt ugrik; 2,5 mezős körben 3d8 + ERŐ sebzés és 2 mp kábítás.",
               windup=0.15, reach=6.0, radius=2.5, dice=(3, 8, 0), status_duration=2.0, color=(244, 204, 112)),
        _power("crown_shockwave", "Lökéshullám", "strike",
               "5 mezős kúpban 4d8 + ERŐ sebzés és 4 mp sántulás.",
               windup=0.30, reach=5.0, dice=(4, 8, 0), status_duration=4.0, color=(232, 176, 104)),
        _power("crown_endure", "Kitartás", "bash",
               "4 mp-ig 75%-kal kevesebbet sebződik; aztán 3 ütésben visszaadja a felfogott sebzés felét.",
               windup=0.05, duration=4.0, color=(206, 214, 226)),
    ),
    "varazslo": (
        _power("crown_blast", "Elemi robbanás", "nova",
               "4,5 mezős körben 6d6 + INT sebzés, a legjobb pálcája elemével; pálca nélkül tűz.",
               windup=0.30, radius=4.5, dice=(6, 6, 0), scale="INT", color=(250, 150, 70)),
        _power("crown_wild_magic", "Vad mágia", "chain",
               "Négy lövés a saját pálcáiból a célra, töltet nélkül.",
               windup=0.20, reach=9.0, scale="INT", color=(178, 130, 250)),
        _power("crown_beacon", "Térugró jelző", "step",
               "Jelzőt tesz le. Újra megnyomva visszaugrik hozzá, ha ugyanazon a szinten van.",
               windup=0.10, scale="INT", color=(120, 220, 250)),
    ),
    "zsivany": (
        _power("crown_smoke", "Füstugrás", "smoke",
               "6 mezőt ugrik; a régi helyén 3 mezőn belül mindenki 5 mp-re megvakul.",
               windup=0.08, reach=6.0, radius=3.0, status_duration=5.0, color=(150, 146, 170)),
        _power("crown_verdict", "Halálítélet", "mark",
               "8 mp-ig +50% sebzés gyűlik a célpontra, és a végén egyszerre sújt le rá.",
               windup=0.15, reach=8.0, duration=8.0, power=0.5, color=(214, 54, 82)),
        _power("crown_clone", "Árnymás", "decoy",
               "Árnyéka 12 mp-ig vele harcol, a sebzése felével.",
               windup=0.15, duration=12.0, power=0.5, color=(126, 106, 176)),
    ),
    "koborlo": (
        _power("crown_blades", "Szellempengék", "knives",
               "Három célpontra lő, mindegyikre a fegyvere teljes sebzésével.",
               windup=0.20, reach=9.0, max_targets=3, projectile_speed=760.0, scale="DEX", color=(150, 232, 236)),
        _power("crown_nature", "A természet ereje", "freerun",
               "10 mp-ig másfélszer gyorsabban mozog és támad.",
               windup=0.05, duration=10.0, power=0.5, color=(132, 220, 110)),
        _power("crown_hawk", "Szellemsólyom", "mark",
               "20 mp-ig támad, és 8 mezős körben felfedi a pályát.",
               windup=0.15, duration=20.0, reach=8.0, color=(170, 226, 250)),
    ),
}
ALL: dict[str, Ability] = {power.key: power for powers in POWERS.values() for power in powers}
ABILITIES.update(ALL)

#: Heroic armour: one for every class and every path.
ARMOR_NAMES = {
    "harcos": "A hős lemezvértje", "gladiator": "Az aréna bajnokának vértje", "kensai": "A mester mellénye",
    "varazslo": "A hős talárja", "nekromanta": "A csontok urának talárja", "warlock": "A lélektolvaj talárja",
    "zsivany": "A hős zubbonya", "bergyilkos": "A néma halál zubbonya", "szabadfuto": "A szélfutó zubbonya",
    "koborlo": "A hős köpenye", "vador": "Az erdő köpenye", "mesterlovesz": "A mesterlövész köpenye",
}


def choices(hero_class: str | None) -> tuple[Ability, ...]:
    return POWERS[base_class_key(hero_class)]


def is_hero_armor(key: str | None) -> bool:
    return str(key or "").partition("?")[2] == TAG


def outfit(player) -> str | None:
    """Which heroic armour the hero shows right now (``None``: an ordinary one)."""
    if not getattr(player, "crown_power", ""):
        return None
    if getattr(player, "is_kensai", False):
        return "kensai"                         # no armour: the crown sits in his gown
    return kind_of(player) if is_hero_armor(getattr(player, "armor_key", "")) else None


def kind_of(player) -> str:
    """His path, if he has chosen one, else his class."""
    return player.hero_class if player.hero_class in ARMOR_NAMES else base_class_key(player.hero_class)
