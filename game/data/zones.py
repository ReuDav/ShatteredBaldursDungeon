"""Zone configuration for the 26 dungeon floors.

Mirrors Shattered Pixel Dungeon's five themed regions plus the final chamber.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ZoneConfig:
    key: str
    name: str
    start_floor: int
    end_floor: int
    wall: tuple[int, int, int]
    floor: tuple[int, int, int]
    floor_alt: tuple[int, int, int]
    accent: tuple[int, int, int]
    water: tuple[int, int, int]
    ambient: tuple[int, int, int]
    fog: tuple[int, int, int]
    room_count: int
    monsters: tuple[tuple[str, int], ...]
    traps: tuple[str, ...]
    has_water: bool = False
    has_lava: bool = False
    pillars: bool = True

    def contains(self, floor: int) -> bool:
        return self.start_floor <= floor <= self.end_floor


# Every ``monsters`` tuple is that zone's Shattered Pixel Dungeon wiki roster.
# tests/test_zone_monsters.py holds the same lists and proves that no ripper
# demon or scorpion spawns above the demon halls.
ZONES: tuple[ZoneConfig, ...] = (
    ZoneConfig(
        key="sewers", name="Csatornarendszer", start_floor=1, end_floor=5,
        wall=(46, 44, 36), floor=(66, 61, 47), floor_alt=(58, 55, 44),
        accent=(110, 132, 78), water=(34, 66, 68), ambient=(255, 194, 120),
        fog=(10, 14, 12), room_count=8,
        monsters=(("rat", 4), ("albino_rat", 2), ("sewer_snake", 3),
                  ("gnoll", 3), ("gnoll_exile", 2), ("crab", 2),
                  ("hermit_crab", 1), ("slime", 3), ("caustic_slime", 2),
                  ("swarm_of_flies", 2)),
        # The live spawn table is depth-weighted in game.data.traps; this tuple
        # documents the traps whose min_depth fits the zone.
        traps=("burning", "chilling", "shocking", "confusion_gas", "toxic_gas",
               "flock", "alarm", "worn_dart", "poison_dart", "ooze"),
        has_water=True,
    ),
    ZoneConfig(
        key="prison", name="Börtön Katakombák", start_floor=6, end_floor=10,
        wall=(52, 47, 44), floor=(70, 62, 56), floor_alt=(60, 54, 49),
        accent=(156, 142, 112), water=(30, 48, 58), ambient=(240, 180, 120),
        fog=(9, 9, 12), room_count=8,
        monsters=(("skeleton", 4), ("crazy_thief", 2), ("crazy_bandit", 2),
                  ("necromancer", 2), ("spectral_necromancer", 1),
                  ("ghoul_warden", 3), ("dm100", 2)),
        traps=("burning", "chilling", "shocking", "poison_dart", "alarm",
               "summoning", "teleportation", "gripping", "explosive",
               "geyser", "weakening"),
    ),
    ZoneConfig(
        key="caves", name="Barlangok és Bányák", start_floor=11, end_floor=15,
        wall=(44, 40, 35), floor=(60, 53, 44), floor_alt=(52, 46, 39),
        accent=(176, 140, 74), water=(32, 74, 76), ambient=(240, 200, 140),
        fog=(10, 9, 8), room_count=11,
        monsters=(("bat", 9), ("gnoll_brute", 9), ("armored_brute", 1),
                  ("gnoll_shaman", 6), ("cave_spinner", 9), ("dm200", 6),
                  ("dm201", 2)),
        traps=("rockfall", "geyser", "explosive", "ooze", "pitfall", "flock",
               "storm", "frost", "gripping", "weakening"),
        has_water=True,
    ),
    ZoneConfig(
        key="dwarven", name="Törp Metropolisz", start_floor=16, end_floor=20,
        wall=(62, 51, 40), floor=(80, 65, 48), floor_alt=(70, 57, 43),
        accent=(196, 154, 66), water=(38, 60, 66), ambient=(255, 210, 140),
        fog=(11, 9, 7), room_count=10,
        monsters=(("ghoul_dwarf", 3), ("dwarf_warlock", 3), ("dwarf_monk", 3),
                  ("senior_monk", 2), ("elemental_fire", 2),
                  ("elemental_frost", 2), ("elemental_shock", 2),
                  ("elemental_chaos", 2), ("golem", 2)),
        traps=("explosive", "shocking", "rockfall", "flashing", "guardian",
               "disarming", "teleportation", "cursing", "weakening"),
        pillars=True,
    ),
    ZoneConfig(
        key="hell", name="Démoni Csarnokok", start_floor=21, end_floor=25,
        wall=(48, 30, 29), floor=(64, 38, 33), floor_alt=(54, 32, 29),
        accent=(210, 90, 44), water=(90, 30, 24), ambient=(255, 120, 70),
        fog=(14, 5, 5), room_count=11,
        # The blood demon comes from the spawner chamber's portal, never from
        # this table.
        monsters=(("succubus", 3), ("elite_succubus", 1), ("evil_eye", 3), ("scorpio", 2),
                  ("acidic_scorpio", 2), ("ripper", 3)),
        traps=("blazing", "storm", "grim", "explosive", "ooze",
               "corrosive_gas", "warping", "gateway", "summoning", "cursing",
               "disintegration"),
        has_lava=True,
    ),
    ZoneConfig(
        key="final", name="A Szem Trónterme", start_floor=26, end_floor=26,
        wall=(52, 32, 34), floor=(62, 36, 40), floor_alt=(50, 30, 34),
        accent=(150, 70, 150), water=(70, 26, 60), ambient=(220, 130, 220),
        fog=(14, 4, 16), room_count=5,
        monsters=(("demon", 2),),
        traps=("grim", "blazing", "storm", "distortion", "gateway"),
        pillars=True,
    ),
)

# Depths 5/10/15/20 are the regional boss floors and floor 26 is the sole
# Yog-Dzewa chamber. Floor 25 is a normal final Demon Halls floor rebuilt from
# the depth_25 reference maps: it carries zero Yog-Dzewa spawns, triggers,
# lock or boss music.
BOSS_FLOORS = {5: "goo", 10: "tengu", 15: "dm300", 20: "dwarf_king",
               26: "yog_dzewa"}

# Strict zero-trap and zero-loot rule on EVERY boss floor (Goo, Tengu,
# DM-300, Dwarf King, Yog-Dzewa).  Boss arenas carry no traps, chests,
# containers or ground loot at generation or reload.
NO_TRAP_BOSS_FLOORS = frozenset(BOSS_FLOORS)


def boss_floor_has_no_traps(floor: int) -> bool:
    return int(floor) in NO_TRAP_BOSS_FLOORS


def zone_for(floor: int) -> ZoneConfig:
    for zone in ZONES:
        if zone.contains(floor):
            return zone
    return ZONES[-1]


def boss_for(floor: int) -> str | None:
    return BOSS_FLOORS.get(floor)
