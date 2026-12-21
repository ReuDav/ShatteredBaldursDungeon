"""AI image audit for the 1000-seed ``<seed>/depth_XX.png`` export.

The pipeline is a structured heuristic vision analyzer (local, no network):
for every exported depth map it

* reads the PNG pixels and recovers the tile grid from the shared colour
  palette (base terrain classes + overlay markers),
* cross-checks the recovered tile grid and every overlay marker against the
  deterministic generator state of that seed/floor (a structured second
  opinion, like a VLM verifier with ground-truth metadata),
* validates the visual rules requested for this milestone:

  - sewer pipe wall alignment (direction marker points at a wall tile),
  - corridor / open-space ratio and water / grass presence on corridor tiles,
  - 1-tile-wide L-shaped water bridge rooms surrounded by chasm, and their
    walkability from the start marker to the down-stairs,
  - enemy distribution inside rooms vs. corridors / open spaces,
  - shop layout (wares only on the room edge, never forbidden goods),
  - forbidden trap-on-fluid, decoration-on-door and bone-pile-per-room cases.

It also writes the structured rule audit (``audit_1000_seeds.audit_level``)
into the same report, so image and data findings are compared side by side.

Usage::

    python helper/ai_audit_1000_seeds.py --seeds 1000 --workers 12
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import traceback
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELPER = Path(__file__).resolve().parent
for path in (str(ROOT), str(HELPER)):
    if path not in sys.path:
        sys.path.insert(0, path)

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import audit_1000_seeds as base  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.world import (  # noqa: E402
    CHASM, DOOR, FLOOR, LAVA, PILLAR, RUBBLE, SLUDGE, SOLID, STAIRS, STATUE,
    WATER, WALL,
)
from game.data.items import item_base_price  # noqa: E402
from game.data.zones import zone_for  # noqa: E402

TILE_PX = base.TILE_PX
LEGEND_W = base.LEGEND_W
DEFAULT_ROOT = ROOT / "sbd_analysis_output" / "maps"
DEFAULT_REPORT = ROOT / "sbd_analysis_output" / "ai_audit_report.json"
DEFAULT_EVIDENCE = ROOT / "sbd_analysis_output" / "ai_evidence"
MAX_FLOOR = 26

# Marker palette shared with the map renderer.
MARKERS: dict[str, tuple[int, int, int]] = {
    "solid_decor": base.SOLID_DECOR_COLOR,
    "pipe_dir": base.PIPE_DIR_COLOR,
    "grass": base.GRASS_COLOR,
    "enemy": base.ENEMY_COLOR,
    "shop_keeper": base.SHOP_KEEPER_COLOR,
    "shop_ware": base.SHOP_WARE_COLOR,
    "shop_room": base.SHOP_ROOM_COLOR,
    "barricade": base.BARRICADE_COLOR,
    "trap": base.TRAP_COLOR,
    "chest": base.CHEST_COLOR,
    "diamond_chest": base.DIAMOND_CHEST_COLOR,
    "bone_pile": base.BONE_PILE_COLOR,
    "item": base.ITEM_COLOR,
    "stairs_up": base.STAIRS_UP_COLOR,
    "stairs_down": base.STAIRS_DOWN_COLOR,
    "start": base.START_COLOR,
}

# Base terrain classes used by the map renderer.
CLASS_NAMES = (
    "WALL", "FLOOR", "WATER", "CHASM", "DOOR", "STAIRS", "LAVA",
    "PILLAR", "RUBBLE", "STATUE",
)
_TILE_TO_CLASS = {
    WALL: "WALL", FLOOR: "FLOOR", WATER: "WATER", CHASM: "CHASM",
    DOOR: "DOOR", STAIRS: "STAIRS", LAVA: "LAVA", PILLAR: "PILLAR",
    RUBBLE: "RUBBLE", STATUE: "STATUE", SLUDGE: "SLUDGE",
}


def _zone_palette(zone):
    def scaled(base_color, factor, offset):
        return tuple(max(0, min(255, int(v * factor + offset)))
                     for v in base_color)

    water = tuple(min(255, int(v * 1.5 + 25)) for v in zone.water)
    floor_a = scaled(zone.floor, 1.08, 18)
    floor_b = scaled(zone.floor_alt, 1.08, 18)
    colors = [
        base._TILE_COLORS[WALL], base._TILE_COLORS[CHASM],
        base._TILE_COLORS[DOOR], base._TILE_COLORS[STAIRS],
        base._TILE_COLORS[PILLAR], base._TILE_COLORS[RUBBLE],
        base._TILE_COLORS[LAVA], base._TILE_COLORS[STATUE],
        base._TILE_COLORS[SLUDGE],
    ]
    labels = ["WALL", "CHASM", "DOOR", "STAIRS", "PILLAR", "RUBBLE",
              "LAVA", "STATUE", "SLUDGE"]
    for color, label in ((floor_a, "FLOOR"), (floor_b, "FLOOR"),
                         (water, "WATER")):
        colors.append(color)
        labels.append(label)
    return np.array(colors, dtype=np.int16), labels


def read_map_image(path: Path, zone):
    """Recover the tile class grid and overlay marker tiles from one PNG."""
    image = np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)
    height, width = image.shape[:2]
    gw = (width - LEGEND_W) // TILE_PX
    gh = height // TILE_PX
    if gw <= 0 or gh <= 0:
        raise ValueError(f"unexpected image size {width}x{height}")
    crop = image[:gh * TILE_PX, :gw * TILE_PX]
    blocks = crop.reshape(gh, TILE_PX, gw, TILE_PX, 3)
    packed = ((blocks[..., 0].astype(np.int32) << 16)
              | (blocks[..., 1].astype(np.int32) << 8)
              | blocks[..., 2].astype(np.int32))
    marker_masks = {}
    marker_counts = {}
    marker_any = np.zeros(packed.shape, dtype=bool)
    for name, rgb in MARKERS.items():
        code = (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]
        mask = packed == code
        marker_masks[name] = mask
        marker_counts[name] = mask.sum(axis=(1, 3))
        marker_any |= mask
    keep = ~marker_any
    summed = np.where(keep[..., None], blocks, 0).sum(axis=(1, 3), dtype=np.int32)
    counts = keep.sum(axis=(1, 3))
    full = blocks.sum(axis=(1, 3), dtype=np.int32)
    total = TILE_PX * TILE_PX
    mean = np.where(counts[..., None] > 0,
                    summed / np.maximum(counts[..., None], 1),
                    full / total)
    palette, labels = _zone_palette(zone)
    dist = ((mean[:, :, None, :] - palette[None, None, :, :]) ** 2).sum(axis=-1)
    idx = dist.argmin(axis=-1)
    classes = np.array(labels, dtype=object)[idx]
    return classes, marker_counts, marker_masks


def _walkable_image(classes, marker_counts):
    """Walkable tiles straight from the image (water, lava, doors are open)."""
    # Lava hurts the hero but stays walkable, exactly like the generator's
    # reachability rule (it never seals a room or a bridge route).
    walk = np.isin(classes, ("FLOOR", "WATER", "LAVA", "SLUDGE", "STAIRS",
                             "DOOR"))
    blocked_marker = ((marker_counts["solid_decor"] > 0)
                      | (marker_counts["barricade"] > 0))
    walk &= ~blocked_marker
    return walk


def _bfs_reachable(walk, start):
    gh, gw = walk.shape
    if start is None or not walk[start[1], start[0]]:
        return set()
    seen = {start}
    queue = deque([start])
    while queue:
        tx, ty = queue.popleft()
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = tx + ox, ty + oy
            if not (0 <= nx < gw and 0 <= ny < gh):
                continue
            if (nx, ny) in seen or not walk[ny, nx]:
                continue
            seen.add((nx, ny))
            queue.append((nx, ny))
    return seen


def detect_l_bridges(classes, room=None):
    """Detect 1-tile-wide L-shaped water strips surrounded by chasm.

    When ``room`` is given, water is analysed only inside that room, so a
    bridge strip that touches corridor water at an opening still forms its
    own 1-tile-wide L component.
    """
    gh, gw = classes.shape
    water = classes == "WATER"
    if room is not None:
        for ty in range(gh):
            for tx in range(gw):
                if water[ty, tx] and not room.contains(tx, ty):
                    water[ty, tx] = False
    seen = np.zeros_like(water, dtype=bool)
    bridges = []
    for ty in range(gh):
        for tx in range(gw):
            if not water[ty, tx] or seen[ty, tx]:
                continue
            comp = []
            queue = deque([(tx, ty)])
            seen[ty, tx] = True
            while queue:
                cx, cy = queue.popleft()
                comp.append((cx, cy))
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + ox, cy + oy
                    if not (0 <= nx < gw and 0 <= ny < gh):
                        continue
                    if water[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        queue.append((nx, ny))
            if len(comp) < 4:
                continue
            comp_set = set(comp)
            # Thin: no 2x2 water block and every tile has <= 2 water neighbours.
            thick = False
            for cx, cy in comp:
                if sum(1 for ox, oy in ((1, 0), (0, 1))
                       if (cx + ox, cy + oy) in comp_set) == 1 and \
                        (cx + 1, cy + 1) in comp_set and \
                        (cx, cy + 1) in comp_set and (cx + 1, cy) in comp_set:
                    thick = True
                    break
                degree = sum(1 for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                             if (cx + ox, cy + oy) in comp_set)
                if degree > 2:
                    thick = True
                    break
            if thick:
                continue
            # Trace the strip from one endpoint: it must contain both a
            # horizontal and a vertical segment (an L turn).
            ends = [cell for cell in comp
                    if sum(1 for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                           if (cell[0] + ox, cell[1] + oy) in comp_set) == 1]
            if not ends:
                continue
            path = [ends[0]]
            previous = None
            while True:
                current = path[-1]
                nxt = [cell for cell in comp
                       if cell != previous
                       and abs(cell[0] - current[0]) + abs(cell[1] - current[1]) == 1]
                if not nxt or len(path) > len(comp):
                    break
                previous = current
                path.append(nxt[0])
            horiz = any(path[i + 1][0] != path[i][0] for i in range(len(path) - 1))
            vert = any(path[i + 1][1] != path[i][1] for i in range(len(path) - 1))
            if not (horiz and vert):
                continue
            # Surrounded by chasm: walls on the outside of the wall-hugging
            # strip are allowed, door/floor only at the two strip ends.
            boundary = 0
            void = 0
            chasm_n = 0
            floor_n = 0
            for cx, cy in comp:
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + ox, cy + oy
                    if not (0 <= nx < gw and 0 <= ny < gh):
                        continue
                    if (nx, ny) in comp_set:
                        continue
                    boundary += 1
                    if classes[ny, nx] == "CHASM":
                        chasm_n += 1
                    if classes[ny, nx] in ("FLOOR", "STAIRS", "DOOR"):
                        floor_n += 1
                    if classes[ny, nx] in ("CHASM", "WALL", "DOOR"):
                        void += 1
            if boundary == 0 or void / boundary < 0.5:
                continue
            if chasm_n < max(1, int(0.6 * len(comp))) or floor_n > 6:
                continue
            bridges.append(comp)
    return bridges


def _tile_crops(level) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Bounded crop boxes (tile coords) for the visual evidence sheets."""
    crops: list[tuple[str, tuple[int, int, int, int]]] = []

    def add(label, tiles, margin=1, max_w=9, max_h=7):
        if not tiles:
            return
        xs = [t[0] for t in tiles]
        ys = [t[1] for t in tiles]
        x0 = max(0, min(xs) - margin)
        y0 = max(0, min(ys) - margin)
        x1 = min(level.w, max(xs) + margin + 1)
        y1 = min(level.h, max(ys) + margin + 1)
        x1 = min(x1, x0 + max_w)
        y1 = min(y1, y0 + max_h)
        crops.append((label, (x0, y0, x1, y1)))

    pipes = [(tx, ty) for tx, ty, _m, kind, _g
             in getattr(level, "decor_props", ()) if kind == "sewer_pipe"]
    add("pipe", pipes)
    shop_room = getattr(level, "shop_room", None)
    if shop_room is not None and getattr(level, "shop", None) is not None:
        add("shop", [(shop_room.x, shop_room.y),
                     (shop_room.x + shop_room.w - 1,
                      shop_room.y + shop_room.h - 1)],
            margin=1, max_w=12, max_h=10)
    bridge = getattr(level, "special_rooms", {}).get("water_bridge")
    if bridge is not None:
        add("l_bridge", [(bridge.x, bridge.y),
                         (bridge.x + bridge.w - 1, bridge.y + bridge.h - 1)],
            margin=1, max_w=12, max_h=10)
    doors = [(tx, ty) for ty in range(level.h) for tx in range(level.w)
             if level.tile(tx, ty) == DOOR]
    add("door1", doors[:1])
    if len(doors) > 1:
        add("door2", doors[1:2])
    sx, sy = int(level.stairs[0] // TILE), int(level.stairs[1] // TILE)
    add("stairs", [(sx, sy)], margin=2, max_w=5, max_h=5)
    fluid = []
    for trap in level.traps:
        tx, ty = int(trap.x // TILE), int(trap.y // TILE)
        if level.tile(tx, ty) in (WATER, LAVA, CHASM, SLUDGE):
            fluid.append((tx, ty))
    add("trap_fluid", fluid)
    return crops


# ---------------------------------------------------------------------------
# One seed
# ---------------------------------------------------------------------------
def audit_seed(args: tuple[int, str, str]) -> dict:
    seed, root_text, evidence_text = args
    root = Path(root_text)
    ev_dir = Path(evidence_text) if evidence_text else None
    summary = {
        "seed": seed, "images": 0, "image_errors": [], "tile_mismatches": 0,
        "pipe_checked": 0, "pipe_misaligned": 0,
        "l_bridges_image": 0, "l_bridges_valid": 0,
        "l_bridges_expected": 0, "l_bridge_mismatch": 0,
        "l_bridge_extra_candidates": 0,
        "enemy_total": 0, "enemy_corridor": 0, "enemy_image_mismatch": 0,
        "grass_floors": 0, "water_floors": 0, "corridor_water_tiles": 0,
        "corridor_grass_tiles": 0, "sewer_corridor_floors": 0,
        "corridor_share_sum": 0.0, "corridor_share_max": 0.0,
        "shop_floors": 0, "shop_wares": 0, "shop_edge_violations": 0,
        "shop_forbidden": 0, "shop_price_violations": 0,
        "trap_fluid": 0, "door_decor": 0, "bone_room": 0,
        "marker_mismatches": 0, "violations": [],
        "file_manifest": [], "evidence_files": [], "failed_floors": [],
        "crops": 0,
    }
    details: list[str] = []
    thumbs: list[tuple[int, Image.Image]] = []
    crops: list[tuple[str, Image.Image]] = []
    try:
        generator = DungeonGenerator(seed)
        for floor in range(1, MAX_FLOOR + 1):
            level = generator.generate(floor)
            zone = zone_for(floor)
            image_path = root / str(seed) / f"depth_{floor:02d}.png"
            if not image_path.is_file():
                summary["image_errors"].append(f"floor {floor}: missing image")
                summary["file_manifest"].append({
                    "seed": seed, "floor": floor, "path": str(image_path),
                    "sha256": None, "bytes": 0, "processed": False,
                    "contact_sheet": None, "feature_sheet": None})
                continue
            raw_bytes = image_path.read_bytes()
            manifest_entry = {
                "seed": seed, "floor": floor, "path": str(image_path),
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "bytes": len(raw_bytes), "processed": False,
                "contact_sheet": None, "feature_sheet": None,
            }
            summary["file_manifest"].append(manifest_entry)
            try:
                classes, marker_counts, marker_masks = read_map_image(
                    image_path, zone)
            except Exception as exc:  # pragma: no cover - corrupt export
                summary["image_errors"].append(f"floor {floor}: {exc}")
                continue
            summary["images"] += 1
            manifest_entry["processed"] = True
            if ev_dir is not None:
                img = Image.open(image_path).convert("RGB")
                thumb_w = 168
                thumb = img.resize((thumb_w, max(1, int(
                    img.height * thumb_w / img.width))))
                thumbs.append((floor, thumb))
                for label, (x0, y0, x1, y1) in _tile_crops(level):
                    crops.append((
                        f"d{floor:02d} {label}",
                        img.crop((x0 * TILE_PX, y0 * TILE_PX,
                                  x1 * TILE_PX, y1 * TILE_PX))))
            snapshot = {key: summary[key] for key in (
                "tile_mismatches", "pipe_misaligned", "enemy_image_mismatch",
                "marker_mismatches", "shop_edge_violations", "shop_forbidden",
                "shop_price_violations", "trap_fluid", "door_decor",
                "bone_room", "l_bridge_mismatch")}
            viol_before = len(summary["violations"])
            gh, gw = classes.shape
            if gh != level.h or gw != level.w:
                summary["image_errors"].append(
                    f"floor {floor}: grid {gw}x{gh} != {level.w}x{level.h}")
                continue

            # 1. Image tile classes vs generator tiles.
            for ty in range(gh):
                for tx in range(gw):
                    expected = _TILE_TO_CLASS.get(level.tile(tx, ty), "FLOOR")
                    if classes[ty, tx] != expected:
                        summary["tile_mismatches"] += 1
                        if len(details) < 12:
                            details.append(
                                f"floor {floor} tile {(tx, ty)} image="
                                f"{classes[ty, tx]} expected={expected}")

            # 2. Pipe wall alignment from the cyan direction marker.
            pipes = [(tx, ty) for tx, ty, _mesh, kind, _g in
                     getattr(level, "decor_props", ())
                     if kind == "sewer_pipe"]
            for tx, ty in pipes:
                summary["pipe_checked"] += 1
                if marker_counts["pipe_dir"][ty, tx] <= 0:
                    summary["pipe_misaligned"] += 1
                    summary["marker_mismatches"] += 1
                    continue
                mask = marker_masks["pipe_dir"][ty, :, tx, :]
                ys, xs = np.nonzero(mask)
                if len(xs) == 0:
                    summary["pipe_misaligned"] += 1
                    continue
                dx_cm = float(xs.mean()) - (TILE_PX - 1) / 2.0
                dy_cm = float(ys.mean()) - (TILE_PX - 1) / 2.0
                if abs(dx_cm) >= abs(dy_cm):
                    ox, oy = (1 if dx_cm >= 0 else -1), 0
                else:
                    ox, oy = 0, (1 if dy_cm >= 0 else -1)
                nx, ny = tx + ox, ty + oy
                aligned = (0 <= nx < gw and 0 <= ny < gh
                           and classes[ny, nx] == "WALL")
                from game.render3d.decor_placement import wall_facing
                expected_dir = wall_facing(level, tx, ty)
                if not aligned or expected_dir != (ox, oy):
                    summary["pipe_misaligned"] += 1
                    if len(details) < 12:
                        details.append(
                            f"floor {floor} pipe {(tx, ty)} marker_dir="
                            f"{(ox, oy)} expected={expected_dir} aligned={aligned}")

            # 3. Corridor/open-area and water/grass metrics.
            room_tiles = {(tx, ty) for room in level.rooms
                          for ty in range(room.y, room.y + room.h)
                          for tx in range(room.x, room.x + room.w)}
            corridor_tiles = [(tx, ty) for ty in range(level.h)
                              for tx in range(level.w)
                              if level.tile(tx, ty) in (FLOOR, WATER, DOOR, STAIRS)
                              and (tx, ty) not in room_tiles]
            if zone.key == "sewers" and not getattr(level, "boss_floor", False):
                metrics = base._sewer_metrics(level)
                share = float(metrics["corridor_share"])
                summary["sewer_corridor_floors"] += 1
                summary["corridor_share_sum"] += share
                summary["corridor_share_max"] = max(
                    summary["corridor_share_max"], share)
                summary["corridor_water_tiles"] += sum(
                    1 for tx, ty in corridor_tiles
                    if classes[ty, tx] == "WATER")
                summary["corridor_grass_tiles"] += sum(
                    1 for tx, ty in corridor_tiles
                    if marker_counts["grass"][ty, tx] > 0)
            if np.any(classes == "WATER"):
                summary["water_floors"] += 1
            if np.any(marker_counts["grass"] > 0):
                summary["grass_floors"] += 1

            # 4. L-shaped water bridges from the image + walkability.  The
            # image detector finds thin L water strips surrounded by chasm;
            # the structured room mask separates the real bridge-room strip
            # from a small corridor-water corner that happens to look alike.
            bridge_room = getattr(level, "special_rooms", {}).get("water_bridge")
            if bridge_room is not None:
                bridges = detect_l_bridges(classes, bridge_room)
            else:
                bridges = []
                # Informational only: corridor water corners that look like
                # a small L are not bridge rooms and are not failures.
                summary["l_bridge_extra_candidates"] += len(
                    detect_l_bridges(classes))
            expected_bridge = bridge_room is not None
            summary["l_bridges_image"] += len(bridges)
            summary["l_bridges_expected"] += 1 if expected_bridge else 0
            if expected_bridge and not bridges:
                summary["l_bridge_mismatch"] += 1
            if bridges:
                walk = _walkable_image(classes, marker_counts)
                starts = np.argwhere(marker_counts["start"] > 0)
                stair_tiles = np.argwhere(marker_counts["stairs_down"] > 0)
                start = (int(starts[0][1]), int(starts[0][0])) if len(starts) else None
                reachable = _bfs_reachable(walk, start)
                valid_here = 0
                for comp in bridges:
                    stair_ok = any((int(tx), int(ty)) in reachable
                                   for ty, tx in stair_tiles)
                    bridge_ok = all((tx, ty) in reachable for tx, ty in comp)
                    if stair_ok and bridge_ok:
                        summary["l_bridges_valid"] += 1
                        valid_here += 1
                if expected_bridge and valid_here != len(bridges):
                    summary["l_bridge_mismatch"] += 1

            # 5. Enemy distribution (image markers vs generator entities).
            enemy_tiles_expected = [
                (int(e.x // TILE), int(e.y // TILE))
                for e in getattr(level, "entities", ())
                if getattr(e, "alive", True)
                and not getattr(e, "is_player", False)
                and getattr(e, "team", "") == "enemy"]
            enemy_marker_tiles = {
                (int(tx), int(ty))
                for ty, tx in np.argwhere(marker_counts["enemy"] > 0)}
            summary["enemy_total"] += len(enemy_tiles_expected)
            summary["enemy_corridor"] += sum(
                1 for tx, ty in enemy_tiles_expected
                if (tx, ty) not in room_tiles)
            # A boss stands on the hidden down-stairs tile of a boss floor;
            # the marker drawn on that tile covers the enemy dot, so ignore
            # tiles that carry a stair/start marker in the comparison.
            stair_overlay = {
                (int(tx), int(ty))
                for ty, tx in np.argwhere(
                    (marker_counts["stairs_down"] > 0)
                    | (marker_counts["stairs_up"] > 0)
                    | (marker_counts["start"] > 0))}
            if (enemy_marker_tiles - stair_overlay
                    != set(enemy_tiles_expected) - stair_overlay):
                summary["enemy_image_mismatch"] += 1
                summary["marker_mismatches"] += 1

            # 6. Shop layout from the image + generator stock.
            shop = getattr(level, "shop", None)
            shop_room = getattr(level, "shop_room", None)
            if shop is not None and shop_room is not None:
                summary["shop_floors"] += 1
                stock = shop.get("stock", ())
                summary["shop_wares"] += len(stock)
                outline = np.argwhere(marker_counts["shop_room"] > 0)
                if len(outline) == 0:
                    summary["shop_edge_violations"] += 1
                    summary["marker_mismatches"] += 1
                keeper = np.argwhere(marker_counts["shop_keeper"] > 0)
                if len(keeper) == 0:
                    summary["marker_mismatches"] += 1
                ware_tiles = {
                    (int(tx), int(ty))
                    for ty, tx in np.argwhere(marker_counts["shop_ware"] > 0)}
                for entry in stock:
                    key = entry.get("key", "")
                    if key in ("upgrade_scroll", "strength_potion"):
                        summary["shop_forbidden"] += 1
                    tx = int(entry["x"] // TILE)
                    ty = int(entry["y"] // TILE)
                    on_edge = (tx in (shop_room.x, shop_room.x + shop_room.w - 1)
                               or ty in (shop_room.y, shop_room.y + shop_room.h - 1))
                    if not on_edge or not shop_room.contains(tx, ty):
                        summary["shop_edge_violations"] += 1
                    expected_price = int(round(
                        item_base_price(key) * 5 * (floor // 5 + 1)))
                    if int(entry.get("price", 0)) != max(1, expected_price):
                        summary["shop_price_violations"] += 1
                    if not entry.get("sold") and (tx, ty) not in ware_tiles:
                        summary["marker_mismatches"] += 1
                capacity = (2 * (shop_room.w + shop_room.h) - 4)
                if len(stock) > capacity:
                    summary["shop_edge_violations"] += 1

            # 7. Forbidden trap / door decoration / bone-pile cases.
            for ty, tx in np.argwhere(marker_counts["trap"] > 0):
                if classes[ty, tx] in ("WATER", "LAVA", "CHASM"):
                    summary["trap_fluid"] += 1
                    if len(details) < 12:
                        details.append(
                            f"floor {floor} trap on {classes[ty, tx]} at {(int(tx), int(ty))}")
            protected = base._door_protected_tiles(level)
            # Match the generator rule exactly: solid props, barricades and
            # vegetation are decorations; chests, bone piles and traps have
            # their own rules and are not "decoration" on a door.
            decor_markers = ("solid_decor", "barricade", "grass")
            for name in decor_markers:
                for ty, tx in np.argwhere(marker_counts[name] > 0):
                    if (int(tx), int(ty)) in protected:
                        summary["door_decor"] += 1
                        if len(details) < 12:
                            details.append(
                                f"seed {seed} floor {floor} {name} at "
                                f"{(int(tx), int(ty))} is on/next to a door")
            pile_tiles = [(int(tx), int(ty))
                          for ty, tx in np.argwhere(marker_counts["bone_pile"] > 0)]
            for room in level.rooms:
                count = sum(1 for tx, ty in pile_tiles if room.contains(tx, ty))
                if count > 1:
                    summary["bone_room"] += 1
                    if len(details) < 12:
                        details.append(
                            f"floor {floor} room {(room.x, room.y)} has {count} "
                            "bone piles (image)")

            # 8. Structured rule audit for the same floor.
            for rule, detail in base.audit_level(level):
                summary["violations"].append(
                    f"floor {floor} {rule}: {detail}")

            # 9. Marker cross-check for solid decor and traps/chests/piles.
            # A marker is drawn only where a later overlay does not cover it
            # completely; skip tiles that carry a higher-priority marker.
            def covered(ty: int, tx: int, names) -> bool:
                return any(marker_counts[name][ty, tx] > 0 for name in names)

            for tx, ty, _mesh, kind, _g in getattr(level, "decor_props", ()):
                if kind == "sewer_pipe":
                    continue
                if marker_counts["solid_decor"][ty, tx] <= 0 and not covered(
                        ty, tx, ("pipe_dir", "grass", "barricade", "trap",
                                 "chest", "diamond_chest", "bone_pile", "item",
                                 "enemy", "shop_keeper", "shop_ware",
                                 "stairs_up", "start")):
                    summary["marker_mismatches"] += 1
            for trap in level.traps:
                tx, ty = int(trap.x / TILE), int(trap.y / TILE)
                if marker_counts["trap"][ty, tx] <= 0 and not covered(
                        ty, tx, ("chest", "diamond_chest", "bone_pile", "item",
                                 "enemy", "shop_keeper", "shop_ware",
                                 "stairs_up", "start")):
                    summary["marker_mismatches"] += 1
            for chest in level.chests:
                if getattr(chest, "consumed", False):
                    continue
                tx, ty = int(chest.x // TILE), int(chest.y // TILE)
                if (marker_counts["chest"][ty, tx] <= 0
                        and marker_counts["diamond_chest"][ty, tx] <= 0
                        and not covered(ty, tx, ("enemy", "shop_keeper",
                                                 "shop_ware", "shop_room"))):
                    summary["marker_mismatches"] += 1
            for pile in level.bone_piles:
                tx, ty = int(pile.x / TILE), int(pile.y / TILE)
                if marker_counts["bone_pile"][ty, tx] <= 0 and not covered(
                        ty, tx, ("enemy", "shop_keeper", "shop_ware",
                                 "stairs_up", "start")):
                    summary["marker_mismatches"] += 1
            for veg in getattr(level, "vegetation", ()):
                if getattr(veg, "charred", False):
                    continue
                if marker_counts["grass"][veg.ty, veg.tx] <= 0 and not covered(
                        veg.ty, veg.tx, ("solid_decor", "pipe_dir", "barricade",
                                         "trap", "chest", "diamond_chest",
                                         "bone_pile", "item", "enemy",
                                         "shop_keeper", "shop_ware",
                                         "stairs_up", "start")):
                    summary["marker_mismatches"] += 1

            # 10. Record a failed seed/depth and save side-by-side evidence
            # (the exported PNG plus a fresh expected map) for review.
            reasons = [key for key, before in snapshot.items()
                       if summary[key] > before]
            if len(summary["violations"]) > viol_before:
                reasons.append("structured_rule_violation")
            if reasons:
                summary["failed_floors"].append(
                    {"floor": floor, "reasons": reasons})
                if ev_dir is not None:
                    fail_dir = ev_dir / "failures" / f"seed_{seed:04d}"
                    fail_dir.mkdir(parents=True, exist_ok=True)
                    src = Image.open(image_path).convert("RGB")
                    src.save(fail_dir / f"depth_{floor:02d}_exported.png")
                    base.render_map(level, seed,
                                    fail_dir / f"depth_{floor:02d}_expected.png")
        if ev_dir is not None:
            seed_dir = ev_dir / "seeds" / f"{seed:04d}"
            seed_dir.mkdir(parents=True, exist_ok=True)
            # Contact sheet: every depth of the seed (26 thumbnails).
            cols = 13
            cell_w, cell_h = 176, 112
            rows = max(1, (len(thumbs) + cols - 1) // cols)
            sheet = Image.new("RGB", (cols * cell_w, rows * cell_h),
                              (12, 12, 16))
            draw = ImageDraw.Draw(sheet)
            for index, (floor, thumb) in enumerate(thumbs):
                cx = (index % cols) * cell_w + 4
                cy = (index // cols) * cell_h + 16
                sheet.paste(thumb, (cx, cy))
                draw.text((cx, cy - 13), f"seed {seed} depth {floor:02d}",
                          fill=(230, 230, 230))
            sheet_path = seed_dir / "contact_sheet.png"
            sheet.save(sheet_path)
            # Feature crops: pipes, shops, doors, stairs, L-bridges, traps.
            cols2, cell_w2, cell_h2 = 6, 184, 116
            capped = crops[:240]
            rows2 = max(1, (len(capped) + cols2 - 1) // cols2)
            fsheet = Image.new("RGB", (cols2 * cell_w2, rows2 * cell_h2),
                               (12, 12, 16))
            fdraw = ImageDraw.Draw(fsheet)
            for index, (label, crop_img) in enumerate(capped):
                crop_img.thumbnail((cell_w2 - 8, cell_h2 - 22))
                px = (index % cols2) * cell_w2 + 4
                py = (index // cols2) * cell_h2 + 16
                fsheet.paste(crop_img, (px, py))
                fdraw.text((px, py - 13), label[:28], fill=(230, 230, 230))
            fpath = seed_dir / "feature_crops.png"
            fsheet.save(fpath)
            summary["evidence_files"] = [str(sheet_path), str(fpath)]
            summary["crops"] = len(crops)
            for entry in summary["file_manifest"]:
                if entry["processed"]:
                    entry["contact_sheet"] = str(sheet_path)
                    entry["feature_sheet"] = str(fpath)
    except Exception as exc:  # pragma: no cover - worker failure
        summary["image_errors"].append(f"{exc}\n{traceback.format_exc()}")
    summary["details"] = details
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=1000)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--root", default=str(DEFAULT_ROOT),
                        help="export root containing <seed>/depth_XX.png")
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--evidence-dir", default=str(DEFAULT_EVIDENCE),
                        help="contact sheets, feature crops and manifest root")
    parser.add_argument("--no-evidence", action="store_true",
                        help="skip the contact sheets, crops and manifest")
    parser.add_argument("--workers", type=int,
                        default=max(1, min(12, (os.cpu_count() or 2) - 2)))
    args = parser.parse_args(argv)

    seeds = list(range(args.start, args.start + args.seeds))
    evidence_text = "" if args.no_evidence else args.evidence_dir
    tasks = [(seed, args.root, evidence_text) for seed in seeds]
    started = time.time()
    rows: list[dict] = []
    if args.workers <= 1:
        for index, task in enumerate(tasks, 1):
            rows.append(audit_seed(task))
            if index % 25 == 0 or index == len(tasks):
                print(f"[ai-audit] {index}/{len(tasks)} seeds", flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(audit_seed, task): task[0] for task in tasks}
            done = 0
            for future in as_completed(futures):
                rows.append(future.result())
                done += 1
                if done % 25 == 0 or done == len(tasks):
                    print(f"[ai-audit] {done}/{len(tasks)} seeds "
                          f"({time.time() - started:.1f}s)", flush=True)
    rows.sort(key=lambda row: row["seed"])

    int_keys = (
        "images", "tile_mismatches", "pipe_checked", "pipe_misaligned",
        "l_bridges_image", "l_bridges_valid", "l_bridges_expected",
        "l_bridge_mismatch", "l_bridge_extra_candidates",
        "enemy_total", "enemy_corridor",
        "enemy_image_mismatch", "grass_floors", "water_floors",
        "corridor_water_tiles", "corridor_grass_tiles", "sewer_corridor_floors",
        "shop_floors", "shop_wares", "shop_edge_violations", "shop_forbidden",
        "shop_price_violations", "trap_fluid", "door_decor", "bone_room",
        "marker_mismatches",
    )
    totals = {key: sum(int(row[key]) for row in rows) for key in int_keys}
    share_sum = sum(float(row["corridor_share_sum"]) for row in rows)
    sewer_floors = max(1, totals["sewer_corridor_floors"])
    violations = [v for row in rows for v in row["violations"]]
    image_errors = [f"seed {row['seed']}: {err}"
                    for row in rows for err in row["image_errors"]]
    details = [f"seed {row['seed']}: {line}"
               for row in rows for line in row["details"]]
    manifest_entries = [entry for row in rows
                        for entry in row.get("file_manifest", ())]
    failed_depths = [
        {"seed": row["seed"], "floor": item["floor"],
         "reasons": item["reasons"]}
        for row in rows for item in row.get("failed_floors", ())]
    expected_images = len(seeds) * MAX_FLOOR
    processed_images = sum(1 for entry in manifest_entries
                           if entry.get("processed"))
    missing_entries = [entry for entry in manifest_entries
                       if not entry.get("processed")]
    evidence: dict = {}
    if evidence_text:
        evidence_root = Path(evidence_text)
        evidence_root.mkdir(parents=True, exist_ok=True)
        manifest_path = evidence_root / "manifest.json"
        manifest_log = evidence_root / "manifest.log"
        contact_sheets = sorted(
            path for row in rows
            for path in row.get("evidence_files", ())
            if path.endswith("contact_sheet.png"))
        feature_sheets = sorted(
            path for row in rows
            for path in row.get("evidence_files", ())
            if path.endswith("feature_crops.png"))
        manifest = {
            "seeds": seeds,
            "seed_range": [seeds[0], seeds[-1]] if seeds else [],
            "export_root": args.root,
            "images_expected": expected_images,
            "images_processed": processed_images,
            "coverage_ratio": round(processed_images / max(1, expected_images), 6),
            "missing_images": [entry["path"] for entry in missing_entries],
            "failed_depths": failed_depths,
            "contact_sheets": contact_sheets,
            "feature_crop_sheets": feature_sheets,
            "crop_count": sum(int(row.get("crops", 0)) for row in rows),
            "entries": manifest_entries,
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=1, ensure_ascii=False),
            encoding="utf-8")
        with manifest_log.open("w", encoding="utf-8") as handle:
            for entry in manifest_entries:
                status = "OK" if entry.get("processed") else "MISSING"
                handle.write(
                    f"{status} seed={entry['seed']} depth={entry['floor']:02d} "
                    f"sha256={entry.get('sha256') or '-'} "
                    f"bytes={entry.get('bytes', 0)} path={entry['path']}\n")
        manifest_digest = hashlib.sha256(
            manifest_path.read_bytes()).hexdigest()
        evidence = {
            "manifest_path": str(manifest_path),
            "manifest_log_path": str(manifest_log),
            "manifest_sha256": manifest_digest,
            "images_expected": expected_images,
            "images_processed": processed_images,
            "coverage_ratio": manifest["coverage_ratio"],
            "missing_images": len(missing_entries),
            "contact_sheets": len(contact_sheets),
            "feature_crop_sheets": len(feature_sheets),
            "feature_crops": manifest["crop_count"],
            "failed_depths": len(failed_depths),
            "failed_seeds": sorted({item["seed"] for item in failed_depths}),
            "rates": {
                "pipe_misaligned": round(
                    totals["pipe_misaligned"] / max(1, totals["pipe_checked"]), 6),
                "shop_layout_or_stock": round(
                    (totals["shop_edge_violations"] + totals["shop_forbidden"]
                     + totals["shop_price_violations"])
                    / max(1, totals["shop_floors"]), 6),
                "forbidden_trap_door_bone": round(
                    (totals["trap_fluid"] + totals["door_decor"]
                     + totals["bone_room"])
                    / max(1, totals["images"]), 6),
                "tile_mismatch": round(
                    totals["tile_mismatches"] / max(1, totals["images"]), 6),
            },
        }
    summary = {
        "evidence": evidence,
        "seeds": len(seeds),
        "seed_range": [seeds[0], seeds[-1]] if seeds else [],
        "images_analyzed": totals["images"],
        "pipeline": "local heuristic vision + deterministic generator cross-check",
        "totals": totals,
        "sewer_mean_corridor_share": round(share_sum / sewer_floors, 4),
        "sewer_max_corridor_share": round(
            max((float(row["corridor_share_max"]) for row in rows), default=0.0), 4),
        "enemy_corridor_share": round(
            totals["enemy_corridor"] / max(1, totals["enemy_total"]), 4),
        "images_with_water": totals["water_floors"],
        "images_with_grass": totals["grass_floors"],
        "l_bridges_all_valid": (totals["l_bridges_valid"]
                                == totals["l_bridges_image"]),
        "structured_rule_violations": len(violations),
        "failed_depths": failed_depths,
        "image_errors": image_errors,
        "sample_findings": details[:60],
        "violations": violations[:60],
        "elapsed_seconds": round(time.time() - started, 2),
        "per_seed": [
            {key: row[key] for key in ("seed", "images", "tile_mismatches",
                                       "pipe_misaligned", "l_bridges_image",
                                       "l_bridges_valid", "enemy_total",
                                       "enemy_corridor", "shop_wares",
                                       "marker_mismatches")}
            for row in rows
        ],
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                           encoding="utf-8")
    printable = {key: value for key, value in summary.items()
                 if key not in ("per_seed", "violations", "sample_findings",
                                "image_errors")}
    print(json.dumps(printable, indent=2, ensure_ascii=False), flush=True)
    if image_errors:
        print(f"IMAGE ERRORS: {len(image_errors)}")
        for line in image_errors[:10]:
            print("  " + line)
    if details:
        print(f"SAMPLE FINDINGS: {len(details)}")
        for line in details[:15]:
            print("  " + line)
    failed = bool(image_errors or violations or totals["pipe_misaligned"]
                  or totals["tile_mismatches"] or totals["shop_edge_violations"]
                  or totals["shop_forbidden"] or totals["shop_price_violations"]
                  or totals["trap_fluid"] or totals["door_decor"]
                  or totals["bone_room"] or totals["l_bridge_mismatch"]
                  or totals["marker_mismatches"] or totals["enemy_image_mismatch"]
                  or failed_depths or missing_entries)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
