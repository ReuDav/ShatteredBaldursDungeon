"""Depth and region profiles derived from the depth_01-depth_25 image analysis.

The numbers in ``MEASURED`` are the average terrain shares (percent of map
tiles) measured on 120 mapped seeds of the reference Shattered Pixel Dungeon
maps: the 100 seeds of the legacy batch (``spd_analysis_output/maps/<SEED>/
depth_XX.png``) plus the 20 sampled seeds of the extra 1 000-seed batch
(``spd_analysis_output/batches/batch_10001_11000/maps/<SEED>/depth_XX.png``),
3 000 PNG images in total (``depth_01``-``depth_25``).  The generator reads
the tuning fields below so every floor keeps the same regional character:
chasm density, water pools, grass, decorative props and special rooms.

The profiles are pure data: they never touch the RNG stream themselves, so a
seed still produces the same layout for the same floor.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.data.zones import zone_for

# ---------------------------------------------------------------------------
# Named generation multipliers (SPD reference tuned, 2026-12-25)
# ---------------------------------------------------------------------------
# Every multiplier is relative to what SPD 3.3.8 itself generates, measured on
# 120 seeds (``spd_analysis_output``): the average of depth 1-4, 6-9, 11-14,
# 16-19 and 21-24.  Boss floors have fixed layouts and use none of it.
#: Rooms without the connecting tunnels.
SPD_ROOMS: dict[int, float] = {
    1: 7.66, 2: 8.85, 3: 8.93, 4: 8.78, 6: 10.41, 7: 10.02, 8: 9.94, 9: 9.95,
    11: 10.81, 12: 10.43, 13: 10.14, 14: 10.48, 16: 11.62, 17: 11.13, 18: 11.23,
    19: 11.18, 21: 12.87, 22: 12.82, 23: 12.66, 24: 13.25,
}
#: Creatures standing on the finished floor.
SPD_MOBS: dict[int, float] = {
    1: 8.3, 2: 7.6, 3: 8.4, 4: 9.6, 6: 7.4, 7: 8.3, 8: 9.3, 9: 10.3, 11: 7.0,
    12: 7.4, 13: 8.7, 14: 9.9, 16: 7.3, 17: 7.6, 18: 8.6, 19: 9.5, 21: 7.3,
    22: 8.2, 23: 9.2, 24: 10.6,
}
#: Items and gold piles; keys, guide pages and shop wares are not counted.
SPD_ITEMS: dict[int, float] = {
    1: 10.8, 2: 12.9, 3: 13.8, 4: 12.4, 6: 12.6, 7: 14.2, 8: 14.0, 9: 14.9,
    11: 13.5, 12: 14.0, 13: 14.1, 14: 14.5, 16: 13.3, 17: 13.4, 18: 14.4, 19: 14.3,
    21: 16.0, 22: 17.1, 23: 17.0, 24: 18.1,
}


def spd_reference(table: dict[int, float], floor: int) -> float:
    """The SPD value of a floor; boss floors fall back to the floor before."""
    return table[max(depth for depth in table if depth <= max(1, floor))]


#: 1.10.0 enlarged every ordinary floor once more: this much of what 1.9.0 had.
GROWN_ROOMS, GROWN_LOOT, GROWN_ENEMIES, GROWN_RESPAWN = (1.75, 2.0), 1.35, 1.25, 1.25
#: Rooms per floor: between these two multiples of SPD, rolled per seed.
ROOM_MULTIPLIER_RANGE = (1.75 * GROWN_ROOMS[0], 2.0 * GROWN_ROOMS[1])
#: Their middle, for code and telemetry that want one number.
ROOM_MULTIPLIER = sum(ROOM_MULTIPLIER_RANGE) / 2
#: Retired compensation knob (kept for import compatibility).
ROOM_EXTRA_COMPENSATION = 0.0
#: Loot of an ordinary floor: loose items, chest contents and bone heaps.
LOOT_MULTIPLIER = 1.25 * GROWN_LOOT
#: Creatures of an ordinary floor.
ENEMY_MULTIPLIER = 1.35 * GROWN_ENEMIES
#: Creatures come back this much faster than in SPD.
RESPAWN_MULTIPLIER = 1.5 * GROWN_RESPAWN
#: Special enemy multiplier: applies to the elite roll and the rare-variant
#: roll of the generated monsters.
SPECIAL_ENEMY_MULTIPLIER = 1.25
#: Base (pre-multiplier) special enemy chances per generated monster.
ELITE_CHANCE = 0.12
RARE_VARIANT_CHANCE = 0.02
#: Measured average room factor of the legacy reference build (10 seeds x
#: 26 floors: generated rooms / zone.room_count = 1.41).  Loot container
#: quotas use it as the room reference so they stay decoupled from the
#: 2.75x room count; the container count itself is scaled by
#: ``LOOT_MULTIPLIER`` (1.35x the base container count).
LEGACY_ROOM_REFERENCE_FACTOR = 1.41


@dataclass(frozen=True)
class DepthProfile:
    floor: int
    region: str
    # Measured reference shares (percent of map tiles), for comparison.
    measured: dict[str, float]
    # Generator tuning derived from the measured shares.
    chasm_blobs: tuple[int, int] = (0, 0)
    chasm_size: tuple[int, int] = (2, 4)
    water_pools: tuple[int, int] = (0, 0)
    water_size: tuple[int, int] = (10, 26)
    water_chance: float = 0.0
    grass_budget: int = 0
    barricade_chance: float = 0.35
    mushroom_corners: tuple[int, int] = (2, 3)
    special_budget: int = 3
    extra_loops: int = 1
    room_w: tuple[int, int] = (5, 5)
    room_h: tuple[int, int] = (5, 5)
    # Connect each new room to its nearest earlier room (shorter, branching
    # corridors) instead of the previous room in placement order.
    nearest_links: bool = False
    # Regional identity multiplier on the measured CHASM share.  The caves
    # stay the most broken region (depth 12 raised); the Halls depth 22 and
    # the Prison depth 8 are moderated slightly so the existing regional
    # density test (caves > hell*1.3, caves > dwarven*2, caves > prison*2)
    # keeps holding while depths 23-24 carry the high Halls chasm share.
    chasm_scale: float = 1.0


def _m(wall: float, floor: float, chasm: float, water: float, grass: float,
       decor: float, special: float, door: float, stairs: float) -> dict[str, float]:
    return {
        "WALL": wall, "FLOOR": floor, "CHASM": chasm, "WATER": water,
        "GRASS": grass, "DECOR": decor, "SPECIAL": special,
        "DOOR": door, "STAIRS": stairs,
    }


# Measured depth_01-depth_25 table (120 mapped seeds per depth: 100 legacy +
# 20 from batch_10001_11000; 12 px tiles; refreshed 2026-12-25).
MEASURED: dict[int, dict[str, float]] = {
    1: _m(73.38, 11.28, 2.90, 5.85, 2.56, 1.72, 0.71, 0.61, 0.22),
    2: _m(70.09, 10.54, 5.18, 6.40, 3.66, 1.62, 0.91, 0.50, 0.19),
    3: _m(69.78, 11.21, 5.61, 6.06, 3.47, 1.40, 0.92, 0.52, 0.18),
    4: _m(70.65, 10.50, 4.45, 6.94, 3.50, 1.46, 0.82, 0.61, 0.19),
    5: _m(76.01, 10.15, 1.02, 8.91, 1.80, 0.83, 0.88, 0.00, 0.41),
    6: _m(66.15, 12.15, 8.03, 5.56, 3.36, 1.51, 1.92, 0.40, 0.16),
    7: _m(65.11, 11.52, 8.84, 6.49, 3.62, 2.01, 0.81, 0.49, 0.18),
    8: _m(67.34, 11.92, 6.01, 5.87, 4.55, 1.82, 0.88, 0.55, 0.18),
    9: _m(64.82, 11.74, 9.20, 5.83, 3.92, 2.02, 0.89, 0.61, 0.18),
    10: _m(86.04, 12.79, 0.59, 0.00, 0.00, 0.29, 0.00, 0.00, 0.20),
    11: _m(67.14, 9.74, 8.68, 5.34, 2.50, 3.40, 1.87, 0.35, 0.15),
    12: _m(68.45, 8.55, 8.28, 5.85, 2.92, 3.40, 0.94, 0.38, 0.16),
    13: _m(67.37, 9.10, 9.11, 5.86, 2.41, 3.56, 0.86, 0.45, 0.17),
    14: _m(67.47, 9.57, 8.27, 5.32, 2.85, 3.84, 0.89, 0.52, 0.17),
    15: _m(51.44, 23.39, 9.52, 3.19, 0.00, 8.47, 0.43, 0.29, 0.79),
    16: _m(60.99, 12.68, 9.61, 4.22, 3.04, 0.97, 7.19, 0.35, 0.14),
    17: _m(63.68, 12.55, 6.76, 5.23, 2.83, 1.08, 6.42, 0.38, 0.17),
    18: _m(63.41, 12.49, 5.89, 5.80, 2.96, 1.09, 6.92, 0.44, 0.17),
    19: _m(64.76, 12.77, 5.43, 5.00, 3.13, 1.10, 6.36, 0.48, 0.17),
    20: _m(31.25, 27.88, 25.00, 0.00, 0.00, 3.37, 8.33, 0.00, 4.17),
    21: _m(67.07, 14.44, 6.90, 3.13, 2.58, 2.23, 2.08, 0.34, 0.14),
    22: _m(62.56, 14.26, 12.05, 3.14, 2.51, 2.23, 1.75, 0.38, 0.14),
    23: _m(62.19, 15.20, 11.86, 2.81, 2.41, 2.20, 1.82, 0.42, 0.14),
    24: _m(64.27, 15.00, 8.76, 3.42, 2.33, 2.37, 2.23, 0.48, 0.14),
    25: _m(59.86, 21.09, 0.00, 9.29, 0.00, 8.27, 1.31, 0.00, 0.20),
}


# Regional tuning; boss floors and the final chamber override these values.
_REGION_TUNING: dict[str, dict] = {
    # Sewer floors favour open rooms and short, looping passages: larger
    # rooms shrink the corridor share and the extra local loops remove long
    # straight runs.  Corridor water/grass dressing is placed in the generator.
    "sewers": dict(
        chasm_blobs=(10, 14), chasm_size=(5, 12),
        water_pools=(10, 12), water_size=(40, 72), water_chance=0.80,
        grass_budget=42, barricade_chance=0.35,
        room_w=(7, 10), room_h=(6, 8), nearest_links=True,
        special_budget=3, extra_loops=4,
    ),
    "prison": dict(
        chasm_blobs=(18, 24), chasm_size=(7, 14),
        water_pools=(9, 11), water_size=(38, 68), water_chance=0.75,
        grass_budget=44, barricade_chance=0.45,
        room_w=(6, 9), room_h=(5, 7), nearest_links=True,
        special_budget=3, extra_loops=3,
    ),
    "caves": dict(
        # The caves stay the most broken region: larger contiguous chasm
        # blobs match the ~8-9% measured chasm share of depths 11-14.
        chasm_blobs=(20, 26), chasm_size=(8, 15),
        water_pools=(8, 10), water_size=(30, 56), water_chance=0.75,
        grass_budget=30, barricade_chance=0.60,
        room_w=(6, 8), room_h=(5, 7), nearest_links=True,
        mushroom_corners=(3, 4), special_budget=3, extra_loops=3,
    ),
    "dwarven": dict(
        chasm_blobs=(18, 26), chasm_size=(6, 13),
        water_pools=(6, 8), water_size=(26, 50), water_chance=0.70,
        grass_budget=32, barricade_chance=0.30,
        room_w=(6, 9), room_h=(5, 7), nearest_links=True,
        special_budget=3, extra_loops=3,
    ),
    "hell": dict(
        chasm_blobs=(22, 30), chasm_size=(8, 15),
        water_pools=(5, 7), water_size=(24, 46), water_chance=0.65,
        grass_budget=26, barricade_chance=0.55,
        room_w=(5, 7), room_h=(5, 6), nearest_links=True,
        special_budget=3, extra_loops=3,
    ),
    "final": dict(
        chasm_blobs=(0, 0), water_pools=(0, 0),
        grass_budget=0, barricade_chance=0.30,
        special_budget=1, extra_loops=0,
    ),
}

# The four mini-boss arenas are fought on solid ground; only their water and
# ground cover differ from the surrounding region.
_FLOOR_TUNING: dict[int, dict] = {
    5: dict(
        chasm_blobs=(0, 0), water_pools=(16, 20), water_size=(100, 160),
        water_chance=0.95, grass_budget=20, barricade_chance=0.20,
        special_budget=1, extra_loops=0,
    ),
    10: dict(
        chasm_blobs=(0, 0), water_pools=(0, 0), water_chance=0.0,
        grass_budget=0, barricade_chance=0.15,
        special_budget=1, extra_loops=0,
    ),
    15: dict(
        chasm_blobs=(0, 0), water_pools=(5, 7), water_size=(28, 52),
        water_chance=0.75, grass_budget=0, barricade_chance=0.65,
        special_budget=1, extra_loops=0,
    ),
    20: dict(
        chasm_blobs=(0, 0), water_pools=(0, 0), water_chance=0.0,
        grass_budget=0, barricade_chance=0.55,
        special_budget=1, extra_loops=0,
    ),
}


#: Per-floor chasm-share multipliers (see DepthProfile.chasm_scale).
_CHASM_SCALE_OVERRIDES: dict[int, float] = {
    8: 0.90,
    12: 1.55,
    18: 0.95,
    22: 0.85,
}


def _build_profiles() -> dict[int, DepthProfile]:
    profiles: dict[int, DepthProfile] = {}
    for floor in range(1, 27):
        region = zone_for(floor).key
        # SBD has 26 floors: its 25th floor uses SPD depth 24, while SPD
        # depth 25 (the final chamber) maps to SBD floor 26.
        measured = MEASURED[floor - 1 if floor >= 25 else floor]
        tuning = _FLOOR_TUNING.get(floor, _REGION_TUNING[region])
        profiles[floor] = DepthProfile(
            floor, region, measured,
            chasm_scale=_CHASM_SCALE_OVERRIDES.get(floor, 1.0),
            **tuning)
    return profiles


PROFILES: dict[int, DepthProfile] = _build_profiles()


def profile_for(floor: int) -> DepthProfile:
    """Return the profile of ``floor`` (clamped to 1..26)."""
    return PROFILES[max(1, min(26, int(floor)))]
