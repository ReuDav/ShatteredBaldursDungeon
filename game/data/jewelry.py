"""Rings and necklaces: lasting gifts for whoever wears them.

A hero wears two rings and one necklace.  The twelve rings follow Shattered
Pixel Dungeon: each has a power, one more than its upgrade level, two equal
rings add up, and every effect grows with a fixed factor per point.  A curse
eats the power (0% and below) and holds the ring on the finger.  Necklaces are
simple: known at sight, never cursed, never upgraded.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

RING, NECKLACE = "ring", "necklace"
#: Worn-at slots of the inventory, and the player field behind each.
SLOTS = {"ring_1": RING, "ring_2": RING, "necklace": NECKLACE}
FIELDS = {"ring_1": "ring_key_1", "ring_2": "ring_key_2", "necklace": "necklace_key"}


@dataclass(frozen=True)
class Jewel:
    key: str
    name: str
    kind: str
    effect: str
    text: str
    color: tuple[int, int, int]
    value: int
    ac: int = 0                 # negative is better
    hit: int = 0
    damage: int = 0
    hp: int = 0
    stamina: float = 1.0        # speed at which stamina comes back
    regen: float = 1.0          # speed of the natural healing
    hunger: float = 1.0         # pace of the hunger clock
    fire: float = 1.0           # share of fire damage taken
    poison: float = 1.0         # share of poison damage taken
    exact: Callable[[int], str] | None = None   # what a ring does at one power


def _percent(value: float) -> str:
    return f"{value * 100:+.0f}%".replace("+0%", "0%").replace("-0%", "0%")


def _grows(per_point: float, limit: float = 99.0):
    return lambda n: _percent(min(limit, per_point ** n) - 1.0)


def _shrinks(per_point: float, least: float = 0.0):
    return lambda n: _percent(1.0 - max(least, per_point ** n))


#: Factor per point of power, straight from the original rings.
ARCANA, ELEMENTS, ENERGY, EVASION, FUROR = 1.175, 0.825, 1.175, 1.125, 1.09051
HASTE, DURABLE, TENACITY, WEALTH = 1.175, 1.2, 0.85, 1.2
#: Where the growth ends, so that no ring wins the game alone.
LEAST_HIT, MOST_FUROR, MOST_HASTE, MOST_ENERGY = 0.45, 1.8, 1.6, 3.0
LEAST_ELEMENTS, LEAST_TENACITY, MOST_WEALTH = 0.25, 0.35, 3.0
MIGHT_LIFE = 6

JEWELRY: dict[str, Jewel] = {jewel.key: jewel for jewel in (
    Jewel("ring_accuracy", "Pontosság gyűrűje", RING, "Biztosabb kézzel találsz.",
          "Borostyán köve úgy fordul a célpont felé, mint egy macska szeme.",
          (250, 190, 70), 75, exact=lambda n: f"{2 * n:+d} találat"),
    Jewel("ring_arcana", "Ősi titkok gyűrűje", RING, "Gyakrabban tör ki a fegyvered bűvölete.",
          "Ametisztjében lassan forog egy csillag. Aki sokáig nézi, betűket lát benne.",
          (176, 96, 246), 75, exact=lambda n: f"{_grows(ARCANA)(n)} bűvöleti esély"),
    Jewel("ring_elements", "Elemek gyűrűje", RING, "Véd a tűz, a méreg, a sav, a villám és a sötét mágia ellen.",
          "Négy apró kő ül benne, és egyik sem hajlandó a másik mellett csendben maradni.",
          (240, 120, 60), 75, exact=lambda n: f"{_shrinks(ELEMENTS, LEAST_ELEMENTS)(n)} elemi ellenállás"),
    Jewel("ring_energy", "Energia gyűrűje", RING, "Gyorsabban töltődnek a pálcák és a képességek.",
          "Topáza szikrázik, ha száraz a levegő, és csíp, ha türelmetlen vagy.",
          (250, 226, 90), 75, exact=lambda n: f"{_grows(ENERGY, MOST_ENERGY)(n)} töltési sebesség"),
    Jewel("ring_evasion", "Kitérés gyűrűje", RING, "Az ütések és lövések egy része melléd megy.",
          "Opál holdsarló. Viselője fél lépéssel mindig odébb áll, mint ahová az ütés érkezik.",
          (196, 226, 250), 75, exact=lambda n: f"{_shrinks(1 / EVASION, LEAST_HIT)(n)} kitérés"),
    Jewel("ring_force", "Erő gyűrűje", RING, "Hatalmassá teszi a puszta kezes és az ökölfegyveres ütéseidet.",
          "Vastag vaspánt, tompa kövekkel. Kézfogáskor illik levenni.",
          (214, 60, 52), 75, exact=lambda n: f"{n:+d} fokú ökölcsapás"),
    Jewel("ring_furor", "Dühöngés gyűrűje", RING, "Gyorsabban követik egymást a csapásaid.",
          "Két tüske közt gránát parázslik. A szívverésed egy idő után hozzá igazodik.",
          (236, 48, 76), 75, exact=lambda n: f"{_grows(FUROR, MOST_FUROR)(n)} támadási sebesség"),
    Jewel("ring_haste", "Sietség gyűrűje", RING, "Gyorsabban jársz és futsz.",
          "Szárnyas ezüst, olyan könnyű, hogy hordás közben el lehet felejteni.",
          (96, 214, 246), 75, exact=lambda n: f"{_grows(HASTE, MOST_HASTE)(n)} mozgási sebesség"),
    Jewel("ring_might", "Hatalom gyűrűje", RING, "Növeli az erődet és az életerődet.",
          "Koronás arany, benne egy rubin, ami nem vér, de úgy lüktet.",
          (246, 60, 90), 75, exact=lambda n: f"{n:+d} erő, {MIGHT_LIFE * n:+d} életerő"),
    Jewel("ring_sharpshooting", "Mesterlövész gyűrűje", RING, "Nagyobbat sebeznek a lövéseid és dobásaid, és tovább bírják a dobófegyvereid.",
          "Smaragd nyílhegy vörösréz pánton. Mindig arra mutat, amerre nézel.",
          (74, 214, 110), 75, exact=lambda n: f"{n:+d} távolsági sebzés, {_grows(DURABLE)(n)} tartósság"),
    Jewel("ring_tenacity", "Kitartás gyűrűje", RING, "Minél sebesültebb vagy, annál kisebbet sebeznek rajtad.",
          "Pajzs alakú gyémánt. Karcolatlan, pedig látszik rajta, hogy próbálták.",
          (232, 240, 250), 75, exact=lambda n: f"legfeljebb {_shrinks(TENACITY, LEAST_TENACITY)(n)} sebzéscsökkentés"),
    Jewel("ring_wealth", "Gazdagság gyűrűje", RING, "Több aranyat találsz, és az ellenfelek többet hagynak maguk után.",
          "Aranypénzekből kovácsolták. Halkan csörög, valahányszor kinyitsz egy ládát.",
          (246, 206, 70), 75, exact=lambda n: f"{_grows(WEALTH, MOST_WEALTH)(n)} arany és zsákmány"),
    Jewel("necklace_bulwark", "Pajzshordó nyaklánca", NECKLACE, "-1 AC, +10 életerő",
          "Egy régi testőr viselte. A foglalaton több a horpadás, mint a díszítés.",
          (74, 134, 246), 160, ac=-1, hp=10),
    Jewel("necklace_pilgrim", "Zarándok gyöngysora", NECKLACE, "33%-kal lassabb éhezés",
          "Minden gyöngy egy nap gyaloglás. A borostyán az utolsó, amikor megérkezel.",
          (250, 190, 90), 90, hunger=2.0 / 3.0),
    Jewel("necklace_hunter", "Vadász agyarai", NECKLACE, "Kétszer olyan gyors gyógyulás",
          "Három agyar, három vad, három seb, ami begyógyult.",
          (74, 206, 110), 130, regen=2.0),
    Jewel("necklace_sun", "Napfény medál", NECKLACE, "Fele méregsebzés",
          "Sötétben is halványan dereng, mérges levegőben pedig ragyog.",
          (172, 92, 240), 100, poison=0.5),
)}
RINGS = tuple(key for key, jewel in JEWELRY.items() if jewel.kind == RING)
NECKLACES = tuple(key for key, jewel in JEWELRY.items() if jewel.kind == NECKLACE)
#: The first, simple rings of the development builds and what became of them.
RENAMED = {"ring_guard": "ring_evasion", "ring_sharp_eye": "ring_accuracy", "ring_wrath": "ring_force",
           "ring_life": "ring_might", "ring_wind": "ring_haste", "ring_salamander": "ring_elements"}

#: One waits somewhere in every region, and any chest may hold another.
CHEST_CHANCE = 0.04
#: A diamond chest without a wand holds a ring this often.
VAULT_RING_CHANCE = 0.75
#: Upgrade levels and curses of a found ring, as in the original.
_LEVELS = ((0, 2 / 3), (1, 4 / 15), (2, 1 / 15))
CURSE_CHANCE = 0.30
_CURSES = ((1, 0.50), (2, 0.35), (3, 0.15))


@lru_cache(maxsize=4096)
def base_of(key: str | None) -> str:
    """``ring_might+2!curse1?4f`` -> ``ring_might``."""
    text = str(key or "")
    for mark in "+!~?":
        text = text.partition(mark)[0]
    return RENAMED.get(text, text)


def jewel_of(key: str | None) -> Jewel | None:
    return JEWELRY.get(base_of(key))


def is_jewel(key: str | None) -> bool:
    return base_of(key) in JEWELRY


def is_ring(key: str | None) -> bool:
    jewel = jewel_of(key)
    return jewel is not None and jewel.kind == RING


def modern_key(key: str) -> str:
    """An old ring's key under its new name; anything else as it is."""
    stem = str(key).partition("+")[0].partition("!")[0].partition("?")[0]
    return RENAMED[stem] + key[len(stem):] if stem in RENAMED else key


def slot_fits(slot: str, key: str | None) -> bool:
    jewel = jewel_of(key)
    return jewel is not None and SLOTS.get(slot) == jewel.kind


def power_of(level: int, curse: int) -> int:
    """1 for a plain ring; a curse leaves nothing, or turns the gift around."""
    return level + 1 if not curse else min(0, level + 1 - curse)


def _pick(rng, table):
    roll = rng.random()
    for value, share in table:
        roll -= share
        if roll < 0.0:
            return value
    return table[0][0]


def roll_ring(rng) -> str:
    """A ring as it lies in a vault: sometimes better, sometimes cursed."""
    key, level = rng.choice(RINGS), _pick(rng, _LEVELS)
    cursed = _pick(rng, _CURSES) if rng.random() < CURSE_CHANCE else 0
    return key + (f"+{level}" if level else "") + (f"!curse{cursed}" if cursed else "")


def roll_jewel(rng) -> str:
    """Any piece: every third one is a necklace."""
    return rng.choice(NECKLACES) if rng.random() < 1 / 3 else roll_ring(rng)


__all__ = ["CHEST_CHANCE", "FIELDS", "JEWELRY", "Jewel", "NECKLACE", "NECKLACES", "RENAMED", "RING", "RINGS", "SLOTS",
           "base_of", "is_jewel", "is_ring", "jewel_of", "modern_key", "power_of", "roll_jewel", "roll_ring", "slot_fits"]
