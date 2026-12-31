"""The thirteen wands: names, numbers and drop odds.

The formulas follow Shattered Pixel Dungeon 3.3.8 (``items/wands``).  Two rules
are this game's own:

* a wand holds ONE charge.  Its recharge time is rolled per copy, 15-35
  seconds, and every upgrade shortens it by 0.75 seconds;
* because SPD wands start with several charges, direct damage, the
  Transfusion barrier and the Corruption power are doubled (``CHARGE_FACTOR``).  Fireblast and Regrowth grow in three steps instead,
  as they do in SPD when more charges are spent at once.

The rolled recharge time is part of the item key, in tenths of a second:
``wand_frost+3^274`` recharges in 27.4 s at +0 and in 25.15 s at +3.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

CHARGE_MARK = "^"
RECHARGE_RANGE = (15.0, 35.0)
RECHARGE_DEFAULT = 25.0             # a copy without a rolled time (console)
RECHARGE_PER_LEVEL = 0.75
RECHARGE_MIN = 2.0
CHARGE_FACTOR = 2

# SPD: Wand.random() -> +0 2/3, +1 4/15, +2 1/15.
LEVEL_ODDS = ((0, 2.0 / 3.0), (1, 4.0 / 15.0), (2, 1.0 / 15.0))
# SPD ShopRoom: the rare pedestal holds a +0 wand one time in ten.
SHOP_CHANCE = 0.10
# SPD CrystalVaultRoom: wand, ring or artifact with equal odds.
VAULT_CHANCE = 1.0 / 3.0
BASE_VALUE = 75                     # SPD Wand.value()


@dataclass(frozen=True)
class Wand:
    key: str
    name: str
    color: tuple[int, int, int]
    description: str


WANDS: dict[str, Wand] = {wand.key: wand for wand in (
    Wand("wand_magic_missile", "Varázslövedék pálcája", (150, 178, 255),
         "Biztosan találó mágikus lövedék. Utána 4 mp-ig egy másik pálcád "
         "ennek a pálcának a szintjén süthető el, ha ez az erősebb."),
    Wand("wand_fireblast", "Tűzcsapás pálcája", (244, 116, 44),
         "Tűzkúp, amely felgyújtja az ellenfeleket. A füvet, polcot, hordót, "
         "torlaszt, zászlót és szőnyeget parázzsá égeti."),
    Wand("wand_frost", "Fagy pálcája", (70, 219, 226),
         "Jeges sugár: sebez és lelassít, vízben tovább. Az átfagyott "
         "célpontot kevésbé sebzi, a tüzet eloltja."),
    Wand("wand_lightning", "Villám pálcája", (246, 226, 104),
         "Villám, amely a közel álló ellenfelekre is átugrik, vízben "
         "messzebbre. Ha te is vízben állsz mellettük, téged is megráz."),
    Wand("wand_disintegration", "Szétbontás pálcája", (190, 92, 236),
         "Sugár, amely falon és ellenfélen is áthatol. Minden további "
         "célpont egy szinttel erősíti. Az útjába eső éghető díszt elpusztítja."),
    Wand("wand_prismatic_light", "Prizmafény pálcája", (250, 246, 214),
         "Fénysugár: vakít, feltárja a térképet és a csapdákat az útján. "
         "Élőholtat és démont harmadával jobban sebez."),
    Wand("wand_corrosion", "Korrózió pálcája", (214, 126, 79),
         "Maró gázsávot lő, amely oldalra szélesedik. A gázban állók folyamatosan "
         "sebződnek, és romlik a védelmük."),
    Wand("wand_living_earth", "Élő föld pálcája", (168, 118, 34),
         "Kőszilánkok: a sebzés pajzsponttá is válik rajtad. Ha elég kő "
         "gyűlt össze, Kőőrző kel fel, és melletted harcol."),
    Wand("wand_blast_wave", "Lökéshullám pálcája", (206, 208, 214),
         "Robbanás, amely elkábítja és szétlöki az ellenfeleket. Falnak "
         "csapódva sebződnek, szakadékba lökve lezuhannak. Vigyázz: közelről "
         "téged is hátralök, akár a szakadékba."),
    Wand("wand_corruption", "Megrontás pálcája", (118, 62, 150),
         "Megronthatja az ellenfelet, aki ettől melletted harcol. Minél "
         "sebesültebb, annál könnyebb. Ha ellenáll, legyengül."),
    Wand("wand_warding", "Őrszem pálcája", (178, 66, 244),
         "Őrszemet idéz, amely másodpercenként rálő a közeli ellenfelekre. "
         "Újra rásütve fokozatot lép: az első három fokozat 1, 3 és 5 lövés "
         "után elhalványul, a 4–6. fokozat a saját életerejéből lő."),
    Wand("wand_regrowth", "Újranövés pálcája", (124, 197, 118),
         "Magas füvet növeszt kúp alakban, a benne állókat "
         "legyökerezteti. Növényt is teremhet, +9-től Lótuszt, amely "
         "megőrzi a magokat."),
    Wand("wand_transfusion", "Vérátömlesztés pálcája", (212, 62, 114),
         "Ellenfélen: elbűvöli, az élőholtat megsebzi, téged pajzsponttal véd. "
         "Szövetségesen: saját életerődből gyógyítja."),
)}
WAND_KEYS: tuple[str, ...] = tuple(WANDS)


# ---------------------------------------------------------------------------
# Item keys
# ---------------------------------------------------------------------------
def split_charge(key: str) -> tuple[str, int | None]:
    """``"wand_frost+3^274"`` -> ``("wand_frost+3", 274)``."""
    text = str(key or "")
    base, mark, tail = text.rpartition(CHARGE_MARK)
    if mark and base and tail.isdigit():
        return base, int(tail)
    return text, None


def with_charge(key: str, tenths: int | None) -> str:
    base, _old = split_charge(key)
    if tenths is None:
        return base
    low, high = (round(edge * 10) for edge in RECHARGE_RANGE)
    return f"{base}{CHARGE_MARK}{max(low, min(high, int(tenths)))}"


def is_wand(key: str | None) -> bool:
    return split_charge(key or "")[0].partition("+")[0] in WANDS


def wand_level(key: str) -> int:
    _base, _plus, level = split_charge(key)[0].partition("+")
    return int(level) if level.isdigit() else 0


def recharge_time(key: str) -> float:
    """Seconds between two zaps of this very copy."""
    text, tenths = split_charge(key)
    base = RECHARGE_DEFAULT if tenths is None else tenths / 10.0
    return max(RECHARGE_MIN, base - RECHARGE_PER_LEVEL * wand_level(text))


def roll_wand(rng, level: int | None = None) -> str:
    """A random wand: every kind is equally likely, as in SPD."""
    key = rng.choice(WAND_KEYS)
    if level is None:
        roll, level = rng.random(), 0
        for step, chance in LEVEL_ODDS:
            level = step
            roll -= chance
            if roll < 0.0:
                break
    low, high = (round(edge * 10) for edge in RECHARGE_RANGE)
    return with_charge(f"{key}+{level}" if level else key, rng.randint(low, high))


# ---------------------------------------------------------------------------
# Strength by level
# ---------------------------------------------------------------------------
def power_step(level: int) -> int:
    """1, 2 or 3 "charges" at once: from +0, +4 and +9."""
    return 1 + (level >= 4) + (level >= 9)


def _twice(low, high) -> tuple[int, int]:
    return round(low * CHARGE_FACTOR), round(high * CHARGE_FACTOR)


def wand_stats(key: str, level: int | None = None) -> dict:
    """Every number of a wand at one level; damage is ``(low, high)``."""
    base = split_charge(key)[0].partition("+")[0]
    n = max(0, wand_level(key) if level is None else int(level))
    p = power_step(n)
    if base == "wand_magic_missile":
        return dict(damage=_twice(2 + n, 8 + 2 * n), reach=10.0, boost_seconds=4.0)
    if base == "wand_fireblast":
        low, high = (1 + n) * p, p * (2 * p + 2 * n)
        damage = _twice(low, high) if p == 1 else (low, high)
        return dict(damage=damage, reach=3.0 + 2.0 * p, angle=30.0 + 20.0 * p,
                    burn=4.0 + 0.2 * n, cripple=4.0 if p == 2 else 0.0,
                    stun=2.0 if p == 3 else 0.0)
    if base == "wand_frost":
        return dict(damage=_twice(2 + n, 8 + 5 * n), reach=10.0,
                    chill=2.0 + n, chill_water=4.0 + n)
    if base == "wand_lightning":
        return dict(damage=_twice(5 + n, 10 + 5 * n), reach=10.0,
                    jump=1.6, jump_water=2.6)
    if base == "wand_disintegration":
        return dict(damage=_twice(2 + n, 8 + 4 * n), reach=min(20.0, 6.0 + 2.0 * n))
    if base == "wand_prismatic_light":
        return dict(damage=_twice(1 + n, 5 + 3 * n), reach=12.0,
                    holy=1.333, blind_chance=1.0 - 3.0 / (5.0 + n),
                    blind=2.0 + n * 0.333)
    if base == "wand_corrosion":
        return dict(damage=(2 + n, 2 + n), reach=9.0, seconds=6.0,
                    radius=1.6 * math.sqrt(1.0 + 0.2 * n))
    if base == "wand_living_earth":
        return dict(damage=_twice(4, 6 + 2 * n), reach=10.0, armor=16 + 8 * n)
    if base == "wand_blast_wave":
        return dict(damage=_twice(1 + n, 3 + 3 * n), reach=9.0, radius=1.6,
                    push=3.0 + n, push_near=1.5 + n / 2.0, stun=1.5 + 0.1 * n)
    if base == "wand_corruption":
        return dict(damage=None, reach=9.0, power=(3.0 + n / 3.0) * CHARGE_FACTOR,
                    weaken=(6.0 + 3.0 * n) / 2.0)
    if base == "wand_warding":
        return dict(damage=(2 + n, 8 + 4 * n), reach=7.0, energy=2 + n)
    if base == "wand_regrowth":
        return dict(damage=None, reach=3.0 + 2.0 * p, angle=30.0 + 20.0 * p,
                    grass=round((3.67 + n / 3.0) * p), root=2.5 + 0.4 * n,
                    pod=p / 6.0, plant=p / 3.0)
    if base == "wand_transfusion":
        return dict(damage=_twice(3 + n, 6 + 2 * n), reach=9.0,
                    barrier=(5 + n) * CHARGE_FACTOR, charm=2.5 + 0.2 * n,
                    self_cost=0.05, heal_extra=3 * n)
    raise KeyError(f"unknown wand: {key}")


def _number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def wand_lines(key: str, level: int | None = None) -> list[str]:
    """The numbers in words, for tooltips and the examiner."""
    base = split_charge(key)[0].partition("+")[0]
    s = wand_stats(key, level)
    lines = []
    if s["damage"]:
        low, high = s["damage"]
        band = str(low) if low == high else f"{low}–{high}"
        lines.append({"wand_corrosion": f"Sebzés: {band} másodpercenként",
                      "wand_warding": f"Őrszem sebzése: {band}",
                      "wand_transfusion": f"Sebzés élőholton: {band}",
                      }.get(base, f"Sebzés: {band}"))
    n = _number
    lines += {
        "wand_magic_missile": lambda: [f"Átadott szint: {n(s['boost_seconds'])} mp-ig"],
        "wand_fireblast": lambda: [
            f"Kúp: {n(s['reach'])} csempe, {n(s['angle'])}°", f"Égés: {n(s['burn'])} mp",
            *([f"Sántulás: {n(s['cripple'])} mp"] if s["cripple"] else []),
            *([f"Kábulás: {n(s['stun'])} mp"] if s["stun"] else [])],
        "wand_frost": lambda: [f"Lassulás: {n(s['chill'])} mp (vízben "
                               f"{n(s['chill_water'])})"],
        "wand_lightning": lambda: [f"Átugrás: {n(s['jump'])} csempe (vízben "
                                   f"{n(s['jump_water'])})"],
        "wand_disintegration": lambda: [f"Hatótáv: {n(s['reach'])} csempe, falon át"],
        "wand_prismatic_light": lambda: [
            f"Vakítás: {round(s['blind_chance'] * 100)}%, {n(s['blind'])} mp"],
        "wand_corrosion": lambda: [f"Gázsáv: {n(2 * s['radius'])} csempe széles, "
                                   f"{n(s['seconds'])} mp"],
        "wand_living_earth": lambda: [f"Kőőrző ennyi kőnél: {s['armor']}"],
        "wand_blast_wave": lambda: [f"Lökés: {n(s['push'])} csempe (mellette "
                                    f"{n(s['push_near'])})",
                                    f"Kábulás: {n(s['stun'])} mp, falnak csapódva több"],
        "wand_corruption": lambda: [f"Megrontó erő: {n(s['power'])}",
                                    f"Gyengítés: {n(s['weaken'])} mp"],
        "wand_warding": lambda: [f"Őrszem-energia: {s['energy']} (a fokozatok összege)"],
        "wand_regrowth": lambda: [f"Fű: {s['grass']} csempe", f"Gyökér: {n(s['root'])} mp",
                                  f"Növény: {round(s['plant'] * 100)}%"],
        "wand_transfusion": lambda: [f"Pajzspont: {s['barrier']}",
                                     f"Elbűvölés: {n(s['charm'])} mp"],
    }[base]()
    return lines


def wand_summary(key: str) -> str:
    """Level, numbers and recharge time in one line."""
    return (f"{'. '.join(wand_lines(key))}. "
            f"Újratöltés: {_number(recharge_time(key))} mp.")
