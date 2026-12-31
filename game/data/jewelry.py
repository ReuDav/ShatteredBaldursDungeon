"""Rings and necklaces: small, lasting gifts for whoever wears them.

A hero wears two rings and one necklace.  Jewellery is known at sight, never
cursed and never upgraded; two equal rings add up, but it takes two of them.
"""

from __future__ import annotations

from dataclasses import dataclass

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


JEWELRY: dict[str, Jewel] = {jewel.key: jewel for jewel in (
    Jewel("ring_guard", "Őrző gyűrű", RING, "-1 AC",
          "Hűvös ezüst, kék kővel. Aki viseli, fél lépéssel mindig odébb áll, mint ahová az ütés érkezik.",
          (74, 134, 246), 90, ac=-1),
    Jewel("ring_sharp_eye", "Éles szem gyűrűje", RING, "+1 találat",
          "Zöld köve úgy fordul a célpont felé, mint egy macska szeme.",
          (74, 206, 110), 90, hit=1),
    Jewel("ring_wrath", "Harag gyűrűje", RING, "+2 sebzés",
          "Fekete vas. A köve ütés előtt felizzik, és másnapig meleg marad.",
          (236, 60, 64), 140, damage=2),
    Jewel("ring_life", "Életerő gyűrűje", RING, "+15 életerő",
          "Arany pánt, benne egy csepp, ami nem vér, de úgy lüktet.",
          (246, 88, 96), 120, hp=15),
    Jewel("ring_wind", "Szélfutó gyűrű", RING, "+50% stamina-visszatöltés",
          "Olyan könnyű, hogy hordás közben el lehet felejteni.",
          (226, 236, 250), 80, stamina=1.5),
    Jewel("ring_salamander", "Szalamandra gyűrű", RING, "Fele tűzsebzés",
          "Vörösréz, tűzszínű kővel. A lángok kikerülik, mint a patak a követ.",
          (250, 166, 50), 100, fire=0.5),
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

#: One waits somewhere in every region, and any chest may hold another.
CHEST_CHANCE = 0.04


def is_jewel(key: str | None) -> bool:
    return key in JEWELRY


def slot_fits(slot: str, key: str | None) -> bool:
    return key in JEWELRY and SLOTS.get(slot) == JEWELRY[key].kind


__all__ = ["CHEST_CHANCE", "FIELDS", "JEWELRY", "Jewel", "NECKLACE", "RING", "SLOTS", "is_jewel", "slot_fits"]
