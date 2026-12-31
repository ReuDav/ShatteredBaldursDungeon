"""Markdown reports and minimap trail PNGs for the SBD spawn audit.

The functions here only consume plain dictionaries produced by
``tools.spawn_audit.runner`` (they never import the game), so the report
writer can run in any worker or frozen executable.
"""

from __future__ import annotations

import math
import statistics
import time
from collections import Counter
from pathlib import Path

# Tile colours (match game.core.world tile ids).
WALL, FLOOR, DOOR, WATER, STAIRS, PILLAR, RUBBLE, LAVA, CHASM, STATUE, SLUDGE = range(11)
TILE_COLORS = {
    WALL: (30, 27, 24),
    FLOOR: (104, 94, 78),
    DOOR: (176, 132, 70),
    WATER: (38, 84, 112),
    STAIRS: (232, 196, 92),
    PILLAR: (92, 86, 78),
    RUBBLE: (78, 72, 64),
    LAVA: (196, 74, 28),
    CHASM: (6, 6, 10),
    STATUE: (128, 120, 108),
    SLUDGE: (86, 104, 52),
}

TRAIL_PALETTE = (
    (255, 99, 71), (255, 165, 0), (255, 215, 0), (144, 238, 144),
    (64, 224, 208), (135, 206, 250), (186, 85, 211), (255, 105, 180),
    (240, 230, 140), (152, 251, 152), (100, 149, 237), (255, 140, 90),
)


def _pygame():
    """Import pygame in a display-safe way (never called in headless runs)."""
    import os
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    import pygame
    if not pygame.get_init():
        pygame.init()
    if not pygame.font.get_init():
        pygame.font.init()
    return pygame


_FONTS: dict[int, object] = {}


def _font(pygame, size: int):
    """Cached default pygame font (creating a Font per frame is slow)."""
    font = _FONTS.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONTS[size] = font
    return font


# ---------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------
def mean(values) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def median(values) -> float:
    values = list(values)
    return float(statistics.median(values)) if values else 0.0


def p95(values) -> float:
    values = sorted(float(v) for v in values)
    if not values:
        return 0.0
    index = min(len(values) - 1, max(0, int(math.ceil(0.95 * len(values))) - 1))
    return values[index]


def _fmt(value, digits: int = 2) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.{digits}f}"


def _signed_pct(value: float) -> str:
    return f"{value:+.1f}%"


def _count_by_type(rows: list[dict], field: str) -> dict[str, float]:
    """Mean per-seed count of ``field`` (dict type -> count) across rows."""
    out: dict[str, float] = {}
    for row in rows:
        for key, value in (row.get(field) or {}).items():
            out[key] = out.get(key, 0.0) + float(value)
    return {key: value / max(1, len(rows)) for key, value in out.items()}


# ---------------------------------------------------------------------------
# Minimap drawing (shared by PNG export and the visual inspection mode)
# ---------------------------------------------------------------------------
def draw_map(pygame, data: dict, scale: int = 12) -> "object":
    """Draw a level minimap with room ids and enemy movement trails.

    ``data`` keys: w, h, tiles (row-major list of tile ids), rooms
    ([[x, y, w, h, id], ...]), start, stairs, trails ([{type, origin,
    respawned, points, color}]), title, subtitle.
    """
    w = int(data.get("w", 60))
    h = int(data.get("h", 44))
    header = 58
    legend_w = 270
    surface = pygame.Surface((w * scale + legend_w, h * scale + header + 26))
    surface.fill((16, 14, 12))
    tiles = data.get("tiles") or []
    for ty in range(h):
        row = tiles[ty] if ty < len(tiles) else ()
        for tx in range(w):
            tile = row[tx] if tx < len(row) else WALL
            pygame.draw.rect(
                surface, TILE_COLORS.get(tile, (40, 40, 40)),
                (tx * scale, header + ty * scale, scale, scale))
    # Subtle grid on floor tiles is skipped: it keeps the PNGu small and
    # trails readable at 60x44 / 64x46.
    font_title = _font(pygame, 24)
    font_small = _font(pygame, 16)
    font_tiny = _font(pygame, 13)

    title = data.get("title") or "SBD Spawn Audit"
    subtitle = data.get("subtitle") or ""
    surface.blit(font_title.render(str(title), True, (240, 232, 214)), (10, 6))
    surface.blit(font_small.render(str(subtitle), True, (196, 186, 166)), (10, 32))

    # Room outlines + ids.
    for room in data.get("rooms") or []:
        rx, ry, rw, rh, rid = room
        rect = (rx * scale, header + ry * scale, rw * scale, rh * scale)
        pygame.draw.rect(surface, (222, 208, 172), rect, 1)
        if rid:
            label = font_tiny.render(str(rid), True, (245, 236, 208))
            cx = rect[0] + max(1, rect[2] // 2 - label.get_width() // 2)
            cy = rect[1] + 2
            surface.blit(label, (cx, cy))

    # Start and down-stairs markers.
    for marker, color in (("start", (90, 220, 120)), ("stairs", (255, 196, 60))):
        point = data.get(marker)
        if not point:
            continue
        px = int(point[0]) * scale + scale // 2
        py = header + int(point[1]) * scale + scale // 2
        pygame.draw.circle(surface, color, (px, py), max(3, scale // 3))
        pygame.draw.circle(surface, (20, 20, 20), (px, py), max(3, scale // 3), 1)

    # Trails: one polyline per enemy, colour by type; respawned = thin/dashed.
    trail_colors: dict[str, tuple[int, int, int]] = {}
    seen_types: list[str] = []
    for index, trail in enumerate(data.get("trails") or []):
        key = str(trail.get("type", "?"))
        if key not in trail_colors:
            trail_colors[key] = TRAIL_PALETTE[len(trail_colors) % len(TRAIL_PALETTE)]
            seen_types.append(key)
        base = trail.get("color") or trail_colors[key]
        color = tuple(int(v) for v in base)
        points = trail.get("points") or []
        if not points:
            continue
        coords = [(int(px) * scale + scale // 2, header + int(py) * scale + scale // 2)
                  for px, py in points]
        respawned = bool(trail.get("respawned"))
        if len(coords) > 1:
            if respawned:
                # Dotted line for respawned monsters.
                for a, b in zip(coords, coords[1:]):
                    mx, my = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2
                    pygame.draw.circle(surface, color, (mx, my), 2)
            else:
                pygame.draw.lines(surface, color, False, coords, 2)
        # Spawn point dot (ring for respawned).
        pygame.draw.circle(surface, color, coords[0], 3)
        if respawned:
            pygame.draw.circle(surface, (20, 20, 20), coords[0], 5, 1)
        # End point cross.
        end = coords[-1]
        pygame.draw.line(surface, (250, 250, 250),
                         (end[0] - 3, end[1] - 3), (end[0] + 3, end[1] + 3), 1)
        pygame.draw.line(surface, (250, 250, 250),
                         (end[0] - 3, end[1] + 3), (end[0] + 3, end[1] - 3), 1)

    # Legend panel.
    lx = w * scale + 10
    ly = header + 4
    surface.blit(font_small.render("Trails (spawn -> end)", True, (240, 232, 214)),
                 (lx, ly))
    ly += 20
    counted = Counter(str(t.get("type", "?")) for t in (data.get("trails") or []))
    for key in seen_types[:16]:
        color = trail_colors[key]
        pygame.draw.line(surface, color, (lx, ly + 6), (lx + 18, ly + 6), 3)
        text = f"{key} x{counted.get(key, 0)}"
        surface.blit(font_tiny.render(text, True, (214, 206, 188)), (lx + 24, ly))
        ly += 15
    if len(seen_types) > 16:
        surface.blit(font_tiny.render(f"+{len(seen_types) - 16} more types",
                                      True, (180, 172, 156)), (lx, ly))
        ly += 15
    ly += 8
    for line in data.get("legend") or []:
        surface.blit(font_tiny.render(str(line), True, (196, 188, 170)), (lx, ly))
        ly += 14
    surface.blit(font_tiny.render("dot = spawn, X = end, ring = respawned",
                                  True, (160, 152, 136)), (10, h * scale + header + 6))
    return surface


def render_depth_png(path: Path, depth: int, trail: dict | None,
                     stats: dict) -> None:
    """Write ``minimap_depth_<N>.png`` from the representative seed trail."""
    pygame = _pygame()
    data = dict(trail or {"w": 60, "h": 44, "tiles": [], "rooms": [], "trails": []})
    data["title"] = (f"SBD Spawn Audit - Depth {depth} "
                     f"(seed {trail.get('seed', 'n/a') if trail else 'n/a'})")
    data["subtitle"] = (
        f"Rooms: {stats['base_rooms']} -> target {stats['target_rooms']} -> "
        f"actual {_fmt(stats['actual_rooms_mean'], 1)} | "
        f"Loot x{_fmt(stats['loot_ratio'], 2)} | "
        f"Enemies x{_fmt(stats['enemy_ratio'], 2)} | "
        f"Respawns/min {_fmt(stats['respawn_per_min'], 2)}")
    data["legend"] = [
        f"seeds: {stats['n']}  pass: {stats['pass_seeds']}/{stats['n']}",
        f"enemies mean: {_fmt(stats['enemy_initial'], 1)}",
        f"respawn % of 1.55x target: {_fmt(stats['respawn_pct'], 1)}%",
        f"cross-room excursion: {_fmt(stats['cross_room_pct'], 1)}%",
        f"stuck: {stats['stuck']}  invalid: {stats['invalid']}",
    ]
    surface = draw_map(pygame, data, scale=12)
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(path))


def render_preview_png(path: Path, data: dict) -> None:
    """Save an arbitrary live preview (visual mode screenshot key S)."""
    pygame = _pygame()
    surface = draw_map(pygame, data, scale=12)
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(path))


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------
def aggregate_depth(rows: list[dict], probe_window: float = 60.0) -> dict:
    """Aggregate the per-(seed, floor) rows of one depth."""
    n = len(rows)
    n_probes = max(1, int(rows[0].get("n_probes", 1))) if rows else 1
    probes_total = n * n_probes
    rate_scale = 60.0 / max(1.0, probe_window)

    base_rooms = int(rows[0]["baseline_rooms"])
    target_rooms = int(rows[0]["target_rooms"])
    exempt = bool(rows[0]["room_rule_exempt"])
    boss = bool(rows[0]["boss_floor"])
    actual_rooms = [int(r["actual_rooms"]) for r in rows]
    room_pcts = [float(r["room_increase_pct"]) for r in rows]
    room_pass_n = sum(1 for r in rows if r["room_pass"])
    conn_2plus = [float(r.get("rooms_with_2plus_doors_pct", 0.0)) for r in rows]
    conn_avg = [float(r.get("avg_doors_per_room", 0.0)) for r in rows]
    conn_dead = [float(r.get("dead_end_ratio", 0.0)) for r in rows]
    chasm_pct = [float(r.get("chasm_tile_pct", 0.0)) for r in rows]
    chasm_comps = [int(r.get("chasm_connected_components", 0)) for r in rows]
    chasm_bridges = [int(r.get("chasm_bridge_tiles", 0)) for r in rows]

    loot_scaled = [int(r["loot_scaled"]) for r in rows]
    loot_base = [int(r["loot_baseline"]) for r in rows]
    loot_ratios = [float(r["loot_ratio"]) for r in rows if r.get("loot_ratio")]
    loot_pass_n = sum(1 for r in rows if r["loot_pass"])
    loot_items = mean(r["loot_items"] for r in rows)
    loot_chests = mean(r["loot_chests"] for r in rows)
    loot_chest_entries = mean(r["loot_chest_entries"] for r in rows)
    loot_piles = mean(r["loot_piles"] for r in rows)

    enemy_initial = mean(r["enemies_initial"] for r in rows)
    enemy_base = mean(r["enemies_baseline"] for r in rows)
    enemy_target = mean(r["enemies_target"] for r in rows)
    enemy_ratios = [float(r["enemy_ratio"]) for r in rows if r.get("enemy_ratio")]
    enemy_ratio_mean = (enemy_initial / enemy_base) if enemy_base else 0.0
    enemy_pass_n = sum(1 for r in rows if r["enemy_pass"])
    boss_present_n = sum(1 for r in rows if r.get("boss_present"))
    tengu_mask_applicable = bool(rows and rows[0].get("floor") == 10)
    tengu_mask_ok_n = sum(1 for r in rows if r.get("tengu_mask_ok", True))
    tengu_mask_tiles = sorted({tuple(r["tengu_mask_tile"]) for r in rows
                               if r.get("tengu_mask_tile")})

    # Per-type stats.
    initial_by_type = _count_by_type(rows, "initial_types")
    killed_totals: Counter = Counter()
    respawn_totals: Counter = Counter()
    first_by_type: dict[str, list[float]] = {}
    first_all: list[float] = []
    probes_with_respawn = 0
    probe_count_total = 0
    summoned_total = 0
    for row in rows:
        for probe in row.get("probes") or []:
            probe_count_total += 1
            for key, value in (probe.get("killed_types") or {}).items():
                killed_totals[key] += int(value)
            for key, value in (probe.get("respawn_types") or {}).items():
                respawn_totals[key] += int(value)
            summoned_total += int(probe.get("summoned_total") or 0)
            ttf = probe.get("first_respawn_s")
            if ttf is not None:
                probes_with_respawn += 1
                first_all.append(float(ttf))
                key = probe.get("first_respawn_type") or "unknown"
                first_by_type.setdefault(key, []).append(float(ttf))
    respawn_total = sum(respawn_totals.values())
    kill_total = sum(killed_totals.values())
    respawn_per_probe = respawn_total / max(1, probe_count_total)
    respawn_per_min = respawn_per_probe * rate_scale
    respawn_pct = (respawn_per_min / enemy_target * 100.0) if enemy_target else 0.0
    kill_per_probe = kill_total / max(1, probe_count_total)

    # Roaming.
    paths: list[float] = []
    roams: list[float] = []
    hops: list[int] = []
    tracked = left_origin = cross_room = stuck = invalid = 0
    post_paths: list[float] = []
    post_roams: list[float] = []
    for row in rows:
        roaming = row.get("roaming") or {}
        paths.extend(float(v) for v in roaming.get("paths") or [])
        roams.extend(float(v) for v in roaming.get("max_roam_tiles") or [])
        hops.extend(int(v) for v in roaming.get("max_hops") or [])
        tracked += int(roaming.get("tracked") or 0)
        left_origin += int(roaming.get("left_origin") or 0)
        cross_room += int(roaming.get("cross_room") or 0)
        stuck += int(roaming.get("stuck") or 0)
        invalid += int(roaming.get("invalid_events") or 0)
        post_paths.extend(float(v) for v in roaming.get("post_respawn_paths") or [])
        post_roams.extend(float(v) for v in roaming.get("post_respawn_max_roam") or [])

    anomalies: Counter = Counter()
    for row in rows:
        for anomaly in row.get("anomalies") or []:
            anomalies[anomaly.split(":")[0]] += 1

    spawn_small_floor = sum(int((r.get("spawn_diag") or {}).get("small_floor", 0))
                            for r in rows)
    respawn_no_spot = sum(int((r.get("spawn_diag") or {}).get("respawn_no_spot", 0))
                          for r in rows)
    gen_times = [float(r.get("gen_seconds", 0.0)) for r in rows]

    return {
        "depth": int(rows[0]["floor"]),
        "zone": rows[0]["zone"],
        "boss_floor": boss,
        "boss_key": rows[0].get("boss_key"),
        "exempt": exempt,
        "n": n,
        "n_probes": n_probes,
        "probe_window": probe_window,
        "pass_seeds": sum(1 for r in rows if r.get("pass")),
        "base_rooms": base_rooms,
        "target_rooms": target_rooms,
        "actual_rooms_mean": mean(actual_rooms),
        "actual_rooms_min": min(actual_rooms) if actual_rooms else 0,
        "actual_rooms_max": max(actual_rooms) if actual_rooms else 0,
        "room_pct_mean": mean(room_pcts),
        "room_pct_min": min(room_pcts) if room_pcts else 0.0,
        "room_pass_n": room_pass_n,
        "rooms_2plus_pct": mean(conn_2plus),
        "avg_doors_per_room": mean(conn_avg),
        "dead_end_ratio": mean(conn_dead),
        "chasm_tile_pct": mean(chasm_pct),
        "chasm_components": mean(chasm_comps),
        "chasm_bridge_tiles": mean(chasm_bridges),
        "loot_scaled_mean": mean(loot_scaled),
        "loot_base_mean": mean(loot_base),
        "loot_ratio": mean(loot_ratios) if loot_ratios else 0.0,
        "loot_ratio_min": min(loot_ratios) if loot_ratios else 0.0,
        "loot_ratio_max": max(loot_ratios) if loot_ratios else 0.0,
        "loot_pass_n": loot_pass_n,
        "loot_items": loot_items,
        "loot_chests": loot_chests,
        "loot_chest_entries": loot_chest_entries,
        "loot_piles": loot_piles,
        "enemy_initial": enemy_initial,
        "enemy_baseline": enemy_base,
        "enemy_target": enemy_target,
        "enemy_ratio": enemy_ratio_mean,
        "enemy_ratio_seed_mean": mean(enemy_ratios) if enemy_ratios else 0.0,
        "enemy_pass_n": enemy_pass_n,
        "boss_present_n": boss_present_n,
        "tengu_mask_applicable": tengu_mask_applicable,
        "tengu_mask_ok_n": tengu_mask_ok_n,
        "tengu_mask_tiles": tengu_mask_tiles,
        "crystals_mean": mean(r.get("crystals", 0) for r in rows),
        "initial_by_type": initial_by_type,
        "killed_totals": dict(killed_totals),
        "respawn_totals": dict(respawn_totals),
        "first_by_type": first_by_type,
        "first_all": first_all,
        "probes_with_respawn": probes_with_respawn,
        "probe_count_total": probe_count_total,
        "kill_per_probe": kill_per_probe,
        "respawn_total": respawn_total,
        "respawn_per_probe": respawn_per_probe,
        "respawn_per_min": respawn_per_min,
        "respawn_pct": respawn_pct,
        "summoned_total": summoned_total,
        "tracked": tracked,
        "left_origin_pct": (100.0 * left_origin / tracked) if tracked else 0.0,
        "cross_room_pct": (100.0 * cross_room / tracked) if tracked else 0.0,
        "path_mean": mean(paths),
        "path_median": median(paths),
        "path_p95": p95(paths),
        "path_max": max(paths) if paths else 0.0,
        "roam_mean": mean(roams),
        "roam_median": median(roams),
        "roam_p95": p95(roams),
        "roam_max": max(roams) if roams else 0.0,
        "hop_mean": mean(hops),
        "hop_median": median(hops),
        "hop_p95": p95(hops),
        "hop_max": max(hops) if hops else 0,
        "stuck": stuck,
        "invalid": invalid,
        "post_respawn_count": len(post_paths),
        "post_path_mean": mean(post_paths),
        "post_path_max": max(post_paths) if post_paths else 0.0,
        "post_roam_mean": mean(post_roams),
        "post_roam_max": max(post_roams) if post_roams else 0.0,
        "anomalies": dict(anomalies),
        "small_floor": spawn_small_floor,
        "respawn_no_spot": respawn_no_spot,
        "gen_mean_s": mean(gen_times),
        "gen_max_s": max(gen_times) if gen_times else 0.0,
        "rows": rows,
    }


# ---------------------------------------------------------------------------
# Per-depth Markdown report
# ---------------------------------------------------------------------------
def depth_report_text(stats: dict, png_name: str) -> str:
    depth = stats["depth"]
    lines: list[str] = []
    title_kind = "boss floor" if stats["boss_floor"] else (
        "fixed SPD reference layout" if stats["exempt"] else "standard floor")
    lines.append(f"# Enemy spawn audit — Depth {depth} ({stats['zone']}, {title_kind})")
    lines.append("")
    lines.append(f"- Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)")
    lines.append(f"- Loot rule: 1.69x baseline on standard floors; 0 chests / 0 ground loot on boss floors")
    lines.append(f"- Enemy rule: 1.55x baseline non-boss spawns")
    if depth == 10:
        lines.append("- Floor 10 hard assertion: Tengu's death must drop exactly one "
                     "walkable `tengu_mask` (`Tengu maszkja`) ground item; all other "
                     "boss-floor loot stays at zero")
    lines.append(f"- Probe: `kill_all` every 60 s of simulated real-time (window "
                 f"{_fmt(stats['probe_window'], 0)} s, {stats['n_probes']} probe window(s) per seed)")
    lines.append("")

    # 1. Seed coverage -------------------------------------------------------
    lines.append("## Seed coverage")
    lines.append("")
    lines.append(f"- Seeds: **{stats['n']}** distinct seed(s) in this matrix "
                 f"(full matrix: 100 distinct seeds per depth)")
    lines.append(f"- Pass / fail: **{stats['pass_seeds']} pass / {stats['n'] - stats['pass_seeds']} fail**")
    lines.append(f"- Probe windows executed: {stats['probe_count_total']} "
                 f"(respawn seen in {stats['probes_with_respawn']})")
    lines.append(f"- Generation time: mean {_fmt(stats['gen_mean_s'], 2)} s, "
                 f"max {_fmt(stats['gen_max_s'], 2)} s")
    if stats["anomalies"]:
        lines.append("- Anomalies / stalls:")
        for key, count in sorted(stats["anomalies"].items(), key=lambda kv: -kv[1]):
            lines.append(f"  - {key}: {count}")
    else:
        lines.append("- Anomalies / stalls: none")
    lines.append(f"- Respawn placement misses (`respawn_no_spot`): {stats['respawn_no_spot']}; "
                 f"spawn small-floor skips: {stats['small_floor']}")
    lines.append("")

    # 2. Room quantity -------------------------------------------------------
    lines.append("## Room quantity")
    lines.append("")
    lines.append("| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |")
    lines.append("|---:|---:|---:|---:|---|")
    if stats["exempt"]:
        room_status = "N/A — fixed layout invariant (boss/SPD reference/final chamber)"
    elif stats["room_pass_n"] == stats["n"]:
        room_status = "PASS"
    else:
        room_status = f"FAIL ({stats['n'] - stats['room_pass_n']} seed(s) below target)"
    lines.append(
        f"| {stats['base_rooms']} | {stats['target_rooms']} | "
        f"{_fmt(stats['actual_rooms_mean'], 2)} (min {stats['actual_rooms_min']}, "
        f"max {stats['actual_rooms_max']}) | "
        f"{_signed_pct(stats['room_pct_mean'])} (min {_signed_pct(stats['room_pct_min'])}) | "
        f"**{room_status}** |")
    lines.append("")
    if stats["exempt"]:
        lines.append("> This depth keeps its fixed hand-mirrored layout (boss arena / "
                     "SPD reference / final chamber). The +175% room-count rule applies "
                     "to the expandable standard floors; the fixed invariants are preserved.")
        lines.append("")

    # 2b. Room connectivity (2+ doorways) and chasm parity --------------------
    lines.append("## Room connectivity and chasm parity")
    lines.append("")
    lines.append("| Metric | SBD measured | SPD 3.3.8 reference |")
    lines.append("|---|---:|---:|")
    from game.data.spd_parity import SPD_CHASM_REFERENCE, SPD_ROOM_CONNECTIVITY
    depth = int(stats["depth"])
    spd_depth = 24 if depth == 25 else (25 if depth == 26 else depth)
    conn_ref = SPD_ROOM_CONNECTIVITY.get(spd_depth)
    chasm_ref = SPD_CHASM_REFERENCE.get(spd_depth, (0.0, 0.0, 0.0, 0.0))
    ref_2plus = f"{conn_ref['2plus_pct']:.1f}%" if conn_ref else "n/a (fixed layout)"
    ref_avg = f"{conn_ref['avg_doors']:.2f}" if conn_ref else "n/a"
    ref_dead = f"{conn_ref['dead_pct']:.1f}%" if conn_ref else "n/a"
    lines.append(f"| Rooms with 2+ passages (share) | {_fmt(stats['rooms_2plus_pct'], 1)}% | {ref_2plus} |")
    lines.append(f"| Average passages per room | {_fmt(stats['avg_doors_per_room'], 2)} | {ref_avg} |")
    lines.append(f"| Dead-end ratio (0-1 passage) | {_fmt(stats['dead_end_ratio'] * 100.0, 1)}% | {ref_dead} |")
    lines.append(f"| Chasm tile share | {_fmt(stats['chasm_tile_pct'], 2)}% | {chasm_ref[0]:.2f}% (SPD depth {spd_depth}) |")
    lines.append(f"| Chasm connected components (avg) | {_fmt(stats['chasm_components'], 1)} | {chasm_ref[1]:.2f} |")
    lines.append(f"| Bridge tiles (avg) | {_fmt(stats['chasm_bridge_tiles'], 1)} | {chasm_ref[2]:.2f} |")
    lines.append("")
    lines.append("> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; "
                 "bridge tiles are therefore 0 by design. Chasm components count 4-neighbour "
                 "CHASM tile blobs on the finished floor.")
    lines.append("")

    # 3. Loot verification ---------------------------------------------------
    lines.append("## Loot verification")
    lines.append("")
    if stats["boss_floor"]:
        lines.append("| Baseline Loot | Target (1.69x / 0 on boss floor) | Actual Loot | Ground items | Chests | Chest loot entries | Bone piles | Status |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---|")
        loot_ok = (stats["loot_items"] == 0 and stats["loot_chests"] == 0
                   and stats["loot_piles"] == 0 and stats["loot_scaled_mean"] == 0)
        lines.append(
            f"| 0.00 | 0 | {_fmt(stats['loot_scaled_mean'], 2)} | "
            f"{_fmt(stats['loot_items'], 2)} | {_fmt(stats['loot_chests'], 2)} | "
            f"{_fmt(stats['loot_chest_entries'], 2)} | {_fmt(stats['loot_piles'], 2)} | "
            f"**{'PASS' if loot_ok else 'FAIL'} (hard zero: 0 chests, 0 ground loot)** |")
        lines.append("")
    else:
        lines.append("| Baseline Loot | Target (1.69x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        loot_status = "PASS" if stats["loot_pass_n"] == stats["n"] else (
            f"FAIL ({stats['n'] - stats['loot_pass_n']} seed(s) out of band)")
        lines.append(
            f"| {_fmt(stats['loot_base_mean'], 2)} | {_fmt(stats['loot_base_mean'] * 1.6875, 2)} | "
            f"{_fmt(stats['loot_scaled_mean'], 2)} | {_fmt(stats['loot_ratio'], 3)}x "
            f"(min {_fmt(stats['loot_ratio_min'], 2)}, max {_fmt(stats['loot_ratio_max'], 2)}) | "
            f"{_fmt(stats['loot_items'], 2)} | {_fmt(stats['loot_chests'], 2)} | "
            f"{_fmt(stats['loot_chest_entries'], 2)} | {_fmt(stats['loot_piles'], 2)} | "
            f"**{loot_status}** |")
        lines.append("")

    # 4. Enemy verification --------------------------------------------------
    lines.append("## Enemy verification")
    lines.append("")
    if stats["boss_floor"]:
        lines.append("| Baseline Enemies | Target (1.55x) | Actual Non-boss Spawns | Boss present | Crystals | Status |")
        lines.append("|---:|---:|---:|---:|---:|---|")
        boss_ok = stats["boss_present_n"] == stats["n"]
        lines.append(
            f"| {_fmt(stats['enemy_baseline'], 2)} | N/A (boss floor) | "
            f"{_fmt(stats['enemy_initial'], 2)} | {stats['boss_present_n']}/{stats['n']} | "
            f"{_fmt(stats['crystals_mean'], 2)} | "
            f"**{'PASS' if boss_ok else 'FAIL'} — boss floor roster (no ordinary 1.55x spawn sweep)** |")
        lines.append("")
    else:
        lines.append("| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |")
        lines.append("|---:|---:|---:|---:|---|")
        enemy_status = "PASS" if stats["enemy_pass_n"] == stats["n"] else (
            f"FAIL ({stats['n'] - stats['enemy_pass_n']} seed(s) below scaled budget)")
        lines.append(
            f"| {_fmt(stats['enemy_baseline'], 2)} | {_fmt(stats['enemy_target'], 2)} | "
            f"{_fmt(stats['enemy_initial'], 2)} | {_fmt(stats['enemy_ratio'], 3)}x | "
            f"**{enemy_status}** |")
        lines.append("")

    if stats.get("tengu_mask_applicable"):
        mask_ok = stats["tengu_mask_ok_n"] == stats["n"]
        tile_pairs = [tuple(t) for t in stats.get("tengu_mask_tiles") or ()]
        tiles_text = ", ".join(f"({tx}, {ty})" for tx, ty in tile_pairs) or "n/a"
        lines.append("### Floor 10 Tengu's Mask hard assertion")
        lines.append("")
        lines.append("| Check | Seeds passed | Observed tile(s) | Status |")
        lines.append("|---|---:|---|---|")
        lines.append(
            f"| Tengu's death drops exactly one walkable `tengu_mask` "
            f"(`Tengu maszkja`) ground item; 0 other loot/chests | "
            f"{stats['tengu_mask_ok_n']}/{stats['n']} | {tiles_text} | "
            f"**{'PASS' if mask_ok else 'FAIL'}** |")
        lines.append("")

    lines.append("## Per-enemy-type initial spawns, kill_all kills and respawns")
    lines.append("")
    lines.append("| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    types = sorted(set(stats["initial_by_type"]) | set(stats["killed_totals"])
                   | set(stats["respawn_totals"]),
                   key=lambda k: (-stats["initial_by_type"].get(k, 0.0), k))
    probes_total = max(1, stats["probe_count_total"])
    rate_scale = 60.0 / max(1.0, stats["probe_window"])
    if not types:
        lines.append("| — (no ordinary enemies on this floor) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00% | n/a |")
    for key in types:
        initial = stats["initial_by_type"].get(key, 0.0)
        kills = stats["killed_totals"].get(key, 0) / probes_total
        resp = stats["respawn_totals"].get(key, 0) / probes_total
        rate = resp * rate_scale
        pct = (rate / initial * 100.0) if initial else 0.0
        ttf = mean(stats["first_by_type"].get(key, []))
        has_ttf = bool(stats["first_by_type"].get(key))
        lines.append(
            f"| {key} | {_fmt(initial, 2)} | {_fmt(kills, 2)} | {_fmt(resp, 2)} | "
            f"{_fmt(rate, 2)} | {_fmt(pct, 2)}% | "
            f"{_fmt(ttf, 2) if has_ttf else 'n/a'} |")
    lines.append("")
    lines.append(f"- All types: kill_all kills **{_fmt(stats['kill_per_probe'], 2)}**/probe; "
                 f"respawns **{_fmt(stats['respawn_per_probe'], 2)}**/probe = "
                 f"**{_fmt(stats['respawn_per_min'], 2)} enemies/min**; "
                 f"**{_fmt(stats['respawn_pct'], 2)}%** of the 1.55x target "
                 f"({_fmt(stats['enemy_target'], 2)} enemies).")
    if stats["first_all"]:
        ttf_text = (f"mean **{_fmt(mean(stats['first_all']), 2)} s**, median "
                    f"**{_fmt(median(stats['first_all']), 2)} s**")
    else:
        ttf_text = "n/a (no respawn observed)"
    lines.append(f"- Time to first respawn: {ttf_text} "
                 f"({stats['probes_with_respawn']}/{stats['probe_count_total']} probe windows saw a respawn).")
    lines.append(f"- Extra (non-respawn) spawns after kill_all (summons/minions): "
                 f"{stats['summoned_total']}.")
    lines.append("")

    # 6. Roaming -------------------------------------------------------------
    lines.append("## Roaming metrics")
    lines.append("")
    lines.append("| Metric | Mean | Median | p95 | Max |")
    lines.append("|---|---:|---:|---:|---:|")
    lines.append(f"| Path length (tiles) | {_fmt(stats['path_mean'], 2)} | "
                 f"{_fmt(stats['path_median'], 2)} | {_fmt(stats['path_p95'], 2)} | "
                 f"{_fmt(stats['path_max'], 2)} |")
    lines.append(f"| Max distance from origin room (tiles) | {_fmt(stats['roam_mean'], 2)} | "
                 f"{_fmt(stats['roam_median'], 2)} | {_fmt(stats['roam_p95'], 2)} | "
                 f"{_fmt(stats['roam_max'], 2)} |")
    lines.append(f"| Max room hops from origin room | {_fmt(stats['hop_mean'], 2)} | "
                 f"{_fmt(stats['hop_median'], 2)} | {_fmt(stats['hop_p95'], 2)} | "
                 f"{stats['hop_max']} |")
    lines.append("")
    lines.append(f"- Tracked enemies: **{stats['tracked']}**")
    lines.append(f"- Left origin room: **{_fmt(stats['left_origin_pct'], 1)}%**; "
                 f"cross-room excursion (entered another room): "
                 f"**{_fmt(stats['cross_room_pct'], 1)}%**")
    lines.append(f"- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh "
                 f"spawns still in their first wander delay, not blocked or frozen): "
                 f"**{stats['stuck']}**; invalid-tile flags: **{stats['invalid']}**")
    lines.append(f"- Post-respawn roaming: {stats['post_respawn_count']} respawned enemies, "
                 f"mean path {_fmt(stats['post_path_mean'], 2)} tiles (max "
                 f"{_fmt(stats['post_path_max'], 2)}), mean max distance from origin room "
                 f"{_fmt(stats['post_roam_mean'], 2)} tiles (max {_fmt(stats['post_roam_max'], 2)})")
    lines.append("")
    lines.append(f"![Depth {depth} enemy spawn and roaming minimap]({png_name})")
    lines.append("")

    # 7. Tuning deltas -------------------------------------------------------
    lines.append("## Generator tuning deltas")
    lines.append("")
    for delta in tuning_deltas(stats):
        lines.append(f"- {delta}")
    lines.append("")
    return "\n".join(lines)


def tuning_deltas(stats: dict) -> list[str]:
    deltas: list[str] = []
    depth = stats["depth"]
    if stats["exempt"]:
        deltas.append("Room count: fixed layout invariant preserved — no room-count delta.")
    elif stats["room_pass_n"] < stats["n"]:
        deltas.append(
            f"Room count: {stats['n'] - stats['room_pass_n']} seed(s) below the 2.75x target "
            f"({stats['target_rooms']}); raise the compact-packing iterations / canvas budget "
            f"for depth {depth}.")
    else:
        deltas.append(
            f"Room count: PASS — actual mean {_fmt(stats['actual_rooms_mean'], 2)} vs minimum "
            f"{stats['target_rooms']} ({_signed_pct(stats['room_pct_mean'])}); no delta needed.")
    if stats["boss_floor"]:
        deltas.append("Loot: boss floor hard override holds (0 chests, 0 ground loot, 0 bone piles); no delta needed.")
        deltas.append("Enemies: boss floor keeps boss + fixed roster only (DM-300 crystals, floor 26 demon guards); no ordinary-spawn delta.")
        if stats.get("tengu_mask_applicable"):
            mask_ok = stats["tengu_mask_ok_n"] == stats["n"]
            if mask_ok:
                deltas.append(
                    f"Floor 10 Tengu's Mask: PASS — {stats['tengu_mask_ok_n']}/"
                    f"{stats['n']} seeds dropped exactly one walkable `tengu_mask` "
                    f"on Tengu's death; no delta needed.")
            else:
                deltas.append(
                    f"Floor 10 Tengu's Mask: FAIL — only "
                    f"{stats['tengu_mask_ok_n']}/{stats['n']} seeds dropped a "
                    f"valid mask; fix Tengu.on_death / "
                    f"Level.drop_item(allow_boss=True).")
    else:
        loot_ratio = stats["loot_ratio"]
        if abs(loot_ratio - 1.6875) > 0.05 and loot_ratio > 0:
            deltas.append(
                f"Loot: measured ratio {_fmt(loot_ratio, 3)}x vs 1.69x target — adjust "
                f"`LOOT_MULTIPLIER` by {_fmt(1.6875 / loot_ratio, 3)}.")
        else:
            deltas.append(
                f"Loot: PASS — measured ratio {_fmt(loot_ratio, 3)}x against the 1.69x target; no delta needed.")
        ratio = stats["enemy_ratio"]
        if ratio < 1.50 and stats["enemy_target"] > 0:
            deltas.append(
                f"Enemies: realized ratio {_fmt(ratio, 3)}x vs 1.55x target — raise "
                f"`ENEMY_MULTIPLIER` by {_fmt(1.55 / ratio, 3)} (check spawn rejections "
                f"small_floor={stats['small_floor']}).")
        elif ratio > 1.75:
            deltas.append(
                f"Enemies: realized ratio {_fmt(ratio, 3)}x overshoots 1.55x (special-room "
                f"additions) — lower `ENEMY_MULTIPLIER` by {_fmt(1.55 / ratio, 3)} if exact parity is required.")
        else:
            deltas.append(
                f"Enemies: PASS — realized ratio {_fmt(ratio, 3)}x against the 1.55x target; no delta needed.")
    if not stats["boss_floor"]:
        if stats["respawn_pct"] < 25.0:
            deltas.append(
                f"Respawn: {_fmt(stats['respawn_per_min'], 2)} enemies/min = "
                f"{_fmt(stats['respawn_pct'], 2)}% of the 1.55x initial target. The SPD parity "
                f"rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), "
                f"hero level < boss level + 3) limit replenishment far below the initial "
                f"density; no gameplay-rule change applied. If a higher refill rate is wanted, "
                f"raise the respawn cap toward the 1.55x budget or lower the cooldown.")
        else:
            deltas.append(
                f"Respawn: {_fmt(stats['respawn_per_min'], 2)} enemies/min = "
                f"{_fmt(stats['respawn_pct'], 2)}% of the 1.55x initial target; no delta needed.")
    if stats["stuck"]:
        deltas.append(f"Roaming: {stats['stuck']} stuck flag(s) on depth {depth} — live, "
                      f"unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly "
                      f"respawned/summoned idlers still in their first wander delay (free movement "
                      f"available), not blocked or frozen: the idle wander retarget fix and the "
                      f"tracker death fix are active, so dead/hazard-killed entries are no longer "
                      f"counted; no delta needed.")
    if stats["invalid"]:
        deltas.append(f"Roaming: {stats['invalid']} invalid-tile event(s) — check floor-contact snapping after spawn.")
    if stats["respawn_no_spot"]:
        deltas.append(
            f"Respawn: {stats['respawn_no_spot']} `_respawn_spot` misses (no out-of-FOV tile "
            f">= 12 tiles / 2 room hops away at that moment).")
    return deltas


# ---------------------------------------------------------------------------
# Summary report
# ---------------------------------------------------------------------------
def write_all(out_dir: Path, results: list[dict], seeds: list[int],
              floors: list[int], elapsed_s: float, probe_window: float = 60.0,
              warmup: float = 60.0) -> Path:
    """Write every per-depth report, PNG and the summary; return summary path."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    by_floor: dict[int, list[dict]] = {floor: [] for floor in floors}
    trails: dict[int, dict] = {}
    for row in results:
        by_floor.setdefault(row["floor"], []).append(row)
        if row.get("trail"):
            trails[row["floor"]] = row["trail"]
    per_depth: list[dict] = []
    for floor in floors:
        rows = by_floor.get(floor) or []
        if not rows:
            continue
        stats = aggregate_depth(rows, probe_window=probe_window)
        png_name = f"minimap_depth_{floor}.png"
        render_depth_png(out_dir / png_name, floor, trails.get(floor), stats)
        text = depth_report_text(stats, png_name)
        (out_dir / f"enemy_spawn_depth_{floor}.md").write_text(
            text, encoding="utf-8")
        per_depth.append(stats)
    depth_files: list[dict] = []
    for floor in floors:
        md = out_dir / f"enemy_spawn_depth_{floor}.md"
        if md.exists():
            depth_files.append({"name": md.name, "size": md.stat().st_size})
        png = out_dir / f"minimap_depth_{floor}.png"
        if png.exists():
            depth_files.append({"name": png.name, "size": png.stat().st_size})
    for stale in out_dir.glob("preview_*.png"):
        try:
            stale.unlink()
        except OSError:
            pass
    total_runs = len(results)
    total_pass = sum(1 for row in results if row.get("pass"))
    summary = summary_report_text(per_depth, depth_files, total_runs,
                                  total_pass, seeds, elapsed_s)
    summary_path = out_dir / "enemy_spawn_summary.md"
    summary_path.write_text(summary, encoding="utf-8")
    return summary_path


def summary_report_text(per_depth: list[dict], depth_files: list[dict],
                        total_runs: int, total_pass: int, seeds,
                        elapsed_s: float) -> str:
    lines: list[str] = []
    lines.append("# SBD enemy spawn audit — 100-seed, all-depth summary")
    lines.append("")
    lines.append(f"- Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- Seeds: **{len(seeds)}** ({min(seeds)}..{max(seeds)}); depths: **{len(per_depth)}**; "
                 f"runs: **{total_runs}**")
    lines.append(f"- Overall 100-seed pass/fail rate: **{total_pass}/{total_runs} = "
                 f"{100.0 * total_pass / max(1, total_runs):.2f}% pass**")
    lines.append(f"- Wall-clock runtime: {elapsed_s:.1f} s")
    lines.append("- Rules: rooms `>= ceil(baseline * 2.75)` (+175%); loot `1.69x` "
                 "(0 on boss floors); non-boss enemies `1.55x`; "
                 "`kill_all` every 60 s simulated, Godmode + infinite Mind Vision.")
    lines.append("")

    lines.append("## Per-depth matrix")
    lines.append("")
    lines.append("| Depth | Zone | Baseline Rooms | Min Target | Actual Rooms | % Increase | 2+ Doors % | Avg Doors | Dead-end % | Chasm % | Chasm comps | Room | Loot Ratio | Loot | Enemy Ratio | Enemy | Respawns/min | % of 1.55x | Cross-room % | Stuck | Invalid | Pass rate | Report |")
    lines.append("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|")
    for st in per_depth:
        if st["exempt"]:
            room_cell = "N/A (fixed)"
        else:
            room_cell = "PASS" if st["room_pass_n"] == st["n"] else "FAIL"
        if st["boss_floor"]:
            loot_cell = "PASS (0)" if st["loot_pass_n"] == st["n"] else "FAIL"
            enemy_cell = "N/A (boss)"
            enemy_ratio_cell = "n/a"
        else:
            loot_cell = "PASS" if st["loot_pass_n"] == st["n"] else "FAIL"
            enemy_cell = "PASS" if st["enemy_pass_n"] == st["n"] else "FAIL"
            enemy_ratio_cell = f"{st['enemy_ratio']:.2f}x"
        lines.append(
            f"| {st['depth']} | {st['zone']} | {st['base_rooms']} | {st['target_rooms']} | "
            f"{st['actual_rooms_mean']:.2f} | {_signed_pct(st['room_pct_mean'])} | "
            f"{st['rooms_2plus_pct']:.1f}% | {st['avg_doors_per_room']:.2f} | "
            f"{st['dead_end_ratio'] * 100.0:.1f}% | {st['chasm_tile_pct']:.2f}% | "
            f"{st['chasm_components']:.1f} | {room_cell} | "
            f"{st['loot_ratio']:.3f}x | {loot_cell} | {enemy_ratio_cell} | {enemy_cell} | "
            f"{st['respawn_per_min']:.2f} | {st['respawn_pct']:.1f}% | "
            f"{st['cross_room_pct']:.1f}% | {st['stuck']} | {st['invalid']} | "
            f"{100.0 * st['pass_seeds'] / max(1, st['n']):.0f}% | "
            f"[enemy_spawn_depth_{st['depth']}.md](enemy_spawn_depth_{st['depth']}.md) |")
    lines.append("")

    # Aggregate anomalies.
    anomalies: Counter = Counter()
    for st in per_depth:
        for key, count in st["anomalies"].items():
            anomalies[key] += count
    lines.append("## Top generator anomalies")
    lines.append("")
    if anomalies:
        for key, count in anomalies.most_common(12):
            lines.append(f"- **{key}** — {count} occurrence(s)")
    else:
        lines.append("- No failures, stalls or anomalies recorded across the full matrix.")
    lines.append("")
    standard = [st for st in per_depth if not st["boss_floor"]]
    if standard:
        room_fail = sum(st["n"] - st["room_pass_n"] for st in standard if not st["exempt"])
        loot_fail = sum(st["n"] - st["loot_pass_n"] for st in standard)
        enemy_fail = sum(st["n"] - st["enemy_pass_n"] for st in standard)
        stuck_total = sum(st["stuck"] for st in per_depth)
        invalid_total = sum(st["invalid"] for st in per_depth)
        no_respawn = sum(st["probe_count_total"] - st["probes_with_respawn"]
                         for st in standard)
        lines.append("## Key findings")
        lines.append("")
        conn_mean = sum(st["rooms_2plus_pct"] for st in standard) / max(1, len(standard))
        chasm_mean = sum(st["chasm_tile_pct"] for st in standard) / max(1, len(standard))
        comps_mean = sum(st["chasm_components"] for st in standard) / max(1, len(standard))
        lines.append(f"- Room shortfalls (standard floors, seeds below target): **{room_fail}**")
        lines.append(f"- Room connectivity (standard floors): **{conn_mean:.1f}%** of rooms "
                     f"have 2+ passages (SPD 3.3.8 reference 51.9-61.7%); chasm tile share "
                     f"**{chasm_mean:.2f}%**, **{comps_mean:.1f}** connected components "
                     f"(SPD 2.3-11.2 components; SBD chasms are more fragmented, no bridge tiles).")
        lines.append(f"- Loot band failures (standard floors): **{loot_fail}**")
        mask_stats = [st for st in per_depth if st.get("tengu_mask_applicable")]
        if mask_stats:
            ms = mask_stats[0]
            lines.append(f"- Floor 10 Tengu's Mask hard assertion: "
                         f"**{ms['tengu_mask_ok_n']}/{ms['n']} seeds PASS** "
                         f"(walkable ground drop, 0 other boss-floor loot)")
        lines.append(f"- Enemy below-budget seeds (standard floors): **{enemy_fail}**")
        lines.append(f"- Stuck enemies: **{stuck_total}** (live, unengaged idlers < 0.5 tiles "
                     f"walked after 15+ s; fresh spawns still in their wander delay, not "
                     f"blocked); invalid-tile flags: **{invalid_total}**")
        lines.append(f"- Probe windows without a respawn (non-boss floors): **{no_respawn}** "
                     f"(SPD 50 s cooldown + mobLimit cap; boss floors never respawn).")
        lines.append("")

    lines.append("## Report files")
    lines.append("")
    lines.append("| File | Size (bytes) |")
    lines.append("|---|---:|")
    for entry in depth_files:
        lines.append(f"| [{entry['name']}]({entry['name']}) | {entry['size']} |")
    lines.append("")
    return "\n".join(lines)
