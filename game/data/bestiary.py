"""Bestiary: monster templates and factories.

Each entry is data; AI lives in the combat engine.  Templates are scaled
slightly with depth so a floor-4 goblin is nastier than a floor-1 one.
"""

from __future__ import annotations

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
    # --- dwarven ----------------------------------------------------------
    "dwarf_guard": MonsterTemplate("dwarf_guard", "Törp őr", "dwarf", 52, 4, 16, 2.6, Dice(1, 10, 2), 0.35, 1.2, 1.4,
                                   65, (180, 140, 90), flat_dr=1),
    "ghoul_dwarf": MonsterTemplate("ghoul_dwarf", "Ghoul törp", "ghoul_dwarf", 44, 5, 16, 2.8, Dice(1, 8, 2), 0.25, 1.0, 1.3,
                                   70, (120, 160, 116), status_key="bleed",
                                   traits=("undead", "ghoul", "revive"), revive_delay=9.0),
    "dwarf_evoker": MonsterTemplate("dwarf_evoker", "Törp idéző", "evoker", 38, 7, 18, 2.0, Dice(2, 6, 1), 0.6, 2.1, 8.0,
                                    75, (170, 130, 190), damage_type="fire", ranged=True, projectile_speed=380.0,
                                    ai_kind="ranged", preferred_range=5.5),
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
    "pit_fiend": MonsterTemplate("pit_fiend", "Vermes úr", "pit_fiend", 100, 1, 14, 2.4, Dice(2, 8, 4), 0.45, 1.4, 1.7,
                                 130, (150, 40, 50), flat_dr=2, resist=0.15, traits=("demon",),
                                 fire_immune=True),
    # The red warrior of the halls: born from the spawner room's portal, a
    # brighter, more muscular demon than the rank-and-file.
    "blood_demon": MonsterTemplate("blood_demon", "Vörös démoni harcos", "blood_demon",
                                   74, 3, 15, 3.0, Dice(2, 6, 3), 0.28, 1.05, 1.45,
                                   110, (206, 48, 44), damage_type="fire",
                                   traits=("demon", "spawned"), fire_immune=True,
                                   aggro_range=8.5),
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
}

# Mimic: a chest that bites.  Its chest-shaped body carries a very faint
# reddish-brown tint, so an attentive player can spot it before opening.
TEMPLATES["mimic"] = MonsterTemplate(
    "mimic", "Mimic", "mimic", 38, 7, 18, 2.3, Dice(1, 8, 2), 0.32, 1.15, 1.4,
    45, (118, 84, 70), traits=("construct", "mimic"), aggro_range=8.0,
)

# SMALL extra template for DM-300's summoned miners
TEMPLATES["mine_spawn"] = MonsterTemplate(
    "mine_spawn", "Bánya-őrjárat", "dwarf", 30, 6, 18, 2.7, Dice(1, 8), 0.3, 1.2, 1.3,
    25, (160, 140, 90), traits=("construct",),
)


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
        name=("Elit " if elite else "") + template.name,
        team="enemy",
        max_hp=max(1, int(template.hp * power)),
        ac=template.ac - (1 if elite else 0),
        thac0=template.thac0 - (1 if elite else 0),
        speed=template.speed,
        radius=int(11 * template.scale) if template.scale != 1.0 else 11,
        color=color,
        sprite=template.sprite,
        xp=int(template.xp * power),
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
    monster.template_key = key
    return monster


def make_mimic(x: float, y: float, floor: int = 1) -> Monster:
    """A chest-mimic scaled to the depth of the floor it ambushes on.

    Much tougher than a normal chest reward: it hits hard, soaks a little
    damage and carries real D&D stats (AC/THAC0) that grow with the floor.
    """
    mimic = make_monster("mimic", x, y, floor)
    depth = max(1, int(floor))
    mimic.max_hp = 40 + depth * 8
    mimic.hp = mimic.max_hp
    mimic.ac = max(1, 7 - depth // 9)
    mimic.thac0 = max(6, 18 - depth // 4)
    mimic.attack = replace(
        mimic.attack,
        dice=Dice(2, 6, 2 + depth // 5),
        hit_bonus=1 + depth // 8,
        cooldown=max(0.75, 1.15 - depth * 0.01),
    )
    mimic.flat_dr = 1 + depth // 10
    mimic.xp = 50 + depth * 18
    mimic.gold = 8 + depth * 3
    mimic.ai_kind = "melee"
    mimic.aggro_range = 9.5
    mimic.traits = tuple(mimic.traits) + ("mimic",)
    return mimic
