"""Depth and region profiles derived from the depth_01-depth_25 image analysis.

The numbers in ``MEASURED`` are the average terrain shares (percent of map
tiles) measured on 100 seeds of the reference Shattered Pixel Dungeon maps
(``spd_analysis_output/maps/<SEED>/depth_XX.png``).  The generator reads the
tuning fields below so every floor keeps the same regional character:
chasm density, water pools, grass, decorative props and special rooms.

The profiles are pure data: they never touch the RNG stream themselves, so a
seed still produces the same layout for the same floor.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.data.zones import zone_for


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


def _m(wall: float, floor: float, chasm: float, water: float, grass: float,
       decor: float, special: float, door: float, stairs: float) -> dict[str, float]:
    return {
        "WALL": wall, "FLOOR": floor, "CHASM": chasm, "WATER": water,
        "GRASS": grass, "DECOR": decor, "SPECIAL": special,
        "DOOR": door, "STAIRS": stairs,
    }


# Measured depth_01-depth_25 table (100 seeds per depth, 12 px tiles).
MEASURED: dict[int, dict[str, float]] = {
    1: _m(73.5, 11.2, 2.9, 5.9, 2.6, 1.7, 0.7, 0.6, 0.2),
    2: _m(70.3, 10.3, 5.0, 6.5, 3.6, 1.6, 0.9, 0.5, 0.2),
    3: _m(69.2, 11.1, 6.2, 6.0, 3.6, 1.4, 1.0, 0.5, 0.2),
    4: _m(71.2, 10.6, 3.8, 7.0, 3.5, 1.5, 0.8, 0.6, 0.2),
    5: _m(76.0, 10.2, 1.0, 8.8, 1.8, 0.8, 0.9, 0.0, 0.4),
    6: _m(65.4, 12.4, 8.4, 5.6, 3.3, 1.5, 2.0, 0.4, 0.2),
    7: _m(66.5, 11.2, 7.6, 6.5, 3.8, 2.0, 0.8, 0.5, 0.2),
    8: _m(67.1, 12.1, 6.2, 5.9, 4.4, 1.9, 0.8, 0.6, 0.2),
    9: _m(64.1, 11.8, 9.8, 5.9, 3.9, 2.1, 0.9, 0.6, 0.2),
    10: _m(86.0, 12.8, 0.6, 0.0, 0.0, 0.3, 0.0, 0.0, 0.2),
    11: _m(67.4, 9.8, 8.5, 5.2, 2.6, 3.4, 1.9, 0.3, 0.1),
    12: _m(69.0, 8.6, 7.9, 5.6, 3.0, 3.4, 0.9, 0.4, 0.2),
    13: _m(66.5, 9.1, 10.1, 5.8, 2.5, 3.5, 0.8, 0.5, 0.2),
    14: _m(67.3, 9.7, 8.3, 5.3, 2.8, 3.9, 0.9, 0.5, 0.2),
    15: _m(51.4, 23.4, 9.5, 3.2, 0.0, 8.5, 0.4, 0.3, 0.8),
    16: _m(61.5, 12.8, 9.0, 4.2, 3.0, 1.0, 7.2, 0.3, 0.1),
    17: _m(63.3, 12.5, 7.4, 5.0, 2.8, 1.1, 6.5, 0.4, 0.2),
    18: _m(62.7, 12.6, 6.5, 5.7, 3.0, 1.1, 6.9, 0.5, 0.2),
    19: _m(64.2, 12.9, 6.1, 4.8, 3.2, 1.1, 6.3, 0.5, 0.2),
    20: _m(31.2, 27.9, 25.0, 0.0, 0.0, 3.4, 8.3, 0.0, 4.2),
    21: _m(67.5, 14.3, 6.3, 3.3, 2.7, 2.2, 2.1, 0.3, 0.1),
    22: _m(62.4, 14.1, 12.4, 3.1, 2.5, 2.2, 1.8, 0.4, 0.1),
    23: _m(62.8, 15.1, 11.3, 2.8, 2.5, 2.2, 1.8, 0.4, 0.1),
    24: _m(64.3, 15.0, 8.7, 3.4, 2.3, 2.4, 2.3, 0.5, 0.1),
    25: _m(59.9, 21.0, 0.0, 9.4, 0.0, 8.2, 1.3, 0.0, 0.2),
}


# Regional tuning; boss floors and the final chamber override these values.
_REGION_TUNING: dict[str, dict] = {
    # Sewer floors favour open rooms and short, looping passages: larger
    # rooms shrink the corridor share and the extra local loops remove long
    # straight runs.  Corridor water/grass dressing is placed in the generator.
    "sewers": dict(
        chasm_blobs=(9, 13), chasm_size=(4, 7),
        water_pools=(10, 12), water_size=(40, 72), water_chance=0.80,
        grass_budget=42, barricade_chance=0.35,
        room_w=(7, 10), room_h=(6, 8), nearest_links=True,
        special_budget=3, extra_loops=4,
    ),
    "prison": dict(
        chasm_blobs=(7, 11), chasm_size=(4, 7),
        water_pools=(9, 11), water_size=(38, 68), water_chance=0.75,
        grass_budget=44, barricade_chance=0.45,
        special_budget=3, extra_loops=0,
    ),
    "caves": dict(
        # The caves stay the most broken region: the wider open vestibules
        # (shortened corridors) eat a little chasm space, so the blobs are a
        # touch larger to keep the regional chasm density characteristic.
        chasm_blobs=(22, 30), chasm_size=(7, 10),
        water_pools=(8, 10), water_size=(30, 56), water_chance=0.75,
        grass_budget=30, barricade_chance=0.60,
        mushroom_corners=(3, 4), special_budget=3, extra_loops=2,
    ),
    "dwarven": dict(
        chasm_blobs=(9, 13), chasm_size=(4, 7),
        water_pools=(6, 8), water_size=(26, 50), water_chance=0.70,
        grass_budget=32, barricade_chance=0.30,
        special_budget=3, extra_loops=1,
    ),
    "hell": dict(
        chasm_blobs=(13, 18), chasm_size=(5, 8),
        water_pools=(5, 7), water_size=(24, 46), water_chance=0.65,
        grass_budget=26, barricade_chance=0.55,
        special_budget=3, extra_loops=2,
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


def _build_profiles() -> dict[int, DepthProfile]:
    profiles: dict[int, DepthProfile] = {}
    for floor in range(1, 27):
        region = zone_for(floor).key
        # SBD has 26 floors: its 25th floor uses SPD depth 24, while SPD
        # depth 25 (the final chamber) maps to SBD floor 26.
        measured = MEASURED[floor - 1 if floor >= 25 else floor]
        tuning = _FLOOR_TUNING.get(floor, _REGION_TUNING[region])
        profiles[floor] = DepthProfile(floor, region, measured, **tuning)
    return profiles


PROFILES: dict[int, DepthProfile] = _build_profiles()


def profile_for(floor: int) -> DepthProfile:
    """Return the profile of ``floor`` (clamped to 1..26)."""
    return PROFILES[max(1, min(26, int(floor)))]
