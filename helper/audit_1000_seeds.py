"""Audit SBD dungeon generation across many seeds and export depth map PNGs.

For every seed the tool generates floors 1..26, checks the mandatory rules and
writes ``<output>/<seed>/depth_XX.png``.  The folder layout matches the earlier
100-seed SPD analysis export (``spd_analysis_output/maps/<SEED>/depth_XX.png``).

Rules checked on every floor
----------------------------
* no trap on water, lava or a chasm tile;
* at most one bone pile in each room;
* no decoration on a door tile or on its entry/exit tile;
* every solid floor prop blocks movement and sight, and sits on FLOOR;
* stairs, doors, rooms and reachable loot are not sealed off;
* sewer floors keep open rooms, local junctions and short passages.

Usage::

    python helper/audit_1000_seeds.py --seeds 1000 --workers 12
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from PIL import Image, ImageDraw  # noqa: E402

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.world import (  # noqa: E402
    CHASM, DOOR, FLOOR, LAVA, PILLAR, RUBBLE, SLUDGE, SOLID, STAIRS, STATUE,
    WALKABLE, WATER, WALL,
)

TILE_PX = 12
LEGEND_W = 300
MAX_FLOOR = 26
DEFAULT_OUTPUT = ROOT / "sbd_analysis_output" / "maps"
DEFAULT_REPORT = ROOT / "sbd_analysis_output" / "audit_summary.txt"

RULE_TRAP_FLUID = "trap_on_water_lava_chasm"
RULE_BONE_LIMIT = "more_than_one_bone_pile_in_room"
RULE_DOOR_DECOR = "decor_on_door_or_entry_exit"
RULE_SOLID_COLLISION = "solid_decor_collision"
RULE_REACHABILITY = "sealed_room_stairs_door_or_loot"
RULE_SEWER_OPENNESS = "sewer_openness"
RULE_GROUND_ONLY_LOOT = "ground_only_loot_toward_stairs"
RULE_SHOP_LAYOUT = "shop_layout_and_forbidden_stock"
RULE_PIPE_ALIGNMENT = "sewer_pipe_wall_alignment"
RULE_SLUDGE = "sewer_sludge_tiles"

# Overlay colors shared by map rendering and legend.  The AI audit script
# uses the exact same palette to read the exported PNGs back.
SOLID_DECOR_COLOR = (206, 160, 64)
PIPE_DIR_COLOR = (0, 255, 255)
GRASS_COLOR = (86, 168, 72)
ENEMY_COLOR = (255, 96, 255)
SHOP_KEEPER_COLOR = (255, 255, 255)
SHOP_WARE_COLOR = (90, 120, 255)
SHOP_ROOM_COLOR = (255, 140, 30)
BARRICADE_COLOR = (190, 132, 72)
TRAP_COLOR = (230, 64, 64)
CHEST_COLOR = (255, 210, 72)
DIAMOND_CHEST_COLOR = (120, 200, 255)
BONE_PILE_COLOR = (236, 232, 220)
ITEM_COLOR = (72, 220, 220)
STAIRS_UP_COLOR = (80, 240, 160)
STAIRS_DOWN_COLOR = (0, 180, 120)
START_COLOR = (90, 255, 120)


def _tile_of(x: float, y: float) -> tuple[int, int]:
    return int(x // TILE), int(y // TILE)


def _decor_tiles(level) -> dict[tuple[int, int], str]:
    """Every decoration tile with a short kind name."""
    found: dict[tuple[int, int], str] = {}

    def add(tiles, kind: str) -> None:
        for tx, ty in tiles:
            found.setdefault((tx, ty), kind)

    add(getattr(level, "solid_props", ()), "solid_prop")
    add(((p[0], p[1]) for p in getattr(level, "barricades", ())), "barricade")
    add(((p[0], p[1]) for p in getattr(level, "decor_props", ())), "decor_prop")
    add(getattr(level, "pylons", ()), "pylon")
    add(getattr(level, "skull_pillars", ()), "skull_pillar")
    add(getattr(level, "altars", ()), "altar")
    add(getattr(level, "statues", ()), "statue")
    add(((v.tx, v.ty) for v in getattr(level, "vegetation", ())), "vegetation")
    add(((m[0], m[1]) for m in getattr(level, "mushroom_blocks", ())), "mushroom")
    throne = getattr(level, "throne", None)
    if throne is not None:
        found.setdefault(throne, "throne")
    return found


def _door_protected_tiles(level) -> set[tuple[int, int]]:
    """Door tiles plus the tile before and after each door."""
    protected: set[tuple[int, int]] = set()
    for ty in range(level.h):
        for tx in range(level.w):
            if level.tile(tx, ty) != DOOR:
                continue
            protected.add((tx, ty))
            up_down = (level.tile(tx, ty - 1) in SOLID
                       and level.tile(tx, ty + 1) in SOLID)
            left_right = (level.tile(tx - 1, ty) in SOLID
                          and level.tile(tx + 1, ty) in SOLID)
            if up_down and not left_right:
                entries = ((tx - 1, ty), (tx + 1, ty))
            elif left_right and not up_down:
                entries = ((tx, ty - 1), (tx, ty + 1))
            else:
                entries = tuple((tx + ox, ty + oy)
                                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                                if level.tile(tx + ox, ty + oy) not in SOLID)
            for spot in entries:
                if level.in_bounds(*spot):
                    protected.add(spot)
    return protected


def _reachable_tiles(level) -> set[tuple[int, int]]:
    # LAVA is walkable in the game (it hurts, but it does not seal a room).
    blocked = SOLID | {CHASM}
    start = _tile_of(*level.start)
    seen = {start}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + ox, y + oy
            if (nx, ny) in seen or not level.in_bounds(nx, ny):
                continue
            if (nx, ny) in getattr(level, "solid_props", ()):
                continue
            if level.tile(nx, ny) in blocked:
                continue
            seen.add((nx, ny))
            queue.append((nx, ny))
    return seen


def _sewer_metrics(level) -> dict:
    rooms = level.rooms
    roomset = {(tx, ty) for room in rooms
               for ty in range(room.y, room.y + room.h)
               for tx in range(room.x, room.x + room.w)}
    walk = {(tx, ty) for ty in range(level.h) for tx in range(level.w)
            if level.tile(tx, ty) in WALKABLE}
    corridor = walk - roomset
    best_run = 0
    for ty in range(level.h):
        run = 0
        for tx in range(level.w):
            if (tx, ty) in corridor:
                run += 1
                best_run = max(best_run, run)
            else:
                run = 0
    for tx in range(level.w):
        run = 0
        for ty in range(level.h):
            if (tx, ty) in corridor:
                run += 1
                best_run = max(best_run, run)
            else:
                run = 0
    junctions = sum(
        1 for (tx, ty) in walk
        if sum(1 for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
               if (tx + ox, ty + oy) in walk) >= 3)
    return {
        "rooms": len(rooms),
        "mean_room_area": round(sum(r.w * r.h for r in rooms) / max(1, len(rooms)), 2),
        "corridor_share": round(len(corridor) / max(1, len(walk)), 4),
        "max_straight_corridor": best_run,
        "junctions": junctions,
    }


def audit_level(level, sewer_metrics: dict | None = None) -> list[tuple[str, str]]:
    """Return a list of (rule, detail) violations for one generated floor."""
    problems: list[tuple[str, str]] = []

    # 1. No trap on water, lava, chasm or sewer sludge.
    for trap in level.traps:
        tx, ty = _tile_of(trap.x, trap.y)
        tile = level.tile(tx, ty)
        if tile in (WATER, LAVA, CHASM, SLUDGE):
            problems.append((RULE_TRAP_FLUID,
                             f"trap {getattr(trap, 'key', '?')} at {(tx, ty)} tile={tile}"))

    # 2. At most one bone pile per room.
    for room in level.rooms:
        count = sum(1 for pile in level.bone_piles
                    if room.contains(*_tile_of(pile.x, pile.y)))
        if count > 1:
            problems.append((RULE_BONE_LIMIT,
                             f"room {(room.x, room.y)} has {count} bone piles"))

    # 3. No decoration on a door or on its entry/exit tile.
    protected = _door_protected_tiles(level)
    decor = _decor_tiles(level)
    for spot, kind in sorted(decor.items()):
        if spot in protected:
            problems.append((RULE_DOOR_DECOR,
                             f"{kind} at {spot} is on/next to a door"))
    for spot in sorted(protected):
        tx, ty = spot
        if level.tile(tx, ty) in (PILLAR, RUBBLE, STATUE):
            # A tile pillar/statue sitting on a door's open entry/exit tile.
            if spot not in (_tile_of(*level.start), _tile_of(*level.stairs),
                            _tile_of(*level.stairs_up)):
                problems.append((RULE_DOOR_DECOR,
                                 f"tile decor {level.tile(tx, ty)} at {spot} "
                                 "is on a door entry/exit"))

    # 4. Solid floor props: on FLOOR, block movement and sight.
    solid_props = set(getattr(level, "solid_props", ()))
    for tx, ty in sorted(solid_props):
        if level.tile(tx, ty) != FLOOR:
            problems.append((RULE_SOLID_COLLISION,
                             f"solid prop at {(tx, ty)} is not on FLOOR"))
            continue
        cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        if level.can_stand(cx, cy, 11):
            problems.append((RULE_SOLID_COLLISION,
                             f"solid prop at {(tx, ty)} is walkable"))
        if not level.is_solid_px(cx, cy):
            problems.append((RULE_SOLID_COLLISION,
                             f"solid prop at {(tx, ty)} is not solid"))
        if not level.blocks_sight(tx, ty):
            problems.append((RULE_SOLID_COLLISION,
                             f"solid prop at {(tx, ty)} does not block sight"))
    def check_solid(label: str, tiles) -> None:
        for tile in tiles:
            spot = (tile[0], tile[1])
            if spot not in solid_props:
                problems.append((RULE_SOLID_COLLISION,
                                 f"{label} at {spot} is not solid"))

    check_solid("barricade", getattr(level, "barricades", ()))
    check_solid("decor", getattr(level, "decor_props", ()))
    check_solid("pylon", getattr(level, "pylons", ()))
    check_solid("skull pillar", getattr(level, "skull_pillars", ()))
    throne = getattr(level, "throne", None)
    if throne is not None:
        check_solid("throne", (throne,))

    # 5. Passages, stairs, rooms and reachable loot stay connected.
    seen = _reachable_tiles(level)
    start = _tile_of(*level.start)
    if start not in seen:
        problems.append((RULE_REACHABILITY, "start is not reachable"))
    for label, pos in (("stairs_up", level.stairs_up),
                       ("stairs_down", level.stairs)):
        tile = _tile_of(*pos)
        if tile not in seen:
            problems.append((RULE_REACHABILITY, f"{label} {tile} is sealed off"))
    diamond_room = getattr(level, "diamond_room", None)
    for room in level.rooms:
        if diamond_room is not None and room is diamond_room:
            continue
        if not any((tx, ty) in seen
                   for ty in range(room.y, room.y + room.h)
                   for tx in range(room.x, room.x + room.w)):
            problems.append((RULE_REACHABILITY,
                             f"room {(room.x, room.y)} is sealed off"))
    for ty in range(level.h):
        for tx in range(level.w):
            if level.tile(tx, ty) == DOOR and (tx, ty) not in seen:
                problems.append((RULE_REACHABILITY,
                                 f"door {(tx, ty)} is unreachable"))

    def in_diamond(tile: tuple[int, int]) -> bool:
        return diamond_room is not None and diamond_room.contains(*tile)

    for item in level.items:
        tile = _tile_of(item.x, item.y)
        if tile not in seen and not in_diamond(tile):
            problems.append((RULE_REACHABILITY,
                             f"item {getattr(item, 'key', '?')} at {tile} is unreachable"))
    for chest in level.chests:
        if getattr(chest, "diamond_locked", False):
            continue
        tile = _tile_of(chest.x, chest.y)
        if tile not in seen:
            problems.append((RULE_REACHABILITY, f"chest at {tile} is unreachable"))
    for pile in level.bone_piles:
        tile = _tile_of(pile.x, pile.y)
        if tile not in seen and not in_diamond(tile):
            problems.append((RULE_REACHABILITY, f"bone pile at {tile} is unreachable"))

    # 6. Sewer openness (non-boss floors).
    if level.zone.key == "sewers" and not getattr(level, "boss_floor", False):
        metrics = (sewer_metrics if sewer_metrics is not None
                   else _sewer_metrics(level))
        if (metrics["mean_room_area"] < 25.0
                or metrics["corridor_share"] > 0.40
                or metrics["junctions"] < 20):
            problems.append((RULE_SEWER_OPENNESS, json.dumps(metrics)))

    # 7. Ground-only loot: no upgrade scroll / strength potion in a chest,
    # and every loose copy sits in a room toward the down-stairs.
    for chest in level.chests:
        for key in getattr(chest, "loot", ()):
            if key in ("upgrade_scroll", "strength_potion"):
                problems.append((RULE_GROUND_ONLY_LOOT,
                                 f"{key} inside a chest at "
                                 f"{(int(chest.x // TILE), int(chest.y // TILE))}"))
    start = getattr(level, "start_room", None)
    stairs = getattr(level, "stairs_room", None)
    anchor = stairs.center if stairs is not None else _tile_of(*level.stairs)
    start_anchor = start.center if start is not None else _tile_of(*level.start)

    def on_stairs_side(room) -> bool:
        if room is None:
            return False
        d_stairs = (abs(room.center[0] - anchor[0])
                    + abs(room.center[1] - anchor[1]))
        d_start = (abs(room.center[0] - start_anchor[0])
                   + abs(room.center[1] - start_anchor[1]))
        return room is not start and d_stairs < d_start

    for item in level.items:
        if getattr(item, "key", "") not in ("upgrade_scroll", "strength_potion"):
            continue
        tile = _tile_of(item.x, item.y)
        room = next((r for r in level.rooms if r.contains(*tile)), None)
        if room is None or not on_stairs_side(room):
            # A one-room or degenerate floor has no stairs-side room; accept
            # the closest room to the stairs in that case.
            if room is not None and len(level.rooms) <= 2:
                continue
            problems.append((RULE_GROUND_ONLY_LOOT,
                             f"{item.key} at {tile} is not in a stairs-side room"))
        if level.tile(*tile) != FLOOR:
            problems.append((RULE_GROUND_ONLY_LOOT,
                             f"{item.key} at {tile} is not on plain FLOOR"))

    # 8. Shop layout: wares fit along the room edge and forbidden items are
    # never sold.
    shop = getattr(level, "shop", None)
    shop_room = getattr(level, "shop_room", None)
    if shop is not None and shop_room is not None:
        stock = shop.get("stock", ())
        edge_tiles = [(tx, ty)
                      for ty in range(shop_room.y, shop_room.y + shop_room.h)
                      for tx in range(shop_room.x, shop_room.x + shop_room.w)
                      if tx in (shop_room.x, shop_room.x + shop_room.w - 1)
                      or ty in (shop_room.y, shop_room.y + shop_room.h - 1)]
        capacity = len(edge_tiles)
        if len(stock) > capacity:
            problems.append((RULE_SHOP_LAYOUT,
                             f"{len(stock)} wares exceed the {capacity}-tile edge"))
        for entry in stock:
            key = entry.get("key", "")
            if key in ("upgrade_scroll", "strength_potion"):
                problems.append((RULE_SHOP_LAYOUT, f"forbidden ware sold: {key}"))
            tile = (int(entry["x"] // TILE), int(entry["y"] // TILE))
            if tile not in edge_tiles:
                problems.append((RULE_SHOP_LAYOUT,
                                 f"ware {key} at {tile} is not on the room edge"))
            if int(entry.get("price", 0)) <= 0:
                problems.append((RULE_SHOP_LAYOUT, f"ware {key} has no price"))

    # 9. Sewer pipe wall alignment: the pipe wants a real wall face beside it
    # and open ground opposite that wall.
    for tx, ty, mesh_key, kind, _glow in getattr(level, "decor_props", ()):
        if kind != "sewer_pipe":
            continue
        walls = [(ox, oy) for ox, oy in ((0, 1), (0, -1), (1, 0), (-1, 0))
                 if level.tile(tx + ox, ty + oy) == WALL
                 and level.tile(tx - ox, ty - oy) != WALL
                 and level.tile(tx - ox, ty - oy) not in SOLID]
        if not walls:
            problems.append((RULE_PIPE_ALIGNMENT,
                             f"pipe at {(tx, ty)} is not against an open wall face"))

    # 10. Sewer sludge: walkable, sight-passing muck that only ever appears
    # on ordinary sewers floors (never on the boss arena or another region).
    sludge_tiles = [(tx, ty)
                    for ty in range(level.h) for tx in range(level.w)
                    if level.tile(tx, ty) == SLUDGE]
    if sludge_tiles:
        if level.zone.key != "sewers":
            problems.append((RULE_SLUDGE,
                             f"{len(sludge_tiles)} sludge tiles outside the sewers"))
        if SLUDGE not in WALKABLE:
            problems.append((RULE_SLUDGE, "sludge is not walkable"))
        for tx, ty in sludge_tiles:
            if level.tile(tx, ty) in SOLID or level.blocks_sight(tx, ty):
                problems.append((RULE_SLUDGE,
                                 f"sludge at {(tx, ty)} blocks movement or sight"))
                break
    if (level.zone.key == "sewers" and not getattr(level, "boss_floor", False)
            and not sludge_tiles):
        problems.append((RULE_SLUDGE, "sewer floor has no sludge tiles"))
    return problems


# ---------------------------------------------------------------------------
# PNG map rendering
# ---------------------------------------------------------------------------
_TILE_COLORS = {
    WALL: (40, 38, 34),
    DOOR: (150, 96, 48),
    STAIRS: (60, 192, 112),
    PILLAR: (128, 128, 132),
    RUBBLE: (96, 96, 100),
    LAVA: (188, 74, 34),
    CHASM: (16, 17, 24),
    STATUE: (176, 176, 184),
    # Mean of the four olive/yellow-green sludge variants (see renderer3d).
    SLUDGE: (124, 128, 50),
}


def _floor_color(level, tx: int, ty: int) -> tuple[int, int, int]:
    zone = level.zone
    base = zone.floor if (tx + ty) % 2 else zone.floor_alt
    color = tuple(max(0, min(255, int(v * 1.08 + 18))) for v in base)
    return color  # type: ignore[return-value]


def _water_color(level) -> tuple[int, int, int]:
    zone = level.zone
    base = zone.water
    return tuple(min(255, int(v * 1.5 + 25)) for v in base)  # type: ignore[return-value]


def render_map(level, seed: int, path: Path) -> None:
    width = level.w * TILE_PX
    height = level.h * TILE_PX
    image = Image.new("RGB", (width + LEGEND_W, height), (12, 12, 16))
    draw = ImageDraw.Draw(image)
    water = _water_color(level)
    for ty in range(level.h):
        for tx in range(level.w):
            tile = level.tile(tx, ty)
            if tile == FLOOR:
                color = _floor_color(level, tx, ty)
            elif tile == WATER:
                color = water
            else:
                color = _TILE_COLORS.get(tile, _floor_color(level, tx, ty))
            x0, y0 = tx * TILE_PX, ty * TILE_PX
            draw.rectangle((x0, y0, x0 + TILE_PX - 1, y0 + TILE_PX - 1),
                           fill=color)
    # Decor and objects overlay
    for tx, ty in getattr(level, "solid_props", ()):
        draw.rectangle((tx * TILE_PX + 1, ty * TILE_PX + 1,
                        tx * TILE_PX + TILE_PX - 2, ty * TILE_PX + TILE_PX - 2),
                       fill=SOLID_DECOR_COLOR)
    # Pipe direction marker: a small cyan square near the wall side.  The
    # renderer places the pipe against this wall; the AI audit reads the
    # offset of this marker and checks the tile toward it is a wall.
    for tx, ty, _mesh_key, kind, _glow in getattr(level, "decor_props", ()):
        if kind != "sewer_pipe":
            continue
        walls = [(ox, oy) for ox, oy in ((0, 1), (0, -1), (1, 0), (-1, 0))
                 if level.tile(tx + ox, ty + oy) == WALL
                 and level.tile(tx - ox, ty - oy) != WALL
                 and level.tile(tx - ox, ty - oy) not in SOLID]
        ox, oy = walls[0] if walls else (0, 1)
        cx = tx * TILE_PX + TILE_PX // 2 + ox * 4
        cy = ty * TILE_PX + TILE_PX // 2 + oy * 4
        draw.rectangle((cx - 1, cy - 1, cx + 1, cy + 1), fill=PIPE_DIR_COLOR)
    for veg in getattr(level, "vegetation", ()):
        if veg.charred:
            continue
        x0, y0 = veg.tx * TILE_PX + 3, veg.ty * TILE_PX + 3
        draw.rectangle((x0, y0, x0 + 5, y0 + 5), fill=GRASS_COLOR)
    for tx, ty, *_rest in getattr(level, "barricades", ()):
        draw.rectangle((tx * TILE_PX + 2, ty * TILE_PX + 2,
                        tx * TILE_PX + TILE_PX - 3, ty * TILE_PX + TILE_PX - 3),
                       fill=BARRICADE_COLOR)
    for trap in level.traps:
        tx, ty = _tile_of(trap.x, trap.y)
        cx, cy = tx * TILE_PX + TILE_PX // 2, ty * TILE_PX + TILE_PX // 2
        draw.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=TRAP_COLOR)
    for chest in level.chests:
        tx, ty = _tile_of(chest.x, chest.y)
        color = (DIAMOND_CHEST_COLOR if getattr(chest, "diamond_locked", False)
                 else CHEST_COLOR)
        draw.rectangle((tx * TILE_PX + 2, ty * TILE_PX + 2,
                        tx * TILE_PX + TILE_PX - 3, ty * TILE_PX + TILE_PX - 3),
                       fill=color)
    for pile in level.bone_piles:
        tx, ty = _tile_of(pile.x, pile.y)
        cx, cy = tx * TILE_PX + TILE_PX // 2, ty * TILE_PX + TILE_PX // 2
        draw.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=BONE_PILE_COLOR)
    for item in level.items:
        tx, ty = _tile_of(item.x, item.y)
        cx, cy = tx * TILE_PX + TILE_PX // 2, ty * TILE_PX + TILE_PX // 2
        draw.rectangle((cx - 1, cy - 1, cx + 1, cy + 1), fill=ITEM_COLOR)
    # Enemy markers (magenta) and the shop layout markers.
    for entity in getattr(level, "entities", ()):
        if not getattr(entity, "alive", True):
            continue
        if getattr(entity, "is_player", False):
            continue
        if getattr(entity, "team", "") != "enemy":
            continue
        tx, ty = _tile_of(entity.x, entity.y)
        cx, cy = tx * TILE_PX + TILE_PX // 2, ty * TILE_PX + TILE_PX // 2
        draw.rectangle((cx - 2, cy - 2, cx + 2, cy + 2), fill=ENEMY_COLOR)
    shop = getattr(level, "shop", None)
    shop_room = getattr(level, "shop_room", None)
    if shop is not None and shop_room is not None:
        x0, y0 = shop_room.x * TILE_PX, shop_room.y * TILE_PX
        x1 = (shop_room.x + shop_room.w) * TILE_PX - 1
        y1 = (shop_room.y + shop_room.h) * TILE_PX - 1
        draw.rectangle((x0, y0, x1, y1), outline=SHOP_ROOM_COLOR, width=1)
        kx, ky = shop["keeper"]
        ktx, kty = int(kx // TILE), int(ky // TILE)
        draw.rectangle((ktx * TILE_PX + 3, kty * TILE_PX + 3,
                        ktx * TILE_PX + TILE_PX - 4,
                        kty * TILE_PX + TILE_PX - 4), fill=SHOP_KEEPER_COLOR)
        for entry in shop.get("stock", ()):
            if entry.get("sold"):
                continue
            stx, sty = int(entry["x"] // TILE), int(entry["y"] // TILE)
            draw.ellipse((stx * TILE_PX + 3, sty * TILE_PX + 3,
                          stx * TILE_PX + TILE_PX - 4,
                          sty * TILE_PX + TILE_PX - 4), fill=SHOP_WARE_COLOR)
    dx, dy = _tile_of(*level.stairs)
    draw.rectangle((dx * TILE_PX + 3, dy * TILE_PX + 3,
                    dx * TILE_PX + TILE_PX - 4, dy * TILE_PX + TILE_PX - 4),
                   fill=STAIRS_DOWN_COLOR)
    sx, sy = _tile_of(*level.stairs_up)
    draw.rectangle((sx * TILE_PX + 1, sy * TILE_PX + 1,
                    sx * TILE_PX + TILE_PX - 2, sy * TILE_PX + TILE_PX - 2),
                   outline=STAIRS_UP_COLOR, width=2)
    px, py = _tile_of(*level.start)
    draw.ellipse((px * TILE_PX + 2, py * TILE_PX + 2,
                  px * TILE_PX + TILE_PX - 3, py * TILE_PX + TILE_PX - 3),
                 outline=START_COLOR, width=2)

    # Legend panel (same 300 px width as the SPD analysis export)
    lx = width + 10
    draw.text((lx, 10), "Shattered Baldurs' Dungeon", fill=(240, 232, 214))
    draw.text((lx, 28), f"Seed: {seed}   Depth: {level.floor:02d}", fill=(220, 220, 220))
    draw.text((lx, 44), f"Zone: {level.zone.name}", fill=(220, 220, 220))
    entries = (
        (_TILE_COLORS[WALL], "Fal"),
        (_floor_color(level, 0, 0), "Padlo"),
        (water, "Viz"),
        (_TILE_COLORS[LAVA], "Lava"),
        (_TILE_COLORS[CHASM], "Szakadek"),
        (_TILE_COLORS[DOOR], "Ajto"),
        (_TILE_COLORS[STAIRS], "Lepcso"),
        (_TILE_COLORS[PILLAR], "Oszlop"),
        (_TILE_COLORS[STATUE], "Szobor"),
        (_TILE_COLORS[SLUDGE], "Trutyi"),
        (SOLID_DECOR_COLOR, "Szilard dekor"),
        (TRAP_COLOR, "Csapda"),
        (CHEST_COLOR, "Lada"),
        (BONE_PILE_COLOR, "Csonthalom"),
        (ITEM_COLOR, "Targy"),
        (GRASS_COLOR, "Fu"),
        (ENEMY_COLOR, "Ellenseg"),
        (SHOP_KEEPER_COLOR, "Boltos"),
        (SHOP_WARE_COLOR, "Aru"),
        (SHOP_ROOM_COLOR, "Bolt szoba"),
        (PIPE_DIR_COLOR, "Cso fal iranya"),
        (STAIRS_DOWN_COLOR, "Lejarat"),
        (START_COLOR, "Jatekos / fel-lepcso"),
    )
    y = 60
    for color, label in entries:
        draw.rectangle((lx, y, lx + 12, y + 10), fill=color, outline=(90, 90, 96))
        draw.text((lx + 20, y), label, fill=(225, 225, 225))
        y += 19
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG")


# ---------------------------------------------------------------------------
# Worker
# ---------------------------------------------------------------------------
def audit_seed(args: tuple[int, str, bool, bool]) -> dict:
    seed, output_root, write_images, reuse_existing = args
    result = {
        "seed": seed, "floors": 0, "violations": [],
        "sewer_metrics": [], "images_present": 0,
        "images_rendered": 0, "error": None,
    }
    try:
        generator = DungeonGenerator(seed)
        out_dir = Path(output_root) / str(seed)
        if write_images:
            out_dir.mkdir(parents=True, exist_ok=True)
        for floor in range(1, MAX_FLOOR + 1):
            level = generator.generate(floor)
            result["floors"] += 1
            metric = None
            if level.zone.key == "sewers" and not getattr(level, "boss_floor", False):
                metric = _sewer_metrics(level)
                result["sewer_metrics"].append(metric)
            for rule, detail in audit_level(level, metric):
                result["violations"].append(
                    {"seed": seed, "floor": floor,
                     "rule": rule, "detail": detail})
            if write_images:
                image_path = out_dir / f"depth_{floor:02d}.png"
                if not (reuse_existing and image_path.is_file()
                        and image_path.stat().st_size > 0):
                    render_map(level, seed, image_path)
                    result["images_rendered"] += 1
                result["images_present"] += 1
    except Exception as exc:  # pragma: no cover - report worker failure
        result["error"] = f"{exc}\n{traceback.format_exc()}"
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=1000,
                        help="how many seeds to run (default 1000)")
    parser.add_argument("--start", type=int, default=1,
                        help="first seed number (default 1)")
    parser.add_argument("--workers", type=int, default=max(1, min(12, (os.cpu_count() or 2) - 2)),
                        help="parallel worker processes")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT),
                        help="PNG export root (<output>/<seed>/depth_XX.png)")
    parser.add_argument("--report", default=str(DEFAULT_REPORT),
                        help="summary report path")
    parser.add_argument("--no-images", action="store_true",
                        help="audit only, skip PNG export")
    parser.add_argument("--reuse-existing", action="store_true",
                        help="keep existing non-empty depth PNGs, render missing only")
    args = parser.parse_args(argv)

    seeds = list(range(args.start, args.start + args.seeds))
    output_root = Path(args.output)
    write_images = not args.no_images
    if write_images:
        output_root.mkdir(parents=True, exist_ok=True)
    started = time.time()
    results: list[dict] = []
    tasks = [(seed, str(output_root), write_images, args.reuse_existing)
             for seed in seeds]
    if args.workers <= 1:
        for index, task in enumerate(tasks, 1):
            results.append(audit_seed(task))
            if index % 25 == 0 or index == len(tasks):
                print(f"[audit] {index}/{len(tasks)} seeds", flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(audit_seed, task): task[0] for task in tasks}
            done = 0
            for future in as_completed(futures):
                results.append(future.result())
                done += 1
                if done % 25 == 0 or done == len(tasks):
                    print(f"[audit] {done}/{len(tasks)} seeds "
                          f"({time.time() - started:.1f}s)", flush=True)
    results.sort(key=lambda row: row["seed"])
    violations = [v for row in results for v in row["violations"]]
    errors = [row for row in results if row["error"]]
    floors = sum(row["floors"] for row in results)
    images_present = sum(row["images_present"] for row in results)
    images_rendered = sum(row["images_rendered"] for row in results)
    sewers = [m for row in results for m in row["sewer_metrics"]]
    elapsed = time.time() - started
    by_rule: dict[str, int] = {}
    for violation in violations:
        by_rule[violation["rule"]] = by_rule.get(violation["rule"], 0) + 1
    summary: dict = {
        "seeds": len(seeds),
        "seed_range": [seeds[0], seeds[-1]] if seeds else [],
        "floors_generated": floors,
        "images_written": images_present if write_images else 0,
        "images_rendered": images_rendered,
        "output_root": str(output_root) if write_images else "",
        "violations_total": len(violations),
        "violations_by_rule": by_rule,
        "violations": violations,
        "worker_errors": [{"seed": row["seed"], "error": row["error"]} for row in errors],
        "elapsed_seconds": round(elapsed, 2),
    }
    if sewers:
        summary["sewer_metrics"] = {
            "floors": len(sewers),
            "mean_room_area": round(sum(m["mean_room_area"] for m in sewers) / len(sewers), 2),
            "mean_corridor_share": round(sum(m["corridor_share"] for m in sewers) / len(sewers), 4),
            "mean_max_straight_corridor": round(
                sum(m["max_straight_corridor"] for m in sewers) / len(sewers), 2),
            "mean_junctions": round(sum(m["junctions"] for m in sewers) / len(sewers), 2),
            "min_room_area": min(m["mean_room_area"] for m in sewers),
            "max_corridor_share": max(m["corridor_share"] for m in sewers),
        }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                           encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("violations", "worker_errors")},
                     indent=2, ensure_ascii=False), flush=True)
    if violations:
        print(f"VIOLATIONS: {len(violations)}")
        for violation in violations[:60]:
            print(f"  seed={violation['seed']} floor={violation['floor']} "
                  f"rule={violation['rule']}: {violation['detail']}")
    if errors:
        print(f"WORKER ERRORS: {len(errors)}")
        for row in errors[:5]:
            print(f"  seed={row['seed']}: {row['error']}")
    return 0 if not violations and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
