"""Weapons, armor, shields and consumables.

All numbers are data, not code, so balancing never touches the combat engine.

Item keys may carry an upgrade suffix (``"sword+2"``).  A pre-upgraded piece of
loot is stored exactly like that, so the green ``+N`` tag survives on the
ground, in chests, in the save file and in the inventory tooltip.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.core.dice_and_rules import Dice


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
        "poisoned_dagger", "Mérgezett tőr", Dice(1, 4, 2), windup=0.16, cooldown=0.55,
        reach=1.4, hit_bonus=2, damage_type="poison", status_key="poison",
        color=(150, 196, 118), tier=1,
        description="Mérgezett penge – sebzés: 3–6, találatkor a méreg elleni mentődobás dönt. "
                    "Több példány halmozódik a hátizsákban.",
    ),
    "rapier": Weapon(
        "rapier", "Tőrkard", Dice(1, 6, 1), windup=0.18, cooldown=0.70, reach=1.9,
        hit_bonus=2, str_req=10, color=(204, 208, 216), tier=1,
        description="Karcsú, fürge szúrófegyver. Sebzés: 2–7, +2 találat, gyors cooldown.",
    ),
    "cudgel": Weapon(
        "cudgel", "Bunkó", Dice(1, 6, 2), windup=0.38, cooldown=1.10, reach=1.6,
        hit_bonus=0, str_req=9, color=(138, 104, 62), tier=1,
        description="Vaskos fatuskó. Sebzés: 3–8, lassú, de megbízható.",
    ),
    "club": Weapon(
        "club", "Dorong", Dice(1, 6, 1), windup=0.36, cooldown=1.05, reach=1.7,
        hit_bonus=0, str_req=9, color=(146, 112, 68), tier=1,
        description="Egyszerű zúzófa, vasalt véggel. Sebzés: 2–7, olcsó és strapabíró.",
    ),
    "mage_staff": Weapon(
        "mage_staff", "Máguspálca", Dice(1, 6, 2), windup=0.34, cooldown=0.95,
        reach=2.0, hit_bonus=1, damage_type="fire", color=(168, 132, 210), tier=1,
        description="Csillagvégű pálca – sebzés: 3–8 tűz, 2,0 csempe hatótáv.",
    ),
    "shortsword": Weapon(
        "shortsword", "Rövidkard", Dice(1, 8), windup=0.26, cooldown=0.82, reach=1.8,
        hit_bonus=1, color=(196, 200, 210), tier=1,
        description="Kiegyensúlyozott kard rövid pengével. Sebzés: 1–8, +1 találat.",
    ),
    "hand_axe": Weapon(
        "hand_axe", "Kézicsatak", Dice(1, 8, 1), windup=0.34, cooldown=1.00, reach=1.6,
        hit_bonus=0, str_req=10, color=(172, 168, 156), tier=1,
        description="Egykezes csatabárd. Sebzés: 2–9, széles csapás.",
    ),
    "spear": Weapon(
        "spear", "Lándzsa", Dice(1, 10, 1), windup=0.32, cooldown=0.90, reach=2.55,
        hit_bonus=1, str_req=11, color=(188, 172, 138), tier=2,
        description="Hosszú nyelű szúrófegyver. Sebzés: 2–11, 2,55 csempe hatótáv. "
                    "STR 11 alatt -3 találat / hiányzó erőpont.",
    ),
    "knuckleduster": Weapon(
        "knuckleduster", "Vasököl", Dice(1, 4, 1), windup=0.12, cooldown=0.42,
        reach=1.15, hit_bonus=2, color=(158, 156, 152), tier=1,
        description="Vasba öntött boxer – sebzés: 2–5, villámgyors, +2 találat. "
                    "Pajzs mellé is kényelmes.",
    ),
    # --- tier 2: prison ---------------------------------------------------
    "dirk": Weapon(
        "dirk", "Tőrkés", Dice(1, 6, 2), windup=0.17, cooldown=0.52, reach=1.45,
        hit_bonus=3, color=(178, 182, 190), tier=2,
        description="Hosszú, keskeny tőr – sebzés: 3–8, +3 találat, villámgyors.",
    ),
    "quarterstaff": Weapon(
        "quarterstaff", "Hosszúbot", Dice(1, 8, 1), windup=0.24, cooldown=0.78,
        reach=2.35, hit_bonus=1, color=(140, 106, 64), tier=2,
        description="Kétkezes hosszúbot – sebzés: 2–9, nagy hatótáv, gyors forgatás.",
    ),
    "sword": Weapon(
        "sword", "Kard", Dice(1, 8, 1), windup=0.30, cooldown=0.95, reach=1.85,
        hit_bonus=1, color=(210, 205, 185), tier=3,
        description="Kiegyensúlyozott kard. Sebzés: 2–9, 1,85 csempényi hatótáv.",
    ),
    "bastard_sword": Weapon(
        "bastard_sword", "Fattyúkard", Dice(1, 10, 1), windup=0.34, cooldown=0.95,
        reach=2.0, hit_bonus=1, str_req=12, color=(204, 206, 214), tier=3,
        description="Hosszú markolatú, robusztus penge – sebzés: 2–11, egy vagy két "
                    "kézzel is forgatható.",
    ),
    "mace": Weapon(
        "mace", "Buzogány", Dice(2, 4, 1), windup=0.40, cooldown=1.20, reach=1.85,
        hit_bonus=0, str_req=11, color=(158, 158, 166), tier=3,
        description="Lassú, de nagyot üt. Sebzés: 3–9.",
    ),
    "morning_star": Weapon(
        "morning_star", "Hajnalcsillag", Dice(2, 4, 2), windup=0.44, cooldown=1.22,
        reach=1.9, hit_bonus=0, str_req=12, color=(164, 162, 168), tier=3,
        description="Tüskés vaskosár a nyélen – sebzés: 4–10, nehéz, de mélyre hatol.",
    ),
    "pickaxe": Weapon(
        "pickaxe", "Csákány", Dice(1, 6, 3), windup=0.38, cooldown=1.02, reach=1.7,
        hit_bonus=0, str_req=11, color=(142, 126, 96), tier=2,
        description="Bányászcsákány – sebzés: 4–9, páncélt repeszt, és a kőfalat is "
                    "tiszteli. Nehéz, de megbízható.",
    ),
    "scimitar": Weapon(
        "scimitar", "Szablya", Dice(1, 8, 2), windup=0.26, cooldown=0.84, reach=1.9,
        hit_bonus=1, str_req=11, color=(214, 208, 186), tier=2,
        description="Ívelt pengéjű szablya – sebzés: 3–10, gyors suhintás.",
    ),
    "sickle": Weapon(
        "sickle", "Sarló", Dice(1, 6, 2), windup=0.22, cooldown=0.74, reach=1.6,
        str_req=9, color=(172, 174, 180), tier=2,
        description="Rövid nyelű sarló – sebzés: 3–8, gyors, íves vágás.",
    ),
    "sai": Weapon(
        "sai", "Sai", Dice(1, 4, 2), windup=0.14, cooldown=0.50, reach=1.4,
        hit_bonus=3, str_req=10, color=(190, 194, 202), tier=3,
        description="Kétágú villa – sebzés: 3–6, +3 találat, villámgyors, kitűnő hárításhoz.",
    ),
    "whip": Weapon(
        "whip", "Ostor", Dice(1, 6, 2), windup=0.22, cooldown=0.72, reach=2.9,
        hit_bonus=1, color=(148, 100, 66), tier=2,
        description="Bőrostor – sebzés: 3–8, 2,9 csempe hatótáv - távolról csap.",
    ),
    "longsword": Weapon(
        "longsword", "Hosszúkard", Dice(2, 4, 1), windup=0.34, cooldown=0.95, reach=2.0,
        hit_bonus=1, str_req=13, color=(206, 208, 218), tier=4,
        description="Nemesi pengéje. Sebzés: 3–9, 2,0 csempe hatótáv. "
                    "STR 13 alatt -3 találat / hiányzó erőpont.",
    ),
    # --- tier 3: caves / dwarven -----------------------------------------
    "battle_axe": Weapon(
        "battle_axe", "Csatabárd", Dice(1, 10, 2), windup=0.42, cooldown=1.12, reach=1.85,
        hit_bonus=0, str_req=13, color=(184, 180, 168), tier=4,
        description="Nehéz csatabárd – sebzés: 3–12, mély sebek.",
    ),
    "flail": Weapon(
        "flail", "Láncos buzogány", Dice(2, 6, 1), windup=0.46, cooldown=1.24, reach=2.1,
        hit_bonus=-1, str_req=14, color=(150, 146, 138), tier=3,
        description="Láncon forgó golyó – sebzés: 3–13, de -1 találat (nehéz irányítani).",
    ),
    "runic_blade": Weapon(
        "runic_blade", "Rúnapenge", Dice(1, 10, 2), windup=0.30, cooldown=0.92, reach=2.0,
        hit_bonus=1, str_req=12, damage_type="fire", color=(150, 196, 236), tier=3,
        description="Rúnákkal ékelt penge – sebzés: 3–12 tűz, +1 találat.",
    ),
    "assassins_blade": Weapon(
        "assassins_blade", "Orgyilkos penge", Dice(1, 8, 2), windup=0.18, cooldown=0.64,
        reach=1.55, hit_bonus=4, str_req=11, color=(84, 78, 104), tier=4,
        description="Hullámos, sötét penge – sebzés: 3–10, +4 találat, orvul üt a legjobban.",
    ),
    "crossbow": Weapon(
        "crossbow", "Számszeríj", Dice(1, 12, 1), windup=0.55, cooldown=1.60, reach=10.0,
        ranged=True, projectile_speed=720.0, hit_bonus=2, str_req=12,
        color=(166, 128, 74), tier=3,
        description="Távoli, páncéltörő vessző – sebzés: 2–13, 10 csempe, lassú újratöltés.",
    ),
    "light_crossbow": Weapon(
        "light_crossbow", "Kis számszeríj", Dice(1, 10, 2), windup=0.38, cooldown=1.50,
        reach=8.5, ranged=True, projectile_speed=700.0, hit_bonus=1, str_req=9,
        color=(178, 146, 92), tier=2,
        description="Fürge, könnyű számszeríj – sebzés: 3–12, 8,5 csempe, "
                    "1,5 mp újratöltés, dárdát lő.",
    ),
    "heavy_crossbow": Weapon(
        "heavy_crossbow", "Nagy számszeríj", Dice(2, 8, 4), windup=0.60, cooldown=2.75,
        reach=11.0, ranged=True, projectile_speed=760.0, hit_bonus=1, str_req=13,
        color=(138, 108, 66), tier=4,
        description="Vaskos, nehéz számszeríj – sebzés: 6–20, 11 csempe, "
                    "2,75 mp újratöltés, nagy dárdát lő.",
    ),
    "katana": Weapon(
        "katana", "Katana", Dice(2, 6, 1), windup=0.22, cooldown=0.68, reach=2.0,
        hit_bonus=2, str_req=13, color=(214, 220, 228), tier=3,
        description="Ívelt, éles penge – sebzés: 3–13, villámgyors vágások.",
    ),
    "broadsword": Weapon(
        "broadsword", "Pallos", Dice(2, 6, 1), windup=0.44, cooldown=1.18, reach=2.0,
        hit_bonus=0, str_req=15, color=(198, 196, 204), tier=3,
        description="Széles, nehéz pallos. Sebzés: 3–13, lassú, de nagyot sebez. "
                    "STR 15 alatt -3 találat / hiányzó erőpont.",
    ),
    # --- tier 4: demon halls / throne ------------------------------------
    "greatsword": Weapon(
        "greatsword", "Nagykard", Dice(2, 8, 2), windup=0.50, cooldown=1.28, reach=2.3,
        hit_bonus=0, str_req=16, color=(202, 206, 218), tier=4,
        description="Kétkezes nagykard – sebzés: 4–18, hatalmas csapások.",
    ),
    "war_hammer": Weapon(
        "war_hammer", "Hadikalapács", Dice(2, 8, 1), windup=0.54, cooldown=1.36, reach=1.9,
        hit_bonus=-1, str_req=16, color=(148, 148, 156), tier=5,
        description="Páncéltörő hadikalapács – sebzés: 3–17, -1 találat, de brutális sebzés.",
    ),
    "glaive": Weapon(
        "glaive", "Alabárd", Dice(2, 6, 2), windup=0.40, cooldown=1.10, reach=3.0,
        hit_bonus=1, str_req=14, color=(190, 194, 204), tier=5,
        description="Rúdra szerelt alárdpenge – sebzés: 4–14, 3,0 csempe hatótáv.",
    ),
    "greataxe": Weapon(
        "greataxe", "Nagy csatabárd", Dice(3, 6, 1), windup=0.58, cooldown=1.42, reach=2.0,
        hit_bonus=-1, str_req=17, color=(178, 174, 162), tier=4,
        description="Kétkezes óriásbárd – sebzés: 4–19, -1 találat, de lesújtó.",
    ),
    "stone_gauntlet": Weapon(
        "stone_gauntlet", "Kőkesztyű", Dice(1, 6, 2), windup=0.14, cooldown=0.46,
        reach=1.2, hit_bonus=2, str_req=12, color=(150, 148, 142), tier=5,
        description="Kőlemezes kesztyű – sebzés: 3–8, villámgyors, +2 találat. "
                    "Pajzs mellé is kényelmes.",
    ),
    "war_scythe": Weapon(
        "war_scythe", "Háborús kasza", Dice(2, 8, 1), windup=0.48, cooldown=1.22, reach=2.9,
        hit_bonus=0, str_req=15, damage_type="necrotic",
        color=(146, 138, 150), tier=4,
        description="Halálos kasza – sebzés: 3–17 nekrotikus, széles ívben arat.",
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
        "shuriken", "Shuriken", Dice(1, 4, 2), windup=0.12, cooldown=0.48,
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
        "javelin", "Hajítólándzsa", Dice(1, 8, 1), windup=0.30, cooldown=0.90,
        reach=8.0, ranged=True, projectile_speed=640.0, hit_bonus=1, str_req=11,
        color=(176, 156, 118), tier=4, durability=3,
        description="Nehéz hajítólándzsa – sebzés: 2–9, 8 csempe, áthatol a sorokon, 3 találatig bírja.",
    ),
    "tomahawk": Weapon(
        "tomahawk", "Hajítóbalta", Dice(1, 6, 2), windup=0.26, cooldown=0.78,
        reach=7.5, ranged=True, projectile_speed=680.0, hit_bonus=1,
        color=(168, 142, 106), tier=4, durability=3,
        description="Forgó hajítóbalta – sebzés: 3–8, 7,5 csempe, széles ívben repül, 3 találatig bírja.",
    ),
    "boomerang": Weapon(
        "boomerang", "Bumeráng", Dice(1, 6, 1), windup=0.24, cooldown=0.72,
        reach=7.0, ranged=True, projectile_speed=560.0, hit_bonus=2,
        color=(150, 116, 72), tier=3, durability=4,
        description="Visszatérő dobófa – sebzés: 2–7, +2 találat, kiszámíthatatlan ív, 4 találatig bírja.",
    ),

    # --- the rest of the thrown ladder ------------------------------------
    "throwing_knife": Weapon(
        "throwing_knife", "Hajítókés", Dice(1, 4, 1), windup=0.16, cooldown=0.50,
        reach=6.0, ranged=True, projectile_speed=720.0, hit_bonus=2,
        color=(176, 178, 184), tier=1, durability=4,
        description="Kiegyensúlyozott dobókés – sebzés: 2–5, +2 találat, 6 csempe, "
                    "4 dobásig bírja.",
    ),
    "throwing_stone": Weapon(
        "throwing_stone", "Hajítókő", Dice(1, 4), windup=0.18, cooldown=0.55,
        reach=5.5, ranged=True, projectile_speed=560.0, hit_bonus=1,
        color=(140, 140, 136), tier=1, durability=6,
        description="Lecsiszolt kő – sebzés: 1–4, 5,5 csempe, 6 dobásig bírja.",
    ),
    "fishing_spear": Weapon(
        "fishing_spear", "Horgászlándzsa", Dice(1, 6, 2), windup=0.24, cooldown=0.72,
        reach=6.6, ranged=True, projectile_speed=600.0, str_req=10,
        color=(186, 170, 132), tier=2, durability=5,
        description="Könnyű horgászlándzsa – sebzés: 3–8, 6,6 csempe, 5 dobásig bírja.",
    ),
    "throwing_club": Weapon(
        "throwing_club", "Hajítófütykös", Dice(1, 6, 1), windup=0.26, cooldown=0.80,
        reach=6.0, ranged=True, projectile_speed=580.0, str_req=10,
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
        "throwing_spear", "Dobólándzsa", Dice(1, 8, 1), windup=0.28, cooldown=0.84,
        reach=7.2, ranged=True, projectile_speed=640.0, hit_bonus=1, str_req=12,
        color=(184, 170, 138), tier=3, durability=6,
        description="Dobólándzsa – sebzés: 2–9, 7,2 csempe, 6 dobásig bírja.",
    ),
    "kunai": Weapon(
        "kunai", "Kunai", Dice(1, 6, 2), windup=0.16, cooldown=0.52,
        reach=6.4, ranged=True, projectile_speed=700.0, hit_bonus=3, str_req=11,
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
        "heavy_boomerang", "Nehéz bumeráng", Dice(1, 8, 1), windup=0.26, cooldown=0.78,
        reach=6.5, ranged=True, projectile_speed=600.0, hit_bonus=1, str_req=12,
        color=(168, 132, 74), tier=4, durability=8,
        description="Nehéz bumeráng – sebzés: 2–9, 6,5 csempe, 8 dobásig bírja.",
    ),
    "trident": Weapon(
        "trident", "Szigony", Dice(2, 6, 1), windup=0.32, cooldown=0.92,
        reach=7.5, ranged=True, projectile_speed=620.0, str_req=13,
        color=(190, 194, 202), tier=5, durability=8,
        description="Háromágú szigony – sebzés: 3–13, 7,5 csempe, 8 dobásig bírja.",
    ),
    "throwing_hammer": Weapon(
        "throwing_hammer", "Hajítókalapács", Dice(2, 6, 1), windup=0.30, cooldown=0.90,
        reach=6.5, ranged=True, projectile_speed=600.0, hit_bonus=-1, str_req=13,
        color=(160, 158, 152), tier=5, durability=10,
        description="Hajítókalapács – sebzés: 3–13, -1 találat, 6,5 csempe, "
                    "10 dobásig bírja.",
    ),
    "force_cube": Weapon(
        "force_cube", "Erőkocka", Dice(2, 6, 1), windup=0.34, cooldown=0.96,
        reach=6.0, ranged=True, projectile_speed=540.0, str_req=14,
        color=(74, 70, 78), tier=5, durability=5,
        description="Erőkocka – sebzés: 3–13, 6 csempe, 5 dobásig bírja. "
                    "Súlya miatt lassan repül.",
    ),

    # --- ranged staples ---------------------------------------------------
    "bow": Weapon(
        "bow", "Vadász íj", Dice(1, 8, 1), windup=0.34, cooldown=1.05, reach=9.5,
        ranged=True, projectile_speed=640.0, hit_bonus=1, str_req=12,
        color=(166, 128, 74), tier=2,
        description="Távoli nyílvessző – sebzés: 2–9, 9,5 csempe. "
                    "STR 12 alatt -3 találat / hiányzó erőpont.",
    ),
    "shortbow": Weapon(
        "shortbow", "Rövidíj", Dice(1, 6, 1), windup=0.28, cooldown=0.90, reach=8.5,
        ranged=True, projectile_speed=660.0, hit_bonus=1, str_req=10,
        color=(158, 118, 66), tier=2,
        description="Rövid, fürge íj – sebzés: 2–7, 8,5 csempe, gyors lövés.",
    ),
    "longbow": Weapon(
        "longbow", "Hosszúíj", Dice(1, 8, 1), windup=0.36, cooldown=1.10, reach=10.0,
        ranged=True, projectile_speed=680.0, hit_bonus=1, str_req=12,
        color=(140, 100, 58), tier=3,
        description="Magas, messzehordó íj – sebzés: 2–9, 10 csempe.",
    ),
    "composite_longbow": Weapon(
        "composite_longbow", "Összetett hosszúíj", Dice(1, 10, 1), windup=0.34,
        cooldown=1.02, reach=10.5, ranged=True, projectile_speed=720.0, hit_bonus=2,
        str_req=13, color=(176, 146, 96), tier=4,
        description="Szaruval és inakkal erősített összetett íj – sebzés: 2–11, "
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
    "throwing_knife", "throwing_stone", "fishing_spear", "throwing_club",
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


# Attack-animation families.  Every weapon key belongs to exactly one family,
# so the hero's swing reads as a slash, a chop, a heavy hit or a thrust instead
# of the same arc for every piece of steel.
_WEAPON_CATEGORIES: dict[str, str] = {}
for _category, _keys in (
    ("axe", ("hand_axe", "battle_axe", "greataxe", "pickaxe", "tomahawk")),
    ("blunt", ("cudgel", "club", "mace", "morning_star", "flail", "war_hammer",
               "knuckleduster", "stone_gauntlet", "throwing_club", "throwing_hammer",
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
               "throwing_knife", "kunai")),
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
# to exactly one category; the category groups weapons the way Baldur's Gate
# groups proficiency slots, and an unmapped key lands in "other".
# ---------------------------------------------------------------------------
PROFICIENCY_MAX = 5
PROFICIENCY_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("dagger", "Tőr"),
    ("short_sword", "Rövid kard"),
    ("long_sword", "Hosszú kard"),
    ("two_handed_sword", "Kétkezes kard"),
    ("blunt", "Hajnalcsillag / buzogány / kalapács"),
    ("axe", "Csatabárd / fejsze"),
    ("polearm", "Lándzsa / rúdfegyver"),
    ("bow", "Íj / számszeríj"),
    ("thrown", "Dobófegyver"),
    ("whip", "Ostor"),
    ("other", "Egyéb fegyver"),
)
PROFICIENCY_NAMES: dict[str, str] = dict(PROFICIENCY_CATEGORIES)
# Rank names shown instead of bonus percentages (index = invested points).
PROFICIENCY_RANKS: tuple[str, ...] = (
    "Kezdő", "Tanonc", "Gyakorlott", "Haladó", "Mester", "Nagymester",
)
# Character levels that grant one extra proficiency point (after the mask).
PROFICIENCY_LEVEL_STEPS: tuple[int, ...] = (10, 15, 20, 25, 30)


def proficiency_rank(level: int) -> str:
    """Hungarian rank name for 0..5 invested proficiency points."""
    index = max(0, min(PROFICIENCY_MAX, int(level)))
    return PROFICIENCY_RANKS[index]

_PROFICIENCY_MEMBERS: dict[str, tuple[str, ...]] = {
    "dagger": ("dagger", "poisoned_dagger", "dirk", "throwing_knife", "kunai"),
    "short_sword": ("worn_shortsword", "shortsword", "rapier", "scimitar", "sickle",
                    "sai", "assassins_blade"),
    "long_sword": ("sword", "bastard_sword", "longsword", "runic_blade", "katana",
                   "broadsword"),
    "two_handed_sword": ("greatsword",),
    "blunt": ("cudgel", "club", "mace", "morning_star", "flail", "war_hammer",
              "knuckleduster", "stone_gauntlet", "throwing_club", "throwing_hammer",
              "throwing_stone", "force_cube"),
    "axe": ("hand_axe", "battle_axe", "greataxe", "pickaxe", "tomahawk"),
    "polearm": ("spear", "quarterstaff", "glaive", "fishing_spear", "throwing_spear",
                "javelin", "trident", "dart", "incendiary_dart", "curare_dart",
                "tipped_dart", "mage_staff", "wand"),
    "bow": ("bow", "shortbow", "longbow", "composite_longbow", "crossbow",
            "light_crossbow", "heavy_crossbow", "sling"),
    "thrown": ("shuriken", "boomerang", "heavy_boomerang", "bolas"),
    "whip": ("whip",),
}

WEAPON_PROFICIENCY: dict[str, str] = {}
for _prof_cat, _prof_keys in _PROFICIENCY_MEMBERS.items():
    for _prof_key in _prof_keys:
        WEAPON_PROFICIENCY[_prof_key] = _prof_cat
for _prof_key in WEAPONS:
    WEAPON_PROFICIENCY.setdefault(_prof_key, "other")


def proficiency_category(key: str | None) -> str:
    """Proficiency category of a weapon key (upgrades/enchants ignored)."""
    base = split_upgrade(str(key or ""))[0]
    return WEAPON_PROFICIENCY.get(base, "other")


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
    "small_shield": Armor("small_shield", "Kispajzs", "shield", -1, str_req=9,
                          description="Könnyű fapajzs bőrborítással, Védelem: 1.",
                          color=(136, 104, 64), tier=1),
    "medium_shield": Armor("medium_shield", "Közepes pajzs", "shield", -2, str_req=11,
                           description="Alkart és vállat fedő pajzs, Védelem: 2.",
                           color=(124, 100, 72), tier=2),
    "round_shield": Armor("round_shield", "Kerek pajzs", "shield", -2, str_req=10,
                          description="Fa és vas kerek pajzs, Védelem: 2.",
                          color=(132, 104, 64), tier=2),
    "kite": Armor("kite", "Sárkánypajzs", "shield", -2, str_req=12,
                  description="Hegyes sárkánypajzs, Védelem: 2.", color=(120, 100, 150),
                  tier=3),
    "large_shield": Armor("large_shield", "Nagypajzs", "shield", -3, str_req=13,
                          description="Derékig érő, vasalt nagypajzs, Védelem: 3, STR 13.",
                          color=(148, 144, 150), tier=3),
    "greatshield": Armor("greatshield", "Csatapajzs", "shield", -4, str_req=15,
                         description="Testet borító nagy pajzs, Védelem: 4, STR 15 kell hozzá.",
                         color=(150, 146, 152), tier=4),
    "epic_shield": Armor("epic_shield", "Epikus pajzs", "shield", -5, str_req=16,
                         description="Rúnákkal ékelt epikus pajzs, Védelem: 5, STR 16.",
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
    "studded": Armor("studded", "Szegecselt bőrvért", "armor", -3, str_req=11,
                     description="Vasszegecsekkel megerősített bőr, Védelem: 3, STR 11.",
                     color=(132, 96, 58), tier=2),
    "hide": Armor("hide", "Állatbőr vért", "armor", -3, str_req=11,
                  description="Vastag, rétegzett állatbőr, Védelem: 3, STR 11.",
                  color=(118, 86, 52), tier=2),
    "chain": Armor("chain", "Láncing", "armor", -4, str_req=12,
                   description="Láncszemekből font védelem, Védelem: 4, STR 12.",
                   color=(150, 150, 160), tier=3),
    "scale": Armor("scale", "Pikkelypáncél", "armor", -5, str_req=13,
                   description="Egymásra csúsztatott fém pikkelyek, Védelem: 5, STR 13.",
                   color=(158, 140, 112), tier=3),
    "splint": Armor("splint", "Sínes páncél", "armor", -5, str_req=13,
                    description="Függőleges acélsínekkel erősített bőrvért, Védelem: 5, STR 13.",
                    color=(156, 152, 146), tier=3),
    "plate": Armor("plate", "Lemezvért", "armor", -6, str_req=15,
                   description="Nehéz, de kiváló védelem, Védelem: 6, STR 15.",
                   color=(180, 175, 165), tier=4),
    "full_plate": Armor("full_plate", "Teljes lemezvért", "armor", -7, str_req=16,
                        description="Fejtől térdig érő, domborított lemezvért, "
                                    "Védelem: 7, STR 16.",
                        color=(192, 188, 178), tier=5),
    "epic_armor": Armor("epic_armor", "Epikus páncél", "armor", -8, str_req=16,
                        description="Ősi rúnákkal erősített epikus vért, Védelem: 8, STR 16.",
                        color=(168, 150, 206), tier=5),
    # Fejsisak: saját slot, nem cseréli le a testpáncélt.  A BG1 szarvas sisak
    # ezüst búrával, ívelt csontszarvakkal és sötét arcnyílással jelenik meg.
    "horned_helmet": Armor("horned_helmet", "Szarvas sisak", "helm", -1,
                           description="Baldur's Gate-i szarvas sisak: ezüst sisakbúra, "
                                       "ívelt csontszarvak és sötét arcnyílás. "
                                       "Védelem: 1.",
                           color=(178, 182, 192), tier=2),
}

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
        "Aranyfényű ital: azonnal tapasztalathoz jutsz, és közelebb kerülsz "
        "a következő szinthez.", (240, 214, 120)),
    "frost": Consumable(
        "frost", "Fagy itala", "frost", None,
        "Jeges pára: a közelben álló ellenfeleket megdermeszti és lassítja.",
        (176, 224, 246)),
    "haste": Consumable(
        "haste", "Sietés itala", "haste", None,
        "Narancsláng ital: húsz másodpercig sokkal gyorsabban mozogsz.",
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
        "Eldobva sárgászöld maró felhő mar a talajon: bent folyamatos "
        "savsebzés és maró nyálka, kilépve rövid utóhatás.",
        (163, 230, 53)),
    "might": Consumable(
        "might", "Hatalom elixírje", "might", None,
        "Sűrű, borostyán színű főzet: állandóan +2 erőt ad.", (218, 160, 74)),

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
        "Három tükörképed lép elő: a támadások egy részét ők vonják el.",
        (196, 212, 236)),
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

# Every potion can appear on a floor, but the permanent +1 STR draught is
# deliberately rare (a boss/floor cache remains the reliable source).
POTION_SPAWN_WEIGHTS: dict[str, int] = {key: 8 for key in POTION_KEYS}
POTION_SPAWN_WEIGHTS.update({"strength_potion": 1, "might": 4,
                             "experience": 5, "purity": 5})


def weighted_potion_key(rng) -> str:
    """Pick one potion type; every key is possible, strength is rare."""
    keys = list(POTION_KEYS)
    weights = [max(1, int(POTION_SPAWN_WEIGHTS.get(key, 1))) for key in keys]
    return rng.choices(keys, weights=weights, k=1)[0]

SCROLL_KEYS: tuple[str, ...] = (
    "identify", "upgrade_scroll", "terror", "magic_mapping", "remove_curse",
    "recharging", "challenge", "teleportation", "psionic_blast", "lullaby",
    "mirror_image", "enchantment", "wipe_out", "healing_scroll",
)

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

# A rune carved on the scroll's 3D mesh.  The name is shown, the effect is not.
SCROLL_RUNES: dict[str, str] = {
    "identify": "YNGVI", "upgrade_scroll": "RAIDO", "terror": "LAGUZ",
    "magic_mapping": "NAUDIZ", "remove_curse": "GYFU", "recharging": "SOWILO",
    "challenge": "MANNAZ", "teleportation": "KAUNAN", "psionic_blast": "ISAZ",
    "lullaby": "BERKANAN", "mirror_image": "ODAL", "enchantment": "TIWAZ",
    "wipe_out": "SKULL", "healing_scroll": "ALGIZ",
}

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


def item_display_name(key: str, player=None) -> str:
    """Player-facing name: unknown potions/scrolls and hidden enchantments stay secret."""
    base, upgrade = split_upgrade(key)
    if player is not None and base in POTION_KEYS \
            and base not in getattr(player, "identified_potions", set()):
        return potion_unknown_name(key)
    if player is not None and base in SCROLL_KEYS \
            and base not in getattr(player, "identified_scrolls", set()):
        return scroll_unknown_name(key)
    name = find_item(base).name
    enchant = enchantment_of(key)
    knows_enchant = getattr(player, "knows_enchantment", None)
    if enchant is not None and player is not None \
            and (knows_enchant is None or not knows_enchant(key)):
        enchant = None
    label = f"{enchant.name} {name}" if enchant is not None else name
    curse = curse_level(key)
    if curse:
        label = f"{label} (átkozott -{curse})"
    return f"{label} +{upgrade}" if upgrade else label


def item_unknown_for_player(key: str, player) -> bool:
    """True while the inventory must paint the pale-violet unknown wash."""
    if player is None:
        return False
    base = split_upgrade(key)[0]
    if base in POTION_KEYS and base not in getattr(player, "identified_potions", set()):
        return True
    if base in SCROLL_KEYS and base not in getattr(player, "identified_scrolls", set()):
        return True
    knows_enchant = getattr(player, "knows_enchantment", None)
    if enchantment_of(key) is not None and (knows_enchant is None
                                            or not knows_enchant(key)):
        return True
    return False


# ---------------------------------------------------------------------------
# Enchantment helpers
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Cursed gear helpers
# ---------------------------------------------------------------------------
MAX_CURSE = 3
CURSE_MARK = "!curse"


def split_curse(key: str) -> tuple[str, int]:
    """``"sword+2!curse3"`` -> ``("sword+2", 3)``; plain keys return 0.

    The curse level is a separate penalty (minus damage/hit/reach or worse
    AC), so it never eats into the item's real upgrade level.  Breaking the
    curse turns that penalty into a matching positive upgrade (``-2`` ->
    ``+2``), exactly as the scroll promises.
    """
    text = str(key or "")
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
        return base
    return f"{base}{CURSE_MARK}{max(1, min(MAX_CURSE, int(level)))}"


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
    return with_curse(result, curse) if curse else result


# Chance that a generated weapon/armour/shield is cursed.  Curses are rare
# enough that most runs only meet a handful, yet common enough to matter.
CURSE_CHANCE = 0.07


def maybe_curse(key: str, rng, floor: int = 1) -> str:
    """Rarely mark generated gear as cursed with a 1-3 point penalty.

    At most one piece per floor is cursed (the same per-floor bookkeeping the
    enchantment roll uses), so a bad streak cannot fill the whole floor with
    cursed loot.  The curse level is weighted against the harshest rolls:
    -1 is the common curse, -3 is rare.
    """
    base, _upgrade = split_upgrade(key)
    if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
        return key
    if is_cursed(key):
        return key
    floor = max(1, int(floor))
    if getattr(rng, "_curse_floor", None) != floor:
        rng._curse_floor = floor
        rng._curse_count = 0
    if getattr(rng, "_curse_count", 0) >= 1:
        return key
    if rng.random() >= CURSE_CHANCE:
        return key
    rng._curse_count = 1
    roll = rng.random()
    level = 1 if roll < 0.60 else (2 if roll < 0.88 else 3)
    return with_curse(key, level)


def maybe_enchant(key: str, rng, floor: int = 1) -> str:
    """Rarely enchant a weapon/armour/shield: about ``1 / (level + 10)``.

    Most generated gear stays plain.  The floor number acts as the item's
    level, so shallow floors are a little richer and the deep halls stingier.
    """
    base, _upgrade = split_upgrade(key)
    if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
        return key
    if enchantment_of(key) is not None:
        return key
    floor = max(1, int(floor))
    # Hard cap: a floor can never turn its whole arsenal magical, even by an
    # unlucky streak.  The budget lives on the floor's RNG instance.
    if getattr(rng, "_enchant_floor", None) != floor:
        rng._enchant_floor = floor
        rng._enchant_count = 0
    if getattr(rng, "_enchant_count", 0) >= 2:
        return key
    chance = 1.0 / (floor + 10)
    if rng.random() >= chance:
        return key
    rng._enchant_count = getattr(rng, "_enchant_count", 0) + 1
    return with_enchantment(key, rng.choice(ENCHANT_KEYS))


def is_potion(key: str | None) -> bool:
    return split_upgrade(key or "")[0] in POTION_KEYS


def is_scroll(key: str | None) -> bool:
    return split_upgrade(key or "")[0] in SCROLL_KEYS


def potion_unknown_name(key: str) -> str:
    base = split_upgrade(key)[0]
    colour = POTION_COLOR_NAMES.get(base, "Ismeretlen")
    return f"{colour} színű varázsital"


def scroll_unknown_name(key: str) -> str:
    base = split_upgrade(key)[0]
    rune = SCROLL_RUNES.get(base, "?")
    if rune == "SKULL":
        return "Fekete tekercs vörös koponyajellel"
    return f"Misztikus tekercs – {rune}"


def weighted_spawn_count(rng) -> int:
    """2-7 items per floor, weighted against the larger counts.

    2 is the most likely roll, 7 the rarest: the exact opposite of a flat
    distribution, so most floors are lean and the jackpot floor stands out.
    """
    roll = rng.random() * 100.0
    cumulative = 0.0
    for count, weight in ((2, 30), (3, 26), (4, 18), (5, 12), (6, 8), (7, 6)):
        cumulative += weight
        if roll < cumulative:
            return count
    return 7

# Floor keys: one per level, opening only that level's locked chest.
KEYS: dict[str, Consumable] = {
    "floor_key": Consumable(
        "floor_key", "Szintkulcs", "key", None,
        "Vasból kovácsolt, hideg kulcs. Egyetlen zár engedelmeskedik neki.",
        (220, 190, 96),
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
        "egy zöld hátizsákban marad a szinten.",
        (232, 196, 88),
    ),
}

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
               "light_crossbow",
               "throwing_knife", "shuriken", "fishing_spear", "tipped_dart",
               "leather", "studded", "hide", "round_shield", "medium_shield"],
    "caves": ["small_heal", "heal_potion", "heal_potion", "greater_heal", "antidote",
              "antidote", "meat", "meat", "fruit", "bread", "ration", "rapier",
              "scimitar", "whip", "mace", "sword", "sai", "shortbow", "sling",
              "light_crossbow",
              "javelin", "throwing_spear", "kunai", "bolas", "bow", "studded",
              "chain", "kite", "large_shield"],
    "dwarven": ["heal_potion", "greater_heal", "greater_heal", "antidote", "holy_water",
                "ward_draught", "meat", "bread", "ration", "fruit", "battle_axe",
                "flail", "runic_blade", "crossbow", "heavy_crossbow", "katana",
                "broadsword", "longsword",
                "bastard_sword", "longbow", "assassins_blade", "boomerang",
                "heavy_boomerang", "throwing_club", "curare_dart", "tomahawk",
                "scale", "splint", "chain", "kite", "large_shield", "greatshield"],
    "hell": ["heal_potion", "greater_heal", "greater_heal", "greater_heal", "antidote",
             "holy_water", "healing_scroll", "meat", "fruit", "ration", "bread",
             "greatsword", "war_hammer", "glaive", "greataxe", "war_scythe",
             "stone_gauntlet", "trident", "throwing_hammer", "incendiary_dart",
             "composite_longbow", "plate", "full_plate", "epic_armor", "scale",
             "greatshield", "epic_shield"],
    "final": ["greater_heal", "greater_heal", "greater_heal", "antidote", "ward_draught",
              "holy_water", "ring_ward", "meat", "bread", "fruit", "greatsword",
              "greataxe", "war_scythe", "composite_longbow", "force_cube", "plate",
              "full_plate", "epic_armor", "epic_shield"],
}

# One guaranteed weapon/armour drop per floor, filtered by zone.
GEAR_POOLS = {
    "sewers": ["worn_shortsword", "dagger", "poisoned_dagger", "cudgel", "club",
               "knuckleduster", "shortsword", "dart", "throwing_stone", "cloth",
               "leather", "buckler", "small_shield"],
    "prison": ["dirk", "quarterstaff", "shortsword", "spear", "sword", "rapier",
               "morning_star", "pickaxe", "sickle", "light_crossbow",
               "throwing_knife", "shuriken",
               "fishing_spear", "tipped_dart",
               "leather", "studded", "hide", "round_shield", "medium_shield"],
    "caves": ["sword", "mace", "scimitar", "whip", "sai", "shortbow", "sling",
              "light_crossbow",
              "javelin", "throwing_spear", "kunai", "bolas", "bow", "chain",
              "studded", "kite", "large_shield"],
    "dwarven": ["longsword", "battle_axe", "flail", "runic_blade", "crossbow",
                "heavy_crossbow", "katana",
                "broadsword", "bastard_sword", "longbow", "assassins_blade",
                "boomerang", "heavy_boomerang", "throwing_club", "curare_dart",
                "tomahawk", "scale", "splint", "chain", "kite", "large_shield",
                "greatshield"],
    "hell": ["greatsword", "war_hammer", "glaive", "greataxe", "war_scythe",
             "stone_gauntlet", "trident", "throwing_hammer", "incendiary_dart",
             "composite_longbow", "plate", "full_plate", "epic_armor", "scale",
             "greatshield", "epic_shield"],
    "final": ["greatsword", "greataxe", "war_scythe", "composite_longbow",
              "force_cube", "plate", "full_plate", "epic_armor", "epic_shield",
              "greatshield"],
}

# Food keys used by the dungeon generator for its guaranteed hunger-supply
# drops on every floor and in chests.
FOOD_KEYS = ("ration", "bread", "meat", "fruit")

# Chance of a weapon dropping already upgraded.  Slightly richer on deeper
# floors, but always rare: +1 ~10%, +2 ~3%, +3 ~1%.
UPGRADE_CHANCES = ((1, 0.10), (2, 0.030), (3, 0.010))


# Hard ceiling of the Scroll of Upgrade.  Weapons and armour share it.
MAX_UPGRADE = 20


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
            return base, max(0, min(MAX_UPGRADE, int(tail)))
    return text, 0


def upgraded_key(key: str, level: int) -> str:
    _base_key, enchant_key = split_enchant(key)
    base, _existing = split_upgrade(key)
    curse = curse_level(key)
    level = max(0, min(MAX_UPGRADE, int(level)))
    result = f"{base}+{level}" if level else base
    result = with_enchantment(result, enchant_key) if enchant_key else result
    return with_curse(result, curse) if curse else result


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


def protection_text(ac_mod: int, upgrade: int = 0, curse: int = 0) -> str:
    """Human readable armour/shield protection plus the AC value it maps to."""
    ac = int(ac_mod) - max(0, int(upgrade)) + max(0, int(curse))
    text = f"Védelem: {abs(ac)} pont (AC {ac:+d})"
    if curse:
        text += f" · átok -{int(curse)}"
    return text


def roll_upgrade(rng, floor: int = 1) -> int:
    """Roll a pre-upgrade level for a weapon drop (0 = plain)."""
    depth_bonus = min(0.03, max(0, floor - 1) * 0.0012)
    roll = rng.random()
    if roll < UPGRADE_CHANCES[2][1] + depth_bonus * 0.4:
        return 3
    if roll < UPGRADE_CHANCES[2][1] + depth_bonus * 0.4 + \
            UPGRADE_CHANCES[1][1] + depth_bonus:
        return 2
    if roll < UPGRADE_CHANCES[2][1] + depth_bonus * 0.4 + \
            UPGRADE_CHANCES[1][1] + depth_bonus + UPGRADE_CHANCES[0][1]:
        return 1
    return 0


def gear_drop(key: str, rng, floor: int = 1) -> str:
    """Apply the rare pre-upgrade roll and the even rarer enchantment."""
    base, _existing = split_upgrade(key)
    if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
        return key
    level = roll_upgrade(rng, floor)
    rolled = maybe_enchant(upgraded_key(base, level), rng, floor)
    return maybe_curse(rolled, rng, floor)


# ---------------------------------------------------------------------------
# Shop economy
# ---------------------------------------------------------------------------
# Prices follow the item's own power, not a flat table: damage dice, reach,
# armour class and tier decide the base value, then an upgraded piece costs
# dramatically more.  The merchant buys at a fraction of his own price.
_CONSUMABLE_VALUES = {
    "small_heal": 32, "heal_potion": 78, "greater_heal": 150,
    "antidote": 48, "holy_water": 58, "ward_draught": 62,
    "healing_scroll": 96, "strength_potion": 210,
    "upgrade_scroll": 185, "ankh": 460,
    "ring_ward": 70, "ration": 18, "meat": 22, "bread": 10, "fruit": 12,
    "floor_key": 0, "diamond_key": 0, "tengu_mask": 0,
}


def _upgrade_multiplier(level: int) -> float:
    level = max(0, int(level))
    return 1.0 + 0.62 * level + 0.09 * level * level


def item_base_price(key: str) -> int:
    """Unhaggled value of one item, before the upgrade premium."""
    base, _level = split_upgrade(key)
    if base in WEAPONS:
        weapon = WEAPONS[base]
        dice_value = weapon.dice.count * (weapon.dice.sides + 1) * 2.4
        value = 34 + weapon.tier * 52 + dice_value + weapon.dice.bonus * 5
        value += max(0.0, weapon.reach - 1.6) * 12
        value += 14 if weapon.ranged else 0
        value += max(0, weapon.str_req - 10) * 5
        return int(round(value))
    if base in ARMORS:
        armor = ARMORS[base]
        return int(round(46 + abs(armor.ac_mod) * 42 + armor.tier * 34
                         + max(0, armor.str_req - 10) * 4))
    if base in SHIELDS:
        shield = SHIELDS[base]
        return int(round(38 + abs(shield.ac_mod) * 46 + shield.tier * 30
                         + max(0, shield.str_req - 10) * 4))
    return int(_CONSUMABLE_VALUES.get(base, 20))


def item_buy_price(key: str, floor: int = 1) -> int:
    """What the merchant charges: base value, depth demand, upgrade premium."""
    _base, level = split_upgrade(key)
    depth = 1.0 + max(0, int(floor) - 1) * 0.018
    price = item_base_price(key) * depth * _upgrade_multiplier(level)
    return max(1, int(round(price)))


def item_sell_price(key: str, floor: int = 1) -> int:
    """What the merchant pays: a fair fraction, upgraded gear still premium."""
    return max(1, int(round(item_buy_price(key, floor) * 0.42)))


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


def resolve_shortcut_icon(key: str) -> tuple[str, tuple[int, int, int]]:
    """Sprite and tint for a quick-slot icon.  Never returns an empty icon.

    Known items get their own mesh colour; anything unrecognised still gets
    the generic item mesh in the parchment tint, so a slot is never blank.
    """
    base, _upgrade = split_upgrade(key)
    entry = (WEAPONS.get(base) or ARMORS.get(base) or SHIELDS.get(base)
             or CONSUMABLES.get(base) or KEYS.get(base))
    color = getattr(entry, "color", (200, 180, 120))
    return item_visual(key), tuple(color)


def item_visual(key: str) -> str:
    """Which low-poly 3D item model represents this item.

    The upgrade suffix is stripped first, so a ``+2`` sword uses the sword mesh
    and only the tooltip/name carries the green upgrade tag.  Every scroll has
    its own rune-carved mesh.
    """
    base, _upgrade = split_upgrade(key)
    try:
        find_item(base)
    except KeyError:
        return "item"
    if base in SCROLL_RUNES:
        return f"{ITEM_MODEL_PREFIX}scroll_{base}"
    return f"{ITEM_MODEL_PREFIX}{base}"
