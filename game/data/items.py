"""Weapons, armor, shields and consumables.

All numbers are data, not code, so balancing never touches the combat engine.

Item keys may carry an upgrade suffix (``"sword+2"``).  A pre-upgraded piece of
loot is stored exactly like that, so the green ``+N`` tag survives on the
ground, in chests, in the save file and in the inventory tooltip.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, replace
from functools import lru_cache

from game.core.dice_and_rules import Dice
from game.core.dew import (
    BLESSED_ANKH_SPRITE, DEW_STAGE_EMPTY, DEW_STAGE_FULL, DEW_STAGE_HALF,
    DEW_VIAL_KEY, DEW_VIAL_MAX, clamp_dew, dew_vial_sprite, dew_vial_stage,
)
from game.data import spd_parity as parity
from game.data.jewelry import JEWELRY, RINGS
from game.data.strength import eased, needed as strength_for
from game.data.plants import PLANTS, SEED_KEYS, plant_of, seed_name
from game.data.wands import (BASE_VALUE as WAND_VALUE, WAND_KEYS, WANDS, split_charge,
                             with_charge)


@dataclass(frozen=True)
class Weapon:
    key: str
    name: str
    dice: Dice
    windup: float
    cooldown: float
    reach: float                 # tiles
    ranged: bool = False
    projectile_speed: float = 0.0
    hit_bonus: int = 0
    damage_type: str = "physical"
    color: tuple[int, int, int] = (220, 210, 180)
    description: str = ""
    # Status applied by a successful hit (poisoned blades etc.).
    status_key: str | None = None
    # Minimum STR to wield it comfortably.  Below it the weapon is still
    # usable, but every missing point costs a heavy attack penalty (see
    # ``Player.weapon_strength_penalty``).
    str_req: int = 0
    # Loot tier: 1 = sewers, 4 = demon halls.  The zone tables use it to keep
    # a greataxe out of the first floor and a worn shortsword out of hell.
    tier: int = 1
    # How many landed hits a hurled weapon survives before it breaks.  0 means
    # the weapon is not consumed by throwing (bows, blades, wands).
    durability: int = 0


@dataclass(frozen=True)
class Armor:
    key: str
    name: str
    slot: str                    # "armor" | "shield" | "helm"
    ac_mod: int                  # negative is better (descending AC)
    description: str = ""
    color: tuple[int, int, int] = (130, 130, 140)
    # Heavy armour needs strength: below it the missing points worsen AC.
    str_req: int = 0
    # Loot tier / price class (1 = cloth, 5 = epic plate).
    tier: int = 1


@dataclass(frozen=True)
class Consumable:
    key: str
    name: str
    kind: str                    # heal | antidote | holy | ward | potion/scroll effects
    dice: Dice | None
    description: str
    color: tuple[int, int, int] = (200, 80, 80)


@dataclass(frozen=True)
class Enchantment:
    """A rare magical property on a weapon, armour or shield.

    Enchantments are deliberately scarce (see :func:`maybe_enchant`).  A piece
    of gear only reveals its enchantment once the hero has equipped it; until
    then the inventory paints it with the pale-violet "unidentified" wash.
    """

    key: str
    name: str
    color: tuple[int, int, int]
    description: str
    effect: str
    proc: float = 0.0            # chance per landed hit; 0 for passive effects


# ---------------------------------------------------------------------------
# Weapons — the full Shattered Pixel Dungeon inspired ladder.
# ---------------------------------------------------------------------------
WEAPONS: dict[str, Weapon] = {
    # --- tier 1: sewers ---------------------------------------------------
    "worn_shortsword": Weapon(
        "worn_shortsword", "Kopott rövidkard", Dice(1, 6), windup=0.26, cooldown=0.85,
        reach=1.7, color=(176, 172, 158), tier=1,
        description="Kicsorbált, de gyors penge. Sebzés: 1–6.",
    ),
    "dagger": Weapon(
        "dagger", "Tőr", Dice(1, 4, 1), windup=0.16, cooldown=0.55, reach=1.4,
        hit_bonus=2, tier=1, description="Gyors, rövid pengéjű támadás. Sebzés: 2–5.",
    ),
    "poisoned_dagger": Weapon(
        "poisoned_dagger", "Mérgezett tőr", Dice(1, 4, 1), windup=0.16, cooldown=0.62,
        reach=1.4, hit_bonus=2, damage_type="poison", status_key="poison",
        color=(150, 196, 118), tier=1,
        description="Mérgezett penge – sebzés: 2–5, találatkor a méreg elleni mentődobás dönt. "
                    "Több példány halmozódik a hátizsákban.",
    ),
    "rapier": Weapon(
        "rapier", "Tőrkard", Dice(1, 6, 1), windup=0.18, cooldown=0.75, reach=1.9,
        hit_bonus=2, color=(204, 208, 216), tier=1,
        description="Karcsú, fürge szúrófegyver. Sebzés: 2–7, +2 találat, gyors cooldown.",
    ),
    "cudgel": Weapon(
        "cudgel", "Bunkó", Dice(1, 6, 3), windup=0.38, cooldown=1.10, reach=1.6,
        hit_bonus=0, color=(138, 104, 62), tier=1,
        description="Vaskos fatuskó. Sebzés: 4–9, lassú, de megbízható.",
    ),
    "club": Weapon(
        "club", "Dorong", Dice(1, 6, 2), windup=0.36, cooldown=0.95, reach=1.7,
        hit_bonus=0, color=(146, 112, 68), tier=1,
        description="Egyszerű zúzófa, vasalt véggel. Sebzés: 3–8, olcsó és strapabíró.",
    ),
    "mage_staff": Weapon(
        "mage_staff", "Máguspálca", Dice(1, 6, 2), windup=0.34, cooldown=0.95,
        reach=2.0, hit_bonus=1, damage_type="fire", color=(168, 132, 210), tier=1,
        description="Csillagvégű pálca – sebzés: 3–8 tűz, 2,0 csempe hatótáv.",
    ),
    "shortsword": Weapon(
        "shortsword", "Rövidkard", Dice(1, 8), windup=0.26, cooldown=0.76, reach=1.8,
        hit_bonus=1, color=(196, 200, 210), tier=1,
        description="Kiegyensúlyozott kard rövid pengével. Sebzés: 1–8, +1 találat.",
    ),
    "hand_axe": Weapon(
        "hand_axe", "Kézicsatak", Dice(1, 8, 1), windup=0.34, cooldown=0.90, reach=1.6,
        hit_bonus=0, color=(172, 168, 156), tier=1,
        description="Egykezes csatabárd. Sebzés: 2–9, széles csapás.",
    ),
    "spear": Weapon(
        "spear", "Lándzsa", Dice(1, 10, 1), windup=0.32, cooldown=1.02, reach=2.55,
        hit_bonus=1, color=(188, 172, 138), tier=2,
        description="Hosszú nyelű szúrófegyver. Sebzés: 2–11, 2,55 csempe hatótáv. ",
    ),
    "knuckleduster": Weapon(
        "knuckleduster", "Vasököl", Dice(1, 4, 1), windup=0.12, cooldown=0.52,
        reach=1.15, hit_bonus=2, color=(158, 156, 152), tier=1,
        description="Vasba öntött boxer – sebzés: 2–5, villámgyors, +2 találat. "
                    "Pajzs mellé is kényelmes.",
    ),
    # --- tier 2: prison ---------------------------------------------------
    "dirk": Weapon(
        "dirk", "Tőrkés", Dice(1, 6, 1), windup=0.17, cooldown=0.62, reach=1.45,
        hit_bonus=3, color=(178, 182, 190), tier=2,
        description="Hosszú, keskeny tőr – sebzés: 2–7, +3 találat, villámgyors.",
    ),
    "quarterstaff": Weapon(
        "quarterstaff", "Hosszúbot", Dice(1, 8, 2), windup=0.24, cooldown=0.80,
        reach=2.35, hit_bonus=1, color=(140, 106, 64), tier=2,
        description="Kétkezes hosszúbot – sebzés: 3–10, nagy hatótáv, gyors forgatás.",
    ),
    "sword": Weapon(
        "sword", "Kard", Dice(1, 8, 3), windup=0.30, cooldown=0.94, reach=1.85,
        hit_bonus=1, color=(210, 205, 185), tier=3,
        description="Kiegyensúlyozott kard. Sebzés: 4–11, 1,85 csempényi hatótáv.",
    ),
    "bastard_sword": Weapon(
        "bastard_sword", "Fattyúkard", Dice(1, 10, 3), windup=0.34, cooldown=1.06,
        reach=2.0, hit_bonus=1, color=(204, 206, 214), tier=3,
        description="Hosszú markolatú, robusztus penge – sebzés: 4–13, egy vagy két "
                    "kézzel is forgatható.",
    ),
    "mace": Weapon(
        "mace", "Buzogány", Dice(2, 4, 4), windup=0.40, cooldown=1.10, reach=1.85,
        hit_bonus=0, color=(158, 158, 166), tier=3,
        description="Lassú, de nagyot üt. Sebzés: 6–12.",
    ),
    "morning_star": Weapon(
        "morning_star", "Hajnalcsillag", Dice(2, 4, 5), windup=0.44, cooldown=1.20,
        reach=1.9, hit_bonus=0, color=(164, 162, 168), tier=3,
        description="Tüskés vaskosár a nyélen – sebzés: 7–13, nehéz, de mélyre hatol.",
    ),
    "pickaxe": Weapon(
        "pickaxe", "Csákány", Dice(1, 6, 4), windup=0.38, cooldown=1.04, reach=1.7,
        hit_bonus=0, color=(142, 126, 96), tier=2,
        description="Bányászcsákány – sebzés: 5–10, páncélt repeszt, és a kőfalat is "
                    "tiszteli. Nehéz, de megbízható.",
    ),
    "scimitar": Weapon(
        "scimitar", "Szablya", Dice(1, 8, 2), windup=0.26, cooldown=0.90, reach=1.9,
        hit_bonus=1, color=(214, 208, 186), tier=2,
        description="Ívelt pengéjű szablya – sebzés: 3–10, gyors suhintás.",
    ),
    "sickle": Weapon(
        "sickle", "Sarló", Dice(1, 6, 2), windup=0.22, cooldown=0.76, reach=1.6,
        color=(172, 174, 180), tier=2,
        description="Rövid nyelű sarló – sebzés: 3–8, gyors, íves vágás.",
    ),
    "sai": Weapon(
        "sai", "Sai", Dice(1, 4, 2), windup=0.14, cooldown=0.55, reach=1.4,
        hit_bonus=3, color=(190, 194, 202), tier=3,
        description="Kétágú villa – sebzés: 3–6, +3 találat, villámgyors, kitűnő hárításhoz.",
    ),
    "whip": Weapon(
        "whip", "Ostor", Dice(1, 6, 2), windup=0.22, cooldown=0.92, reach=2.9,
        hit_bonus=1, color=(148, 100, 66), tier=2,
        description="Bőrostor – sebzés: 3–8, 2,9 csempe hatótáv - távolról csap.",
    ),
    "longsword": Weapon(
        "longsword", "Hosszúkard", Dice(2, 4, 4), windup=0.34, cooldown=0.98, reach=2.0,
        hit_bonus=1, color=(206, 208, 218), tier=4,
        description="Nemesi pengéje. Sebzés: 6–12, 2,0 csempe hatótáv. ",
    ),
    # --- tier 3: caves / dwarven -----------------------------------------
    "battle_axe": Weapon(
        "battle_axe", "Csatabárd", Dice(2, 8, 2), windup=0.42, cooldown=1.12, reach=1.85,
        hit_bonus=0, color=(184, 180, 168), tier=4,
        description="Nehéz csatabárd – sebzés: 4–18, mély sebek.",
    ),
    "flail": Weapon(
        "flail", "Láncos buzogány", Dice(2, 6, 3), windup=0.46, cooldown=1.18, reach=2.1,
        hit_bonus=-1, color=(150, 146, 138), tier=3,
        description="Láncon forgó golyó – sebzés: 5–15, de -1 találat (nehéz irányítani).",
    ),
    "runic_blade": Weapon(
        "runic_blade", "Rúnapenge", Dice(1, 10, 2), windup=0.30, cooldown=0.92, reach=2.0,
        hit_bonus=1, damage_type="fire", color=(150, 196, 236), tier=3,
        description="Rúnákkal ékelt penge – sebzés: 3–12 tűz, +1 találat.",
    ),
    "assassins_blade": Weapon(
        "assassins_blade", "Orgyilkos penge", Dice(1, 8, 2), windup=0.18, cooldown=0.73,
        reach=1.55, hit_bonus=4, color=(84, 78, 104), tier=4,
        description="Hullámos, sötét penge – sebzés: 3–10, +4 találat, orvul üt a legjobban.",
    ),
    "crossbow": Weapon(
        "crossbow", "Számszeríj", Dice(1, 12, 3), windup=0.55, cooldown=1.60, reach=10.0,
        ranged=True, projectile_speed=720.0, hit_bonus=2,
        color=(166, 128, 74), tier=3,
        description="Távoli, páncéltörő vessző – sebzés: 4–15, 10 csempe, lassú újratöltés.",
    ),
    "light_crossbow": Weapon(
        "light_crossbow", "Kis számszeríj", Dice(1, 10, 2), windup=0.38, cooldown=1.50,
        reach=8.5, ranged=True, projectile_speed=700.0, hit_bonus=1,
        color=(178, 146, 92), tier=2,
        description="Fürge, könnyű számszeríj – sebzés: 3–12, 8,5 csempe, "
                    "1,5 mp újratöltés, dárdát lő.",
    ),
    "heavy_crossbow": Weapon(
        "heavy_crossbow", "Nagy számszeríj", Dice(2, 8, 10), windup=0.60, cooldown=2.75,
        reach=11.0, ranged=True, projectile_speed=760.0, hit_bonus=1,
        color=(138, 108, 66), tier=4,
        description="Vaskos, nehéz számszeríj – sebzés: 12–26, 11 csempe, "
                    "2,75 mp újratöltés, nagy dárdát lő.",
    ),
    "katana": Weapon(
        "katana", "Katana", Dice(1, 10, 1), windup=0.22, cooldown=0.84, reach=2.0,
        hit_bonus=2, color=(214, 220, 228), tier=3,
        description="Ívelt, éles penge – sebzés: 2–11, villámgyors vágások.",
    ),
    "broadsword": Weapon(
        "broadsword", "Pallos", Dice(2, 6, 3), windup=0.44, cooldown=1.17, reach=2.0,
        hit_bonus=0, color=(198, 196, 204), tier=3,
        description="Széles, nehéz pallos. Sebzés: 5–15, lassú, de nagyot sebez. ",
    ),
    # --- tier 4: demon halls / throne ------------------------------------
    "greatsword": Weapon(
        "greatsword", "Nagykard", Dice(2, 8, 4), windup=0.50, cooldown=1.26, reach=2.3,
        hit_bonus=0, color=(202, 206, 218), tier=4,
        description="Kétkezes nagykard – sebzés: 6–20, hatalmas csapások.",
    ),
    "war_hammer": Weapon(
        "war_hammer", "Hadikalapács", Dice(2, 10, 3), windup=0.54, cooldown=1.25, reach=1.9,
        hit_bonus=-1, color=(148, 148, 156), tier=5,
        description="Páncéltörő hadikalapács – sebzés: 5–23, -1 találat, de brutális sebzés.",
    ),
    "light_hammer": Weapon(
        "light_hammer", "Harci kalapács", Dice(1, 6, 2), windup=0.26, cooldown=0.78,
        reach=1.55, hit_bonus=1, color=(164, 164, 172), tier=2,
        description="Könnyű, egykezes kalapács lapos ütőfejjel és hátsó csőrrel – "
                    "sebzés: 3–8, +1 találat, pajzs mellé is jó.",
    ),
    "wakizashi": Weapon(
        "wakizashi", "Vakizasi", Dice(1, 8, 1), windup=0.22, cooldown=0.80, reach=1.65,
        hit_bonus=2, color=(208, 212, 220), tier=2,
        description="Rövid, ívelt vágópenge – sebzés: 2–9, gyors, +2 találat.",
    ),
    "ninjato": Weapon(
        "ninjato", "Nindzsató", Dice(1, 8, 2), windup=0.26, cooldown=0.82, reach=1.8,
        hit_bonus=1, color=(178, 182, 196), tier=3,
        description="Egyenes, ferdére vágott végű kard – sebzés: 3–10, +1 találat.",
    ),
    "glaive": Weapon(
        "glaive", "Alabárd", Dice(2, 6, 3), windup=0.40, cooldown=1.08, reach=3.0,
        hit_bonus=1, color=(190, 194, 204), tier=5,
        description="Bárdfej, döfőhegy és hátsó kampó egy hosszú rúdon – "
                    "sebzés: 5–15, 3,0 csempe hatótáv.",
    ),
    "greataxe": Weapon(
        "greataxe", "Nagy csatabárd", Dice(3, 6, 4), windup=0.58, cooldown=1.38, reach=2.0,
        hit_bonus=-1, color=(178, 174, 162), tier=4,
        description="Kétkezes óriásbárd – sebzés: 7–22, -1 találat, de lesújtó.",
    ),
    "stone_gauntlet": Weapon(
        "stone_gauntlet", "Kőkesztyű", Dice(1, 6, 3), windup=0.14, cooldown=0.56,
        reach=1.2, hit_bonus=2, color=(150, 148, 142), tier=5,
        description="Kőlemezes kesztyű – sebzés: 4–9, villámgyors, +2 találat. "
                    "Pajzs mellé is kényelmes.",
    ),
    "war_scythe": Weapon(
        "war_scythe", "Háborús kasza", Dice(2, 8, 2), windup=0.48, cooldown=1.20, reach=2.9,
        hit_bonus=0, damage_type="necrotic",
        color=(146, 138, 150), tier=4,
        description="Halálos kasza – sebzés: 4–18 nekrotikus, széles ívben arat.",
    ),
    # --- thrown / ranged weapons -----------------------------------------
    "dart": Weapon(
        "dart", "Dárda", Dice(1, 4, 1), windup=0.18, cooldown=0.55,         reach=6.5, ranged=True, projectile_speed=660.0, hit_bonus=2, color=(186, 178, 150),
        tier=1, durability=6,
        description="Könnyű dobódárda – sebzés: 2–5, gyors, 6,5 csempe, 6 találatig bírja.",
    ),
    "incendiary_dart": Weapon(
        "incendiary_dart", "Gyújtódárda", Dice(1, 4, 2), windup=0.22, cooldown=0.85,
        reach=7.0, ranged=True, projectile_speed=600.0, hit_bonus=1,
        damage_type="fire", status_key="burn", color=(238, 132, 62), tier=2,
        durability=4,
        description="Olajba mártott dárda – sebzés: 3–6 tűz, találatkor égés, 4 találatig bírja.",
    ),
    "shuriken": Weapon(
        "shuriken", "Shuriken", Dice(1, 4, 2), windup=0.12, cooldown=0.64,
        reach=7.5, ranged=True, projectile_speed=760.0, hit_bonus=3,
        color=(198, 204, 212), tier=2, durability=5,
        description="Csillag alakú dobóvas – sebzés: 3–6, +3 találat, villámgyors, 5 találatig bírja.",
    ),
    "curare_dart": Weapon(
        "curare_dart", "Curare dárda", Dice(1, 4, 1), windup=0.20, cooldown=0.70,
        reach=7.0, ranged=True, projectile_speed=610.0, hit_bonus=2,
        damage_type="poison", status_key="poison", color=(132, 190, 110), tier=2,
        durability=4,
        description="Bénító méreggel bevont dárda – sebzés: 2–5, találatkor méreg, 4 találatig bírja.",
    ),
    "javelin": Weapon(
        "javelin", "Hajítólándzsa", Dice(1, 8, 3), windup=0.30, cooldown=0.90,
        reach=8.0, ranged=True, projectile_speed=640.0, hit_bonus=1,
        color=(176, 156, 118), tier=4, durability=3,
        description="Nehéz hajítólándzsa – sebzés: 4–11, 8 csempe, áthatol a sorokon, 3 találatig bírja.",
    ),
    "tomahawk": Weapon(
        "tomahawk", "Hajítóbalta", Dice(1, 6, 3), windup=0.26, cooldown=0.78,
        reach=7.5, ranged=True, projectile_speed=680.0, hit_bonus=1,
        color=(168, 142, 106), tier=4, durability=3,
        description="Forgó hajítóbalta – sebzés: 4–9, 7,5 csempe, széles ívben repül, 3 találatig bírja.",
    ),
    "boomerang": Weapon(
        "boomerang", "Bumeráng", Dice(1, 6, 2), windup=0.24, cooldown=0.72,
        reach=7.0, ranged=True, projectile_speed=560.0, hit_bonus=2,
        color=(150, 116, 72), tier=3, durability=4,
        description="Visszatérő dobófa – sebzés: 3–8, +2 találat, kiszámíthatatlan ív, 4 találatig bírja.",
    ),

    # --- the rest of the thrown ladder ------------------------------------
    "throwing_knife": Weapon(
        "throwing_knife", "Hajítókés", Dice(1, 4, 1), windup=0.16, cooldown=0.56,
        reach=6.0, ranged=True, projectile_speed=720.0, hit_bonus=2,
        color=(176, 178, 184), tier=1, durability=4,
        description="Kiegyensúlyozott dobókés – sebzés: 2–5, +2 találat, 6 csempe, "
                    "4 dobásig bírja.",
    ),
    "poisoned_throwing_knife": Weapon(
        "poisoned_throwing_knife", "Mérgezett hajítókés", Dice(1, 4, 1), windup=0.16,
        cooldown=0.62, reach=6.0, ranged=True, projectile_speed=720.0, hit_bonus=1,
        damage_type="poison", status_key="poison", color=(120, 176, 104), tier=2,
        durability=2,
        description="Zöld méreggel bekent dobókés – sebzés: 2–5, találatkor méreg, "
                    "6 csempe, 2 találatig bírja.",
    ),
    "throwing_stone": Weapon(
        "throwing_stone", "Hajítókő", Dice(1, 4), windup=0.18, cooldown=0.55,
        reach=5.5, ranged=True, projectile_speed=560.0, hit_bonus=1,
        color=(140, 140, 136), tier=1, durability=6,
        description="Lecsiszolt kő – sebzés: 1–4, 5,5 csempe, 6 dobásig bírja.",
    ),
    "fishing_spear": Weapon(
        "fishing_spear", "Horgászlándzsa", Dice(1, 6, 2), windup=0.24, cooldown=0.78,
        reach=6.6, ranged=True, projectile_speed=600.0,
        color=(186, 170, 132), tier=2, durability=5,
        description="Könnyű horgászlándzsa – sebzés: 3–8, 6,6 csempe, 5 dobásig bírja.",
    ),
    "throwing_club": Weapon(
        "throwing_club", "Hajítófütykös", Dice(1, 6, 1), windup=0.26, cooldown=0.80,
        reach=6.0, ranged=True, projectile_speed=580.0,
        color=(152, 140, 120), tier=2, durability=8,
        description="Kőfejű hajítófütykös – sebzés: 2–7, 6 csempe, 8 dobásig bírja.",
    ),
    "tipped_dart": Weapon(
        "tipped_dart", "Bevont dárda", Dice(1, 4, 1), windup=0.18, cooldown=0.60,
        reach=7.0, ranged=True, projectile_speed=620.0, hit_bonus=2,
        damage_type="poison", status_key="poison", color=(198, 84, 60),
        tier=2, durability=2,
        description="Mérgezett hegyű dárda – sebzés: 2–5, találatkor méreg, "
                    "2 dobásig bírja.",
    ),
    "throwing_spear": Weapon(
        "throwing_spear", "Dobólándzsa", Dice(1, 8, 2), windup=0.28, cooldown=0.84,
        reach=7.2, ranged=True, projectile_speed=640.0, hit_bonus=1,
        color=(184, 170, 138), tier=3, durability=6,
        description="Dobólándzsa – sebzés: 3–10, 7,2 csempe, 6 dobásig bírja.",
    ),
    "kunai": Weapon(
        "kunai", "Kunai", Dice(1, 6, 2), windup=0.16, cooldown=0.68,
        reach=6.4, ranged=True, projectile_speed=700.0, hit_bonus=3,
        color=(178, 182, 192), tier=3, durability=4,
        description="Kisméretű szúrópenge – sebzés: 3–8, +3 találat, 6,4 csempe, "
                    "4 dobásig bírja.",
    ),
    "bolas": Weapon(
        "bolas", "Bolasz", Dice(1, 4, 1), windup=0.24, cooldown=0.76,
        reach=6.8, ranged=True, projectile_speed=560.0, status_key="slow",
        color=(170, 150, 110), tier=3, durability=5,
        description="Összekötözött kövek – sebzés: 2–5, találatkor lassulás, "
                    "5 dobásig bírja.",
    ),
    "heavy_boomerang": Weapon(
        "heavy_boomerang", "Nehéz bumeráng", Dice(1, 8, 2), windup=0.26, cooldown=0.78,
        reach=6.5, ranged=True, projectile_speed=600.0, hit_bonus=1,
        color=(168, 132, 74), tier=4, durability=8,
        description="Nehéz bumeráng – sebzés: 3–10, 6,5 csempe, 8 dobásig bírja.",
    ),
    "trident": Weapon(
        "trident", "Szigony", Dice(2, 6, 2), windup=0.32, cooldown=0.92,
        reach=7.5, ranged=True, projectile_speed=620.0,
        color=(190, 194, 202), tier=5, durability=8,
        description="Háromágú szigony – sebzés: 4–14, 7,5 csempe, 8 dobásig bírja.",
    ),
    "throwing_hammer": Weapon(
        "throwing_hammer", "Hajítókalapács", Dice(2, 6, 2), windup=0.30, cooldown=0.90,
        reach=6.5, ranged=True, projectile_speed=600.0, hit_bonus=-1,
        color=(160, 158, 152), tier=5, durability=10,
        description="Hajítókalapács – sebzés: 4–14, -1 találat, 6,5 csempe, "
                    "10 dobásig bírja.",
    ),
    "force_cube": Weapon(
        "force_cube", "Erőkocka", Dice(2, 6, 2), windup=0.34, cooldown=0.96,
        reach=6.0, ranged=True, projectile_speed=540.0,
        color=(74, 70, 78), tier=5, durability=5,
        description="Erőkocka – sebzés: 4–14, 6 csempe, 5 dobásig bírja. "
                    "Súlya miatt lassan repül.",
    ),

    # --- ranged staples ---------------------------------------------------
    "bow": Weapon(
        "bow", "Vadász íj", Dice(1, 8, 1), windup=0.34, cooldown=1.05, reach=9.5,
        ranged=True, projectile_speed=640.0, hit_bonus=1,
        color=(166, 128, 74), tier=2,
        description="Távoli nyílvessző – sebzés: 2–9, 9,5 csempe. ",
    ),
    "shortbow": Weapon(
        "shortbow", "Rövidíj", Dice(1, 6, 1), windup=0.28, cooldown=0.90, reach=8.5,
        ranged=True, projectile_speed=660.0, hit_bonus=1,
        color=(158, 118, 66), tier=2,
        description="Rövid, fürge íj – sebzés: 2–7, 8,5 csempe, gyors lövés.",
    ),
    "longbow": Weapon(
        "longbow", "Hosszúíj", Dice(1, 8, 2), windup=0.36, cooldown=1.08, reach=10.0,
        ranged=True, projectile_speed=680.0, hit_bonus=1,
        color=(140, 100, 58), tier=3,
        description="Magas, messzehordó íj – sebzés: 3–10, 10 csempe.",
    ),
    "composite_longbow": Weapon(
        "composite_longbow", "Összetett hosszúíj", Dice(1, 10, 2), windup=0.34,
        cooldown=1.04, reach=10.5, ranged=True, projectile_speed=720.0, hit_bonus=2,
        color=(176, 146, 96), tier=4,
        description="Szaruval és inakkal erősített összetett íj – sebzés: 3–12, "
                    "10,5 csempe, +2 találat.",
    ),
    "sling": Weapon(
        "sling", "Parittya", Dice(1, 6), windup=0.26, cooldown=0.80, reach=7.5,
        ranged=True, projectile_speed=560.0, hit_bonus=0,
        color=(154, 126, 86), tier=1,
        description="Bőr parittya és kő – sebzés: 1–6, 7,5 csempe, könnyű és csendes.",
    ),
    "wand": Weapon(
        "wand", "Szikra-pálca", Dice(2, 6, 1), windup=0.45, cooldown=1.60, reach=8.0,
        ranged=True, projectile_speed=520.0, hit_bonus=2, damage_type="fire",
        color=(240, 150, 70), tier=2, description="Távoli mágikus lövedék. Sebzés: 3–13 tűz.",
    ),
}

# The visible ammunition of the ranged weapons.  A crossbow fires a dart and
# the sling fires a small white stone; both fly as their own low-poly mesh but
# are never picked up and have no durability of their own.
RANGED_AMMO_MODELS: dict[str, str] = {
    "crossbow": "item_dart",
    "light_crossbow": "item_dart",
    "heavy_crossbow": "item_dart",
    "sling": "item_sling_stone",
}


def ranged_ammo_model(key: str | None) -> str | None:
    """Mesh name of the projectile a ranged weapon fires, or ``None``."""
    return RANGED_AMMO_MODELS.get(split_upgrade(str(key or ""))[0])


# Weapons meant to leave the hand.  The quick bar and the throw key hurl these
# as their own 3D model; each landed hit wears the weapon down (see the
# ``durability`` field) and a worn-out weapon shatters instead of landing.
THROWN_WEAPONS: tuple[str, ...] = (
    "dart", "incendiary_dart", "shuriken", "curare_dart", "javelin",
    "tomahawk", "boomerang",
    "throwing_knife", "poisoned_throwing_knife", "throwing_stone", "fishing_spear",
    "throwing_club",
    "tipped_dart", "throwing_spear", "kunai", "bolas", "heavy_boomerang",
    "trident", "throwing_hammer", "force_cube",
)

# The last-resort profile when the hero has thrown away every weapon.  It is
# deliberately not part of ``WEAPONS``: it never drops, sells or upgrades, but
# ``Player.weapon`` can always answer with a real AttackStyle.
UNARMED = Weapon(
    "fists", "Puszta kéz", Dice(1, 4), windup=0.16, cooldown=0.62, reach=1.15,
    hit_bonus=1, color=(206, 176, 136), tier=0,
    description="Öklöd és a találékonyságod. Sebzés: 1–4.",
)


def is_thrown_weapon(key: str | None) -> bool:
    """True for weapons that can be hurled (and wear out doing so)."""
    return bool(key) and split_upgrade(str(key))[0] in THROWN_WEAPONS


def thrown_durability(key: str | None, player=None) -> tuple[int, int]:
    """Remaining/max durability of a thrown weapon for HUD and overlays.

    ``thrown_uses`` tracks the remaining hits of the exact key carried or
    lying on the floor.  Non-thrown weapons return ``(0, 0)``.
    """
    base = split_upgrade(str(key or ""))[0]
    weapon = WEAPONS.get(base)
    maximum = int(getattr(weapon, "durability", 0) or 0)
    if maximum <= 0:
        return 0, 0
    remaining = maximum
    if player is not None:
        limit = getattr(player, "thrown_max", None)
        maximum = limit(key) if callable(limit) else maximum
        remaining = int(player.thrown_uses.get(key, maximum))
    return max(0, remaining), maximum


# Attack-animation families.  Every weapon key belongs to exactly one family,
# so the hero's swing reads as a slash, a chop, a heavy hit or a thrust instead
# of the same arc for every piece of steel.
_WEAPON_CATEGORIES: dict[str, str] = {}
for _category, _keys in (
    ("axe", ("hand_axe", "battle_axe", "greataxe", "pickaxe", "tomahawk")),
    ("blunt", ("cudgel", "club", "mace", "morning_star", "flail", "war_hammer",
               "light_hammer", "knuckleduster", "stone_gauntlet", "throwing_club", "throwing_hammer",
               "throwing_stone", "force_cube")),
    ("polearm", ("spear", "quarterstaff", "mage_staff", "wand", "glaive",
                 "fishing_spear", "throwing_spear", "javelin", "trident",
                 "dart", "incendiary_dart", "curare_dart", "tipped_dart")),
    ("whip", ("whip",)),
    ("ranged", ("bow", "shortbow", "longbow", "composite_longbow", "crossbow",
                "light_crossbow", "heavy_crossbow")),
    ("thrown", ("shuriken", "boomerang", "heavy_boomerang", "bolas", "sling")),
    ("blade", ("worn_shortsword", "dagger", "poisoned_dagger", "rapier",
               "shortsword", "dirk", "sword", "scimitar", "sickle", "sai",
               "longsword", "bastard_sword", "runic_blade", "assassins_blade",
               "katana", "broadsword", "greatsword", "war_scythe",
               "wakizashi", "ninjato", "throwing_knife", "poisoned_throwing_knife",
               "kunai")),
):
    for _key in _keys:
        _WEAPON_CATEGORIES[_key] = _category


def weapon_category(key: str | None) -> str:
    """Attack-animation family of a weapon key ("blade", "axe", "blunt"...).

    Unknown melee keys and bare fists fall back to a plain swinging hit, so a
    future weapon still animates instead of freezing the arm.
    """
    base = split_upgrade(str(key or ""))[0]
    return _WEAPON_CATEGORIES.get(base, "blade")


# ---------------------------------------------------------------------------
# Weapon proficiency categories (Kensai).  Every weapon in ``WEAPONS`` belongs
# to exactly one of the eight groups of the first Baldur's Gate: large and
# small swords, axes, blunt and spiked weapons, spears, bows and missiles.
# ---------------------------------------------------------------------------
PROFICIENCY_MAX = 5
PROFICIENCY_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("large_sword", "Nagy kardok"),
    ("small_sword", "Kis kardok"),
    ("axe", "Fejszék"),
    ("blunt", "Zúzófegyverek"),
    ("spiked", "Tüskés fegyverek"),
    ("spear", "Szálfegyverek"),
    ("bow", "Íjak"),
    ("missile", "Hajítófegyverek"),
)
PROFICIENCY_NAMES: dict[str, str] = dict(PROFICIENCY_CATEGORIES)
#: What belongs there, in a few words for the allocation window.
PROFICIENCY_HINTS: dict[str, str] = {
    "large_sword": "kard, hosszúkard, fattyúkard, szablya, katana, nindzsató, tőrkard, pallos, nagykard",
    "small_sword": "tőrök, rövidkard, vakizasi, orgyilkos penge, sai, sarló, dobókések, kunai",
    "axe": "kézicsatak, csatabárd, nagy csatabárd, csákány, tomahawk",
    "blunt": "bunkó, dorong, buzogány, kalapácsok, hosszúbot, máguspálca, öklök, puszta kéz",
    "spiked": "hajnalcsillag, láncos buzogány, ostor",
    "spear": "lándzsa, alabárd, háborús kasza, szigony, hajítólándzsák",
    "bow": "rövidíj, vadász íj, hosszúíj, összetett hosszúíj",
    "missile": "számszeríjak, parittya, dobónyilak, dobócsillag, bumerángok, bólák, kő, szikra-pálca",
}
# Groups of even older saves that live on under another name.  The points of
# the three broad groups of 1.11 fit nowhere: they are given back to spend.
LEGACY_PROFICIENCY_KEYS: dict[str, str] = {
    "dagger": "small_sword", "short_sword": "small_sword", "long_sword": "large_sword",
    "two_handed_sword": "large_sword", "polearm": "spear", "thrown": "missile", "whip": "spiked",
}
REFUNDED_PROFICIENCY_KEYS = frozenset({"kensai_main", "kensai_heavy", "kensai_ranged", "other"})
# Rank names shown instead of bonus percentages (index = invested points).
PROFICIENCY_RANKS: tuple[str, ...] = (
    "Kezdő", "Tanonc", "Gyakorlott", "Haladó", "Mester", "Nagymester",
)
# Character levels that grant one extra proficiency point (after the mask).
PROFICIENCY_LEVEL_STEPS: tuple[int, ...] = (10, 15, 20, 25, 30)


#: Weapons of the cutting groups that only stab, and two of the others that cut.
_STABS = frozenset(("rapier", "sai", "pickaxe"))
_CUTS = frozenset(("glaive", "war_scythe"))


def weapon_cuts(key: str | None) -> bool:
    """Does this weapon have an edge that slices (swords, daggers, axes, scythes)?"""
    base = split_upgrade(str(key or ""))[0]
    return base in _CUTS or (base in WEAPONS and base not in _STABS
                             and proficiency_category(base) in ("large_sword", "small_sword", "axe"))


def proficiency_rank(level: int) -> str:
    """Hungarian rank name for 0..5 invested proficiency points."""
    index = max(0, min(PROFICIENCY_MAX, int(level)))
    return PROFICIENCY_RANKS[index]

# The eight groups of the first Baldur's Gate.  What that game does not know
# joins its nearest relative: the katana goes with the long blades, the
# wakizashi with the short ones, fists with whatever bruises.
_PROFICIENCY_MEMBERS: dict[str, tuple[str, ...]] = {
    "large_sword": ("sword", "longsword", "bastard_sword", "scimitar", "katana", "ninjato",
                    "rapier", "runic_blade", "broadsword", "greatsword"),
    "small_sword": ("worn_shortsword", "shortsword", "dagger", "poisoned_dagger", "dirk",
                    "wakizashi", "assassins_blade", "sai", "sickle", "throwing_knife",
                    "poisoned_throwing_knife", "kunai"),
    "axe": ("hand_axe", "battle_axe", "greataxe", "pickaxe", "tomahawk"),
    "blunt": ("cudgel", "club", "mace", "light_hammer", "war_hammer", "quarterstaff",
              "mage_staff", "throwing_club", "throwing_hammer", "knuckleduster",
              "stone_gauntlet", ""),
    "spiked": ("morning_star", "flail", "whip"),
    "spear": ("spear", "glaive", "war_scythe", "fishing_spear", "trident", "javelin",
              "throwing_spear"),
    "bow": ("bow", "shortbow", "longbow", "composite_longbow"),
    "missile": ("crossbow", "light_crossbow", "heavy_crossbow", "sling", "dart",
                "incendiary_dart", "curare_dart", "tipped_dart", "shuriken", "boomerang",
                "heavy_boomerang", "bolas", "throwing_stone", "force_cube", "wand"),
}

WEAPON_PROFICIENCY: dict[str, str] = {}
for _prof_cat, _prof_keys in _PROFICIENCY_MEMBERS.items():
    for _prof_key in _prof_keys:
        WEAPON_PROFICIENCY[_prof_key] = _prof_cat
assert set(WEAPONS) <= set(WEAPON_PROFICIENCY), "every weapon belongs to a group"


def proficiency_category(key: str | None) -> str:
    """Proficiency category of a weapon key (upgrades/enchants ignored)."""
    base = split_upgrade(str(key or ""))[0]
    return WEAPON_PROFICIENCY.get(base, "blunt")


def proficiency_bonuses(level: int) -> dict[str, int]:
    """Per-point bonuses of a proficiency category.

    Each point is +5% accuracy/THAC0 and +5% critical chance; the fifth
    (Grandmaster) point is worth +10%.  Higher levels also add a little
    defence (lower AC).
    """
    level = max(0, min(PROFICIENCY_MAX, int(level)))
    pct = min(30, level * 5 + (5 if level >= PROFICIENCY_MAX else 0))
    defense = (1 if level >= 2 else 0) + (1 if level >= 4 else 0) \
        + (1 if level >= PROFICIENCY_MAX else 0)
    return {"accuracy_pct": pct, "crit_pct": pct, "thac0": pct // 5,
            "defense_ac": defense}


# Shields are wielded in the off hand; they live in their own table so the
# inventory can list them apart from body armour.
SHIELDS: dict[str, Armor] = {
    "buckler": Armor("buckler", "Öklös pajzs", "shield", -1,
                     description="Kis, öklön hordott kerek pajzs, Védelem: 1.",
                     color=(140, 110, 70), tier=1),
    "small_shield": Armor("small_shield", "Kispajzs", "shield", -1,
                          description="Könnyű fapajzs bőrborítással, Védelem: 1.",
                          color=(136, 104, 64), tier=1),
    "medium_shield": Armor("medium_shield", "Közepes pajzs", "shield", -2,
                           description="Alkart és vállat fedő pajzs, Védelem: 2.",
                           color=(124, 100, 72), tier=2),
    "round_shield": Armor("round_shield", "Kerek pajzs", "shield", -2,
                          description="Fa és vas kerek pajzs, Védelem: 2.",
                          color=(132, 104, 64), tier=2),
    "kite": Armor("kite", "Sárkánypajzs", "shield", -2,
                  description="Hegyes sárkánypajzs, Védelem: 2.", color=(120, 100, 150),
                  tier=3),
    "large_shield": Armor("large_shield", "Nagypajzs", "shield", -3,
                          description="Derékig érő, vasalt nagypajzs, Védelem: 3.",
                          color=(148, 144, 150), tier=3),
    "greatshield": Armor("greatshield", "Csatapajzs", "shield", -4,
                         description="Testet borító nagy pajzs, Védelem: 4.",
                         color=(150, 146, 152), tier=4),
    "epic_shield": Armor("epic_shield", "Epikus pajzs", "shield", -5,
                         description="Rúnákkal ékelt epikus pajzs, Védelem: 5.",
                         color=(176, 156, 206), tier=5),
}

# ---------------------------------------------------------------------------
# Body armour: six ascending tiers with an explicit STR requirement.
# ---------------------------------------------------------------------------
ARMORS: dict[str, Armor] = {
    "robes": Armor("robes", "Vándor köpeny", "armor", 0,
                   description="Nincs páncélvédelem, csak a mozgékonyság.",
                   color=(90, 80, 70), tier=1),
    "cloth": Armor("cloth", "Vászon ruha", "armor", 0,
                   description="Rongyos vászon és bőrfoltok, nincs AC-bónusz.",
                   color=(122, 108, 86), tier=1),
    "leather": Armor("leather", "Bőrpáncél", "armor", -2,
                     description="Könnyű bőrvért, Védelem: 2.", color=(120, 88, 52), tier=2),
    "studded": Armor("studded", "Szegecselt bőrvért", "armor", -3,
                     description="Vasszegecsekkel megerősített bőr, Védelem: 3.",
                     color=(132, 96, 58), tier=2),
    "hide": Armor("hide", "Állatbőr vért", "armor", -3,
                  description="Vastag, rétegzett állatbőr, Védelem: 3.",
                  color=(118, 86, 52), tier=2),
    "chain": Armor("chain", "Láncing", "armor", -4,
                   description="Láncszemekből font védelem, Védelem: 4.",
                   color=(150, 150, 160), tier=3),
    "scale": Armor("scale", "Pikkelypáncél", "armor", -5,
                   description="Egymásra csúsztatott fém pikkelyek, Védelem: 5.",
                   color=(158, 140, 112), tier=3),
    "splint": Armor("splint", "Sínes páncél", "armor", -5,
                    description="Függőleges acélsínekkel erősített bőrvért, Védelem: 5.",
                    color=(156, 152, 146), tier=3),
    "plate": Armor("plate", "Lemezvért", "armor", -6,
                   description="Nehéz, de kiváló védelem, Védelem: 6.",
                   color=(180, 175, 165), tier=4),
    "full_plate": Armor("full_plate", "Teljes lemezvért", "armor", -7,
                        description="Fejtől térdig érő, domborított lemezvért, "
                                    "Védelem: 7.",
                        color=(192, 188, 178), tier=5),
    "epic_armor": Armor("epic_armor", "Epikus páncél", "armor", -8,
                        description="Ősi rúnákkal erősített epikus vért, Védelem: 8.",
                        color=(168, 150, 206), tier=5),
    # Fejsisak: saját slot, nem cseréli le a testpáncélt.  A szarvas sisak
    # ezüst búrával, ívelt csontszarvakkal és sötét arcnyílással jelenik meg.
    "horned_helmet": Armor("horned_helmet", "Szarvas sisak", "helm", -1,
                           description="Ezüstösen csillogó acélbúra két ívelt csontszarvval és "
                                       "mély árnyékot vető arcnyílással. Védelem: 1.",
                           color=(178, 182, 192), tier=2),
    **{key: Armor(key, name, "helm", -1, description=f"{text} Védelem: 1.",
                  color=color, tier=2)
       for key, name, color, text in (
        ("steel_cap", "Egyszerű acélsisak", (150, 154, 164),
         "Sima acélbúra rövid orrvédővel és arclemezekkel."),
        ("open_helm", "Nyitott acélsisak", (172, 178, 190),
         "Szögletes sisak, amely az orrot és a nyakat is védi."),
        ("crested_helm", "Taréjos sisak", (166, 172, 186),
         "T-nyílású sisak magas, rozsdavörös lószőrtaréjjal."),
        ("watch_helm", "Taréjos őrsisak", (150, 150, 176),
         "Kis szarvú, orrvédős őrsisak vörös tollbokrétával."),
        ("winged_helm", "Szárnyas katonasisak", (170, 178, 164),
         "Nyitott, kúpos búra kétoldalt rétegzett fémtollakkal."),
        ("bat_helm", "Vörös szárnyú sisak", (196, 172, 160),
         "Nyitott búra feszülő, vörös bőrszárnyakkal."),
        ("dwarven_helm", "Törp szárnyas sisak", (146, 150, 156),
         "Mély, vastag falú törpmunka két felfelé álló fémszárnnyal."),
        ("great_helm", "Csöbörsisak", (156, 160, 172),
         "Teljesen zárt lovagi sisak keskeny szemréssel."),
        ("plumed_helm", "Tollforgós zárt sisak", (190, 196, 208),
         "Aranyszegélyes, zárt sisak kerek, vörös tollforgóval."),
        ("royal_helm", "Szárnyas díszsisak", (198, 202, 214),
         "Zárt díszsisak vörös szárnyakkal, tollforgóval és aranyszegéllyel."),
    )},
    "antler_guard_helm": Armor("antler_guard_helm", "Szarvas őrsisak", "helm", -1,
                               description="Nehéz őrsisak ágas aganccsal: sötét acélbúra, "
                                           "csontszarvak és arany homlokpánt. Védelem: 1.",
                               color=(160, 164, 174), tier=2),
}


def _asking(table: dict) -> None:
    """Fill in how much strength each piece asks for (``game.data.strength``)."""
    for key, entry in table.items():
        needed = strength_for(key, entry.tier, key in THROWN_WEAPONS)
        text = entry.description
        if needed > 10:
            text = f"{text.rstrip()} Erőigény: {needed}."
        table[key] = replace(entry, str_req=needed, description=text)


for _table in (WEAPONS, SHIELDS, ARMORS):
    _asking(_table)

# Placeholder worn by a Kensai (who may wear no armour at all).
NO_ARMOR = Armor("none", "Nincs páncél", "armor", 0,
                 description="A Kensai nem visel páncélt és sisakot.",
                 color=(108, 100, 90), tier=0)


def is_helm(key: str | None) -> bool:
    """True when the key names a head-slot helmet from ``ARMORS``."""
    base = split_upgrade(key or "")[0]
    entry = ARMORS.get(base)
    return entry is not None and entry.slot == "helm"


CONSUMABLES: dict[str, Consumable] = {
    # The three healing draughts restore a share of the hero's maximum HP, so
    # they stay meaningful from floor 1 to floor 26.  The share shrinks slowly
    # with depth (Shattered Pixel Dungeon's potion scaling): early floors heal
    # generously, the deep halls less so.  The small draught is drunk in two
    # stages: most of it lands at once, the rest seeps in over ten seconds.
    "small_heal": Consumable("small_heal", "Kis gyógyital", "heal", Dice(1, 6, 2),
                             "A max HP 25%-a: 15% azonnal, a maradék 10% tíz "
                             "másodperc alatt szivárog be. Elállítja a vérzést.",
                             (214, 84, 84)),
    "heal_potion": Consumable("heal_potion", "Gyógyital", "heal", Dice(2, 4, 4),
                              "A max HP 45%-a azonnal (a mélységgel enyhén csökken). "
                              "Elállítja a vérzést.", (200, 60, 60)),
    "greater_heal": Consumable("greater_heal", "Nagy gyógyital", "heal", Dice(4, 8, 8),
                               "A max HP 80%-a azonnal (a mélységgel enyhén csökken). "
                               "Elállítja a vérzést.", (230, 90, 120)),
    "antidote": Consumable("antidote", "Ellenméreg ital", "antidote", None,
                           "Eltávolítja a mérgezést és a maró nyálkát, majd 30 mp-re "
                           "védelmet ad ellenük (felezett méregsebzés, +5 a méreg elleni mentődobáshoz).",
                           (100, 190, 90)),
    "holy_water": Consumable("holy_water", "Szentelt víz", "holy", Dice(3, 6, 0),
                             "Élőholtak ellen 3–18, elpusztítja a ghoul-tetemeket.",
                             (200, 210, 250)),
    "ward_draught": Consumable("ward_draught", "Védőital", "ward", None,
                               "8 mp-re Védelem: 2 (Hit pajzsa).", (110, 180, 210)),
    "healing_scroll": Consumable("healing_scroll", "Gyógyító tekercs", "heal", Dice(3, 8, 3),
                                 "Ősi igék – sebzés: 6–27 HP gyógyulás.", (226, 206, 160)),
    "ration": Consumable("ration", "Úti élelem", "food", Dice(1, 6, 2),
                         "Száraz kenyér és sajt – sebzés: 3–8 HP, és újra jóllakottá tesz "
                         "(5 perc éhségmentesség).", (188, 150, 92)),
    "bread": Consumable(        "bread", "Kenyér", "food", Dice(1, 4, 1),
                        "Friss kenyér – sebzés: 2–5 HP, és 30 mp jóllakottság. "
                        "Halmozódik (10 kenyér = 5:00 jóllakottság).",
                        (198, 160, 92)),
    "meat": Consumable("meat", "Sült hús", "food", Dice(1, 6, 3),
                       "Sült hús – sebzés: 4–9 HP, és 2 perc / 120 mp jóllakottság "
                       "(a 5:00-os plafonig halmozódik).",
                       (172, 92, 72)),
    "fruit": Consumable("fruit", "Erdei gyümölcs", "food", Dice(1, 4, 1),
                        "Édes gyümölcs – sebzés: 2–5 HP, és 1 perc / 60 mp jóllakottság "
                        "(a 5:00-os plafonig halmozódik).",
                        (196, 88, 108)),
    "ring_ward": Consumable("ring_ward", "Oltalom gyűrűje", "ward", None,
                            "Egyszer használatos gyűrű: Védelem: 3 12 mp-re.",
                            (200, 180, 120)),
    "strength_potion": Consumable(
        "strength_potion", "Erő itala", "strength", None,
        "Állandó +1 STR (max 25). Nehéz vastól duzzad az izom, de a gyomrot "
        "megviseli.", (222, 152, 78)),
    "upgrade_scroll": Consumable(
        "upgrade_scroll", "Fejlesztési tekercs", "upgrade", None,
        "Kiválasztott fegyver vagy páncél +1 szint: nagyobb sebzés/támadás, "
        "jobb védelem, kisebb erőigény és helyreállított állapot.", (132, 214, 132)),

    # --- the full Shattered Pixel Dungeon potion shelf -------------------
    # Every potion below starts unidentified: the inventory and the tooltip
    # only show its colour until the hero drinks the first copy.
    "experience": Consumable(
        "experience", "Tapasztalat itala", "experience", None,
        "Azonnal tapasztalathoz jutsz, és közelebb kerülsz a következő "
        "szinthez.", (240, 214, 120)),
    "frost": Consumable(
        "frost", "Fagy itala", "frost", None,
        "Jeges pára: a közelben álló ellenfeleket megdermeszti és lassítja.",
        (176, 224, 246)),
    "haste": Consumable(
        "haste", "Sietés itala", "haste", None,
        "Húsz másodpercig sokkal gyorsabban mozogsz.",
        (238, 158, 76)),
    "invisibility": Consumable(
        "invisibility", "Láthatatlanság itala", "invisibility", None,
        "Elhalványulsz: az ellenfelek tizenöt másodpercig nem vesznek észre.",
        (206, 222, 232)),
    "levitation": Consumable(
        "levitation", "Levitáció itala", "levitation", None,
        "A levegőbe emelkedsz: húsz másodpercig nem aktiválódsz csapdákra.",
        (196, 174, 232)),
    "liquid_flame": Consumable(
        "liquid_flame", "Folyékony láng itala", "liquid_flame", None,
        "Eldobva lángtenger borítja a talajt: mindenkit megéget, aki a "
        "tűzben áll, és tíz másodpercig égve hagyja.",
        (238, 110, 56)),
    "mind_vision": Consumable(
        "mind_vision", "Elmevízió itala", "mind_vision", None,
        "Az elméd kitekint a szintre: minden élő ellenfél helye feltárul.",
        (118, 216, 214)),
    "paralytic_gas": Consumable(
        "paralytic_gas", "Bénító gáz itala", "paralytic_gas", None,
        "Eldobva sűrű gázfelhő marad a talajon: aki benne áll, megbénul.",
        (150, 196, 118)),
    "purity": Consumable(
        "purity", "Tisztaság itala", "purity", None,
        "Lemásolja a testedről a mérget, a vérzést, az égést és minden átkot.",
        (238, 238, 224)),
    "toxic_gas": Consumable(
        "toxic_gas", "Mérgező gáz itala", "toxic_gas", None,
        "Eldobva tíz másodpercig mérgező felhő áll a talajon: bent tíz "
        "másodperc mérgezés, kilépve három másodpercig marad a méreg.",
        (132, 180, 84)),
    "corrosive_gas": Consumable(
        "corrosive_gas", "Maró gáz itala", "corrosive_gas", None,
        "Eldobva maró felhő mar a talajon: bent folyamatos savsebzés és "
        "maró nyálka, kilépve rövid utóhatás.",
        (163, 230, 53)),
    "might": Consumable(
        "might", "Hatalom elixírje", "might", None,
        "Sűrű főzet: állandóan +2 erőt ad.", (218, 160, 74)),

    # --- the scroll rack, each with its own carved rune ------------------
    "identify": Consumable(
        "identify", "Azonosítás tekercse", "identify", None,
        "Kiválasztott ital, tekercs vagy tárgy valódi természetét fedi fel. "
        "Egy tekercsfajta azonosításakor annak minden példánya felismerve lesz.",
        (214, 202, 156)),
    "terror": Consumable(
        "terror", "Rettenet tekercse", "terror", None,
        "Rettegés fut át a közelben álló ellenfeleken: menekülnek és lassulnak.",
        (150, 110, 196)),
    "magic_mapping": Consumable(
        "magic_mapping", "Mágikus térkép tekercse", "magic_mapping", None,
        "Feltárja a teljes szint térképét, a falakon túl is.",
        (128, 196, 180)),
    "remove_curse": Consumable(
        "remove_curse", "Átoktörő tekercs", "remove_curse", None,
        "Kiválasztott átkozott tárgyról töri le az átkot: a -N büntetés "
        "+N fejlesztéssé fordul, a tárgy a hátizsákba kerül.",
        (226, 214, 168)),
    "recharging": Consumable(
        "recharging", "Feltöltés tekercse", "recharging", None,
        "Azonnal újra elérhetővé teszi minden képességedet.",
        (140, 186, 238)),
    "challenge": Consumable(
        "challenge", "Kihívás tekercse", "challenge", None,
        "Kiáltásod csatára hívja a szint ellenfeleit: közelebb jönnek, te pedig "
        "erősebben harcolsz rövid ideig.", (230, 162, 82)),
    "teleportation": Consumable(
        "teleportation", "Teleportáció tekercse", "teleportation", None,
        "Egy pillanat alatt a szint egy másik járható pontjára visz.",
        (166, 132, 224)),
    "psionic_blast": Consumable(
        "psionic_blast", "Pszionikus robbanás tekercse", "psionic_blast", None,
        "Láthatatlan lökéshullám sebez és kábít minden közeli ellenfelet.",
        (206, 120, 224)),
    "lullaby": Consumable(
        "lullaby", "Altatódal tekercse", "lullaby", None,
        "Halk dallam: a közeli ellenfelek mély álomba merülnek.",
        (154, 170, 232)),
    "mirror_image": Consumable(
        "mirror_image", "Tükörkép tekercse", "mirror_image", None,
        "Két tükörképed lép elő (szintenként legfeljebb 2): 1 HP-juk van, "
        "1,25-szeres találati és kitérési esélyük, és minden sebzés azonnal "
        "eloszlatja őket.",
        (196, 212, 236)),
    "rage": Consumable(
        "rage", "Düh tekercse", "rage", None,
        "Dühödt üvöltésedre a szint összes ellenfele a felolvasás helyére "
        "rohan, jobban kóborolnak, és a szint utánpótlása 1,2-szeres.",
        (214, 72, 58)),
    "enchantment": Consumable(
        "enchantment", "Bűbáj tekercse", "enchantment", None,
        "A fegyvered pengéjére ideiglenes mágikus élt varázsol.",
        (220, 176, 108)),
    "wipe_out": Consumable(
        "wipe_out", "Kiirtás tekercse", "wipe_out", None,
        "A szint összes közönséges ellenfelét porrá égeti. Ritka és drága.",
        (214, 74, 74)),
    # Tengu halálakor marad a földön: innen a hátizsákba kerül, és onnan
    # használható.  A Harcos végleges sorsút választ vele (Gladiátor / Kensai).
    "tengu_mask": Consumable(
        "tengu_mask", "Tengu maszkja", "mask", None,
        "Fémes, arcra illeszkedő maszk. A szemeknél fekete vízszintes vonal fut, "
        "közepéből fekete függőleges vonal a szájig: a két vonal egy T betűt "
        "formáz. A Harcos a hátizsákból használhatja: Gladiátor vagy Kensai "
        "lesz - a döntés végleges, a maszk füstként eltűnik.",
        (190, 194, 204),
    ),
    # Left by the dwarf king (see game.data.crown).
    "kings_crown": Consumable(
        "kings_crown", "A Törp Király koronája", "crown", None,
        "Az utolsó törp király nehéz aranykoronája. Ha a fejedre teszed, varázsa "
        "a viselt páncélodba költözik: hősi páncél lesz belőle, a három nagy "
        "képesség egyikével. A döntés végleges.",
        (236, 192, 74),
    ),
    # Found at the end of floor 27 only; it can never be put down again.
    "amulet": Consumable(
        "amulet", "Yendor Amulettje", "amulet", None,
        "Ezért jöttél le a mélybe. Nem tudod eldobni, és átok ül rajta: fölfelé "
        "menet minden szinten győzz le legalább 3 ellenséget, mielőtt "
        "továbbmész. Különben az átok zöldből sárga, narancs, végül piros lesz.",
        (92, 214, 112),
    ),
    # Reusable Dew Vial: tall grass gives a 10% chance per trampled clump to
    # add one Dewdrop (hard cap 20/20).  Drinking heals strictly proportional
    # to the fill; a full 20/20 vial also blesses a carried Ankh.
    "dew_vial": Consumable(
        "dew_vial", "Harmatfiola", "dew", None,
        "Húsz Harmatcseppig tölthető fiola. Magas fű taposásakor 10% eséllyel "
        "egy Harmatcsepp kerül bele. Megivása a töltés arányában gyógyít: "
        "max HP × (töltet / 20). 20/20-nál a hátizsákból az Ankh-ra kattintva "
        "megáldhatod az Ankhot, és a fiola kiürül.",
        (112, 206, 226),
    ),
}

# Potion and scroll keys share the consumable table but drive the unknown-name
# and identification rules.  ``small_heal``/``greater_heal`` are the game's own
# draughts; ``strength_potion`` is deliberately *not* in the random potion pool
# because the boss-floor strength cache rolls an exact count.
POTION_KEYS: tuple[str, ...] = (
    "small_heal", "heal_potion", "greater_heal", "experience", "frost",
    "haste", "invisibility", "levitation", "liquid_flame", "mind_vision",
    "paralytic_gas", "purity", "toxic_gas", "corrosive_gas", "might",
    "antidote", "holy_water", "ward_draught", "ring_ward", "strength_potion",
)

# SPD 3.3.8 deck parity: Healing 3, Experience 2, Might 2, the rest 1.
# The permanent +1 STR draught stays a regional limited drop and is replaced
# out of the random potion batch (see DungeonGenerator._place_loot).
POTION_SPAWN_WEIGHTS: dict[str, int] = {
    key: int(parity.POTION_DECK_WEIGHTS.get(key, 1)) for key in POTION_KEYS
}


def weighted_potion_key(rng) -> str:
    """Pick one potion type; every key is possible, strength is rare."""
    keys = list(POTION_KEYS)
    weights = [max(1, int(POTION_SPAWN_WEIGHTS.get(key, 1))) for key in keys]
    return rng.choices(keys, weights=weights, k=1)[0]

# The thirteen wands share the consumables' table, bag and quick slots; they
# are zapped and recharge instead of being used up (game.core.wands).
CONSUMABLES.update({
    wand.key: Consumable(wand.key, wand.name, "wand", None, wand.description, wand.color)
    for wand in WANDS.values()})
# Seeds are thrown or planted (game.core.plants), never eaten.
CONSUMABLES.update({
    key: Consumable(key, seed_name(plant_of(key)), "seed", None,
                    PLANTS[plant_of(key)].description, PLANTS[plant_of(key)].color)
    for key in SEED_KEYS})


SCROLL_KEYS: tuple[str, ...] = (
    "identify", "upgrade_scroll", "terror", "magic_mapping", "remove_curse",
    "recharging", "challenge", "teleportation", "psionic_blast", "lullaby",
    "mirror_image", "rage", "enchantment", "wipe_out", "healing_scroll",
)

# SPD 3.3.8 scroll deck parity.  The Scroll of Upgrade is a regional limited
# drop (3 per 5-floor region), so it never enters the random scroll batch.
SCROLL_SPAWN_WEIGHTS: dict[str, int] = {
    key: int(parity.SCROLL_DECK_WEIGHTS.get(key, 1)) for key in SCROLL_KEYS
}
ROLL_SCROLL_KEYS: tuple[str, ...] = tuple(
    key for key in SCROLL_KEYS if key != "upgrade_scroll"
)


def weighted_scroll_key(rng) -> str:
    """Pick one scroll type from the SPD-weighted deck (no upgrade scroll)."""
    keys = list(ROLL_SCROLL_KEYS)
    weights = [max(1, int(SCROLL_SPAWN_WEIGHTS.get(key, 1))) for key in keys]
    return rng.choices(keys, weights=weights, k=1)[0]


# Harmful draughts can be hurled at the floor: they shatter into a lingering
# cloud or a pool of fire that keeps hurting everyone standing in it.
THROWABLE_POTIONS: tuple[str, ...] = ("liquid_flame", "paralytic_gas",
                                      "toxic_gas", "corrosive_gas")


def is_throwable_potion(key: str | None) -> bool:
    """True for potions that work as a thrown area attack."""
    return bool(key) and split_upgrade(str(key))[0] in THROWABLE_POTIONS

# The colour seen before the first sip.  This is the only clue the inventory
# gives: the potion's effect stays secret until it is drunk.
POTION_COLOR_NAMES: dict[str, str] = {
    "small_heal": "Vörös", "heal_potion": "Bíbor", "greater_heal": "Rózsaszín",
    "experience": "Aranysárga", "frost": "Jégkék", "haste": "Narancs",
    "invisibility": "Áttetsző", "levitation": "Levendula", "liquid_flame": "Lángvörös",
    "mind_vision": "Türkiz", "paralytic_gas": "Halványzöld", "purity": "Fehér",
    "toxic_gas": "Mocsárzöld", "corrosive_gas": "Sárgászöld",
    "might": "Borostyán", "antidote": "Zöld",
    "ward_draught": "Kék", "ring_ward": "Arany", "strength_potion": "Barna",
    "holy_water": "Ezüstfehér",
}

# Canonical liquid colour of every potion colour name.  A shuffled colour name
# always resolves through this table to the exact RGB the 3D flask, inventory
# swatch and tooltip preview use, so the label and the model can never drift
# apart.
POTION_COLOR_RGB: dict[str, tuple[int, int, int]] = {
    POTION_COLOR_NAMES[key]: tuple(CONSUMABLES[key].color)
    for key in POTION_COLOR_NAMES if key in CONSUMABLES
}

# Potions whose colour is shuffled per run; the healing draughts and the
# antidote keep their canonical colour and their dedicated 3D model.
SHUFFLED_POTION_KEYS: tuple[str, ...] = tuple(
    key for key in POTION_KEYS if key not in parity.SHUFFLE_FIXED_POTIONS)

# A rune carved on the scroll's 3D mesh.  The name is shown, the effect is not.
SCROLL_RUNES: dict[str, str] = {
    "identify": "YNGVI", "upgrade_scroll": "RAIDO", "terror": "LAGUZ",
    "magic_mapping": "NAUDIZ", "remove_curse": "GYFU", "recharging": "SOWILO",
    "challenge": "MANNAZ", "teleportation": "KAUNAN", "psionic_blast": "ISAZ",
    "lullaby": "BERKANAN", "mirror_image": "ODAL", "rage": "EIHWAZ",
    "enchantment": "TIWAZ", "wipe_out": "SKULL", "healing_scroll": "ALGIZ",
}

# Inverse of SCROLL_RUNES: which scroll carries a given carved rune.
SCROLL_BY_RUNE: dict[str, str] = {rune: key for key, rune in SCROLL_RUNES.items()}

# ---------------------------------------------------------------------------
# Enchantments: rare gear properties, never guaranteed on any drop
# ---------------------------------------------------------------------------
ENCHANTMENTS: dict[str, Enchantment] = {
    "blazing": Enchantment(
        "blazing", "Lángoló", (238, 126, 44),
        "Találatkor lángra lobban a penge: égés 4 mp-re.", "burn", 0.25),
    "venomous": Enchantment(
        "venomous", "Mérgező", (126, 190, 84),
        "Találatkor méreg marja az ellenfelet 8 mp-en át.", "poison", 0.28),
    "grim": Enchantment(
        "grim", "Kaszás", (198, 52, 52),
        "Időnként halálos csapást mér: +60% sebzés.", "grim", 0.12),
    "stunning": Enchantment(
        "stunning", "Kábító", (232, 208, 96),
        "Találatkor 1,5 mp-re megbénítja az ellenfelet.", "stun", 0.16),
    "vampiric": Enchantment(
        "vampiric", "Vérszívó", (174, 32, 64),
        "A sebzés negyedét életerőként szívja el.", "vampiric", 0.22),
    "chilling": Enchantment(
        "chilling", "Fagyasztó", (124, 196, 236),
        "Találatkor 3,5 mp-re lelassítja az ellenfelet.", "chill", 0.22),
    "unstable": Enchantment(
        "unstable", "Ingatag", (186, 120, 224),
        "Minden találatnál véletlenszerű mágikus hatás tör ki.", "unstable", 0.18),
    "eldritch": Enchantment(
        "eldritch", "Ősi", (146, 92, 216),
        "Találatkor páncélt átütő ősi sebzést okoz.", "eldritch", 0.18),
    "lucky": Enchantment(
        "lucky", "Szerencsés", (232, 196, 96),
        "Találatkor néha plusz aranyat hullajt az ellenfél.", "lucky", 0.15),
    "shocking": Enchantment(
        "shocking", "Villámló", (110, 176, 244),
        "Találatkor villámcsapás sebez és lelassít.", "shock", 0.20),
    "tempered": Enchantment(
        "tempered", "Edzett", (188, 194, 206),
        "Passzív: fegyveren +1 sebzés, páncélon és pajzson +1 védelem.",
        "tempered", 0.0),
}

ENCHANT_KEYS: tuple[str, ...] = tuple(ENCHANTMENTS)
ANCIENT = "eldritch"


def item_is_equipment(key: str) -> bool:
    """True for weapons, armour, shields, helmets and rings."""
    base = split_upgrade(key)[0]
    return base in WEAPONS or base in ARMORS or base in SHIELDS or base in RINGS


def gear_fully_identified(key: str, player) -> bool:
    """True when the hero knows the exact gear type and its upgrade level."""
    if not item_is_equipment(key):
        return True
    if player is None or not hasattr(player, "identified_gear"):
        return True
    known = set(getattr(player, "known_gear", ()))
    identified = set(getattr(player, "identified_gear", ()))
    return key in known or key in identified


def gear_curse_visible(key: str, player) -> bool:
    """Curse is known once the piece is worn/held or fully identified."""
    if player is None or not item_is_equipment(key):
        return True
    if gear_fully_identified(key, player):
        return True
    seen = set(getattr(player, "equipped_gear_seen", ()))
    if key in seen:
        return True
    # A currently worn/held cursed piece is always revealed immediately, even
    # in an older save that did not record the seen set yet.
    return any(getattr(player, attr, None) == key for attr in
               ("weapon_key", "armor_key", "shield_key", "helm_key", "ring_key_1", "ring_key_2"))


def visible_enchantment(key: str | None, player) -> Enchantment | None:
    """The magic the hero can make out.

    Only the Ancient ("Ősi") kind shows itself on an unknown piece; every
    other one is felt when the piece is first put on.
    """
    enchant = enchantment_of(key)
    if enchant is None or enchant.key == ANCIENT or player is None:
        return enchant if enchant is not None and enchant.key == ANCIENT else None
    return enchant if gear_curse_visible(key, player) else None


def visible_key(key: str, player) -> str:
    """``key`` as the hero knows it: hidden levels, curses and magic left out.

    Whatever is priced, sorted or painted for the player goes through here.
    """
    if not item_is_equipment(key):
        return key
    base, level = split_upgrade(key)
    result = upgraded_key(base, level) if gear_fully_identified(key, player) \
        and player is not None else base
    enchant = visible_enchantment(key, player)
    if enchant is not None:
        result = with_enchantment(result, enchant.key)
    if player is not None and is_cursed(key) and gear_curse_visible(key, player):
        result = with_curse(result, curse_level(key))
    return result


def armor_value_known(key: str, player) -> bool:
    """Worn once, a piece of armour shows how much it really protects."""
    return player is not None and gear_curse_visible(key, player)


def gear_visible_upgrade(key: str, player) -> int:
    """Upgrade level shown to the player (+0 until full identification)."""
    if not gear_fully_identified(key, player):
        return 0
    return split_upgrade(key)[1]


def gear_row_blue(key: str, player) -> bool:
    """True while worn/held gear still hides its level (blue row wash).

    The blue wash marks a piece whose curse is known but whose upgrade level
    is still being walked out (150-300 blocks).  As soon as the piece is fully
    identified the wash disappears; an unknown, never-equipped piece stays
    violet instead.
    """
    if player is None or not item_is_equipment(key):
        return False
    return gear_curse_visible(key, player) and not gear_fully_identified(key, player)


def item_display_name(key: str, player=None) -> str:
    """Player-facing name: unknown items hide only what is not yet known.

    Unknown gear only shows its plain name, or that it is Ancient.  Putting it
    on tells its magic and whether it is cursed; the exact +N / -N follows with
    full identification (150-300 walked blocks, a Scroll of Identify, starter
    kit or shop ware).  Without a player context gear counts as unknown, so no
    caller can leak anything by accident.
    """
    base, upgrade = split_upgrade(key)
    if base == DEW_VIAL_KEY:
        charge = getattr(player, "dew_charge", 0) if player is not None else 0
        return f"{find_item(base).name} ({clamp_dew(charge)}/{DEW_VIAL_MAX})"
    if base == "ankh" and player is not None \
            and getattr(player, "ankh_blessed", False):
        if player.ankhs_all_blessed:
            return "Megáldott Ankh"
        return f"Ankh ({player.blessed_ankhs} megáldott)"
    if player is not None and base in POTION_KEYS \
            and base not in getattr(player, "identified_potions", set()):
        return potion_unknown_name(key, player)
    if player is not None and base in SCROLL_KEYS \
            and base not in getattr(player, "identified_scrolls", set()):
        return scroll_unknown_name(key, player)
    name = find_item(base).name
    if split_tag(key)[1] == "hero" and player is not None:
        from game.data import crown
        name = f"{crown.ARMOR_NAMES[crown.kind_of(player)]} ({name})"
    enchant = visible_enchantment(key, player)
    label = f"{enchant.name} {name}" if enchant is not None else name
    equipment = item_is_equipment(key)
    if equipment and player is None:
        full = False
    else:
        full = gear_fully_identified(key, player)
    # The number (-N curse or +N upgrade) is only named once the piece is
    # fully identified.
    if equipment and full:
        curse = curse_level(key)
        if curse:
            label = f"{label} (átkozott -{curse})"
    elif equipment and player is not None and is_cursed(key) \
            and gear_curse_visible(key, player):
        label = f"{label} (átkozott)"
    return f"{label} +{upgrade}" if full and upgrade else label


def item_unknown_for_player(key: str, player) -> bool:
    """True while the inventory must paint the pale-violet unknown wash."""
    if player is None:
        return False
    base = split_upgrade(key)[0]
    if base in POTION_KEYS and base not in getattr(player, "identified_potions", set()):
        return True
    if base in SCROLL_KEYS and base not in getattr(player, "identified_scrolls", set()):
        return True
    if item_is_equipment(key):
        # Every weapon and piece of armour outside the starter kit and the
        # shop wares stays violet until the hero equips it once.
        if not hasattr(player, "equipped_gear_seen"):
            return False
        return not gear_curse_visible(key, player)
    return False


# ---------------------------------------------------------------------------
# Enchantment helpers
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Cursed gear helpers
# ---------------------------------------------------------------------------
MAX_CURSE = 3
CURSE_MARK = "!curse"
TAG_MARK = "?"


def split_tag(key: str | None) -> tuple[str, str]:
    """``"sword+2!curse1?k3f9"`` -> ``("sword+2!curse1", "k3f9")``.

    Found gear carries a serial of its own.  What the hero learns belongs to
    that one piece, and a plain sword that was found never merges with a known
    one: the difference would give away the special ones.
    """
    text, _mark, tag = str(key or "").partition(TAG_MARK)
    return text, tag


def with_tag(key: str, source: str | None) -> str:
    """``key`` with the serial of ``source`` (none stays none)."""
    tag = split_tag(source)[1]
    text = split_tag(key)[0]
    return f"{text}{TAG_MARK}{tag}" if tag else text


def tag_found(key: str, rng) -> str:
    """Give freshly generated gear its serial.  Thrown weapons stack instead."""
    if not item_is_equipment(key) or split_tag(key)[1] or thrown_durability(key)[1]:
        return key
    # Read, not rolled: the dungeon of a seed must not depend on serials.
    state = rng.getstate()[1] if hasattr(rng, "getstate") else (id(rng),)
    return f"{key}{TAG_MARK}{zlib.crc32(repr((state[-1], state[0], state[1:3], key)).encode()):08x}"


@lru_cache(maxsize=8192)
def split_curse(key: str) -> tuple[str, int]:
    """``"sword+2!curse3"`` -> ``("sword+2", 3)``; plain keys return 0.

    The curse level is a separate penalty (minus damage/hit/reach or worse
    AC), so it never eats into the item's real upgrade level.  Breaking the
    curse turns that penalty into a matching positive upgrade (``-2`` ->
    ``+2``), exactly as the scroll promises.
    """
    text = split_charge(split_tag(key)[0])[0]   # no serial, no recharge time
    if CURSE_MARK in text:
        base, _, tail = text.rpartition(CURSE_MARK)
        if base and tail.isdigit():
            return base, max(1, min(MAX_CURSE, int(tail)))
    return text, 0


def curse_level(key: str | None) -> int:
    return split_curse(key or "")[1]


def is_cursed(key: str | None) -> bool:
    return curse_level(key) > 0


def with_curse(key: str, level: int = 1) -> str:
    base, _existing = split_curse(key)
    if int(level) <= 0:
        return with_tag(base, key)
    return with_tag(f"{base}{CURSE_MARK}{max(1, min(MAX_CURSE, int(level)))}", key)


@lru_cache(maxsize=8192)
def split_enchant(key: str) -> tuple[str, str | None]:
    """``"sword+2~blazing!curse1"`` -> ``("sword+2", "blazing")``."""
    text, _curse = split_curse(key)
    if "~" in text:
        base, _, suffix = text.rpartition("~")
        if base and suffix in ENCHANTMENTS:
            return base, suffix
    return text, None


def enchantment_of(key: str | None) -> Enchantment | None:
    _base, suffix = split_enchant(key or "")
    return ENCHANTMENTS.get(suffix) if suffix else None


def with_enchantment(key: str, enchant_key: str) -> str:
    base, _existing = split_enchant(key)
    curse = curse_level(key)
    result = f"{base}~{enchant_key}" if enchant_key in ENCHANTMENTS else base
    return with_tag(with_curse(result, curse) if curse else result, key)


# SPD 3.3.8 parity: every generated weapon and armour has a 30% chance to be
# cursed (``Weapon.random`` / ``Armor.random``).  The SBD -1..-3 penalty
# scale stays: -1 is common, -3 is rare.
CURSE_CHANCE = parity.SPD_WEAPON_CURSE_CHANCE


def _is_weapon_key(key: str) -> bool:
    base, _upgrade = split_upgrade(key)
    return base in WEAPONS


def maybe_curse(key: str, rng, floor: int = 1) -> str:
    """Mark generated gear cursed with the SPD 30% chance.

    The curse strength stays on the SBD -1..-3 scale (60% / 28% / 12%).
    """
    base, _upgrade = split_upgrade(key)
    if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
        return key
    if is_cursed(key):
        return key
    chance = (parity.SPD_WEAPON_CURSE_CHANCE if _is_weapon_key(key)
              else parity.SPD_ARMOR_CURSE_CHANCE)
    if rng.random() >= chance:
        return key
    roll = rng.random()
    level = 1
    cumulative = 0.0
    for value, weight in parity.SPD_CURSE_LEVEL_WEIGHTS:
        cumulative += weight
        if roll < cumulative:
            level = value
            break
    return with_curse(key, level)


def maybe_enchant(key: str, rng, floor: int = 1) -> str:
    """Enchant generated gear with the SPD chance: 10% weapon, 15% armour."""
    base, _upgrade = split_upgrade(key)
    if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
        return key
    if enchantment_of(key) is not None:
        return key
    chance = (parity.SPD_WEAPON_ENCHANT_CHANCE if _is_weapon_key(key)
              else parity.SPD_ARMOR_ENCHANT_CHANCE)
    if rng.random() >= chance:
        return key
    return with_enchantment(key, rng.choice(ENCHANT_KEYS))


def is_potion(key: str | None) -> bool:
    return split_upgrade(key or "")[0] in POTION_KEYS


def is_scroll(key: str | None) -> bool:
    return split_upgrade(key or "")[0] in SCROLL_KEYS


def _run_appearance(key: str, player, attr: str, table: dict[str, str],
                    default: str) -> str:
    """Shuffled label of this run, or the canonical table value."""
    mapping = getattr(player, attr, None) or {}
    base = split_upgrade(key)[0]
    return mapping.get(base) or table.get(base, default)


def potion_color_for(key: str, player=None) -> str:
    """Colour seen before the potion is known (shuffled per run)."""
    return _run_appearance(key, player, "potion_colors",
                           POTION_COLOR_NAMES, "Ismeretlen")


def scroll_rune_for(key: str, player=None) -> str:
    """Rune carved on the scroll (shuffled per run)."""
    return _run_appearance(key, player, "scroll_runes", SCROLL_RUNES, "?")


def potion_color_rgb_for(key: str, player=None) -> tuple[int, int, int]:
    """Exact RGB of the potion's current (shuffled) colour name."""
    return POTION_COLOR_RGB.get(potion_color_for(key, player), (220, 180, 90))


def item_display_color(key: str, player=None) -> tuple[int, int, int]:
    """Colour used by every visual surface (3D, swatch, tooltip, icon)."""
    base = split_upgrade(key)[0]
    if base in POTION_KEYS:
        return potion_color_rgb_for(key, player)
    if base == DEW_VIAL_KEY:
        charge = getattr(player, "dew_charge", 0) if player is not None else 0
        return {DEW_STAGE_EMPTY: (176, 198, 208),
                DEW_STAGE_HALF: (112, 206, 226),
                DEW_STAGE_FULL: (64, 226, 220)}[dew_vial_stage(charge)]
    if base == "ankh" and player is not None \
            and getattr(player, "ankhs_all_blessed", False):
        return (250, 252, 255)
    entry = (WEAPONS.get(base) or ARMORS.get(base) or SHIELDS.get(base)
             or CONSUMABLES.get(base) or KEYS.get(base))
    return tuple(getattr(entry, "color", (200, 180, 120)))


def potion_unknown_name(key: str, player=None) -> str:
    colour = potion_color_for(key, player)
    return f"{colour} színű varázsital"


def scroll_unknown_name(key: str, player=None) -> str:
    rune = scroll_rune_for(key, player)
    if rune == "SKULL":
        return "Fekete tekercs vörös koponyajellel"
    return f"Misztikus tekercs – {rune}"


def _shuffled_labels(table: dict[str, str], keys, rng) -> dict[str, str]:
    """Copy of ``table`` with the labels of ``keys`` permuted by ``rng``."""
    values = [table[key] for key in keys]
    rng.shuffle(values)
    return {**table, **dict(zip(keys, values))}


def build_run_appearances(seed) -> tuple[dict[str, str], dict[str, str]]:
    """Per-run shuffled potion colours and scroll runes (SPD initColors/initLabels).

    Healing potions and the antidote keep their fixed look; every other potion
    swaps colours and every scroll swaps runes, so a colour or rune never
    means the same effect in two different runs.
    """
    import random
    rng = random.Random((int(seed) ^ 0x5A17C0DE) & 0xFFFFFFFF)
    return (_shuffled_labels(POTION_COLOR_NAMES, SHUFFLED_POTION_KEYS, rng),
            _shuffled_labels(SCROLL_RUNES, SCROLL_KEYS, rng))


def weighted_spawn_count(rng) -> int:
    """SPD 3.3.8 ``RegularLevel.createItems`` roll: 3 / 4 / 5 items.

    ``3 + Random.chances({6, 3, 1})`` gives 60% / 30% / 10% for 3 / 4 / 5.
    """
    total = sum(weight for _count, weight in parity.SPD_ITEM_COUNT_WEIGHTS)
    roll = rng.random() * total
    cumulative = 0.0
    for count, weight in parity.SPD_ITEM_COUNT_WEIGHTS:
        cumulative += weight
        if roll < cumulative:
            return count
    return parity.SPD_ITEM_COUNT_WEIGHTS[-1][0]

# Floor keys: one per level, opening only that level's locked chest.
KEYS: dict[str, Consumable] = {
    "floor_key": Consumable(
        "floor_key", "Aranykulcs", "key", None,
        "Lóhere fejű, rubinos aranykulcs. Az aranyzáras ládák egyike ismeri.",
        (232, 184, 62),
    ),
    # Carried by Goo and hidden in Tengu's prison (see game.core.skull_key).
    "skull_key": Consumable(
        "skull_key", "Szintkulcs", "key", None,
        "Kopott bronzkulcs. A fejéről koponya néz rád.",
        (150, 104, 58),
    ),
    "diamond_key": Consumable(
        "diamond_key", "Gyémántkulcs", "key", None,
        "Hideg, metszett gyémántból faragott kulcs. A gyémántzár ismeri a "
        "formáját; a szoba ajtaja nem.",
        (196, 232, 246),
    ),
    # Passive resurrection charm: it is never drunk or used from a slot.  When
    # the hero dies with an Ankh in the backpack it burns out instead and the
    # hero wakes up somewhere else on the floor with only two items.
    "ankh": Consumable(
        "ankh", "Ankh", "ankh", None,
        "Egyiptomi arany kereszt. Ha meghalsz, elég: 35-50% életerővel, "
        "3-5 mp halhatatlansággal éledsz fel, két tárggyal. A többi holmid "
        "egy zöld hátizsákban marad a szinten. 20/20 Harmatfoliával "
        "megáldható: megáldva fehér fénnyel villog, és halálkor az egész "
        "szint érintetlen marad, 70-100% HP-val és 5 mp halhatatlansággal.",
        (232, 196, 88),
    ),
}

# Rings and necklaces are consumables to every table and list of the game;
# only their kind says that they are worn (see game.core.jewels).  Rings are
# gear besides: found unknown, sometimes cursed, and a scroll improves them.
CONSUMABLES.update({jewel.key: Consumable(jewel.key, jewel.name, jewel.kind, None,
                                          f"{jewel.effect.rstrip('.')}. {jewel.text}", jewel.color)
                    for jewel in JEWELRY.values()})

STARTER_INVENTORY = {
    "small_heal": 2,
    "heal_potion": 3,
    "antidote": 1,
    "holy_water": 1,
    "ration": 2,
    "bread": 1,
}

STARTER_WEAPONS = ("sword", "dagger")


# ---------------------------------------------------------------------------
# Loot tables
# ---------------------------------------------------------------------------
# Food is deliberately over-represented: the 5-5-5 hunger clock needs a steady
# supply, while weapons and armour are a little rarer than before.  The antidote
# is general loot in every zone, not a rogue-only item.
ZONE_LOOT = {
    "sewers": ["small_heal", "small_heal", "heal_potion", "heal_potion", "antidote",
               "ration", "ration", "bread", "bread", "bread", "fruit", "fruit",
               "meat", "dagger", "poisoned_dagger", "worn_shortsword", "cudgel",
               "club", "shortsword", "knuckleduster", "dart", "throwing_stone",
               "cloth", "buckler", "small_shield"],
    "prison": ["small_heal", "heal_potion", "heal_potion", "antidote", "antidote",
               "healing_scroll", "bread", "meat", "fruit", "ration", "ration",
               "poisoned_dagger", "dirk", "quarterstaff", "shortsword", "rapier",
               "spear", "pickaxe", "sickle", "sword", "morning_star",
               "light_crossbow", "light_hammer", "poisoned_throwing_knife",
               "throwing_knife", "shuriken", "fishing_spear", "tipped_dart",
               "leather", "studded", "hide", "horned_helmet", "steel_cap", "open_helm",
               "round_shield", "medium_shield"],
    "caves": ["small_heal", "heal_potion", "heal_potion", "greater_heal", "antidote",
              "antidote", "meat", "meat", "fruit", "bread", "ration", "rapier",
              "scimitar", "whip", "mace", "sword", "sai", "shortbow", "sling",
              "light_crossbow", "wakizashi",
              "javelin", "throwing_spear", "kunai", "bolas", "bow", "studded",
              "chain", "horned_helmet", "crested_helm", "watch_helm", "winged_helm",
              "kite", "large_shield"],
    "dwarven": ["heal_potion", "greater_heal", "greater_heal", "antidote", "holy_water",
                "ward_draught", "meat", "bread", "ration", "fruit", "battle_axe",
                "flail", "runic_blade", "crossbow", "heavy_crossbow", "katana",
                "broadsword", "longsword", "ninjato",
                "bastard_sword", "longbow", "assassins_blade", "boomerang",
                "heavy_boomerang", "throwing_club", "curare_dart", "tomahawk",
                "scale", "splint", "chain", "horned_helmet", "dwarven_helm",
                "bat_helm", "great_helm", "kite", "large_shield", "greatshield"],
    "hell": ["heal_potion", "greater_heal", "greater_heal", "greater_heal", "antidote",
             "holy_water", "healing_scroll", "meat", "fruit", "ration", "bread",
             "greatsword", "war_hammer", "glaive", "greataxe", "war_scythe",
             "stone_gauntlet", "trident", "throwing_hammer", "incendiary_dart",
             "composite_longbow", "plate", "full_plate", "epic_armor", "scale",
             "plumed_helm", "royal_helm", "greatshield", "epic_shield"],
    "final": ["greater_heal", "greater_heal", "greater_heal", "antidote", "ward_draught",
              "holy_water", "ring_ward", "meat", "bread", "fruit", "greatsword",
              "greataxe", "war_scythe", "composite_longbow", "force_cube", "plate",
              "full_plate", "epic_armor", "royal_helm", "epic_shield"],
}

# One guaranteed weapon/armour drop per floor, filtered by zone.
GEAR_POOLS = {
    "sewers": ["worn_shortsword", "dagger", "poisoned_dagger", "cudgel", "club",
               "knuckleduster", "shortsword", "dart", "throwing_stone", "cloth",
               "leather", "buckler", "small_shield"],
    "prison": ["dirk", "quarterstaff", "shortsword", "spear", "sword", "rapier",
               "morning_star", "pickaxe", "sickle", "light_crossbow",
               "light_hammer", "poisoned_throwing_knife",
               "throwing_knife", "shuriken",
               "fishing_spear", "tipped_dart",
               "leather", "studded", "hide", "horned_helmet", "steel_cap", "open_helm",
               "round_shield", "medium_shield"],
    "caves": ["sword", "mace", "scimitar", "whip", "sai", "shortbow", "sling",
              "light_crossbow", "wakizashi",
              "javelin", "throwing_spear", "kunai", "bolas", "bow", "chain",
              "studded", "horned_helmet", "crested_helm", "watch_helm", "winged_helm",
              "kite", "large_shield"],
    "dwarven": ["longsword", "battle_axe", "flail", "runic_blade", "crossbow",
                "heavy_crossbow", "katana", "ninjato",
                "broadsword", "bastard_sword", "longbow", "assassins_blade",
                "boomerang", "heavy_boomerang", "throwing_club", "curare_dart",
                "tomahawk", "scale", "splint", "chain", "horned_helmet",
                "dwarven_helm", "bat_helm", "great_helm", "kite",
                "large_shield", "greatshield"],
    "hell": ["greatsword", "war_hammer", "glaive", "greataxe", "war_scythe",
             "stone_gauntlet", "trident", "throwing_hammer", "incendiary_dart",
             "composite_longbow", "plate", "full_plate", "epic_armor", "scale",
             "plumed_helm", "royal_helm", "greatshield", "epic_shield"],
    "final": ["greatsword", "greataxe", "war_scythe", "composite_longbow",
              "force_cube", "plate", "full_plate", "epic_armor", "royal_helm",
              "epic_shield", "greatshield"],
}

# Food keys used by the dungeon generator for its hunger-supply drops.
FOOD_KEYS = ("ration", "bread", "meat", "fruit")


def weighted_food_key(rng) -> str:
    """SPD-weighted food pick: ration 4, bread 2, meat 2, fruit 1."""
    keys = list(FOOD_KEYS)
    weights = [max(1, int(parity.FOOD_SPAWN_WEIGHTS.get(key, 1))) for key in keys]
    return rng.choices(keys, weights=weights, k=1)[0]

# SPD 3.3.8 parity: +0 75%, +1 20%, +2 5% (``Weapon.random``), plus the SBD
# +3 jackpot at 1% so the drop scale stays +1..+3.
UPGRADE_CHANCES = parity.SPD_UPGRADE_CHANCES


# Hard ceiling of the Scroll of Upgrade.  Weapons and armour share it.
MAX_UPGRADE = 20
#: Rings grow by a factor per level, so they stop earlier.
MAX_RING_UPGRADE = 10


def upgrade_limit(base: str) -> int:
    return MAX_RING_UPGRADE if base in RINGS else MAX_UPGRADE


@lru_cache(maxsize=8192)
def split_upgrade(key: str) -> tuple[str, int]:
    """``"sword+2"`` -> ``("sword", 2)``; plain keys map to level 0.

    Older save files wrote prefixed upgrades with a dash (``dagger-1``), so a
    trailing ``-N`` is accepted as an alias and normalised to the modern form.
    An enchantment suffix (``word+2~blazing``) is stripped first; use
    :func:`enchantment_of` to read it.
    """
    text, _enchant = split_enchant(key)
    for marker in ("+", "-"):
        if marker not in text:
            continue
        base, _, tail = text.rpartition(marker)
        if base and tail.isdigit():
            return base, max(0, min(upgrade_limit(base), int(tail)))
    return text, 0


def upgraded_key(key: str, level: int) -> str:
    _base_key, enchant_key = split_enchant(key)
    base, _existing = split_upgrade(key)
    curse = curse_level(key)
    level = max(0, min(upgrade_limit(base), int(level)))
    result = f"{base}+{level}" if level else base
    result = with_enchantment(result, enchant_key) if enchant_key else result
    if base in WANDS:
        return with_charge(result, split_charge(key)[1])
    return with_tag(with_curse(result, curse) if curse else result, key)


#: Seconds between two blows at which a flat bonus counts in full.
_STEADY_PACE = 0.95


def swing_weight(weapon) -> float:
    """How much of a flat bonus one blow of this weapon carries.

    Strength and upgrades add to every blow, so a weapon that strikes twice as
    often would gain twice as much from them: a quick one carries less.
    """
    return max(0.5, min(2.8, float(weapon.cooldown) / _STEADY_PACE))


def upgrade_damage(weapon, level: int) -> int:
    """Extra damage of ``+level``: by pace, and better forged tiers gain more."""
    level = max(0, int(level))
    if not level:
        return 0
    return max(1, int(level * swing_weight(weapon) * (0.85 + 0.05 * weapon.tier) + 0.5))


def strength_needed(key: str) -> int:
    """Strength an exact piece of gear asks for, its upgrades included."""
    base, level = split_upgrade(key)
    entry = WEAPONS.get(base) or ARMORS.get(base) or SHIELDS.get(base)
    return eased(entry.str_req, level) if entry is not None else 0


def strength_missing(key: str, player) -> int:
    """Points the hero lacks for a piece, as far as he knows its level."""
    if player is None:
        return 0
    base = split_upgrade(key)[0]
    known = key if gear_fully_identified(key, player) or gear_curse_visible(key, player) else base
    return max(0, strength_needed(known) - player.strength)


def dice_range(dice, upgrade: int = 0, curse: int = 0) -> tuple[int, int]:
    """Lowest/highest damage a weapon roll can produce, modifiers included."""
    bonus = int(getattr(dice, "bonus", 0)) + max(0, int(upgrade)) - max(0, int(curse))
    count = max(1, int(getattr(dice, "count", 1)))
    sides = max(1, int(getattr(dice, "sides", 1)))
    return max(1, count + bonus), count * sides + bonus


def damage_range_text(dice, upgrade: int = 0, bonus: int = 0,
                      curse: int = 0) -> str:
    """Human readable damage band, e.g. ``Sebzés: 9–13``."""
    low, high = dice_range(dice, upgrade, curse)
    low += int(bonus)
    high += int(bonus)
    return f"Sebzés: {low}–{high}"


def weapon_damage_text(weapon, upgrade: int = 0, curse: int = 0) -> str:
    """The damage band of a weapon with its upgrade level."""
    return damage_range_text(weapon.dice, upgrade_damage(weapon, upgrade), curse=curse)


def protection_text(ac_mod: int, upgrade: int = 0, curse: int = 0) -> str:
    """Human readable armour/shield protection plus the AC value it maps to."""
    ac = int(ac_mod) - max(0, int(upgrade)) + max(0, int(curse))
    text = f"Védelem: {abs(ac)} pont (AC {ac:+d})"
    if curse:
        text += f" · átok -{int(curse)}"
    return text


def roll_upgrade(rng, floor: int = 1) -> int:
    """Roll a pre-upgrade level for a drop (0 = plain).

    SPD 3.3.8 parity: +1 20%, +2 5%, +3 1%, plain 74%.  The SPD roll is depth
    independent, so the old depth bonus is gone.
    """
    roll = rng.random()
    cumulative = 0.0
    for level, chance in UPGRADE_CHANCES:
        cumulative += chance
        if roll < cumulative:
            return level
    return 0


def gear_drop(key: str, rng, floor: int = 1) -> str:
    """Apply the rare pre-upgrade roll and the even rarer enchantment."""
    base, _existing = split_upgrade(key)
    if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
        return key
    level = roll_upgrade(rng, floor)
    rolled = maybe_enchant(upgraded_key(base, level), rng, floor)
    return tag_found(maybe_curse(rolled, rng, floor), rng)


# ---------------------------------------------------------------------------
# Shop economy (Pixel Dungeon price model)
# ---------------------------------------------------------------------------
# Mapping of the Pixel Dungeon / Shattered Pixel Dungeon price rules
# (https://pixeldungeon.fandom.com/wiki/Item_price,
#  SPD 3.3.8 Item.value() and Shopkeeper.sellPrice()):
#
#   value(gear)  = 20 * 2**(tier - 1)            # tier 1..5 -> 20..320
#                  * (upgrade + 1) when upgrade > 0
#                  * 1.5 when a good enchantment is present
#                  / 2 when cursed
#   value(consumable/food) = the table below (SBD-only items are mapped to
#                  the closest Pixel Dungeon value class)
#   merchant BUY  = value * 5 * (depth // 5 + 1)
#                  depth 6/11/16/21 -> x10/x15/x20/x25 (the wiki table)
#   merchant SELL = value  (the full listed value, SPD item.value())
#
# Keys and quest items are worth 0 and the merchant never stocks the
# Scroll of Upgrade or the Potion of Strength.
_CONSUMABLE_VALUES = {
    # SBD-only draughts mapped onto the PD value classes
    "small_heal": 20, "heal_potion": 30, "greater_heal": 50,
    "antidote": 30, "holy_water": 50, "ward_draught": 40,
    "ring_ward": 50, "healing_scroll": 30,
    # permanent upgrades (never sold in the shop)
    "strength_potion": 50, "upgrade_scroll": 50,
    "experience": 80, "frost": 50, "haste": 40, "invisibility": 40,
    "levitation": 35, "liquid_flame": 40, "mind_vision": 35,
    "paralytic_gas": 40, "purity": 50, "toxic_gas": 40,
    "corrosive_gas": 40, "might": 40,
    "identify": 30, "terror": 50, "magic_mapping": 25,
    "remove_curse": 30, "recharging": 40, "challenge": 15,
    "teleportation": 40, "psionic_blast": 80, "lullaby": 50,
    "mirror_image": 15, "rage": 30, "enchantment": 15, "wipe_out": 80,
    "ankh": 50, "dew_vial": 0,
    "ration": 10, "bread": 10, "meat": 8, "fruit": 5,
    "floor_key": 0, "skull_key": 0, "diamond_key": 0, "tengu_mask": 0, "kings_crown": 0, "amulet": 0,
    **{jewel.key: jewel.value for jewel in JEWELRY.values()},
    **dict.fromkeys(WAND_KEYS, WAND_VALUE),
    **dict.fromkeys(SEED_KEYS, 10), "seed_starflower": 30,
}


#: Every helmet protects alike, so looks set the price.  The horned helmet is
#: the plain, cheapest one.
_HELM_VALUES: dict[str, int] = {
    "horned_helmet": 40, "steel_cap": 50, "open_helm": 55, "crested_helm": 65,
    "watch_helm": 70, "winged_helm": 80, "bat_helm": 90, "dwarven_helm": 100,
    "great_helm": 110, "plumed_helm": 130, "royal_helm": 160,
}
#: The merchant always offers this many different helmets, the cheapest included.
SHOP_HELMETS = 3


def shop_helmets(rng) -> list[str]:
    """The horned helmet and two other kinds, for one shop's shelf."""
    others = [key for key in _HELM_VALUES if key != "horned_helmet"]
    return ["horned_helmet", *rng.sample(others, SHOP_HELMETS - 1)]


def _gear_base_value(tier: int) -> int:
    """Pixel Dungeon tier ladder: 20 / 40 / 80 / 160 / 320."""
    return 20 * (2 ** max(0, min(4, int(tier) - 1)))


def item_base_price(key: str) -> int:
    """Pixel Dungeon value() of one item (upgrade, enchant, curse included)."""
    clean, curse = split_curse(key)
    base, level = split_upgrade(clean)
    value: float
    if base in WEAPONS:
        value = _gear_base_value(WEAPONS[base].tier)
    elif base in ARMORS:
        value = _HELM_VALUES.get(base) or _gear_base_value(ARMORS[base].tier)
    elif base in SHIELDS:
        value = _gear_base_value(SHIELDS[base].tier)
    else:
        value = float(_CONSUMABLE_VALUES.get(base, 20))
    if base in WEAPONS or base in ARMORS or base in SHIELDS:
        if enchantment_of(clean) is not None:
            value *= 1.5
        if curse > 0:
            value /= 2.0
        if level > 0:
            value *= (level + 1)
    elif base in WANDS or base in RINGS:
        value *= level + 1
        if curse > 0:
            value /= 2.0
    if value <= 0:
        return 0
    return max(1, int(round(value)))


def item_buy_price(key: str, floor: int = 1) -> int:
    """What the merchant charges: value * 5 * (depth // 5 + 1)."""
    depth = max(1, int(floor))
    return max(1, int(round(item_base_price(key) * 5 * (depth // 5 + 1))))


def item_sell_price(key: str, floor: int = 1) -> int:
    """What the merchant pays: the item's Pixel Dungeon value."""
    value = item_base_price(key)
    return max(1, value) if value > 0 else 0


def find_item(key: str):
    base, _upgrade = split_upgrade(key)
    for table in (WEAPONS, ARMORS, SHIELDS, CONSUMABLES, KEYS):
        if base in table:
            return table[base]
    raise KeyError(f"unknown item: {key}")


def item_tier(key: str) -> int:
    """Power class of an item (1-5), used by pricing and loot sorting."""
    base, _upgrade = split_upgrade(key)
    entry = WEAPONS.get(base) or ARMORS.get(base) or SHIELDS.get(base)
    return int(getattr(entry, "tier", 1) or 1)


def item_category(key: str) -> str:
    base, _upgrade = split_upgrade(key)
    if base in WEAPONS:
        return "weapon"
    if base in ARMORS:
        return "armor"
    if base in SHIELDS:
        return "shield"
    if base in KEYS:
        return "key"
    return "consumable"


def item_name(key: str) -> str:
    base, upgrade = split_upgrade(key)
    name = find_item(base).name
    enchant = enchantment_of(key)
    label = f"{enchant.name} {name}" if enchant is not None else name
    curse = curse_level(key)
    if curse:
        label = f"{label} (átkozott -{curse})"
    return f"{label} +{upgrade}" if upgrade else label


def item_base_name(key: str) -> str:
    """Name without the upgrade tag (used where the tag is drawn separately)."""
    return find_item(key).name


# ---------------------------------------------------------------------------
# Special gear bonuses (no skill tree required)
# ---------------------------------------------------------------------------
# Equipping complementary pieces grants a small passive bonus.  Every bonus is
# computed from the *base* keys, so an upgraded copy keeps its synergy.
_ONE_HANDED_BLADES = frozenset({
    "worn_shortsword", "dagger", "poisoned_dagger", "rapier", "shortsword",
    "dirk", "sword", "scimitar", "longsword", "katana", "runic_blade",
    "wakizashi", "ninjato",
})
# Heavy melee weapons whose two-handed weight adds raw damage (the gear
# synergy below).  Bows and polearms also fill both hands, but their bonus is
# the hunter/rune synergy, not a second "heavy weight" bonus.
_TWO_HANDED = frozenset({
    "battle_axe", "broadsword", "greatsword", "war_hammer", "glaive",
    "greataxe", "war_scythe",
})
# Every weapon that needs both hands, from the BG1 rule: a shield is never
# usable next to a bow, a crossbow or the quarterstaff.  The sling stays
# one-handed, as in BG1, so it can be used with a shield.
_TWO_HANDED_GRIP = _TWO_HANDED | frozenset({
    "bow", "shortbow", "longbow", "composite_longbow",
    "crossbow", "light_crossbow", "heavy_crossbow", "quarterstaff",
})
_RANGED = frozenset({"bow", "shortbow", "longbow", "composite_longbow",
                     "crossbow", "light_crossbow", "heavy_crossbow", "sling"})
_ARCANE = frozenset({"mage_staff", "wand"})
_LIGHT_ARMOR = frozenset({"robes", "cloth", "leather", "studded", "hide"})
_ROBES = frozenset({"robes", "cloth"})
_HEAVY_ARMOR = frozenset({"plate", "full_plate", "splint", "epic_armor"})
_ONE_HAND_SHIELDS = frozenset({"buckler", "small_shield", "medium_shield",
                               "round_shield", "kite"})
_HEAVY_SHIELDS = frozenset({"large_shield", "greatshield", "epic_shield"})
_ASSASSIN_BLADES = frozenset({"dagger", "poisoned_dagger", "dirk"})


def weapon_is_two_handed(key: str | None) -> bool:
    """True for weapons that fill both hands (the ``_TWO_HANDED_GRIP`` set).

    A two-handed grip leaves no off hand, so a worn shield gives no AC, no
    shield synergy and is not drawn on the hero.  Equipping a two-handed
    weapon while a shield is worn is refused; the hero stows the shield first
    (a click on the worn shield) and can take it up again afterwards.
    """
    return split_upgrade(key or "")[0] in _TWO_HANDED_GRIP


@dataclass(frozen=True)
class GearRule:
    """One passive bonus and the worn pieces that activate it."""

    name: str
    weapons: frozenset[str] = frozenset()
    armors: frozenset[str] = frozenset()
    shields: frozenset[str] = frozenset()
    ac: int = 0
    hit: int = 0
    damage: int = 0


GEAR_SYNERGIES: tuple[GearRule, ...] = (
    GearRule("Pajzsfal", weapons=_ONE_HANDED_BLADES,
             shields=_ONE_HAND_SHIELDS, ac=-1),
    GearRule("Kétkezes súly", weapons=_TWO_HANDED, damage=2),
    GearRule("Vadász összhang", weapons=_RANGED, armors=_LIGHT_ARMOR, hit=2),
    GearRule("Rúnaösszhang", weapons=_ARCANE, armors=_ROBES, damage=2),
    GearRule("Védőfal", armors=_HEAVY_ARMOR, shields=_HEAVY_SHIELDS, ac=-1),
    GearRule("Orgyilkos összhang", weapons=_ASSASSIN_BLADES,
             armors=frozenset({"leather"}), hit=1),
)


def gear_bonuses(weapon_key: str | None, armor_key: str | None,
                 shield_key: str | None) -> list[GearRule]:
    """Active special gear bonuses for the worn kit."""
    weapon = split_upgrade(weapon_key or "")[0]
    armor = split_upgrade(armor_key or "")[0]
    shield = split_upgrade(shield_key or "")[0]
    active: list[GearRule] = []
    for rule in GEAR_SYNERGIES:
        if rule.weapons and weapon not in rule.weapons:
            continue
        if rule.armors and armor not in rule.armors:
            continue
        if rule.shields and shield not in rule.shields:
            continue
        active.append(rule)
    return active


def upgrade_labels(upgrades: dict[str, int], limit: int = 3) -> list[str]:
    """``{"spear": 9, "spear+9": 9}`` -> ``["Lándzsa +9"]``.

    Save metadata carries both the base key and the exact upgraded key of the
    same item, so the menu summary must not list it twice.
    """
    labels: list[str] = []
    for key, value in sorted(upgrades.items()):
        if not value:
            continue
        label = f"{item_base_name(key)} +{int(value)}"
        if label not in labels:
            labels.append(label)
            if len(labels) == limit:
                break
    return labels


#: The most dexterity a hero can use in heavy armour (light armour: no limit).
DEX_LIMIT = {"hide": 3, "chain": 3, "scale": 2, "splint": 2, "plate": 1, "full_plate": 0, "epic_armor": 1}
#: Heavy shields slow every blow a little.
SHIELD_DRAG = {"large_shield": 1.05, "greatshield": 1.10, "epic_shield": 1.12}


# One dedicated low-poly mesh per item key.  Every key in the four tables
# resolves to its own builder in ``game.render3d.models._BUILDERS``.
ITEM_MODEL_PREFIX = "item_"

_GENERIC_ITEM_MODELS = {
    "potion": "item_potion",
    "scroll": "item_scroll",
    "weapon": "item_weapon",
    "armor": "item_armor",
    "shield": "item_shield",
    "wand": "item_wand",
    "food": "item_food",
    "ring": "item_ring",
}


def resolve_shortcut_icon(key: str, player=None) -> tuple[str, tuple[int, int, int]]:
    """Sprite and tint for a quick-slot icon.  Never returns an empty icon.

    Known items get their own mesh colour; anything unrecognised still gets
    the generic item mesh in the parchment tint, so a slot is never blank.
    """
    return item_visual(key, player), item_display_color(key, player)


#: The first three upgrades change how a common weapon looks.
MAX_WEAPON_LOOK = 3
#: Famous pieces, and the whip with its own variants, always look the same.
UNIQUE_LOOKS = frozenset(("runic_blade", "assassins_blade", "war_scythe", "stone_gauntlet",
                          "force_cube", "whip"))


def weapon_look(key: str | None, player) -> int:
    """0 plain, 1-3 the look of its upgrade; nothing shows before it is identified."""
    base = split_upgrade(key or "")[0]
    if player is None or base not in WEAPONS or base in UNIQUE_LOOKS:
        return 0
    return max(0, min(MAX_WEAPON_LOOK, gear_visible_upgrade(key, player)))


#: Legendary armour, helmets and shields keep their look as well.
UNIQUE_GEAR_LOOKS = frozenset(("epic_armor", "epic_shield", "antler_guard_helm", "none"))


def gear_look(key: str | None, player) -> int:
    """The same for anything worn: a weapon, armour, a helmet or a shield."""
    base = split_upgrade(key or "")[0]
    if base in WEAPONS:
        return weapon_look(key, player)
    if player is None or base in UNIQUE_GEAR_LOOKS or (base not in ARMORS and base not in SHIELDS):
        return 0
    return max(0, min(MAX_WEAPON_LOOK, gear_visible_upgrade(key, player)))


def worn_key(key: str | None, player, armor: bool = False) -> str | None:
    """The key the hero's model is built from: ``plate@2`` for a known +2 plate."""
    look = gear_look(key, player)
    if armor and getattr(player, "crown_power", ""):
        from game.data import crown
        dress = crown.outfit(player)
        if dress is not None:
            return f"hero_{dress}"              # a legend has one look only
    return f"{split_upgrade(key)[0]}@{look}" if look else key


def item_visual(key: str, player=None) -> str:
    """Which low-poly 3D item model represents this item.

    The upgrade suffix is stripped first, so a ``+2`` sword uses the sword mesh
    and only the tooltip/name carries the green upgrade tag.  Shuffle-eligible
    potions share the tintable flask mesh (their liquid colour comes from the
    shuffled colour name); the fixed healing draughts and antidote keep their
    dedicated models.  Scrolls resolve the shuffled rune to that rune's carved
    mesh so the rune drawn on the parchment matches the shown rune name.
    """
    base, _upgrade = split_upgrade(key)
    try:
        find_item(base)
    except KeyError:
        return "item"
    if split_tag(key)[1] == "hero" and player is not None:
        from game.data import crown
        return f"item_hero_{crown.kind_of(player)}"
    if base == DEW_VIAL_KEY:
        charge = getattr(player, "dew_charge", 0) if player is not None else 0
        return dew_vial_sprite(charge)
    if base == "ankh" and player is not None \
            and getattr(player, "ankhs_all_blessed", False):
        return BLESSED_ANKH_SPRITE
    if base in SHUFFLED_POTION_KEYS:
        return "item_potion"
    if base in SCROLL_RUNES:
        rune = scroll_rune_for(key, player)
        return f"{ITEM_MODEL_PREFIX}scroll_{SCROLL_BY_RUNE.get(rune, base)}"
    if base == "whip":
        # The whip has three selectable models (A/B/C); every surface asks
        # item_visual, so one variant flag updates icons, shop, loot, hand and
        # tooltip together.
        from game import whip_settings
        return whip_settings.whip_sprite()
    look = gear_look(key, player)
    return f"{ITEM_MODEL_PREFIX}{base}" + (f"@{look}" if look else "")
