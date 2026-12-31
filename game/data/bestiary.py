"""Bestiary: monster templates and factories.

Each entry is data; AI lives in the combat engine.  Templates are scaled
slightly with depth so a floor-4 goblin is nastier than a floor-1 one.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle, Monster


@dataclass(frozen=True)
class MonsterTemplate:
    key: str
    name: str
    sprite: str
    hp: int
    ac: int
    thac0: int
    speed: float
    dice: Dice
    windup: float
    cooldown: float
    reach: float
    xp: int
    color: tuple[int, int, int]
    damage_type: str = "physical"
    ranged: bool = False
    projectile_speed: float = 0.0
    status_key: str | None = None
    traits: tuple[str, ...] = ()
    ai_kind: str = "melee"
    aggro_range: float = 7.0
    preferred_range: float = 1.2
    revive_delay: float = 0.0
    loot: tuple[str, ...] = ()
    gold: int = 0
    flat_dr: int = 0
    resist: float = 0.0
    # Demons of the halls are made of the same fire they throw: burning and
    # fire damage simply do not touch them.
    fire_immune: bool = False
    # Multiplies every point of damage the creature deals.
    damage_scale: float = 1.0
    scale: float = 1.0


TEMPLATES: dict[str, MonsterTemplate] = {
    # --- sewers -----------------------------------------------------------
    "rat": MonsterTemplate("rat", "Csatorna-patkány", "rat", 12, 9, 20, 3.3, Dice(1, 4), 0.2, 1.0, 1.1,
                           10, (120, 100, 80), scale=0.8),
    "slime": MonsterTemplate("slime", "Nyálkafolt", "slime", 20, 9, 20, 1.5, Dice(1, 6), 0.45, 1.5, 1.2,
                             16, (110, 160, 80), damage_type="acid", status_key="corrosion"),
    "goblin": MonsterTemplate("goblin", "Goblin portyázó", "goblin", 18, 8, 19, 2.9, Dice(1, 6, 1), 0.3, 1.1, 1.3,
                              18, (140, 150, 90)),
    "crawler": MonsterTemplate("crawler", "Kígyóféreg", "crawler", 22, 7, 19, 2.2, Dice(1, 6), 0.35, 1.3, 1.4,
                               24, (160, 140, 110), status_key="poison", traits=("beast",)),
    "gnoll": MonsterTemplate("gnoll", "Gnoll portyázó", "gnoll", 26, 8, 19, 2.8, Dice(1, 6, 2), 0.3, 1.1, 1.4,
                             20, (152, 124, 84), traits=("beast", "gnoll"), scale=1.02),
    "crab": MonsterTemplate("crab", "Óriás rák", "crab", 24, 4, 20, 3.9, Dice(1, 6, 1), 0.4, 1.4, 1.2,
                            16, (176, 88, 64), flat_dr=2, traits=("beast", "shell")),
    # A fast demon of the halls: low armour, but enough bite to punish a
    # hero who lets it close in.
    # It never moves nor strikes; its rules live in game.core.demon_spawner.
    "demon_spawner": MonsterTemplate("demon_spawner", "Démonidéző", "demon_spawner", 90, 9, 20, 0.0,
                                     Dice(1, 4), 0.5, 1.0, 1.0, 15, (206, 34, 30), traits=("demon",),
                                     ai_kind="stationary", aggro_range=0.0, fire_immune=True, scale=1.25),
    "ripper": MonsterTemplate("ripper", "Hasító démon", "ripper", 62, 8, 19, 3.3, Dice(2, 6, 2), 0.25, 0.9, 1.2,
                              44, (156, 72, 140), traits=("demon",), fire_immune=True, scale=0.95),
    "piranha": MonsterTemplate("piranha", "Vérszomjas pirája", "piranha", 18, 9, 20, 3.1, Dice(1, 4, 1), 0.18, 0.8, 1.0,
                               14, (104, 150, 176), status_key="bleed",
                               traits=("beast", "aquatic"), loot=("meat",), scale=0.85),
    # --- prison -----------------------------------------------------------
    "skeleton": MonsterTemplate("skeleton", "Csontváz őrjárőr", "skeleton", 28, 7, 19, 2.4, Dice(1, 8, 1), 0.35, 1.2, 1.4,
                                28, (200, 195, 175), traits=("undead", "skeleton")),
    "ghoul_warden": MonsterTemplate("ghoul_warden", "Ghoul börtönőr", "ghoul", 32, 6, 18, 2.7, Dice(1, 6, 2), 0.25, 1.0, 1.3,
                                    36, (140, 170, 120), status_key="bleed",
                                    traits=("undead", "ghoul", "revive"), revive_delay=8.0),
    "cultist": MonsterTemplate("cultist", "Vérkultista", "cultist", 22, 9, 20, 2.2, Dice(1, 8, 1), 0.5, 1.8, 7.0,
                               34, (170, 70, 90), damage_type="fire", ranged=True, projectile_speed=360.0,
                               ai_kind="ranged", preferred_range=4.5),
    "zombie": MonsterTemplate("zombie", "Rothadó fogoly", "zombie", 40, 8, 20, 1.3, Dice(1, 8), 0.5, 1.5, 1.3,
                              26, (110, 130, 90), traits=("undead",)),
    "necromancer": MonsterTemplate("necromancer", "Nekromanta", "necromancer", 36, 7, 18, 1.9, Dice(2, 6),
                                   0.7, 2.0, 7.0, 52, (124, 96, 168),
                                   damage_type="necrotic", ranged=True, projectile_speed=320.0,
                                   ai_kind="ranged", preferred_range=5.5),
    "scorpio": MonsterTemplate("scorpio", "Óriás skorpió", "scorpio", 52, 5, 18, 3.0, Dice(1, 8, 3), 0.45, 1.6, 8.0,
                               48, (160, 116, 62), ranged=True, projectile_speed=430.0, ai_kind="ranged",
                               preferred_range=6.0, aggro_range=9.0, traits=("beast", "shell")),
    # --- caves ------------------------------------------------------------
    "bat": MonsterTemplate("bat", "Barlangi denevér", "bat", 16, 9, 20, 4.0, Dice(1, 4, 1), 0.15, 0.8, 1.0,
                           22, (120, 100, 140), traits=("beast", "flying")),
    "golem": MonsterTemplate("golem", "Szikla-gólem", "golem", 60, 4, 17, 1.8, Dice(2, 6), 0.55, 1.6, 1.6,
                             55, (140, 130, 115), flat_dr=2, traits=("construct",)),
    "spider": MonsterTemplate("spider", "Kristálypók", "spider", 26, 7, 18, 3.0, Dice(1, 6, 1), 0.25, 1.0, 1.4,
                              42, (110, 140, 160), status_key="poison", traits=("beast",)),
    "wraith": MonsterTemplate("wraith", "Bányaszellem", "wraith", 30, 6, 18, 2.0, Dice(2, 6), 0.6, 2.0, 7.0,
                              58, (120, 170, 200), damage_type="necrotic", ranged=True, projectile_speed=300.0,
                              ai_kind="ranged", preferred_range=5.0, traits=("undead",)),
    "evil_eye": MonsterTemplate("evil_eye", "Gonosz szem", "evil_eye", 46, 6, 17, 2.1, Dice(2, 10), 0.65, 1.9, 7.5,
                                56, (150, 118, 186), damage_type="necrotic", ranged=True,
                                projectile_speed=330.0, ai_kind="ranged", preferred_range=5.5,
                                traits=("aberration",), scale=1.1),
    # --- dwarven ----------------------------------------------------------
    "dwarf_guard": MonsterTemplate("dwarf_guard", "Törp őr", "dwarf", 52, 4, 16, 2.6, Dice(1, 10, 2), 0.35, 1.2, 1.4,
                                   65, (180, 140, 90), flat_dr=1),
    "ghoul_dwarf": MonsterTemplate("ghoul_dwarf", "Ghoul törp", "ghoul_dwarf", 44, 5, 16, 2.8, Dice(1, 8, 2), 0.25, 1.0, 1.3,
                                   70, (120, 160, 116), status_key="bleed",
                                   traits=("undead", "ghoul", "revive"), revive_delay=9.0),
    "dwarf_evoker": MonsterTemplate("dwarf_evoker", "Törp idéző", "evoker", 38, 7, 18, 2.0, Dice(2, 6, 1), 0.6, 2.1, 8.0,
                                    75, (170, 130, 190), damage_type="fire", ranged=True, projectile_speed=380.0,
                                    ai_kind="ranged", preferred_range=5.5),
    # The four elementals of the dwarven city: same body, different element.
    "elemental_fire": MonsterTemplate("elemental_fire", "Tűzelementál", "elemental_fire",
                                      42, 6, 17, 2.4, Dice(1, 8, 2), 0.3, 1.1, 1.4,
                                      62, (222, 108, 44), damage_type="fire",
                                      status_key="burn", traits=("elemental",),
                                      fire_immune=True),
    "elemental_frost": MonsterTemplate("elemental_frost", "Fagyelementál", "elemental_frost",
                                       44, 5, 17, 2.2, Dice(1, 8, 2), 0.32, 1.15, 1.4,
                                       64, (128, 190, 220), status_key="slow",
                                       traits=("elemental",)),
    "elemental_shock": MonsterTemplate("elemental_shock", "Szikelementál", "elemental_shock",
                                       40, 5, 17, 2.8, Dice(1, 8, 1), 0.26, 1.0, 1.4,
                                       64, (226, 214, 120), status_key="stun",
                                       traits=("elemental",)),
    "elemental_chaos": MonsterTemplate("elemental_chaos", "Káoszelementál", "elemental_chaos",
                                       46, 4, 17, 2.5, Dice(2, 6, 1), 0.35, 1.2, 1.4,
                                       70, (172, 96, 196), damage_type="necrotic",
                                       status_key="confusion", traits=("elemental",)),
    # --- hell -------------------------------------------------------------
    "demon": MonsterTemplate("demon", "Démon harcos", "demon", 66, 3, 15, 2.9, Dice(2, 6, 2), 0.3, 1.1, 1.4,
                             90, (190, 70, 60), damage_type="fire", traits=("demon",),
                             fire_immune=True),
    "hellhound": MonsterTemplate("hellhound", "Pokolkutya", "hellhound", 50, 5, 16, 3.6, Dice(1, 10, 1), 0.25, 1.0, 1.3,
                                 80, (200, 100, 50), damage_type="fire", status_key="burn",
                                 traits=("beast", "demon"), fire_immune=True),
    "abyss_mage": MonsterTemplate("abyss_mage", "Mélységi mágus", "abyss_mage", 44, 6, 16, 2.1, Dice(2, 8), 0.7, 2.2, 8.5,
                                  90, (160, 90, 200), damage_type="fire", ranged=True, projectile_speed=340.0,
                                  ai_kind="ranged", preferred_range=5.5, traits=("demon",),
                                  fire_immune=True),
    # The red warrior of the halls: born from the spawner room's portal, a
    # brighter, more muscular demon than the rank-and-file.
    "succubus": MonsterTemplate("succubus", "Succubus", "succubus", 66, 3, 16, 3.1, Dice(2, 8, 2), 0.28, 1.05, 1.45,
                                86, (202, 86, 132), traits=("demon",), fire_immune=True, scale=1.05),
    # She charms like her sisters, but strikes from two tiles away with a whip:
    # 150% of their life, and 125% of their damage.
    "elite_succubus": MonsterTemplate("elite_succubus", "Elit Succubus", "elite_succubus",
                                      99, 2, 14, 3.1, Dice(2, 8, 2), 0.42, 1.30, 2.2,
                                      120, (232, 104, 168), traits=("demon",), fire_immune=True,
                                      aggro_range=8.0, preferred_range=1.8, damage_scale=1.25, scale=1.10),
    "blood_demon": MonsterTemplate("blood_demon", "Vörös démoni harcos", "blood_demon",
                                   74, 3, 15, 3.0, Dice(2, 6, 3), 0.28, 1.05, 1.45,
                                   110, (206, 48, 44), damage_type="fire",
                                   traits=("demon", "spawned"), fire_immune=True,
                                   aggro_range=8.5),
    # The three machines of the prison, the caves and the halls have their own
    # models, so they stay full templates instead of family variants.
    "dm100": MonsterTemplate("dm100", "DM-100", "dm100", 46, 5, 18, 2.0, Dice(1, 8, 1),
                             0.5, 1.5, 1.5, 40, (150, 148, 140), flat_dr=3,
                             traits=("construct",), scale=0.78),
    "dm200": MonsterTemplate("dm200", "DM-200", "dm200", 62, 4, 17, 2.1, Dice(2, 6, 1),
                             0.45, 1.4, 1.5, 66, (158, 154, 146), flat_dr=3,
                             traits=("construct",), scale=0.86),
    "dm201": MonsterTemplate("dm201", "DM-201", "dm201", 70, 3, 17, 2.2, Dice(2, 6, 2),
                             0.45, 1.35, 1.5, 76, (176, 162, 138), flat_dr=4,
                             traits=("construct",), scale=0.95),
    # --- final ------------------------------------------------------------
    "yog_spawn": MonsterTemplate("yog_spawn", "Szem-sarj", "spawn", 24, 7, 18, 3.0, Dice(1, 8, 1), 0.25, 1.0, 1.2,
                                 20, (170, 100, 190), damage_type="necrotic"),
    "demon_guard": MonsterTemplate("demon_guard", "Trónőr démon", "demon", 80, 2, 14, 3.0, Dice(2, 6, 3), 0.3, 1.0, 1.5,
                                   100, (200, 80, 60), damage_type="fire",
                                   traits=("demon",), fire_immune=True),
    # --- dwarf king summons ----------------------------------------------
    "royal_ghoul": MonsterTemplate("royal_ghoul", "Királyi ghoul", "ghoul_dwarf", 50, 4, 15, 3.0, Dice(1, 10, 2), 0.25, 1.0, 1.3,
                                   60, (140, 180, 120), status_key="bleed",
                                   traits=("undead", "ghoul", "revive"), revive_delay=7.0),
    # The necromancer's summoned servant: a grey copy of the skeleton guard.
    "bone_skeleton": MonsterTemplate("bone_skeleton", "Idézett csontváz", "bone_skeleton",
                                     28, 8, 19, 2.4, Dice(1, 8, 1), 0.35, 1.2, 1.4,
                                     10, (156, 156, 168),
                                     traits=("undead", "skeleton", "summoned")),
}

# --- wiki roster fillers ----------------------------------------------
# A zone filler is a named variant of a family already in the table: only the
# fields that change are listed, the rest (mesh, AI, loot, resistances) come
# from the family template.  A new creature is one line here.
def _add_family_variants(rows: dict[str, tuple[str, dict]]) -> None:
    """Register each variant as a copy of its family template."""
    for key, (family, changes) in rows.items():
        TEMPLATES[key] = replace(TEMPLATES[family], key=key, **changes)


_add_family_variants({
    "albino_rat": ("rat", dict(
        name="Albínó patkány", hp=14, speed=3.6, dice=Dice(1, 4, 1),
        windup=0.18, cooldown=0.9, xp=12, color=(234, 230, 222),
        traits=("beast",), scale=0.82)),
    "sewer_snake": ("crawler", dict(
        name="Csatorna-kígyó", hp=10, ac=3, speed=2.6, windup=0.32,
        cooldown=1.2, reach=1.35, xp=20, color=(122, 162, 116))),
    "gnoll_exile": ("goblin", dict(
        name="Gnoll száműzött", sprite="gnoll", hp=16, thac0=20, speed=2.8, dice=Dice(1, 4, 1),
        xp=15, color=(146, 138, 104), traits=("beast", "gnoll"))),
    "hermit_crab": ("crab", dict(
        name="Remeterák", sprite="hermit_crab", hp=30, ac=3, speed=2.2, xp=20, color=(150, 118, 92),
        flat_dr=3)),
    "caustic_slime": ("slime", dict(
        name="Maró nyálka", hp=24, thac0=19, dice=Dice(1, 6, 1), reach=1.25,
        xp=20, color=(128, 180, 72))),
    "swarm_of_flies": ("bat", dict(
        name="Legyek raja", sprite="swarm", hp=12, speed=4.2, dice=Dice(1, 4), windup=0.14,
        cooldown=0.7, reach=0.95, xp=12, color=(96, 92, 70), status_key="bleed",
        scale=0.55)),
    "crazy_thief": ("goblin", dict(
        name="Őrült tolvaj", sprite="thief", hp=24, speed=3.4, windup=0.22, cooldown=0.95,
        reach=1.2, xp=28, color=(150, 150, 130))),
    "crazy_bandit": ("goblin", dict(
        name="Őrült bandita", sprite="bandit", hp=30, ac=7, dice=Dice(1, 8, 1), windup=0.28,
        xp=34, color=(168, 116, 88), scale=1.05)),
    "spectral_necromancer": ("necromancer", dict(
        name="Kísértő nekromanta", hp=40, ac=6, speed=2.1, dice=Dice(2, 6, 1),
        windup=0.65, cooldown=1.9, reach=7.2, xp=62, color=(152, 196, 226),
        projectile_speed=330.0, traits=("undead",))),
    "gnoll_brute": ("gnoll", dict(
        name="Gnoll vadállat", sprite="gnoll_brute", hp=40, ac=7, thac0=18, speed=2.7,
        dice=Dice(1, 10, 1), cooldown=1.15, xp=48, color=(158, 118, 76),
        scale=1.14)),
    "armored_brute": ("gnoll", dict(
        # 1.35x the HP and the damage of a plain brute: a soldier with kabuto,
        # medium shield and spear.
        name="Páncélos gnoll vadállat", hp=54, ac=5, thac0=18, speed=2.4,
        damage_scale=1.35, sprite="armored_brute",
        dice=Dice(1, 10, 1), windup=0.32, cooldown=1.2, reach=1.45, xp=58,
        color=(140, 128, 112), flat_dr=3, scale=1.18)),
    "gnoll_shaman": ("cultist", dict(
        name="Gnoll sámán", sprite="gnoll_shaman", hp=30, ac=8, thac0=19, speed=2.1, dice=Dice(2, 6),
        windup=0.6, cooldown=2.0, xp=52, color=(168, 132, 92),
        projectile_speed=340.0, traits=("gnoll",), preferred_range=5.0)),
    "cave_spinner": ("spider", dict(
        name="Barlangi szövő", hp=34, ac=6, speed=3.1, dice=Dice(1, 6, 2),
        windup=0.24, xp=50, color=(152, 128, 96))),
    "dwarf_warlock": ("dwarf_evoker", dict(
        name="Törp varázsló", hp=34, speed=2.1, cooldown=2.0, xp=74,
        color=(150, 150, 200))),
    "dwarf_monk": ("dwarf_guard", dict(
        name="Törp szerzetes", sprite="monk", hp=50, ac=5, speed=3.5, dice=Dice(1, 8, 2),
        windup=0.2, cooldown=0.9, reach=1.35, xp=70, color=(196, 168, 120))),
    "senior_monk": ("dwarf_guard", dict(
        name="Idős szerzetes", sprite="senior_monk", hp=60, speed=3.7, windup=0.18, cooldown=0.85,
        reach=1.35, xp=80, color=(182, 148, 96), flat_dr=2)),
    "acidic_scorpio": ("scorpio", dict(
        name="Savas skorpió", hp=62, ac=4, thac0=17, speed=3.1,
        dice=Dice(2, 6, 2), windup=0.42, xp=70, color=(150, 176, 84),
        damage_type="acid")),
})


# Mimic: a chest that bites.  Its chest-shaped body carries a very faint
# reddish-brown tint, so an attentive player can spot it before opening.
TEMPLATES["mimic"] = MonsterTemplate(
    "mimic", "Mimic", "mimic", 38, 7, 18, 2.3, Dice(1, 8, 2), 0.32, 1.15, 1.4,
    45, (118, 84, 70), traits=("construct", "mimic"), aggro_range=8.0,
)

# Fixed kill XP per enemy instance, no multiplier (Pixel Dungeon enemy table).
# Variants share the scale of their listed family; Yog-Dzewa gives 0 XP.
ENEMY_XP: dict[str, int] = {
    "rat": 1,
    "albino_rat": 1,
    "gnoll": 2,
    "gnoll_exile": 2,
    "goblin": 2,
    "crab": 3,
    "hermit_crab": 3,
    "slime": 3,
    "caustic_slime": 3,
    "crawler": 3,
    "sewer_snake": 3,
    "piranha": 3,
    "swarm_of_flies": 4,
    "skeleton": 5,
    "bone_skeleton": 5,
    "ghoul_warden": 5,
    "zombie": 5,
    "crazy_thief": 5,
    "crazy_bandit": 5,
    "dm100": 6,
    "cultist": 6,
    "necromancer": 6,
    "gnoll_shaman": 6,
    "spectral_necromancer": 6,
    "dm200": 8,
    "gnoll_brute": 8,
    "armored_brute": 8,
    "ripper": 9,
    "spider": 9,
    "cave_spinner": 9,
    "bat": 9,
    "dm201": 10,
    "elemental_fire": 10,
    "elemental_frost": 10,
    "elemental_shock": 10,
    "elemental_chaos": 10,
    "dwarf_guard": 11,
    "ghoul_dwarf": 11,
    "royal_ghoul": 11,
    "dwarf_monk": 11,
    "senior_monk": 11,
    "wraith": 11,
    "dwarf_warlock": 12,
    "dwarf_evoker": 12,
    "golem": 12,
    "succubus": 12,
    "elite_succubus": 15,
    "demon": 12,
    "demon_spawner": 15,
    "hellhound": 12,
    "abyss_mage": 12,
    "blood_demon": 12,
    "demon_guard": 12,
    "yog_spawn": 12,
    "evil_eye": 13,
    "scorpio": 14,
    "acidic_scorpio": 14,
    "mimic": 5,
}
for _key, _xp in ENEMY_XP.items():
    TEMPLATES[_key] = replace(TEMPLATES[_key], xp=_xp)

@dataclass(frozen=True)
class RareVariant:
    """A very rare, named version of a common creature.

    It hits harder, has more hit points and always leaves its fixed reward.
    """
    name: str
    color: tuple[int, int, int]
    hp_mult: float
    dice: Dice
    drop: str


# One rare variant per common family.  The chance is very low (2%); the drop
# is fixed at 100% so meeting one always pays for the fight.
RARE_VARIANTS: dict[str, RareVariant] = {
    "rat": RareVariant("Vérszemű patkánypatriárka", (196, 66, 74), 2.4,
                       Dice(1, 6, 2), "heal_potion"),
    "goblin": RareVariant("Goblin vészhozó", (188, 168, 74), 2.2,
                          Dice(1, 8, 2), "upgrade_scroll"),
    "gnoll": RareVariant("Gnoll kopóvezér", (188, 144, 92), 2.2,
                         Dice(2, 6, 1), "haste"),
    "crab": RareVariant("Páncélozott rákmatriarcha", (198, 96, 62), 2.3,
                        Dice(1, 10, 2), "greater_heal"),
    "piranha": RareVariant("Vérszomjas fogkirály", (118, 172, 200), 2.2,
                           Dice(1, 8, 2), "purity"),
    "skeleton": RareVariant("Csontkapitány", (222, 214, 190), 2.0,
                            Dice(1, 10, 3), "ward_draught"),
    "ghoul_warden": RareVariant("Börtönök falója", (152, 190, 124), 2.0,
                                Dice(2, 6, 2), "recharging"),
    "cultist": RareVariant("Vérfőpap", (198, 62, 84), 2.0,
                           Dice(2, 6, 2), "terror"),
    "bat": RareVariant("Vérszívó denevérherceg", (150, 116, 176), 2.2,
                       Dice(1, 6, 2), "mind_vision"),
    "golem": RareVariant("Ércszívű gólem", (168, 150, 118), 1.8,
                         Dice(2, 8, 1), "strength_potion"),
    "spider": RareVariant("Kristálypók anyakirálynő", (132, 168, 194), 2.2,
                          Dice(1, 8, 2), "antidote"),
    "dwarf_guard": RareVariant("Kőpajzsú törp kapitány", (198, 158, 96), 2.0,
                               Dice(2, 6, 2), "upgrade_scroll"),
    "ghoul_dwarf": RareVariant("Törp ghoul söpredék", (140, 180, 128), 2.0,
                               Dice(1, 10, 3), "heal_potion"),
    "demon": RareVariant("Lángkoronás démonúr", (210, 82, 62), 2.0,
                         Dice(2, 8, 3), "liquid_flame"),
    "hellhound": RareVariant("Pokolkutya falkavezér", (214, 112, 54), 2.0,
                             Dice(1, 12, 2), "frost"),
}


def maybe_rare_variant(monster: Monster, rng, chance: float = 0.02) -> Monster:
    """Promote ``monster`` to its family's rare variant with a small chance."""
    variant = RARE_VARIANTS.get(getattr(monster, "template_key", ""))
    if variant is None or rng.random() >= chance:
        return monster
    monster.name = variant.name
    monster.color = variant.color
    monster.max_hp = max(1, int(monster.max_hp * variant.hp_mult))
    monster.hp = monster.max_hp
    if monster.attack is not None:
        monster.attack = replace(monster.attack, dice=variant.dice,
                                 hit_bonus=monster.attack.hit_bonus + 1)
    monster.loot = [variant.drop]
    if getattr(monster, "template_key", "") == "piranha" and \
            "meat" not in monster.loot:
        # Every piranha, rare or not, leaves cooked meat (plus its rare drop).
        monster.loot.append("meat")
    monster.scale *= 1.08
    monster.rare_variant = True
    return monster


def depth_aim(floor: int) -> int:
    """Points of THAC0 a creature gains with depth.

    Heroes find ever better armour, so the deep ones must aim better, or the
    best suit would make its wearer untouchable.
    """
    return int(1.6 * math.sqrt(max(0, int(floor) - 1)) + 0.5)


def make_monster(key: str, x: float, y: float, floor: int = 1, *, elite: bool = False) -> Monster:
    template = TEMPLATES[key]
    # Depth and elite power scaling share one multiplier.
    power = 1.0 + 0.035 * max(0, floor - 1)
    if elite:
        power *= 1.35
    r, g, b = template.color
    color = ((min(255, r + 45), min(255, g + 35), max(0, b - 15))
             if elite else template.color)
    style = AttackStyle(
        name=template.name,
        dice=template.dice,
        windup=template.windup,
        cooldown=template.cooldown,
        reach=template.reach,
        ranged=template.ranged,
        projectile_speed=template.projectile_speed,
        hit_bonus=1 if elite else 0,
        damage_type=template.damage_type,
        status_key=template.status_key,
        color=template.color,
    )
    monster = Monster(
        x, y,
        name=("Elit " if elite and not template.name.startswith("Elit ") else "") + template.name,
        team="enemy",
        max_hp=max(1, int(template.hp * power)),
        ac=template.ac - (1 if elite else 0),
        thac0=max(1, template.thac0 - depth_aim(floor) - (1 if elite else 0)),
        speed=template.speed,
        radius=int(11 * template.scale) if template.scale != 1.0 else 11,
        color=color,
        sprite=template.sprite,
        xp=int(template.xp),
        level=max(1, floor // 2),
        attack=style,
        scale=template.scale * (1.15 if elite else 1.0),
        aggro_range=template.aggro_range,
        preferred_range=template.preferred_range,
        ai_kind=template.ai_kind,
        traits=template.traits,
        revive_delay=template.revive_delay,
        loot=list(template.loot) + (["heal_potion"] if elite else []),
        gold=int(template.gold * 1.8) + 5 if elite else template.gold,
        elite=elite,
    )
    monster.flat_dr = template.flat_dr
    monster.resist_pct = template.resist
    monster.fire_immune = bool(template.fire_immune)
    monster.damage_scale = float(template.damage_scale)
    monster.template_key = key
    return monster


#: rank -> name, life, extra damage per floor, colour
MIMIC_RANKS = (("Mimic", 1.0, 0.0, (118, 84, 70)),
               ("Arany mimic", 1.5, 0.20, (214, 168, 76)),
               ("Gyémánt mimic", 2.0, 0.35, (120, 196, 236)))


def make_mimic(x: float, y: float, floor: int = 1, rank: int = 0) -> Monster:
    """A chest-mimic scaled to the depth of the floor it ambushes on.

    Much tougher than a normal chest reward: it hits hard, soaks a little
    damage and carries real D&D stats (AC/THAC0) that grow with the floor.
    ``rank`` 1 copies a gold-locked chest, 2 a diamond-locked one: tougher,
    quicker and harder hitting.
    """
    mimic = make_monster("mimic", x, y, floor)
    depth = max(1, int(floor))
    mimic.max_hp = 40 + depth * 8
    mimic.hp = mimic.max_hp
    mimic.ac = max(1, 7 - depth // 9)
    mimic.thac0 = max(6, 18 - depth_aim(depth))
    mimic.attack = replace(
        mimic.attack,
        dice=Dice(2, 6, 2 + depth // 5),
        hit_bonus=1 + depth // 8,
        cooldown=max(0.75, 1.15 - depth * 0.01),
    )
    mimic.flat_dr = 1 + depth // 10
    mimic.gold = 8 + depth * 3
    mimic.ai_kind = "melee"
    mimic.aggro_range = 9.5
    mimic.traits = tuple(mimic.traits) + ("mimic",)
    if rank:
        name, life, bite, color = MIMIC_RANKS[rank]
        mimic.name, mimic.color = name, color
        mimic.sprite = ("mimic", "mimic_gold", "mimic_diamond")[rank]
        mimic.max_hp = mimic.hp = round(mimic.max_hp * life)
        mimic.ac = max(0, mimic.ac - rank)
        mimic.thac0 = max(4, mimic.thac0 - rank)
        mimic.flat_dr += 2 * rank
        mimic.speed *= 1.0 + 0.10 * rank
        mimic.attack = replace(mimic.attack, dice=Dice(
            2, 6, mimic.attack.dice.bonus + rank + round(depth * bite)))
    return mimic
