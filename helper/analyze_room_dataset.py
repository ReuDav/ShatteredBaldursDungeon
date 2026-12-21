"""Room-type, area and openness analysis of the 1000-seed map export.

Reads every ``sbd_analysis_output/maps/<seed>/depth_XX.png`` image (1000 x 26),
recovers the 60x44 tile grid from the colour palette (same decoder as the
1000-seed AI audit), segments rooms from corridor tiles, classifies rooms and
corridor segments, and aggregates the results per region and per depth.

Usage::

    python helper/analyze_room_dataset.py --workers 12
    python helper/analyze_room_dataset.py --workers 4 --seeds 25 --report-dir docs/room_analysis_sample

Outputs (default ``docs/room_analysis``):
    report.json, categories_by_region.csv, categories_by_depth.csv,
    subtypes_by_region.csv, room_area_distribution.csv,
    floor_metrics_by_region.csv, floor_metrics_by_depth.csv,
    seed_examples.csv, README.md
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict, deque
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

DEFAULT_MAPS = ROOT / "sbd_analysis_output" / "maps"
DEFAULT_REPORT_DIR = ROOT / "docs" / "room_analysis"
MAX_FLOOR = 26
MAP_TILES = 60 * 44
INTERIOR_TILES = 58 * 42
BOSS_FLOORS = {5: "goo", 10: "tengu", 15: "dm300", 20: "dwarf_king", 26: "yog_dzewa"}

REGION_LABELS = {
    "sewers": "Sewers",
    "prison": "Prison",
    "caves": "Caves",
    "dwarven": "City",
    "hell": "Halls",
    "final": "Final (26)",
}
REGION_ORDER = ["Sewers", "Prison", "Caves", "City", "Halls", "Final (26)"]
CATEGORY_ORDER = ["open_hall", "standard", "corridor", "water", "special"]
CATEGORY_LABELS_HU = {
    "open_hall": "nyílt / nagy csarnok",
    "standard": "standard szoba",
    "corridor": "folyosó / járat",
    "water": "vizes / elárasztott szoba",
    "special": "oszlopos / berendezett / speciális",
}

# Classification thresholds (documented in report.json and README.md).
OPEN_HALL_MIN_AREA = 64          # 8x8 tiles or larger
OPEN_HALL_MIN_WALKABLE = 0.70    # walkable share inside the room
OPEN_HALL_MAX_CHASM = 0.08
OPEN_HALL_MAX_OBSTACLE = 0.10    # pillars + statues + rubble share
WATER_MIN_SHARE = 0.15
WATER_MIN_TILES = 3
CHASM_MIN_SHARE = 0.12
CHASM_MIN_TILES = 3
DECOR_DENSITY_THRESHOLD = 0.10
DECOR_MIN_MARKERS = 4
TRAP_MIN_MARKERS = 2
CHEST_MIN_MARKERS = 2
GRASS_DENSITY_THRESHOLD = 0.25
GRASS_MIN_MARKERS = 8

CLASS_NAMES = ("WALL", "FLOOR", "WATER", "CHASM", "DOOR", "STAIRS", "LAVA",
               "PILLAR", "RUBBLE", "STATUE", "SLUDGE")
WALKABLE_CLASSES = ("FLOOR", "WATER", "LAVA", "SLUDGE", "STAIRS", "DOOR")
OBSTACLE_CLASSES = ("PILLAR", "STATUE", "RUBBLE")
MARKER_KEYS = ("solid_decor", "pipe_dir", "grass", "enemy", "shop_keeper",
               "shop_ware", "shop_room", "barricade", "trap", "chest",
               "diamond_chest", "bone_pile", "item", "stairs_up",
               "stairs_down", "start")

SAMPLE_FIELDS = ("seed", "floor", "region", "depth", "category", "subtype",
                 "area", "w", "h", "water_share", "chasm_share",
                 "walkable_share", "pillar_count", "decor_count", "trap_count",
                 "chest_count", "exits", "multi_exit")

FLOOR_METRIC_FIELDS = (
    "open_ratio", "walkable_share", "wall_share", "floor_wall_ratio",
    "plain_floor_share", "separator_wall_density", "inner_wall_share",
    "corridor_share_open", "corridor_share_total", "corridor_tiles",
    "corridor_segments", "room_count", "room_tiles_share", "pillar_count",
    "pillar_density_per_1000", "water_share_total", "chasm_share_total",
    "avg_room_exits", "multi_exit_room_share", "max_room_area",
    "max_nonboss_room_area", "open_hall_count",
)


def _pct(part, total):
    return round(100.0 * part / total, 2) if total else 0.0


def _decode_image(path: Path, zone):
    """Decode one PNG into (classes grid, marker_counts dict)."""
    from helper import ai_audit_1000_seeds as ai
    classes, marker_counts, _masks = ai.read_map_image(path, zone)
    return classes, marker_counts


def _components(mask):
    """4-neighbour connected components of a boolean grid: list of point lists."""
    gh, gw = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    comps = []
    for y in range(gh):
        row = mask[y]
        for x in range(gw):
            if not row[x] or seen[y, x]:
                continue
            q = deque([(x, y)])
            seen[y, x] = True
            pts = []
            while q:
                cx, cy = q.popleft()
                pts.append((cx, cy))
                if cx + 1 < gw and mask[cy, cx + 1] and not seen[cy, cx + 1]:
                    seen[cy, cx + 1] = True
                    q.append((cx + 1, cy))
                if cx > 0 and mask[cy, cx - 1] and not seen[cy, cx - 1]:
                    seen[cy, cx - 1] = True
                    q.append((cx - 1, cy))
                if cy + 1 < gh and mask[cy + 1, cx] and not seen[cy + 1, cx]:
                    seen[cy + 1, cx] = True
                    q.append((cx, cy + 1))
                if cy > 0 and mask[cy - 1, cx] and not seen[cy - 1, cx]:
                    seen[cy - 1, cx] = True
                    q.append((cx, cy - 1))
            comps.append(pts)
    return comps


def _detect_rooms(open_mask):
    """Detect carved rectangular rooms from 3x3-eroded open-space cores.

    Rooms are carved as solid rectangles (5x5 or larger) with a wall ring;
    corridors are one or two lanes wide (a 3-wide vestibule only erodes to a
    1-wide line, junctions at most to a small 2x2/2x3 stub).  The eroded core
    of a rectangular room is its interior bbox; expanding by one tile on each
    side recovers the full room rectangle.
    """
    gh, gw = open_mask.shape
    er = np.zeros_like(open_mask, dtype=bool)
    inner = np.ones((gh - 2, gw - 2), dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            inner &= open_mask[1 + dy:gh - 1 + dy, 1 + dx:gw - 1 + dx]
    er[1:-1, 1:-1] = inner
    rooms = []
    for pts in _components(er):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        cw = max(xs) - min(xs) + 1
        ch = max(ys) - min(ys) + 1
        area_core = len(pts)
        fill = area_core / (cw * ch)
        if min(cw, ch) < 2 or area_core < 6 or fill < 0.95:
            continue
        if min(cw, ch) < 3 and max(cw, ch) < 6:
            continue
        x = max(1, min(xs) - 1)
        y = max(1, min(ys) - 1)
        x2 = min(gw - 2, max(xs) + 1)
        y2 = min(gh - 2, max(ys) + 1)
        w = x2 - x + 1
        h = y2 - y + 1
        if w < 4 or h < 4:
            continue
        # A real room interior is completely carved (non-WALL); a lower
        # threshold lets wide corridor junctions masquerade as rooms.
        open_frac = open_mask[y:y2 + 1, x:x2 + 1].mean()
        if open_frac < 0.98:
            continue
        rooms.append((x, y, w, h))
    # Drop duplicates / resolve accidental overlaps deterministically.
    rooms.sort(key=lambda r: (-r[2] * r[3], r[1], r[0]))
    kept = []
    for r in rooms:
        x, y, w, h = r
        if any(not (x + w <= kx or kx + kw <= x or y + h <= ky or
                    ky + kh <= y) for kx, ky, kw, kh in kept):
            continue
        kept.append(r)
    kept.sort(key=lambda r: (r[1], r[0]))
    return kept


def _count_exits(open_mask, x, y, w, h):
    """Count corridor openings touching the room rectangle's four sides."""
    gh, gw = open_mask.shape
    exits = 0

    def side_cells(coords):
        run = False
        count = 0
        for cx, cy in coords:
            inside = 0 <= cx < gw and 0 <= cy < gh
            is_open = bool(inside and open_mask[cy, cx])
            if is_open and not run:
                count += 1
            run = is_open
        return count

    exits += side_cells(((tx, y - 1) for tx in range(x, x + w)))
    exits += side_cells(((tx, y + h) for tx in range(x, x + w)))
    exits += side_cells(((x - 1, ty) for ty in range(y, y + h)))
    exits += side_cells(((x + w, ty) for ty in range(y, y + h)))
    return exits


def _classify_rooms(rooms, classes, marker_counts, floor):
    """Build room records and top-level category/subtype for one floor."""
    room_mask = np.zeros(classes.shape, dtype=bool)
    infos = []
    for x, y, w, h in rooms:
        sub = classes[y:y + h, x:x + w]
        counts = {name: int(np.count_nonzero(sub == name)) for name in CLASS_NAMES}
        area = w * h
        markers = {}
        for key in MARKER_KEYS:
            arr = marker_counts.get(key)
            if arr is not None:
                markers[key] = int(np.count_nonzero(arr[y:y + h, x:x + w] > 0))
            else:
                markers[key] = 0
        exits = _count_exits(classes != "WALL", x, y, w, h)
        walkable = sum(counts[c] for c in WALKABLE_CLASSES)
        obstacles = sum(counts[c] for c in OBSTACLE_CLASSES)
        decor_markers = (markers["solid_decor"] + markers["barricade"] +
                         markers["bone_pile"] + markers["trap"] +
                         markers["chest"] + markers["diamond_chest"] +
                         markers["item"])
        infos.append({
            "x": x, "y": y, "w": w, "h": h, "area": area,
            "counts": counts, "markers": markers, "exits": exits,
            "walkable": walkable, "obstacles": obstacles,
            "water_share": counts["WATER"] / area,
            "chasm_share": counts["CHASM"] / area,
            "walkable_share": walkable / area,
            "obstacle_share": obstacles / area,
            "pillar_share": counts["PILLAR"] / area,
            "decor_markers": decor_markers,
            "decor_density": decor_markers / area,
            "trap_count": markers["trap"],
            "chest_count": markers["chest"] + markers["diamond_chest"],
            "grass_count": markers["grass"],
            "grass_density": markers["grass"] / area,
        })
        room_mask[y:y + h, x:x + w] = True

    boss_room = None
    if floor in BOSS_FLOORS and infos:
        boss_room = max(infos, key=lambda r: r["area"])

    records = []
    for info in infos:
        cat, sub = "standard", "plain"
        m = info["markers"]
        counts = info["counts"]
        if info is boss_room:
            cat = "special"
            sub = "boss_" + BOSS_FLOORS[floor] if floor != 26 else "boss_final_yog"
        elif floor == 26:
            cat = "special"
            sub = "final_side_chamber"
        elif m["shop_room"] > 0 or m["shop_keeper"] > 0 or m["shop_ware"] > 0:
            cat = "special"
            sub = "shop"
        elif m["diamond_chest"] > 0:
            cat = "special"
            sub = "vault"
        elif (counts["CHASM"] >= CHASM_MIN_TILES and
              info["chasm_share"] >= CHASM_MIN_SHARE):
            cat = "special"
            sub = "chasm"
        elif (counts["WATER"] >= WATER_MIN_TILES and
              info["water_share"] >= WATER_MIN_SHARE):
            cat = "water"
            sub = "flooded"
        elif (info["area"] >= OPEN_HALL_MIN_AREA and
              info["walkable_share"] >= OPEN_HALL_MIN_WALKABLE and
              info["chasm_share"] <= OPEN_HALL_MAX_CHASM and
              info["obstacle_share"] <= OPEN_HALL_MAX_OBSTACLE):
            cat = "open_hall"
            if info["exits"] >= 3:
                sub = "open_hall_multi_exit"
            elif counts["PILLAR"] > 0:
                sub = "open_hall_pillared"
            else:
                sub = "open_hall"
        elif counts["PILLAR"] > 0:
            cat = "special"
            sub = "pillared"
        elif info["trap_count"] >= TRAP_MIN_MARKERS:
            cat = "special"
            sub = "trap"
        elif info["chest_count"] >= CHEST_MIN_MARKERS:
            cat = "special"
            sub = "treasure"
        elif (info["decor_markers"] >= DECOR_MIN_MARKERS and
              info["decor_density"] >= DECOR_DENSITY_THRESHOLD):
            cat = "special"
            sub = "furnished"
        elif (info["grass_count"] >= GRASS_MIN_MARKERS and
              info["grass_density"] >= GRASS_DENSITY_THRESHOLD):
            cat = "special"
            sub = "garden"
        records.append({
            "x": info["x"], "y": info["y"], "w": info["w"], "h": info["h"],
            "area": info["area"], "category": cat, "subtype": sub,
            "water_share": round(info["water_share"], 4),
            "chasm_share": round(info["chasm_share"], 4),
            "walkable_share": round(info["walkable_share"], 4),
            "pillar_count": counts["PILLAR"],
            "decor_count": info["decor_markers"],
            "trap_count": info["trap_count"],
            "chest_count": info["chest_count"],
            "exits": info["exits"],
            "multi_exit": info["exits"] >= 3,
        })
    return records, room_mask


def _corridor_records(classes, room_mask, floor):
    open_mask = classes != "WALL"
    corr_mask = open_mask & ~room_mask
    comps = _components(corr_mask)
    records = []
    for pts in comps:
        area = len(pts)
        if area <= 0:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        water = chasm = door = walkable = pillars = 0
        for cx, cy in pts:
            name = classes[cy, cx]
            if name == "WATER":
                water += 1
            elif name == "CHASM":
                chasm += 1
            elif name == "DOOR":
                door += 1
            if name in WALKABLE_CLASSES:
                walkable += 1
            if name == "PILLAR":
                pillars += 1
        if water >= 2 and water / area >= 0.15:
            sub = "corridor_water"
        elif door > 0:
            sub = "corridor_door"
        else:
            sub = "corridor"
        records.append({
            "x": min(xs), "y": min(ys),
            "w": max(xs) - min(xs) + 1, "h": max(ys) - min(ys) + 1,
            "area": area, "category": "corridor", "subtype": sub,
            "water_share": round(water / area, 4),
            "chasm_share": round(chasm / area, 4),
            "walkable_share": round(walkable / area, 4),
            "pillar_count": pillars, "decor_count": 0,
            "trap_count": 0, "chest_count": 0,
            "exits": 0, "multi_exit": False,
        })
    return records, len(comps), int(corr_mask.sum())


def _floor_metrics(classes, marker_counts, room_records, room_mask,
                   corridor_tiles, corridor_segments):
    counts = {name: int(np.count_nonzero(classes == name)) for name in CLASS_NAMES}
    total = classes.size
    open_mask = classes != "WALL"
    open_count = int(open_mask.sum())
    walkable = sum(counts[c] for c in WALKABLE_CLASSES)
    plain = counts["FLOOR"] + counts["STAIRS"] + counts["DOOR"]
    wall = max(1, counts["WALL"])
    inner = np.zeros_like(open_mask, dtype=bool)
    inner[1:-1, 1:-1] = True
    inner_wall_mask = (~open_mask) & inner
    adjacent = np.zeros_like(open_mask, dtype=bool)
    adjacent[1:-1, 1:-1] = (open_mask[:-2, 1:-1] | open_mask[2:, 1:-1] |
                            open_mask[1:-1, :-2] | open_mask[1:-1, 2:])
    separator_walls = int(np.count_nonzero(inner_wall_mask & adjacent))
    inner_walls = int(np.count_nonzero(inner_wall_mask))

    rooms = [r for r in room_records if r["category"] != "corridor"]
    room_tiles = sum(r["area"] for r in rooms)
    room_count = len(rooms)
    nonboss = [r["area"] for r in rooms
               if not r["subtype"].startswith(("boss_", "final_"))]
    exits = [r["exits"] for r in rooms]
    multi = sum(1 for r in rooms if r["multi_exit"])
    open_halls = sum(1 for r in rooms if r["category"] == "open_hall")
    blocker_tiles = (int(np.count_nonzero(marker_counts.get("solid_decor", 0) > 0))
                     if "solid_decor" in marker_counts else 0)
    return {
        "seed": None, "floor": None, "region": None, "depth": None,
        "open_ratio": open_count / total,
        "walkable_share": walkable / total,
        "wall_share": counts["WALL"] / total,
        "floor_wall_ratio": walkable / wall,
        "plain_floor_share": plain / total,
        "separator_wall_density": separator_walls / INTERIOR_TILES,
        "inner_wall_share": inner_walls / INTERIOR_TILES,
        "corridor_share_open": corridor_tiles / open_count if open_count else 0.0,
        "corridor_share_total": corridor_tiles / total,
        "corridor_tiles": corridor_tiles,
        "corridor_segments": corridor_segments,
        "room_count": room_count,
        "room_tiles_share": room_tiles / total,
        "pillar_count": counts["PILLAR"],
        "pillar_density_per_1000": counts["PILLAR"] / total * 1000.0,
        "water_share_total": counts["WATER"] / total,
        "chasm_share_total": counts["CHASM"] / total,
        "avg_room_exits": (sum(exits) / room_count) if room_count else 0.0,
        "multi_exit_room_share": (multi / room_count) if room_count else 0.0,
        "max_room_area": max((r["area"] for r in rooms), default=0),
        "max_nonboss_room_area": max(nonboss, default=0),
        "open_hall_count": open_halls,
        "solid_decor_tiles": blocker_tiles,
        "boss_floor": 1 if room_records and any(
            r["subtype"].startswith("boss_") for r in rooms) else 0,
    }


def _process_chunk(chunk):
    """Worker: process a list of (seed, floors) jobs."""
    from game.data.zones import zone_for

    seed_list = chunk
    floor_records = []
    sample_records = []
    for seed in seed_list:
        for floor in range(1, MAX_FLOOR + 1):
            path = MAPS_DIR / str(seed) / f"depth_{floor:02d}.png"
            zone = zone_for(floor)
            classes, marker_counts = _decode_image(path, zone)
            open_mask = classes != "WALL"
            room_rects = _detect_rooms(open_mask)
            rooms, room_mask = _classify_rooms(room_rects, classes,
                                               marker_counts, floor)
            corridors, corr_n, corr_tiles = _corridor_records(
                classes, room_mask, floor)
            region = REGION_LABELS[zone.key]
            depth = f"depth_{floor:02d}"
            for rec in rooms + corridors:
                sample_records.append((
                    seed, floor, region, depth, rec["category"],
                    rec["subtype"], rec["area"], rec["w"], rec["h"],
                    rec["water_share"], rec["chasm_share"],
                    rec["walkable_share"], rec["pillar_count"],
                    rec["decor_count"], rec["trap_count"],
                    rec["chest_count"], rec["exits"],
                    1 if rec["multi_exit"] else 0,
                ))
            fm = _floor_metrics(classes, marker_counts, rooms, room_mask,
                                corr_tiles, corr_n)
            fm["seed"] = seed
            fm["floor"] = floor
            fm["region"] = region
            fm["depth"] = depth
            floor_records.append(fm)
    return floor_records, sample_records


MAPS_DIR = DEFAULT_MAPS


def _init_worker(maps_dir):
    global MAPS_DIR
    MAPS_DIR = Path(maps_dir)
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def _stats(values):
    if not values:
        return {"count": 0, "mean": 0.0, "median": 0.0, "p90": 0.0,
                "max": 0.0, "min": 0.0}
    arr = np.asarray(values, dtype=float)
    return {
        "count": int(arr.size),
        "mean": round(float(arr.mean()), 2),
        "median": round(float(np.median(arr)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
        "max": round(float(arr.max()), 2),
        "min": round(float(arr.min()), 2),
    }


def _aggregate_categories(samples, floor_records, group_field, group_order):
    """Per-group category + subtype statistics from sample tuples."""
    idx = {name: i for i, name in enumerate(SAMPLE_FIELDS)}
    result = {}
    floors_by_group = defaultdict(list)
    for fr in floor_records:
        floors_by_group[fr[group_field]].append(fr)

    for group in group_order:
        group_samples = [s for s in samples if s[idx[group_field]] == group]
        floors = floors_by_group.get(group, [])
        n_floors = len(floors)
        n_samples = len(group_samples)
        room_samples = [s for s in group_samples if s[idx["category"]] != "corridor"]
        n_rooms = len(room_samples)

        def build(rows, key_index):
            out = {}
            keys = sorted({r[key_index] for r in rows},
                          key=lambda k: (CATEGORY_ORDER.index(k)
                                         if k in CATEGORY_ORDER else 99, k))
            for key in keys:
                sel = [r for r in rows if r[key_index] == key]
                areas = [r[idx["area"]] for r in sel]
                floor_keys = {(r[idx["seed"]], r[idx["floor"]]) for r in sel}
                if key == "corridor":
                    floor_keys |= {(f["seed"], f["floor"]) for f in floors
                                   if f["corridor_segments"] > 0}
                is_room_cat = key != "corridor" and key not in (
                    "corridor_water", "corridor_door", "corridor")
                denom_samples = n_rooms if is_room_cat else n_samples
                out[key] = {
                    "count": len(sel),
                    "share_of_all_samples_pct": _pct(len(sel), n_samples),
                    "share_of_rooms_pct": _pct(len(sel), n_rooms)
                    if is_room_cat else None,
                    "floor_incidence_pct": _pct(len(floor_keys), n_floors),
                    "area_sum": sum(areas),
                    "area_share_of_map_pct": _pct(sum(areas), n_floors * MAP_TILES),
                    "area": _stats(areas),
                    "mean_w": round(float(np.mean([r[idx["w"]] for r in sel])), 2)
                    if sel else 0.0,
                    "mean_h": round(float(np.mean([r[idx["h"]] for r in sel])), 2)
                    if sel else 0.0,
                    "water_ratio_mean_pct": round(100.0 * float(np.mean(
                        [r[idx["water_share"]] for r in sel])), 2) if sel else 0.0,
                    "chasm_ratio_mean_pct": round(100.0 * float(np.mean(
                        [r[idx["chasm_share"]] for r in sel])), 2) if sel else 0.0,
                    "walkable_ratio_mean_pct": round(100.0 * float(np.mean(
                        [r[idx["walkable_share"]] for r in sel])), 2) if sel else 0.0,
                    "multi_exit_share_pct": _pct(sum(r[idx["multi_exit"]] for r in sel),
                                                 len(sel)),
                    "mean_exits": round(float(np.mean(
                        [r[idx["exits"]] for r in sel])), 2) if sel else 0.0,
                }
            return out

        floor_metric_stats = {}
        for field in FLOOR_METRIC_FIELDS:
            values = [f[field] for f in floors]
            floor_metric_stats[field] = _stats(values)
        # Room-level area distribution per group (all rooms, non-boss rooms).
        all_room_areas = [s[idx["area"]] for s in room_samples]
        nonboss_areas = [s[idx["area"]] for s in room_samples
                         if not s[idx["subtype"]].startswith(("boss_", "final_"))]
        hall_sensitivity = {
            f"area_ge_{threshold}": {
                "room_count": sum(1 for a in all_room_areas if a >= threshold),
                "share_of_rooms_pct": _pct(
                    sum(1 for a in all_room_areas if a >= threshold), n_rooms),
                "floor_incidence_pct": _pct(
                    sum(1 for f in floors if f["max_room_area"] >= threshold),
                    n_floors),
            }
            for threshold in (48, 64, 80, 100)
        }
        result[group] = {
            "floors": n_floors,
            "samples": n_samples,
            "rooms": n_rooms,
            "categories": build(group_samples, idx["category"]),
            "subtypes": build(group_samples, idx["subtype"]),
            "floor_metrics": floor_metric_stats,
            "room_area_stats": _stats(all_room_areas),
            "nonboss_room_area_stats": _stats(nonboss_areas),
            "large_room_sensitivity": hall_sensitivity,
        }
    return result


def _examples(samples, floor_records):
    idx = {name: i for i, name in enumerate(SAMPLE_FIELDS)}
    floors_by_group = defaultdict(list)
    for fr in floor_records:
        floors_by_group[fr["region"]].append(fr)
    sample_lookup = defaultdict(list)
    for s in samples:
        sample_lookup[(s[idx["seed"]], s[idx["floor"]])].append(s)
    rows = []

    def add(kind, region, seed, depth, category, area, w, h, metric, value, note):
        rows.append({
            "kind": kind, "region": region, "seed": seed, "depth": depth,
            "category": category, "area": area, "w": w, "h": h,
            "metric": metric, "value": round(float(value), 4), "note": note,
            "path": f"sbd_analysis_output/maps/{seed}/{depth}.png",
        })

    for region in REGION_ORDER:
        floors = floors_by_group.get(region, [])
        if not floors:
            continue
        def desc(f):
            counts = Counter(s[idx["category"]]
                             for s in sample_lookup[(f["seed"], f["floor"])])
            return ", ".join(f"{k}:{counts.get(k, 0)}" for k in CATEGORY_ORDER)
        tight = min(floors, key=lambda f: (f["open_ratio"], f["room_count"]))
        openest = max(floors, key=lambda f: (f["open_ratio"], f["room_count"]))
        largest = max(floors, key=lambda f: f["max_nonboss_room_area"])
        most_multi = max(floors, key=lambda f: (f["multi_exit_room_share"],
                                                f["open_hall_count"]))
        mean_open = float(np.mean([f["open_ratio"] for f in floors]))
        typical = min(floors, key=lambda f: abs(f["open_ratio"] - mean_open))
        picks = [("tightest_floor", tight), ("most_open_floor", openest)]
        if region != "Final (26)":
            picks.extend((("largest_regular_room_floor", largest),
                          ("most_multi_exit_floor", most_multi)))
        picks.append(("typical_floor", typical))
        for label, f in picks:
            add(label, region, f["seed"], f["depth"], "floor_mix",
                int(f["max_nonboss_room_area"]), 0, 0,
                "open_ratio_pct", f["open_ratio"] * 100.0,
                f"rooms={f['room_count']}, corridor={f['corridor_share_open']*100:.1f}% open, "
                f"open_ratio={f['open_ratio']*100:.1f}%, max_nonboss={f['max_nonboss_room_area']}, "
                f"multi_exit={f['multi_exit_room_share']*100:.0f}%; cats=[{desc(f)}]")

    # Global largest non-boss rooms, largest open halls, most exits.
    room_samples = [s for s in samples
                    if s[idx["category"]] != "corridor" and
                    not s[idx["subtype"]].startswith(("boss_", "final_"))]
    room_samples.sort(key=lambda s: -s[idx["area"]])
    for s in room_samples[:10]:
        add("largest_regular_room", s[idx["region"]], s[idx["seed"]],
            s[idx["depth"]], s[idx["category"]], s[idx["area"]],
            s[idx["w"]], s[idx["h"]], "area_tiles", s[idx["area"]],
            f"subtype={s[idx['subtype']]}, exits={s[idx['exits']]}, "
            f"walkable={s[idx['walkable_share']]*100:.0f}%, "
            f"water={s[idx['water_share']]*100:.0f}%, chasm={s[idx['chasm_share']]*100:.0f}%")
    hall_samples = sorted((s for s in samples if s[idx["category"]] == "open_hall"),
                          key=lambda s: -s[idx["area"]])
    for s in hall_samples[:10]:
        add("largest_open_hall", s[idx["region"]], s[idx["seed"]],
            s[idx["depth"]], s[idx["category"]], s[idx["area"]],
            s[idx["w"]], s[idx["h"]], "area_tiles", s[idx["area"]],
            f"subtype={s[idx['subtype']]}, exits={s[idx['exits']]}, "
            f"walkable={s[idx['walkable_share']]*100:.0f}%")
    multi_samples = sorted((s for s in samples
                            if s[idx["category"]] != "corridor" and
                            s[idx["exits"]] >= 3),
                           key=lambda s: (-s[idx["exits"]], -s[idx["area"]]))
    for s in multi_samples[:10]:
        add("most_exits_room", s[idx["region"]], s[idx["seed"]],
            s[idx["depth"]], s[idx["category"]], s[idx["area"]],
            s[idx["w"]], s[idx["h"]], "exits", s[idx["exits"]],
            f"subtype={s[idx['subtype']]}, area={s[idx['area']]}")
    smallest = sorted((s for s in room_samples), key=lambda s: s[idx["area"]])
    seen_small = set()
    picked_small = 0
    for s in smallest:
        key = (s[idx["seed"]], s[idx["floor"]])
        if key in seen_small:
            continue
        seen_small.add(key)
        add("smallest_regular_room", s[idx["region"]], s[idx["seed"]],
            s[idx["depth"]], s[idx["category"]], s[idx["area"]],
            s[idx["w"]], s[idx["h"]], "area_tiles", s[idx["area"]],
            f"subtype={s[idx['subtype']]}, exits={s[idx['exits']]}")
        picked_small += 1
        if picked_small >= 5:
            break
    return rows


def _write_csv(path, rows, fieldnames):
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _flatten_group_table(stats, group_field):
    rows = []
    for group, data in stats.items():
        for category, cat in data["categories"].items():
            rows.append({
                group_field: group, "category": category,
                "count": cat["count"],
                "share_of_all_samples_pct": cat["share_of_all_samples_pct"],
                "share_of_rooms_pct": cat["share_of_rooms_pct"],
                "floor_incidence_pct": cat["floor_incidence_pct"],
                "area_mean": cat["area"]["mean"],
                "area_median": cat["area"]["median"],
                "area_p90": cat["area"]["p90"],
                "area_max": cat["area"]["max"],
                "area_sum": cat["area_sum"],
                "area_share_of_map_pct": cat["area_share_of_map_pct"],
                "mean_w": cat["mean_w"], "mean_h": cat["mean_h"],
                "water_ratio_mean_pct": cat["water_ratio_mean_pct"],
                "chasm_ratio_mean_pct": cat["chasm_ratio_mean_pct"],
                "walkable_ratio_mean_pct": cat["walkable_ratio_mean_pct"],
                "multi_exit_share_pct": cat["multi_exit_share_pct"],
                "mean_exits": cat["mean_exits"],
            })
    return rows


def _flatten_subtypes(stats, group_field):
    rows = []
    for group, data in stats.items():
        for subtype, cat in data["subtypes"].items():
            rows.append({
                group_field: group, "subtype": subtype,
                "count": cat["count"],
                "share_of_all_samples_pct": cat["share_of_all_samples_pct"],
                "floor_incidence_pct": cat["floor_incidence_pct"],
                "area_mean": cat["area"]["mean"],
                "area_median": cat["area"]["median"],
                "area_p90": cat["area"]["p90"],
                "area_max": cat["area"]["max"],
                "area_share_of_map_pct": cat["area_share_of_map_pct"],
                "water_ratio_mean_pct": cat["water_ratio_mean_pct"],
                "chasm_ratio_mean_pct": cat["chasm_ratio_mean_pct"],
                "walkable_ratio_mean_pct": cat["walkable_ratio_mean_pct"],
                "multi_exit_share_pct": cat["multi_exit_share_pct"],
            })
    return rows


def _flatten_floor_metrics(stats, group_field):
    rows = []
    for group, data in stats.items():
        for metric in FLOOR_METRIC_FIELDS:
            st = data["floor_metrics"][metric]
            rows.append({
                group_field: group, "metric": metric,
                "mean": st["mean"], "median": st["median"],
                "p90": st["p90"], "max": st["max"], "min": st["min"],
            })
    return rows


def _area_distribution_rows(region_stats, depth_stats):
    rows = []
    for scope, stats, key in (("region", region_stats, "region"),
                              ("depth", depth_stats, "depth")):
        for group, data in stats.items():
            for category in CATEGORY_ORDER:
                cat = data["categories"].get(category)
                if not cat or cat["count"] == 0:
                    continue
                rows.append({
                    "scope": scope, key: group, "category": category,
                    "count": cat["count"],
                    "mean": cat["area"]["mean"],
                    "median": cat["area"]["median"],
                    "p90": cat["area"]["p90"],
                    "max": cat["area"]["max"],
                    "min": cat["area"]["min"],
                    "mean_w": cat["mean_w"], "mean_h": cat["mean_h"],
                })
            rows.append({
                "scope": scope + "_all_rooms", key: group, "category": "ALL_ROOMS",
                "count": data["room_area_stats"]["count"],
                "mean": data["room_area_stats"]["mean"],
                "median": data["room_area_stats"]["median"],
                "p90": data["room_area_stats"]["p90"],
                "max": data["room_area_stats"]["max"],
                "min": data["room_area_stats"]["min"],
                "mean_w": 0.0, "mean_h": 0.0,
            })
            rows.append({
                "scope": scope + "_nonboss_rooms", key: group,
                "category": "NONBOSS_ROOMS",
                "count": data["nonboss_room_area_stats"]["count"],
                "mean": data["nonboss_room_area_stats"]["mean"],
                "median": data["nonboss_room_area_stats"]["median"],
                "p90": data["nonboss_room_area_stats"]["p90"],
                "max": data["nonboss_room_area_stats"]["max"],
                "min": data["nonboss_room_area_stats"]["min"],
                "mean_w": 0.0, "mean_h": 0.0,
            })
    return rows


def _fmt_pct(x):
    return f"{x:.1f}%" if x is not None else "–"


def _render_markdown(report):
    """Build the Hungarian Markdown report from the computed aggregate JSON."""
    lines = []
    meta = report["meta"]
    region = report["by_region"]
    depth = report["by_depth"]
    lines.append("# Szoba- és nyitottság-elemzés – 1000 seed × 26 mélység")
    lines.append("")
    lines.append(f"Adathalmaz: `sbd_analysis_output/maps/<seed>/depth_XX.png`, "
                 f"{meta['images']} kép ({meta['seeds']} seed × 26 mélység), "
                 f"60×44 tile (12 px/tile).")
    lines.append("")
    lines.append("## Módszer")
    lines.append("")
    lines.append("- A tile-rácsot a 1000-seed AI audit paletta-dekódolójával "
                 "(`helper/ai_audit_1000_seeds.py: read_map_image`) nyertük ki.")
    lines.append("- Szobafelismerés: a nem-WALL (kivágott) mező 3×3-as eróziójából "
                 "kapott magkomponensek; a téglalap-mag bbox ±1 tile-jából áll elő a "
                 "szoba belseje. A folyosók a szobákon kívüli nyitott mező "
                 "4-szomszédos komponensei.")
    lines.append("- Kategóriák (top-level): `open_hall` (nyílt/nagy csarnok), "
                 "`standard`, `corridor`, `water`, `special` (oszlopos / berendezett / "
                 "speciális: boss, vault, shop, chasm, pillared, trap, treasure, "
                 "furnished, garden, final_side_chamber).")
    lines.append(f"- `open_hall` küszöb: alapterület ≥ {OPEN_HALL_MIN_AREA} tile (≥8×8), "
                 f"járható arány ≥ {OPEN_HALL_MIN_WALKABLE*100:.0f}%, szakadék ≤ "
                 f"{OPEN_HALL_MAX_CHASM*100:.0f}%, akadály (oszlop/szobor/törmelék) ≤ "
                 f"{OPEN_HALL_MAX_OBSTACLE*100:.0f}%, víz < {WATER_MIN_SHARE*100:.0f}%.")
    lines.append(f"- `water`: víz ≥ {WATER_MIN_TILES} tile és ≥ {WATER_MIN_SHARE*100:.0f}% "
                 f"szobaterület. `special/chasm`: szakadék ≥ {CHASM_MIN_TILES} tile és ≥ "
                 f"{CHASM_MIN_SHARE*100:.0f}%. `special/pillared`: ≥1 PILLAR tile. "
                 f"`special/trap`: ≥{TRAP_MIN_MARKERS} csapda marker; `treasure`: "
                 f"≥{CHEST_MIN_MARKERS} láda marker; `furnished`: ≥{DECOR_MIN_MARKERS} "
                 f"dekor marker és ≥{DECOR_DENSITY_THRESHOLD*100:.0f}% sűrűség; "
                 f"`garden`: ≥{GRASS_MIN_MARKERS} fű marker és ≥"
                 f"{GRASS_DENSITY_THRESHOLD*100:.0f}% sűrűség.")
    lines.append("- Régiók: Sewers 1–5, Prison 6–10, Caves 11–15, City (dwarven) "
                 "16–20, Halls (hell) 21–25, Final 26. A City/Halls elnevezés a kért "
                 "régióneveket követi (`dwarven`→City, `hell`→Halls).")
    lines.append("- A megoszlásoknál a minta = szoba vagy folyosó-szegmens; a "
                 "`share_of_rooms_pct` csak a szobákra, a `floor_incidence_pct` a "
                 "szintet tartalmazó szintek arányára vonatkozik. Egy folyosó-"
                 "szegmens a szobákon kívüli nyitott mező összefüggő komponense "
                 "(elágazásnál több folyosó is összeolvadhat egy mintába).")
    lines.append("")
    lines.append("## Fő eredmények")
    lines.append("")
    lines.append(f"- Összes minta: {meta['total_samples']} "
                 f"({meta['total_rooms']} szoba, {meta['total_corridors']} folyosó-szegmens).")
    global_cat = report["global"]["categories"]
    lines.append("")
    lines.append("| Kategória | Darab | Minta-arány | Szoba-arány | Szint-előfordulás | Terület átlag | Medián | p90 | Max |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    total_rooms_meta = meta["total_rooms"]
    for cat in CATEGORY_ORDER:
        c = global_cat.get(cat)
        if not c:
            continue
        room_share = "–" if cat == "corridor" else _fmt_pct(100.0 * c["count"] / total_rooms_meta)
        lines.append(f"| {cat} ({CATEGORY_LABELS_HU[cat]}) | {c['count']} | "
                     f"{_fmt_pct(c['share_of_all_samples_pct'])} | {room_share} | "
                     f"{_fmt_pct(c['floor_incidence_pct'])} | {c['area']['mean']} | "
                     f"{c['area']['median']} | {c['area']['p90']} | {c['area']['max']} |")
    lines.append("")
    lines.append("### Régiós eloszlás (kategóriák)")
    lines.append("")
    lines.append("| Régió | Kategória | Darab | Minta % | Szoba % | Szint-előfordulás % | Átlag | Medián | p90 | Max | Multi-kijárat % |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for reg in REGION_ORDER:
        data = region.get(reg)
        if not data:
            continue
        for cat in CATEGORY_ORDER:
            c = data["categories"].get(cat)
            if not c:
                continue
            lines.append(f"| {reg} | {cat} | {c['count']} | "
                         f"{_fmt_pct(c['share_of_all_samples_pct'])} | "
                         f"{_fmt_pct(c['share_of_rooms_pct'])} | "
                         f"{_fmt_pct(c['floor_incidence_pct'])} | "
                         f"{c['area']['mean']} | {c['area']['median']} | "
                         f"{c['area']['p90']} | {c['area']['max']} | "
                         f"{_fmt_pct(c['multi_exit_share_pct'])} |")
    lines.append("")
    lines.append("### Régiós nyitottsági és fal-metrikák (szintenkénti átlag)")
    lines.append("")
    lines.append("| Régió | Szintek | Szobák/szint | Szoba átlag | Medián | p90 | Max | Nem-boss medián | Nem-boss p90 | Nyitott mező (nem-WALL) % | Járható/fal arány | Belső elválasztó fal sűrűség % | Belső fal arány % | Folyosó / nyitott % | Oszlop/szint | Több-kijáratos szoba % |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for reg in REGION_ORDER:
        data = region.get(reg)
        if not data:
            continue
        fm = data["floor_metrics"]
        rs = data["room_area_stats"]
        nb = data["nonboss_room_area_stats"]
        def m(k, mult=1.0):
            return fm[k]["mean"] * mult
        lines.append(
            f"| {reg} | {data['floors']} | {m('room_count'):.2f} | {rs['mean']} | "
            f"{rs['median']} | {rs['p90']} | {rs['max']} | "
            f"{nb['median']} | {nb['p90']} | "
            f"{m('open_ratio', 100):.1f}% | {m('floor_wall_ratio'):.2f} | "
            f"{m('separator_wall_density', 100):.1f}% | "
            f"{m('inner_wall_share', 100):.1f}% | "
            f"{m('corridor_share_open', 100):.1f}% | "
            f"{m('pillar_count'):.2f} | {m('multi_exit_room_share', 100):.1f}% |")
    lines.append("")
    lines.append("### Régiós altípusok (fő kategórián belül)")
    lines.append("")
    lines.append("| Régió | Altípus | Darab | Minta % | Szint-előfordulás % | Átlag | Medián | p90 | Max |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for reg in REGION_ORDER:
        data = region.get(reg)
        if not data:
            continue
        for sub, c in sorted(data["subtypes"].items(),
                             key=lambda kv: -kv[1]["count"]):
            lines.append(f"| {reg} | {sub} | {c['count']} | "
                         f"{_fmt_pct(c['share_of_all_samples_pct'])} | "
                         f"{_fmt_pct(c['floor_incidence_pct'])} | "
                         f"{c['area']['mean']} | {c['area']['median']} | "
                         f"{c['area']['p90']} | {c['area']['max']} |")
    lines.append("")
    lines.append("### Mélységenkénti kategória-eloszlás (darab / minta %)")
    lines.append("")
    lines.append("| Mélység | Régió | Szobák | Nyitott csarnok | Standard | Folyosó | Vizes | Speciális | Nyitott mező % | Belső fal sűrűség % | Folyosó/nyitott % |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for floor in range(1, MAX_FLOOR + 1):
        key = f"depth_{floor:02d}"
        data = depth.get(key)
        if not data:
            continue
        cats = data["categories"]
        def c(k, f="count"):
            return cats[k][f] if k in cats else 0
        fm = data["floor_metrics"]
        reg = report["depth_region"].get(key, "")
        lines.append(
            f"| {floor} | {reg} | {data['rooms']} | "
            f"{c('open_hall')} / {c('open_hall', 'share_of_all_samples_pct'):.1f}% | "
            f"{c('standard')} / {c('standard', 'share_of_all_samples_pct'):.1f}% | "
            f"{c('corridor')} / {c('corridor', 'share_of_all_samples_pct'):.1f}% | "
            f"{c('water')} / {c('water', 'share_of_all_samples_pct'):.1f}% | "
            f"{c('special')} / {c('special', 'share_of_all_samples_pct'):.1f}% | "
            f"{fm['open_ratio']['mean']*100:.1f}% | "
            f"{fm['separator_wall_density']['mean']*100:.1f}% | "
            f"{fm['corridor_share_open']['mean']*100:.1f}% |")
    lines.append("")
    lines.append("### Mélységenkénti szoba-alapterület és nyitottság")
    lines.append("")
    lines.append("| Mélység | Régió | Szobák/szint | Szoba átlag | Medián | p90 | Max | Nem-boss max | ≥48 tile szoba % | ≥64 tile szoba % | ≥80 tile szoba % | Nem-WALL % | Járható/fal | Elválasztó fal % |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for floor in range(1, MAX_FLOOR + 1):
        key = f"depth_{floor:02d}"
        data = depth.get(key)
        if not data:
            continue
        rs = data["room_area_stats"]
        fm = data["floor_metrics"]
        sens = data["large_room_sensitivity"]
        lines.append(
            f"| {floor} | {report['depth_region'].get(key, '')} | "
            f"{fm['room_count']['mean']:.2f} | {rs['mean']} | {rs['median']} | "
            f"{rs['p90']} | {rs['max']} | "
            f"{fm['max_nonboss_room_area']['mean']:.1f} | "
            f"{sens['area_ge_48']['share_of_rooms_pct']:.1f}% | "
            f"{sens['area_ge_64']['share_of_rooms_pct']:.1f}% | "
            f"{sens['area_ge_80']['share_of_rooms_pct']:.1f}% | "
            f"{fm['open_ratio']['mean']*100:.1f}% | {fm['floor_wall_ratio']['mean']:.2f} | "
            f"{fm['separator_wall_density']['mean']*100:.1f}% |")
    lines.append("")
    lines.append("## Jellemző seed-példák")
    lines.append("")
    lines.append("| Típus | Régió | Seed | Mélység | Fontos metrika | Érték | Megjegyzés |")
    lines.append("|---|---|---:|---|---|---:|---|")
    for ex in report["examples"]:
        lines.append(f"| {ex['kind']} | {ex['region']} | {ex['seed']} | {ex['depth']} | "
                     f"{ex['metric']} | {ex['value']} | {ex['note']} |")
    lines.append("")
    lines.append("## Diagnózis: miért nincsenek nagy, nyílt szobák?")
    lines.append("")
    lines.append(report["diagnosis_md"])
    lines.append("")
    lines.append("## Konkrét paraméter- és súlyjavaslatok")
    lines.append("")
    lines.append(report["suggestions_md"])
    lines.append("")
    lines.append("## Fájlok")
    lines.append("")
    for name in ("report.json", "categories_by_region.csv",
                 "categories_by_depth.csv", "subtypes_by_region.csv",
                 "room_area_distribution.csv", "floor_metrics_by_region.csv",
                 "floor_metrics_by_depth.csv", "seed_examples.csv"):
        lines.append(f"- `docs/room_analysis/{name}`")
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--maps", default=str(DEFAULT_MAPS))
    parser.add_argument("--seeds", type=int, default=1000)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--report-dir", default=str(DEFAULT_REPORT_DIR))
    parser.add_argument("--chunk-seeds", type=int, default=10)
    args = parser.parse_args()

    global MAPS_DIR
    MAPS_DIR = Path(args.maps)
    report_dir = Path(args.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    seeds = list(range(1, args.seeds + 1))
    chunks = [seeds[i:i + args.chunk_seeds]
              for i in range(0, len(seeds), args.chunk_seeds)]
    t0 = time.time()
    floor_records = []
    sample_records = []
    done = 0
    with ProcessPoolExecutor(max_workers=args.workers, initializer=_init_worker,
                             initargs=(str(MAPS_DIR),)) as pool:
        futures = [pool.submit(_process_chunk, chunk) for chunk in chunks]
        for fut in as_completed(futures):
            fr, sr = fut.result()
            floor_records.extend(fr)
            sample_records.extend(sr)
            done += 1
            if done % 10 == 0 or done == len(chunks):
                elapsed = time.time() - t0
                print(f"[{done}/{len(chunks)}] seeds={min(done*args.chunk_seeds, len(seeds))}"
                      f" floors={len(floor_records)} samples={len(sample_records)}"
                      f" {elapsed:.1f}s", flush=True)
    floor_records.sort(key=lambda r: (r["seed"], r["floor"]))

    idx = {name: i for i, name in enumerate(SAMPLE_FIELDS)}
    corridors = [s for s in sample_records if s[idx["category"]] == "corridor"]
    rooms = [s for s in sample_records if s[idx["category"]] != "corridor"]
    depth_keys = [f"depth_{f:02d}" for f in range(1, MAX_FLOOR + 1)] if args.seeds > 0 else []
    by_region = _aggregate_categories(sample_records, floor_records,
                                      "region", REGION_ORDER)
    by_depth = _aggregate_categories(sample_records, floor_records,
                                     "depth", depth_keys)
    depth_region = {}
    for fr in floor_records:
        depth_region[fr["depth"]] = fr["region"]

    # Global category stats.
    global_cats = {}
    for cat in CATEGORY_ORDER:
        sel = [s for s in sample_records if s[idx["category"]] == cat]
        areas = [s[idx["area"]] for s in sel]
        floor_keys = {(s[idx["seed"]], s[idx["floor"]]) for s in sel}
        if cat == "corridor" and floor_records:
            floor_keys = {(f["seed"], f["floor"]) for f in floor_records
                          if f["corridor_segments"] > 0}
        global_cats[cat] = {
            "count": len(sel),
            "share_of_all_samples_pct": _pct(len(sel), len(sample_records)),
            "floor_incidence_pct": _pct(len(floor_keys), len(floor_records)),
            "area": _stats(areas),
            "area_share_of_map_pct": _pct(sum(areas), len(floor_records) * MAP_TILES),
        }
    examples = _examples(sample_records, floor_records)

    meta = {
        "images": len(floor_records), "seeds": args.seeds,
        "floors_per_seed": MAX_FLOOR,
        "map_tiles": MAP_TILES, "interior_tiles": INTERIOR_TILES,
        "elapsed_seconds": round(time.time() - t0, 1),
        "total_samples": len(sample_records), "total_rooms": len(rooms),
        "total_corridors": len(corridors),
        "thresholds": {
            "open_hall_min_area": OPEN_HALL_MIN_AREA,
            "open_hall_min_walkable": OPEN_HALL_MIN_WALKABLE,
            "open_hall_max_chasm": OPEN_HALL_MAX_CHASM,
            "open_hall_max_obstacle": OPEN_HALL_MAX_OBSTACLE,
            "water_min_share": WATER_MIN_SHARE,
            "water_min_tiles": WATER_MIN_TILES,
            "chasm_min_share": CHASM_MIN_SHARE,
            "chasm_min_tiles": CHASM_MIN_TILES,
            "decor_density_threshold": DECOR_DENSITY_THRESHOLD,
            "decor_min_markers": DECOR_MIN_MARKERS,
            "trap_min_markers": TRAP_MIN_MARKERS,
            "chest_min_markers": CHEST_MIN_MARKERS,
            "grass_density_threshold": GRASS_DENSITY_THRESHOLD,
            "grass_min_markers": GRASS_MIN_MARKERS,
        },
        "category_labels_hu": CATEGORY_LABELS_HU,
        "region_labels": REGION_LABELS,
        "boss_floors": {str(k): v for k, v in BOSS_FLOORS.items()},
    }

    # Reference (SPD measured profile) non-WALL share per region, for comparison.
    reference_open = {}
    try:
        from game.core.map_profiles import MEASURED
        from game.data.zones import zone_for
        ref_vals = defaultdict(list)
        for floor in range(1, MAX_FLOOR + 1):
            mapped = floor - 1 if floor >= 25 else floor
            wall = MEASURED[mapped]["WALL"]
            ref_vals[REGION_LABELS[zone_for(floor).key]].append(100.0 - wall)
        reference_open = {region: round(float(np.mean(vals)), 2)
                          for region, vals in ref_vals.items()}
    except Exception:
        reference_open = {}

    report = {
        "meta": meta,
        "global": {"categories": global_cats,
                   "room_area_stats": _stats([s[idx["area"]] for s in rooms]),
                   "nonboss_room_area_stats": _stats([
                       s[idx["area"]] for s in rooms
                       if not s[idx["subtype"]].startswith(("boss_", "final_"))])},
        "by_region": by_region,
        "by_depth": by_depth,
        "depth_region": depth_region,
        "reference_open_ratio_pct_by_region": reference_open,
        "examples": examples,
        "diagnosis_md": report_diagnosis_md(by_region, by_depth, global_cats,
                                            len(rooms), len(corridors),
                                            reference_open),
        "suggestions_md": report_suggestions_md(by_region, by_depth, global_cats),
    }

    # CSV exports.
    cat_fields = ["region", "category", "count", "share_of_all_samples_pct",
                  "share_of_rooms_pct", "floor_incidence_pct", "area_mean",
                  "area_median", "area_p90", "area_max", "area_sum",
                  "area_share_of_map_pct", "mean_w", "mean_h",
                  "water_ratio_mean_pct", "chasm_ratio_mean_pct",
                  "walkable_ratio_mean_pct", "multi_exit_share_pct", "mean_exits"]
    region_rows = _flatten_group_table(by_region, "region")
    depth_rows = _flatten_group_table(by_depth, "depth")
    for row in region_rows + depth_rows:
        for k in ("area_mean", "area_median", "area_p90", "area_max"):
            src = k.replace("area_", "")
            row[k] = row.pop(k, None)
        # re-add flattened names from nested area stats
    # regenerate flat table with correct area field mapping
    def flatten(rows, stats, field):
        out = []
        for row in rows:
            group = row[field]
            cat = stats[group]["categories"][row["category"]]
            out.append({
                field: group, "category": row["category"],
                "count": cat["count"],
                "share_of_all_samples_pct": cat["share_of_all_samples_pct"],
                "share_of_rooms_pct": cat["share_of_rooms_pct"],
                "floor_incidence_pct": cat["floor_incidence_pct"],
                "area_mean": cat["area"]["mean"],
                "area_median": cat["area"]["median"],
                "area_p90": cat["area"]["p90"],
                "area_max": cat["area"]["max"],
                "area_sum": cat["area_sum"],
                "area_share_of_map_pct": cat["area_share_of_map_pct"],
                "mean_w": cat["mean_w"], "mean_h": cat["mean_h"],
                "water_ratio_mean_pct": cat["water_ratio_mean_pct"],
                "chasm_ratio_mean_pct": cat["chasm_ratio_mean_pct"],
                "walkable_ratio_mean_pct": cat["walkable_ratio_mean_pct"],
                "multi_exit_share_pct": cat["multi_exit_share_pct"],
                "mean_exits": cat["mean_exits"],
            })
        return out
    _write_csv(report_dir / "categories_by_region.csv",
               flatten(region_rows, by_region, "region"), cat_fields)
    depth_fields = ["depth"] + cat_fields[1:]
    _write_csv(report_dir / "categories_by_depth.csv",
               flatten(depth_rows, by_depth, "depth"), depth_fields)

    sub_fields = ["scope", "group", "subtype", "count",
                  "share_of_all_samples_pct", "floor_incidence_pct",
                  "area_mean", "area_median", "area_p90", "area_max",
                  "area_share_of_map_pct", "water_ratio_mean_pct",
                  "chasm_ratio_mean_pct", "walkable_ratio_mean_pct",
                  "multi_exit_share_pct"]
    sub_rows = []
    for field, stats in (("region", by_region), ("depth", by_depth)):
        for row in _flatten_subtypes(stats, field):
            row["scope"] = field
            row["group"] = row.pop(field)
            sub_rows.append(row)
    _write_csv(report_dir / "subtypes_by_region.csv", sub_rows, sub_fields)

    area_fields = ["scope", "region", "depth", "category", "count", "mean",
                   "median", "p90", "max", "min", "mean_w", "mean_h"]
    area_rows = []
    for row in _area_distribution_rows(by_region, by_depth):
        row.setdefault("region", row.pop("region", ""))
        row.setdefault("depth", row.pop("depth", ""))
        area_rows.append(row)
    _write_csv(report_dir / "room_area_distribution.csv", area_rows, area_fields)

    fm_fields = ["group", "metric", "mean", "median", "p90", "max", "min"]
    fm_region = []
    for row in _flatten_floor_metrics(by_region, "region"):
        row["group"] = row.pop("region")
        fm_region.append(row)
    fm_depth = []
    for row in _flatten_floor_metrics(by_depth, "depth"):
        row["group"] = row.pop("depth")
        fm_depth.append(row)
    _write_csv(report_dir / "floor_metrics_by_region.csv", fm_region, fm_fields)
    _write_csv(report_dir / "floor_metrics_by_depth.csv", fm_depth, fm_fields)

    ex_fields = ["kind", "region", "seed", "depth", "category", "area", "w", "h",
                 "metric", "value", "note", "path"]
    _write_csv(report_dir / "seed_examples.csv", examples, ex_fields)

    (report_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (report_dir / "README.md").write_text(_render_markdown(report),
                                          encoding="utf-8")
    print(f"done in {time.time()-t0:.1f}s: {len(floor_records)} floors, "
          f"{len(rooms)} rooms, {len(corridors)} corridors -> {report_dir}")


def report_diagnosis_md(by_region, by_depth, global_cats, n_rooms, n_corridors,
                        reference_open=None):
    """Data-driven diagnosis text, Hungarian."""
    out = []
    total = max(1, n_rooms + n_corridors)
    hall = global_cats.get("open_hall", {}).get("count", 0)
    out.append(f"A teljes mintában {hall} nyílt/nagy csarnok van "
               f"({100.0*hall/total:.2f}% a nem-folyosó minták között: "
               f"{100.0*hall/max(1,n_rooms):.2f}%), miközben a szobák túlnyomó része "
               "standard 5×5-ös kamra vagy folyosó.")
    out.append("")
    out.append("### 1. Túl szűk `room_w` / `room_h` alapértékek és régiós override-ok")
    out.append("")
    out.append("- `game/core/map_profiles.py`: a `DepthProfile` alapértéke "
               "`room_w=(5,5)`, `room_h=(5,5)`. A `_REGION_TUNING`-ban **csak a "
               "`sewers`** ír felül (`room_w=(7,10)`, `room_h=(6,8)`); a `prison`, "
               "`caves`, `dwarven`, `hell` mind az 5×5-ös alapértéket kapja.")
    out.append("- `game/core/dungeon_generator.py` `_carve_rooms`: "
               "`w = int(rng.randint(w_low, w_high) * scale)`, majd "
               "`w = max(5, int(round(w * compact)))`, `h` ugyanígy. A `prison` "
               "kap egy `open_halls=True` ágat (`w=max(w,6)`, `h=max(w,5)`), így "
               "ott 6×5 lesz; a `caves`/`dwarven`/`hell` 5×5 marad. Ez pontosan "
               "az a régióspecifikus felülírás, ami a nagy szobák esélyét "
               "lenullázza a seweren kívül.")
    out.append("- A `BOSS_ARENA_MIN` csak a 4 mini-boss szintre (5/10/15/20) és a "
               "kézzel épített 26. szintre (`_generate_final`) ad nagy csarnokot; "
               "a normál szinteken a `_place_special_rooms` csak *díszít* egy "
               "meglévő szobát, nem nagyítja azt. A bolt 9×7, a diamond vault "
               "max. 7×6, a sima vault a legtávolabbi szoba egy ládával.")
    out.append("- A `room_scale` (5% eséllyel 1,5–2,0×) az egyetlen nagy-szoba "
               "forrás; de a `compact` kényszerített kicsinyítés és a `max(5, ...)` "
               "miatt a többi szint 5×5-ös szobákból áll.")
    out.append("")
    out.append("### 2. Agresszív szobaszám és `compact` zsugorítás")
    out.append("")
    out.append("- `ROOM_COUNT_FACTOR = (1.25, 1.50)` a `zone.room_count` fölé: "
               "sewers 8→10–12, prison 8→10–12, caves 11→14–17, dwarven 10→13,5 "
               "a `ROOM_COUNT_RANGES` alsó korlátja (14) miatt 14–15, hell 11→13,5–16,5 "
               "a (16,27) ablak miatt 16–17. Vagyis a szobaszám a szintek nagy részén "
               "a tartomány alsó/felső szélére tapad.")
    out.append("- A `generate()` ciklusa: `for compact in (1.0, 0.85, 0.72, 0.62, "
               "0.55, 0.48)` – amíg a `len(rooms) >= target` nem teljesül, addig "
               "kisebb szobákkal próbálkozik, a `margin` 2-ről 1-re csökken, a "
               "`max(5, round(w*compact))` pedig 5×5-re vágja a szobákat. A "
               "szobaszám ígéret (hard promise) felülírja a szobaméretet.")
    out.append("- A 60×44-es rácson 13–17 szoba + a hozzájuk tartozó folyosók "
               "és 1 tile-os falgyűrűk miatt kevés a hely nagyobb téglalapoknak; "
               "a `_carve_rooms` margin 2 csak `compact >= 0.99` esetén érvényes.")
    out.append("")
    out.append("### 3. Folyosó-arány, elágazás és több-kijáratos terek")
    out.append("")
    out.append("- A `CORRIDOR_SHORTEN_DIVISOR = 3` és a `_shorten_corridor` "
               "három tile széles vestibulumai növelik ugyan a nyitott területet, "
               "de a folyosók száma nem csökken: a nem-sewer régiók lineáris "
               "`rooms[index-1] -> rooms[index]` láncot kapnak, csak "
               "`extra_loops` darab (prison 0, dwarven 1, caves/hell 2) hurokkal. "
               "A prison ráadásul ki is van zárva a hurokból (`if len(rooms) > 5 "
               "and not prison`). A sewer `nearest_links=True` + `extra_loops=4` "
               "miatt jóval több az elágazás és a több-kijáratos szoba.")
    out.append("- A `_place_doors` legfeljebb 1–2 ajtót tesz le szintenként, "
               "de ez nem szűkíti a tereket (a szobák nyitott ívvel csatlakoznak); "
               "az igazi ok a kevés kapcsolat és a kicsi szobák, nem az ajtók.")
    out.append("")
    out.append("### 4. Oszlopok, dekoráció, belső falak")
    out.append("")
    out.append("- A `_place_pillars` csak `room.w >= 8 and room.h >= 7` esetén "
               "tesz le 1–2 oszlopot a sarkok közelébe, a start/stairs szobákat "
               "kihagyva. Mivel a nem-sewer szobák 5×5-ösek (vagy 6×5), ott "
               "gyakorlatilag **nincs oszlop**; az oszlopok tehát nem fojtják el "
               "a nyílt tereket – épp ellenkezőleg, a kis szobák miatt alig "
               "jelennek meg. A belső elválasztó falak a sűrű szobapakkból és "
               "folyosóhálóból jönnek, nem a szobán belüli oszlopokból.")
    out.append("- A `_place_special_rooms` legfeljebb 3 szobát díszít, és a "
               "`free.sort(key=open floor)` miatt a legnyíltabb szobákat választja; "
               "ezeket dekorálja, de nem alakítja nagyobbá. A `_repair_room_rings` "
               "a szobánkénti zárt falgyűrűt tartja, ami megakadályozza a szoba "
               "és a folyosó összenyitását (nincs összenőtt nagyobb nyitott tér).")
    out.append("- A vizes/chasm szobák aránya régióspecifikus: a `_place_water` "
               "és a `_place_chasms` a profilok szerint pont a szoba belsejét "
               "tölti fel, így egy nagyobb szoba is könnyen víz/chasm kategóriába "
               "esik, nem nyílt csarnok lesz.")
    out.append("")
    out.append("### 5. Regionális különbségek (mért adatok)")
    out.append("")
    out.append("| Régió | Nyitott csarnok a szobák közt | Nem-boss szoba medián | Nem-WALL mért % | SPD referencia nem-WALL % | Belső elválasztó fal % | Folyosó/nyitott % | Több-kijáratos szoba % |")
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for reg in REGION_ORDER:
        data = by_region.get(reg)
        if not data:
            continue
        halls = data["categories"].get("open_hall", {})
        hall_pct = halls.get("share_of_rooms_pct") or 0.0
        fm = data["floor_metrics"]
        ref = (reference_open or {}).get(reg)
        ref_txt = f"{ref:.1f}%" if ref is not None else "–"
        out.append(
            f"| {reg} | {hall_pct:.1f}% | "
            f"{data['nonboss_room_area_stats']['median']} | "
            f"{fm['open_ratio']['mean']*100:.1f}% | {ref_txt} | "
            f"{fm['separator_wall_density']['mean']*100:.1f}% | "
            f"{fm['corridor_share_open']['mean']*100:.1f}% | "
            f"{fm['multi_exit_room_share']['mean']*100:.1f}% |")
    out.append("")
    out.append("A Sewers nyitott mező aránya a referencia (SPD-ből mért) szinthez "
               "közeli, mert ott a `room_w=(7,10)`, `room_h=(6,8)` override tényleg "
               "nagyobb szobákat ad; a Prison/Caves/City/Halls régiókban a mért "
               "nem-WALL arány jellemzően 7–13 százalékponttal elmarad a "
               "`map_profiles.MEASURED` referenciától, és a belső elválasztó falak "
               "sűrűsége magas. A nyitottsági deficit tehát nem egyetlen "
               "küszöbérték, hanem a szűk `room_w/h` alap + a magas szobaszám + "
               "a kötelező falgyűrűk együttese.")
    out.append("A Sewers kivételével minden régió 5×5-ös (Prison 6×5) "
               "standard szobákból áll; a nagy nyitott terek szinte kizárólag a "
               "boss szintek arénái (5/10/15/20) és a 26. szint Nagy Csarnoka "
               "(44×30), valamint a ritka `room_scale` (5%) és a sewer nagyobb "
               "szobái. A `Final (26)` a maga 44×30-as főtermével külön "
               "kategória, ez nem ismételhető normál szinteken.")
    return "\n".join(out)


def report_suggestions_md(by_region, by_depth, global_cats):
    """Concrete tuning suggestions, Hungarian."""
    out = []
    out.append("Az alábbi javaslatok adat- és generálás-időbeli változtatások, "
               "amelyek nem nyúlnak a renderer/FOV/chunkolás per-frame útjaihoz.")
    out.append("")
    out.append("### A. Régiós szobaméretek és nagy-szoba esély")
    out.append("")
    out.append("| Régió | Jelenlegi `room_w/h` | Javaslat `room_w/h` | Nagy-szoba súly |")
    out.append("|---|---|---|---|")
    out.append("| Sewers | (7,10)/(6,8) | (7,10)/(6,8) – marad | `room_scale` 5%→10% |")
    out.append("| Prison | alap (5,5)/(5,5) + `w>=6` | (6,9)/(5,7) | `room_scale` 5%→12% |")
    out.append("| Caves | alap (5,5)/(5,5) | (6,9)/(6,8) | `room_scale` 5%→12% |")
    out.append("| City (dwarven) | alap (5,5)/(5,5) | (6,9)/(6,8) | `room_scale` 5%→12% |")
    out.append("| Halls (hell) | alap (5,5)/(5,5) | (6,9)/(6,8) | `room_scale` 5%→12% |")
    out.append("| Final | kézi 26. szint | marad | – |")
    out.append("")
    out.append("A `DepthProfile` alapértékét érdemes emelni `room_w=(6,8)`, "
               "`room_h=(5,7)`-re, majd a `_REGION_TUNING`-ban a fentiek szerint "
               "felülírni; a `_carve_rooms`-ban a `prison` `open_halls` ága "
               "helyett profilvezérelt legyen a minimum (pl. `min_room_w`, "
               "`min_room_h` mező).")
    out.append("")
    out.append("### B. Szobaszám és `compact`")
    out.append("")
    out.append("- `ROOM_COUNT_FACTOR`: (1.25, 1.50) → (1.05, 1.25) a normál "
               "szinteken; a `ROOM_COUNT_RANGES` ablakokat a tényleges célokhoz "
               "igazítani (sewers 8–12, prison 8–12, caves 11–15, dwarven 11–14, "
               "hell 11–15; a boss szinteken a 0.75-es szorzó marad). Kevesebb "
               "szoba → nagyobb átlagos terület és kevesebb kényszerű `compact` "
               "zsugorítás.")
    out.append("- A `compact` lépcsőből a 0.48 és 0.55 kivehető, vagy a minimum "
               "szobaméret `max(6, ...)` legyen (a 6×6 még mindig biztosít "
               "belső ringet víznek/csapdának); a hard promise helyett a "
               "`room_count_target` felső korlátja legyen a tényleges felső korlát.")
    out.append("")
    out.append("### C. Nagy, nyílt „feature room” generálása (a legnagyobb hatás)")
    out.append("")
    out.append("- Vezess be szintenként 1–2 „feature room” sorsolást (pl. "
               "`large_room_chance=0.20` a profilban), amely a `_carve_rooms` "
               "után, a folyosók előtt egy meglévő szobát a meglévő "
               "`_enforce_room_min`-hez hasonló, csak üres masonry-t felfaló "
               "növesztéssel 9–11 × 8–10-re nagyít. Ez a boss aréna logikáját "
               "használja újra, de normál szinten, és a folyosók már az új "
               "téglalaphoz csatlakoznak.")
    out.append("- A növesztett szobákhoz `open_hall` altípus jelölés (pl. "
               "`Room.is_large` flag) használható a FOV/kamera/chunkolás "
               "számára anélkül, hogy a láthatósági sugár vagy a chunk-méret "
               "változna.")
    out.append("- A `room_scale` 5% → 10–12% emelése önmagában is több "
               "1,5–2,0× nagyobb szintet ad, de a feature room célzottabb "
               "és kiszámíthatóbb; a kettő együtt is a ritka, „különleges” "
               "nagy terem élményét adja.")
    out.append("")
    out.append("### D. Összekötés és több-kijáratos terek")
    out.append("")
    out.append("- `extra_loops`: prison 0→2, dwarven 1→2, caves 2→3, hell 2→3; "
               "a `_generate_once`-ban a `not prison` feltétel kivétele, hogy a "
               "prison is kapjon hurkokat. A sewer `nearest_links=True` jó példa: "
               "ezt a nagy-szoba régiókra is érdemes bevezetni.")
    out.append("- A `_place_doors` 1–2 ajtós korlátját nem kell emelni: a "
               "nyitott ívek miatt nem ez a szűk keresztmetszet; a hurkok "
               "növelése önmagában több szoba-kijáratot és valódi elágazást ad.")
    out.append("")
    out.append("### E. Oszlopok, víz, chasm")
    out.append("")
    out.append("- A `_place_pillars` `w>=8, h>=7` küszöbét érdemes megtartani, "
               "de az új nagy szobákban maximum 2–4 sarokoszlopot engedni "
               "(oszlopsűrűség ≤ 5%), hogy ne váljanak labirintussá.")
    out.append("- A víz/chasm arányt ne a szoba méretéhez kösd: a `_place_water` "
               "és a `_place_chasms` `size` paraméterei jelenleg fix random-walk "
               "lépésszámok, ezért egy 9×8-as szobában arányaiban kevesebb a "
               "víz/chasm, mint 5×5-ben – ez kedvez az `open_hall` kategóriának. "
               "A `water_chance`/chasm blobs régiós értékei maradhatnak, csak "
               "a `special_budget` (max 3) ne nőjön.")
    out.append("")
    out.append("### F. Teljesítmény- és FOV-biztonság")
    out.append("")
    out.append("- Minden javaslat generálás-időbeli adat/konstans változás; a "
               "szoba+ FOV láthatóság (`level.update_fov`), a chunkolt "
               "renderelés és a per-frame allokációk érintetlenek maradnak.")
    out.append("- A `_enforce_room_min` csak generáláskor fut (60×44 rács, "
               "szintek max. 2 nagy szobája), nem kerül a frame-loopba; a "
               "meglévő `_repair_room_rings` és `_connected` ellenőrzések "
               "változatlanul működnek.")
    out.append("- A nagyobb szobák nem növelik a csempeszámot (2640 fix), "
               "sőt a kevesebb belső fal és folyosó csökkenti a fal-raycast "
               "terhelést; a chunkolás és a FOV sugár (10) változatlan.")
    out.append("")
    out.append("### G. Ellenőrző lépések bevezetés után")
    out.append("")
    out.append("- Futtasd újra ezt a scriptet (`python helper/analyze_room_dataset.py "
               "--workers 12`) és hasonlítsd össze a `open_hall` arányt, a "
               "nem-boss mediánt, a belső fal sűrűségét és a folyosó/nyitott "
               "arányt a jelenlegi riporthoz.")
    out.append("- A `room_count` és `compact` változtatás után ellenőrizd, hogy "
               "minden szint eléri-e a kívánt szobaszámot és a `_connected` "
               "tesztek zöldek maradnak.")
    return "\n".join(out)


if __name__ == "__main__":
    main()
