"""Floor 27: the long bridge over the void, and the amulet at its far end.

Proportions follow the last level of Shattered Pixel Dungeon: a three-tile
path of some forty steps, chasm on both sides, and a round platform.
"""

from __future__ import annotations

from dataclasses import replace

from game.config import TILE
from game.core.amulet import HALL, KEY
from game.core.world import CHASM, FLOOR, WALL, Level, Room

W, H = 27, 60
MID = W // 2
PLATFORM = Room(MID - 3, 6, 7, 7)
PATH = Room(MID - 1, 13, 3, 37)
GATE = Room(MID - 3, 51, 7, 5)
AMULET_TILE = (MID, 9)
CANDLES = tuple((MID + ox, 9 + oy) for ox, oy in (
    (-2, -2), (2, -2), (-2, 2), (2, 2), (-3, 0), (3, 0), (0, -3)))
NAME = "Az Amulett Csarnoka"


def middle(tile) -> tuple[float, float]:
    return (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE


def build(floor: int, zone, seed: int) -> Level:
    tiles = [[CHASM] * W for _ in range(H)]
    for room in (PLATFORM, PATH, GATE):
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                tiles[ty][tx] = FLOOR
    for tx in (PLATFORM.x, PLATFORM.x + PLATFORM.w - 1):        # rounded corners
        for ty in (PLATFORM.y, PLATFORM.y + PLATFORM.h - 1):
            tiles[ty][tx] = CHASM
    for ty in range(GATE.y - 1, H):                             # the gatehouse
        for tx in range(W):
            if not GATE.contains(tx, ty) and (ty >= GATE.y or not PATH.contains(tx, ty)):
                if GATE.x - 1 <= tx <= GATE.x + GATE.w and ty <= GATE.y + GATE.h:
                    tiles[ty][tx] = WALL
    for tx in range(PATH.x, PATH.x + PATH.w):
        tiles[GATE.y - 1][tx] = FLOOR

    stairs = middle((MID, GATE.y + GATE.h - 1))
    level = Level(floor, replace(zone, name=NAME), tiles, [GATE, PATH, PLATFORM],
                  middle((MID, GATE.y + GATE.h - 2)), stairs, seed * 1000 + floor)
    level.stairs_up = stairs            # there is no way further down
    level.start_room = level.stairs_room = GATE
    level.lush = False
    level.room_rule_exempt = True
    lights = [(GATE.x, GATE.y + 1), (GATE.x + GATE.w - 1, GATE.y + 1)]
    for index, ty in enumerate(range(PATH.y + PATH.h - 5, PATH.y, -6)):
        lights.append((PATH.x if index % 2 else PATH.x + PATH.w - 1, ty))
    for tile in lights:
        level.torches.append(middle(tile))
        level.torch_tiles.add(tile)
    level.drop_item(KEY, "consumable", *middle(AMULET_TILE))
    level.update_fov(level.start[0], level.start[1], radius=12, force=True)
    return level


__all__ = ["AMULET_TILE", "CANDLES", "HALL", "NAME", "build", "middle"]
