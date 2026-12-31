"""Standalone SBD spawn / respawn / roaming audit runner.

Runs the real Python dungeon generator and the real-time combat engine
headless across a seed x depth matrix (default: 100 seeds, depths 1-26):

* Godmode + infinite Mind Vision on the hero.
* Every enemy is tracked: origin room id, spawn coordinates, movement trail,
  total distance traveled, max roaming distance from the spawn room (tiles
  and room hops), stuck / invalid-tile flags.
* Every 60 s of simulated real-time clock ``kill_all`` removes all non-boss
  enemies (bosses and DM-300 blue crystals are spared), then the next 60 s
  window measures respawn counts, respawn rate and time-to-first-respawn.
* Writes ``enemy_spawn_depth_<N>.md`` .. ``enemy_spawn_summary.md`` and
  minimap trail PNGs under ``./audit_reports/spawn_100_seeds/``.

Modes
-----
``--headless`` (or ``--batch``)  deterministic accelerated batch run.
``--visual``                     interactive pygame inspection window
                                 (arrows: depth/seed, space: pause, K: kill_all,
                                 R: reset, S: save preview PNG, Esc: quit).

Run from source:
    python -m tools.spawn_audit.runner --headless
    python -m tools.spawn_audit.runner --visual
"""

from __future__ import annotations

import argparse
import math
import multiprocessing
import os
import sys
import time
from collections import Counter, deque
from pathlib import Path

# Make ``tools.spawn_audit`` importable when this file is run directly.
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

DEFAULT_OUT = Path("audit_reports") / "spawn_100_seeds"
STEP = 0.05           # engine update clamp / deterministic simulation step (s)
WARMUP = 60.0         # simulated seconds before the first kill_all
PROBE_WINDOW = 60.0   # simulated seconds between kill_all probes
PROBES = 2            # probe windows after the warm-up (kills at 60 s, 120 s)
TRAIL_SAMPLE_STEPS = 3
TRAIL_MAX_POINTS = 700

_GAME: dict | None = None


def _prepare_headless_env() -> None:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def _load_game() -> dict:
    """Import the game modules once per process (lazy, env prepared first)."""
    global _GAME
    if _GAME is not None:
        return _GAME
    from game.config import TILE
    from game.core.combat_engine import CombatEngine
    from game.core.combat_log import CombatLog
    from game.core.dungeon_generator import DungeonGenerator
    from game.core.player import Player
    from game.core.status import make_effect
    from game.core.world import (
        WALKABLE, WATER_TILES, SOLID,
    )
    from game.data.zones import boss_for, zone_for

    _GAME = {
        "TILE": TILE,
        "CombatEngine": CombatEngine,
        "CombatLog": CombatLog,
        "DungeonGenerator": DungeonGenerator,
        "Player": Player,
        "make_effect": make_effect,
        "WALKABLE": WALKABLE,
        "WATER_TILES": WATER_TILES,
        "SOLID": SOLID,
        "boss_for": boss_for,
        "zone_for": zone_for,
    }
    return _GAME


def _type_key(entity) -> str:
    return str(
        getattr(entity, "template_key", "")
        or getattr(entity, "boss_key", "")
        or getattr(entity, "sprite", "")
        or "unknown")


def _is_ordinary_enemy(entity, player) -> bool:
    if entity is player or getattr(entity, "is_player", False):
        return False
    if getattr(entity, "team", "") != "enemy":
        return False
    if getattr(entity, "is_boss", False) or getattr(entity, "is_crystal", False):
        return False
    return bool(getattr(entity, "alive", True))


# ---------------------------------------------------------------------------
# Room graph (room hops) and origin-room distance
# ---------------------------------------------------------------------------
def _build_room_graph(level, walkable) -> dict:
    """Room per tile, corridor components and the room adjacency graph."""
    room_of: dict[tuple[int, int], int] = {}
    rects: dict[int, tuple[int, int, int, int]] = {}
    for index, room in enumerate(level.rooms):
        rid = int(getattr(room, "room_id", 0) or (index + 1))
        rects[rid] = (room.x, room.y, room.w, room.h)
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                if level.in_bounds(tx, ty) and (tx, ty) not in room_of:
                    room_of[(tx, ty)] = rid
    adj: dict[int, set[int]] = {rid: set() for rid in rects}
    for (tx, ty), rid in room_of.items():
        for ox, oy in ((1, 0), (0, 1)):
            other = room_of.get((tx + ox, ty + oy))
            if other is not None and other != rid:
                adj[rid].add(other)
                adj[other].add(rid)
    comp_of: dict[tuple[int, int], int] = {}
    comp_rooms: list[set[int]] = []
    seen: set[tuple[int, int]] = set()
    for ty in range(level.h):
        for tx in range(level.w):
            tile = (tx, ty)
            if tile in seen or tile in room_of:
                continue
            if level.tile(tx, ty) not in walkable:
                continue
            stack = [tile]
            seen.add(tile)
            cells = [tile]
            touching: set[int] = set()
            while stack:
                cx, cy = stack.pop()
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + ox, cy + oy
                    if not level.in_bounds(nx, ny):
                        continue
                    nxt = (nx, ny)
                    orid = room_of.get(nxt)
                    if orid is not None:
                        touching.add(orid)
                        continue
                    if nxt in seen:
                        continue
                    if level.tile(nx, ny) not in walkable:
                        continue
                    seen.add(nxt)
                    stack.append(nxt)
                    cells.append(nxt)
            cid = len(comp_rooms)
            for cell in cells:
                comp_of[cell] = cid
            comp_rooms.append(touching)
    for touching in comp_rooms:
        rooms = list(touching)
        for i in range(len(rooms)):
            for j in range(i + 1, len(rooms)):
                adj.setdefault(rooms[i], set()).add(rooms[j])
                adj.setdefault(rooms[j], set()).add(rooms[i])
    return {"room_of": room_of, "rects": rects, "adj": adj,
            "comp_of": comp_of, "comp_rooms": comp_rooms}


def _room_distance(rect: tuple[int, int, int, int], tx: int, ty: int) -> float:
    rx, ry, rw, rh = rect
    dx = max(rx - tx, 0, tx - (rx + rw - 1))
    dy = max(ry - ty, 0, ty - (ry + rh - 1))
    return math.hypot(dx, dy)


def _choose_hero_spot(level, tile: int) -> tuple[float, float] | None:
    """A neutral room near the map centre (never the refuge start/stairs)."""
    excluded = {id(room) for room in (
        getattr(level, "start_room", None), getattr(level, "stairs_room", None),
        getattr(level, "shop_room", None), getattr(level, "diamond_room", None),
        getattr(level, "library_room", None),
        getattr(level, "demon_spawn_room", None))}
    cx, cy = level.w / 2.0, level.h / 2.0
    rooms = [room for room in level.rooms if id(room) not in excluded] or list(level.rooms)
    rooms.sort(key=lambda r: (r.center[0] - cx) ** 2 + (r.center[1] - cy) ** 2)
    for room in rooms[:8]:
        candidates = []
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                candidates.append((abs(tx - room.center[0]) + abs(ty - room.center[1]),
                                   tx, ty))
        candidates.sort()
        for _d, tx, ty in candidates:
            px, py = (tx + 0.5) * tile, (ty + 0.5) * tile
            if level.can_stand(px, py, 11):
                return px, py
    return None


# ---------------------------------------------------------------------------
# Audit session (generator + real-time engine + roaming/respawn tracking)
# ---------------------------------------------------------------------------
class AuditSession:
    """One generated floor driven by the real combat engine in real time."""

    def __init__(self, seed: int, floor: int, *, record_trail: bool = False) -> None:
        game = _load_game()
        self.game = game
        self.TILE = game["TILE"]
        self.seed = int(seed)
        self.floor = int(floor)
        self.record_trail = bool(record_trail)
        t0 = time.perf_counter()
        self.level = game["DungeonGenerator"](self.seed).generate(self.floor)
        self.gen_seconds = time.perf_counter() - t0
        self.player = game["Player"](*self.level.start, "harcos")
        self.player.godmode = True
        # Infinite Mind Vision: every living enemy is revealed on the minimap.
        self.player.statuses.add(game["make_effect"]("mind_vision", duration=1e9))
        spot = _choose_hero_spot(self.level, self.TILE)
        if spot is not None:
            self.player.x, self.player.y = spot
        self.level.update_fov(self.player.x, self.player.y, radius=10, force=True)
        self.engine = game["CombatEngine"](
            self.level, self.player, game["CombatLog"](),
            seed=self.seed * 100 + self.floor)
        self.sim_t = 0.0
        self.step_count = 0
        # --- generation-time snapshot (loot/enemies before simulation) -----
        self.initial_items = len(self.level.items)
        self.initial_chests = len(self.level.chests)
        self.initial_chest_entries = sum(
            len(getattr(c, "loot", ()) or ()) for c in self.level.chests)
        self.initial_piles = len(self.level.bone_piles)
        initial_enemies = [e for e in self.level.entities
                           if _is_ordinary_enemy(e, self.player)]
        self.initial_enemy_count = len(initial_enemies)
        self.initial_types = Counter(_type_key(e) for e in initial_enemies)
        self.boss_present = bool(
            getattr(self.level, "boss", None) is not None
            or getattr(self.level, "deferred_boss_key", None) == "dm300")
        self.crystals = len(getattr(self.level, "crystals", ()) or ())
        # --- room graph / room ids ------------------------------------------
        self.graph = _build_room_graph(self.level, game["WALKABLE"])
        self.room_rects = self.graph["rects"]
        self._hop_cache: dict[int, dict[int, int]] = {}
        # --- tracking --------------------------------------------------------
        self.tracker: dict = {}
        self._initial_done = False
        self.probe_state: dict | None = None
        self.probes: list[dict] = []
        self.kills_total = 0
        self.respawns_total = 0
        self._tiles_cache = None
        self._register_initial(initial_enemies)

    # -- tracking helpers ----------------------------------------------------
    def _key_of(self, entity):
        uid = getattr(entity, "uid", None)
        if uid is not None:
            return ("u", int(uid))
        return ("o", id(entity))

    def _hops_from(self, origin: int) -> dict[int, int]:
        cached = self._hop_cache.get(origin)
        if cached is not None:
            return cached
        dist = {origin: 0}
        queue = deque([origin])
        adj = self.graph["adj"]
        while queue:
            room = queue.popleft()
            for nxt in adj.get(room, ()):
                if nxt not in dist:
                    dist[nxt] = dist[room] + 1
                    queue.append(nxt)
        self._hop_cache[origin] = dist
        return dist

    def _register_initial(self, enemies) -> None:
        for enemy in enemies:
            self._register_entry(enemy, respawned=False, initial=True)
        self._initial_done = True

    def _register_entry(self, entity, *, respawned: bool, initial: bool) -> dict:
        key = self._key_of(entity)
        if key in self.tracker:
            return self.tracker[key]
        TILE = self.TILE
        tile = (int(entity.x // TILE), int(entity.y // TILE))
        origin = int(getattr(entity, "origin_room_id", 0) or 0)
        if origin not in self.room_rects:
            origin = self.graph["room_of"].get(tile, 0)
        etype = _type_key(entity)
        static = bool(
            getattr(entity, "immobile", False)
            or getattr(entity, "ai_kind", "melee") == "stationary"
            or getattr(entity, "no_ai", False)
            or "aquatic" in getattr(entity, "traits", ()) or ())
        entry = {
            "key": key,
            "type": etype,
            "origin": origin,
            "spawn_tile": tile,
            "spawn_x": float(entity.x),
            "spawn_y": float(entity.y),
            "respawned": bool(respawned),
            "first_seen": self.sim_t,
            "alive": bool(getattr(entity, "alive", True)),
            "entity": entity,
            "died": False,
            "static": static,
            "aquatic": "aquatic" in getattr(entity, "traits", ()) or bool(
                getattr(entity, "is_aquatic", False)),
            "radius": int(getattr(entity, "radius", 11)),
            "last_x": float(entity.x),
            "last_y": float(entity.y),
            "last_tile": tile,
            "path": 0.0,
            "max_roam": 0.0,
            "max_hops": 0,
            "last_hop": 0,
            "left_origin": False,
            "cross_room": False,
            "teleports": 0,
            "invalid": 0,
            "killed": 0,
            "engaged": False,
            "trail": [list(tile)] if (self.record_trail and initial) else [],
        }
        self.tracker[key] = entry
        if not initial:
            self._attribute_spawn(entry)
        return entry

    def _attribute_spawn(self, entry: dict) -> None:
        self.respawns_total += 1
        probe = self.probe_state
        if probe is None:
            return
        if entry["respawned"]:
            probe["respawn_types"][entry["type"]] += 1
            probe["respawn_total"] += 1
            if probe["first_respawn_s"] is None:
                probe["first_respawn_s"] = round(self.sim_t - probe["start"], 2)
                probe["first_respawn_type"] = entry["type"]
        else:
            probe["summoned_total"] += 1

    def _track(self) -> None:
        TILE = self.TILE
        level = self.level
        graph = self.graph
        room_of = graph["room_of"]
        comp_of = graph["comp_of"]
        comp_rooms = graph["comp_rooms"]
        check_invalid = (self.step_count % 8 == 0)
        # Mark tracker entries dead when their entity is no longer alive or
        # has left level.entities.  Enemies killed by hazards (e.g. burning
        # to death on a lava tile) never pass through kill_all(), so without
        # this sweep their entries stayed "alive" and were miscounted as
        # stuck idle enemies.
        live_ids = {id(entity) for entity in level.entities}
        for entry in self.tracker.values():
            if not entry["alive"]:
                continue
            tracked = entry.get("entity")
            if (tracked is None or not getattr(tracked, "alive", True)
                    or id(tracked) not in live_ids):
                entry["alive"] = False
                entry["died"] = True
        for entity in list(level.entities):
            if not _is_ordinary_enemy(entity, self.player):
                continue
            if not getattr(entity, "alive", True):
                continue
            key = self._key_of(entity)
            entry = self.tracker.get(key)
            if entry is None:
                entry = self._register_entry(
                    entity, respawned=bool(getattr(entity, "respawned", False)),
                    initial=False)
            entry["alive"] = True
            entry["entity"] = entity
            # An enemy that is attacking, charging a shot or actively chasing
            # is engaged in combat, not stuck: ranged/charging monsters hold
            # position on purpose while their lane/cast runs.
            if (getattr(entity, "provoked", False)
                    or getattr(entity, "pending", None) is not None
                    or float(getattr(entity, "attack_cooldown", 0.0) or 0.0) > 0.0
                    or getattr(entity, "ai_dir", None) is not None):
                entry["engaged"] = True
            tx, ty = int(entity.x // TILE), int(entity.y // TILE)
            dx = entity.x - entry["last_x"]
            dy = entity.y - entry["last_y"]
            moved = math.hypot(dx, dy) / TILE
            if moved > 3.0:
                entry["teleports"] += 1
            else:
                entry["path"] += moved
            entry["last_x"] = float(entity.x)
            entry["last_y"] = float(entity.y)
            tile = (tx, ty)
            origin = entry["origin"]
            if origin and origin in self.room_rects:
                roam = _room_distance(self.room_rects[origin], tx, ty)
            else:
                roam = math.hypot(entity.x - entry["spawn_x"],
                                  entity.y - entry["spawn_y"]) / TILE
            if roam > entry["max_roam"]:
                entry["max_roam"] = roam
            cur_rid = room_of.get(tile)
            if origin:
                if cur_rid != origin:
                    entry["left_origin"] = True
                if cur_rid == origin:
                    hop = 0
                elif cur_rid is not None:
                    hop = self._hops_from(origin).get(cur_rid, entry["last_hop"])
                else:
                    cid = comp_of.get(tile)
                    if cid is not None:
                        dist_map = self._hops_from(origin)
                        hop = min((dist_map.get(r, 99) for r in comp_rooms[cid]),
                                  default=99)
                        if hop >= 99:
                            hop = entry["last_hop"]
                    else:
                        hop = entry["last_hop"]
                if hop >= 1:
                    entry["cross_room"] = True
                entry["last_hop"] = hop
                if hop > entry["max_hops"]:
                    entry["max_hops"] = int(hop)
            elif cur_rid is not None:
                entry["left_origin"] = True
                entry["cross_room"] = True
                entry["max_hops"] = max(1, entry["max_hops"])
            if check_invalid:
                allowed = self.game["WATER_TILES"] if entry["aquatic"] else None
                if not level.can_stand(entity.x, entity.y, entry["radius"],
                                       allowed=allowed):
                    entry["invalid"] += 1
            if (self.record_trail and tile != entry["last_tile"]
                    and self.step_count % TRAIL_SAMPLE_STEPS == 0
                    and len(entry["trail"]) < TRAIL_MAX_POINTS):
                entry["trail"].append(list(tile))
            entry["last_tile"] = tile

    # -- simulation API ------------------------------------------------------
    def step(self, dt: float = STEP) -> None:
        self.engine.update(dt)
        self.sim_t += dt
        self.step_count += 1
        self._track()

    def kill_all(self) -> list:
        """Kill every non-boss enemy; bosses and blue crystals are spared."""
        killed = []
        for entity in list(self.level.entities):
            if entity is self.player or getattr(entity, "is_player", False):
                continue
            if getattr(entity, "is_boss", False) or getattr(entity, "is_crystal", False):
                continue
            if getattr(entity, "team", "") != "enemy":
                continue
            if not getattr(entity, "alive", True):
                continue
            entity.alive = False
            entity.hp = 0
            entity.pending = None
            try:
                entity.ai_dir = None
                entity.ai_path = []
            except Exception:
                pass
            uid = getattr(entity, "uid", None)
            if uid is not None:
                try:
                    self.level.dead_uids.add(int(uid))
                except Exception:
                    pass
            killed.append(entity)
        for entity in killed:
            if entity in self.level.entities:
                self.level.entities.remove(entity)
            entry = self.tracker.get(self._key_of(entity))
            if entry is not None:
                entry["alive"] = False
                entry["died"] = True
                entry["killed"] += 1
            if self.probe_state is not None:
                etype = _type_key(entity)
                self.probe_state["killed_types"][etype] += 1
                self.probe_state["killed_total"] += 1
        self.kills_total += len(killed)
        return killed

    def begin_probe(self) -> None:
        self.probe_state = {
            "start": self.sim_t,
            "killed_types": Counter(),
            "killed_total": 0,
            "respawn_types": Counter(),
            "respawn_total": 0,
            "summoned_total": 0,
            "first_respawn_s": None,
            "first_respawn_type": None,
        }

    def end_probe(self) -> None:
        if self.probe_state is not None:
            self.probes.append(self.probe_state)
            self.probe_state = None

    # -- reporting -----------------------------------------------------------
    def _tengu_mask_probe(self) -> dict:
        """Hard assertion for Depth 10: Tengu's death drops its mask.

        A fresh floor is generated and driven through the real engine damage
        path until Tengu falls; the mask must be the single ground item and
        must lie on a walkable tile (1-item-per-tile / overflow respected).
        """
        if self.floor != 10:
            return {"ok": True, "applicable": False, "count": 0,
                    "tile": None, "items_total": 0}
        game = self.game
        TILE = self.TILE
        level = game["DungeonGenerator"](self.seed).generate(10)
        player = game["Player"](*level.start, "harcos")
        player.godmode = True
        engine = game["CombatEngine"](
            level, player, game["CombatLog"](), seed=self.seed * 100 + 10)
        boss = getattr(level, "boss", None)
        for _ in range(80):
            if boss is None or not getattr(boss, "alive", True):
                break
            engine.apply_damage(boss, 9999, "physical", player, show=False)
            engine.update(0.05)
            if getattr(boss, "invulnerable_timer", 0.0):
                boss.invulnerable_timer = 0.0
        masks = [it for it in level.items
                 if getattr(it, "key", "") == "tengu_mask"]
        tile = None
        walkable_tile = False
        if len(masks) == 1:
            tx, ty = int(masks[0].x // TILE), int(masks[0].y // TILE)
            tile = [tx, ty]
            walkable_tile = bool(
                level.in_bounds(tx, ty)
                and level.tile(tx, ty) in game["WALKABLE"]
                and not masks[0].fallen)
        chests = len(getattr(level, "chests", ()) or ())
        ok = bool(boss is not None and not getattr(boss, "alive", True)
                  and len(masks) == 1 and len(level.items) == 1
                  and chests == 0 and walkable_tile)
        return {"ok": ok, "applicable": True, "count": len(masks),
                "tile": tile, "items_total": len(level.items)}

    def build_result(self) -> dict:
        game = self.game
        level = self.level
        zone = level.zone
        floor = self.floor
        boss_key = game["boss_for"](floor)
        boss_floor = bool(getattr(level, "boss_floor", False) or boss_key is not None)
        baseline_rooms = int(getattr(level, "baseline_room_count", zone.room_count))
        target_rooms = int(getattr(level, "target_min_room_count",
                                   math.ceil(zone.room_count * 2.75)))
        actual_rooms = len(level.rooms)
        exempt = bool(getattr(level, "room_rule_exempt", False))
        room_pct = round((actual_rooms - baseline_rooms) * 100.0
                         / max(1, baseline_rooms), 2)
        room_pass = bool(exempt or actual_rooms >= target_rooms)

        loot_scaled = int(getattr(level, "scaled_loot_count", 0))
        loot_baseline = int(getattr(level, "baseline_loot_count", 0))
        if boss_floor:
            loot_ratio = 0.0
            loot_pass = bool(self.initial_items == 0 and self.initial_chests == 0
                             and self.initial_piles == 0 and loot_scaled == 0)
        else:
            loot_ratio = (round(loot_scaled / loot_baseline, 4)
                          if loot_baseline > 0 else 0.0)
            from game.core.map_profiles import LOOT_MULTIPLIER
            loot_pass = bool(loot_scaled > 0 and 0.9 * LOOT_MULTIPLIER <= loot_ratio <= 1.12 * LOOT_MULTIPLIER)

        enemy_initial = self.initial_enemy_count
        enemy_baseline = int(getattr(level, "baseline_enemy_count", 0))
        enemy_target = int(getattr(level, "target_enemy_count", 0)
                           or math.ceil(enemy_baseline * 1.55))
        if boss_floor:
            enemy_ratio = 0.0
            enemy_pass = bool(self.boss_present)
        else:
            enemy_ratio = round(enemy_initial / max(1, enemy_baseline), 4)
            min_enemies = max(1, int(math.floor(0.9 * enemy_baseline * 1.55)))
            enemy_pass = bool(enemy_initial >= min_enemies)

        # Roaming aggregates.
        paths: list[float] = []
        roams: list[float] = []
        hops: list[int] = []
        post_paths: list[float] = []
        post_roams: list[float] = []
        tracked = left = cross = stuck = invalid = 0
        for entry in self.tracker.values():
            tracked += 1
            invalid += int(entry["invalid"])
            if entry["left_origin"]:
                left += 1
            if entry["cross_room"]:
                cross += 1
            if entry["respawned"]:
                post_paths.append(round(entry["path"], 2))
                post_roams.append(round(entry["max_roam"], 2))
            else:
                paths.append(round(entry["path"], 2))
                roams.append(round(entry["max_roam"], 2))
                hops.append(int(entry["max_hops"]))
            if (entry["alive"] and not entry["static"] and not entry["engaged"]
                    and (self.sim_t - entry["first_seen"]) >= 15.0
                    and entry["path"] < 0.5):
                stuck += 1

        probes_out = []
        for probe in self.probes:
            probes_out.append({
                "killed_types": dict(probe["killed_types"]),
                "killed_total": int(probe["killed_total"]),
                "respawn_types": dict(probe["respawn_types"]),
                "respawn_total": int(probe["respawn_total"]),
                "summoned_total": int(probe["summoned_total"]),
                "first_respawn_s": probe["first_respawn_s"],
                "first_respawn_type": probe["first_respawn_type"],
            })
        total_respawns = sum(p["respawn_total"] for p in probes_out)

        mask_probe = self._tengu_mask_probe()
        anomalies: list[str] = []
        if self.gen_seconds > 5.0:
            anomalies.append(f"generation stall: {self.gen_seconds:.2f}s")
        if not exempt and actual_rooms < target_rooms:
            anomalies.append(f"room shortfall: {actual_rooms} < {target_rooms}")
        if boss_floor and not loot_pass:
            anomalies.append(
                f"boss loot leak: items={self.initial_items} "
                f"chests={self.initial_chests} piles={self.initial_piles}")
        if not boss_floor and not loot_pass:
            anomalies.append(f"loot ratio out of band: {loot_ratio:.3f}")
        if not boss_floor and not enemy_pass:
            anomalies.append(
                f"enemy shortfall: {enemy_initial} < "
                f"{int(math.floor(0.9 * enemy_baseline * 1.55))}")
        if boss_floor and not self.boss_present:
            anomalies.append("boss missing on boss floor")
        if self.floor == 10 and not mask_probe["ok"]:
            anomalies.append("Floor 10 Tengu's Mask drop missing or invalid")
        if self.floor == 10 and mask_probe["ok"]:
            self._tengu_mask_ok = True
        if not boss_floor and probes_out and total_respawns == 0:
            anomalies.append(f"no respawn in {len(probes_out)} probe window(s)")
        if stuck:
            anomalies.append(f"stuck enemies: {stuck}")
        if invalid:
            anomalies.append(f"invalid-tile events: {invalid}")
        diag = dict(getattr(level, "spawn_diag", {}) or {})
        if diag.get("small_floor"):
            anomalies.append(f"small-floor spawn skips: {diag.get('small_floor')}")
        if diag.get("respawn_no_spot"):
            anomalies.append(f"respawn no-spot misses: {diag.get('respawn_no_spot')}")

        passed = bool(room_pass and loot_pass and enemy_pass
                      and (not boss_floor or self.boss_present)
                      and (self.floor != 10 or mask_probe["ok"]))
        return {
            "seed": self.seed,
            "floor": floor,
            "zone": zone.key,
            "boss_floor": boss_floor,
            "boss_key": boss_key,
            "room_rule_exempt": exempt,
            "baseline_rooms": baseline_rooms,
            "target_rooms": target_rooms,
            "actual_rooms": actual_rooms,
            "room_increase_pct": room_pct,
            "room_pass": room_pass,
            "rooms_with_2plus_doors": int(getattr(level, "rooms_with_2plus_doors", 0)),
            "rooms_with_2plus_doors_pct": float(getattr(level, "rooms_with_2plus_doors_pct", 0.0)),
            "avg_doors_per_room": float(getattr(level, "avg_doors_per_room", 0.0)),
            "dead_end_ratio": float(getattr(level, "dead_end_ratio", 0.0)),
            "chasm_tile_pct": float(getattr(level, "chasm_tile_pct", 0.0)),
            "chasm_connected_components": int(getattr(level, "chasm_connected_components", 0)),
            "chasm_bridge_tiles": int(getattr(level, "chasm_bridge_tiles", 0)),
            "loot_items": int(self.initial_items),
            "loot_chests": int(self.initial_chests),
            "loot_chest_entries": int(self.initial_chest_entries),
            "loot_piles": int(self.initial_piles),
            "loot_scaled": loot_scaled,
            "loot_baseline": loot_baseline,
            "loot_ratio": loot_ratio,
            "loot_pass": loot_pass,
            "enemies_initial": enemy_initial,
            "enemies_baseline": enemy_baseline,
            "enemies_target": enemy_target,
            "enemy_ratio": enemy_ratio,
            "enemy_pass": enemy_pass,
            "boss_present": self.boss_present,
            "tengu_mask_ok": bool(mask_probe["ok"]),
            "tengu_mask_count": int(mask_probe["count"]),
            "tengu_mask_tile": mask_probe.get("tile"),
            "tengu_mask_items_total": int(mask_probe.get("items_total", 0)),
            "crystals": self.crystals,
            "initial_types": dict(self.initial_types),
            "n_probes": len(probes_out),
            "probes": probes_out,
            "roaming": {
                "tracked": tracked,
                "paths": paths,
                "max_roam_tiles": roams,
                "max_hops": hops,
                "left_origin": left,
                "cross_room": cross,
                "stuck": stuck,
                "invalid_events": invalid,
                "post_respawn_paths": post_paths,
                "post_respawn_max_roam": post_roams,
            },
            "spawn_diag": diag,
            "gen_seconds": round(self.gen_seconds, 4),
            "pass": passed,
            "anomalies": anomalies,
        }

    def trail_data(self) -> dict:
        """Minimap source: tiles, rooms, start/stairs, enemy trails."""
        if self._tiles_cache is None:
            level = self.level
            self._tiles_cache = {
                "w": level.w,
                "h": level.h,
                "tiles": [list(row) for row in level.tiles],
                "rooms": [[r.x, r.y, r.w, r.h,
                           int(getattr(r, "room_id", i + 1))]
                          for i, r in enumerate(level.rooms)],
                "start": [int(level.start[0] // self.TILE),
                          int(level.start[1] // self.TILE)],
                "stairs": [int(level.stairs[0] // self.TILE),
                           int(level.stairs[1] // self.TILE)],
            }
        data = dict(self._tiles_cache)
        data["seed"] = self.seed
        trails = []
        for entry in self.tracker.values():
            points = entry["trail"] or [list(entry["spawn_tile"])]
            trails.append({
                "type": entry["type"],
                "origin": entry["origin"],
                "respawned": entry["respawned"],
                "points": [list(p) for p in points],
            })
        data["trails"] = trails
        return data

    def live_stats(self) -> dict:
        living = sum(1 for e in self.level.entities
                     if _is_ordinary_enemy(e, self.player)
                     and getattr(e, "alive", True))
        paths = [e["path"] for e in self.tracker.values()]
        roams = [e["max_roam"] for e in self.tracker.values()]
        hops = [e["max_hops"] for e in self.tracker.values()]
        return {
            "sim_t": self.sim_t,
            "seed": self.seed,
            "floor": self.floor,
            "living": living,
            "initial": self.initial_enemy_count,
            "kills": self.kills_total,
            "respawns": self.respawns_total,
            "tracked": len(self.tracker),
            "mean_path": (sum(paths) / len(paths)) if paths else 0.0,
            "max_path": max(paths) if paths else 0.0,
            "mean_roam": (sum(roams) / len(roams)) if roams else 0.0,
            "max_roam": max(roams) if roams else 0.0,
            "max_hops": max(hops) if hops else 0,
            "stuck": sum(1 for e in self.tracker.values()
                         if e["alive"] and not e["static"] and not e["engaged"]
                         and (self.sim_t - e["first_seen"]) >= 15.0
                         and e["path"] < 0.5),
            "invalid": sum(e["invalid"] for e in self.tracker.values()),
        }


# ---------------------------------------------------------------------------
# Batch task (top-level so multiprocessing can pickle it)
# ---------------------------------------------------------------------------
def run_task(task: dict) -> dict:
    _prepare_headless_env()
    session = AuditSession(task["seed"], task["floor"],
                           record_trail=bool(task.get("record_trail")))
    step = STEP
    warmup_steps = max(1, int(round(float(task.get("warmup", WARMUP)) / step)))
    window_steps = max(1, int(round(float(task.get("probe_window", PROBE_WINDOW)) / step)))
    probes = max(0, int(task.get("probes", PROBES)))
    total_steps = warmup_steps + probes * window_steps
    last_kill = warmup_steps + max(0, probes - 1) * window_steps
    for index in range(total_steps):
        session.step(step)
        done = index + 1
        if (probes > 0 and done >= warmup_steps and done <= last_kill
                and (done - warmup_steps) % window_steps == 0):
            session.end_probe()
            session.begin_probe()
            session.kill_all()
    session.end_probe()
    result = session.build_result()
    if task.get("record_trail"):
        result["trail"] = session.trail_data()
    return result


# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------
def parse_floors(text: str) -> list[int]:
    floors: list[int] = []
    for part in str(text).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            low, high = part.split("-", 1)
            floors.extend(range(int(low), int(high) + 1))
        else:
            floors.append(int(part))
    return sorted({f for f in floors if 1 <= f <= 26})


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="SBD Spawn Audit: 100-seed, all-depth spawn/respawn/roaming audit",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--headless", "--batch", dest="headless", action="store_true",
                      help="deterministic accelerated batch run (default)")
    mode.add_argument("--visual", action="store_true",
                      help="interactive pygame inspection mode")
    parser.add_argument("--seeds", type=int, default=100,
                        help="number of distinct seeds (default 100)")
    parser.add_argument("--start-seed", type=int, default=1,
                        help="first seed of the matrix (default 1)")
    parser.add_argument("--depths", default="1-26",
                        help="depths to audit, e.g. '1-26' or '1,5,12,26'")
    parser.add_argument("--warmup", type=float, default=WARMUP,
                        help="simulated seconds before the first kill_all (default 60)")
    parser.add_argument("--probe-window", type=float, default=PROBE_WINDOW,
                        help="simulated seconds between kill_all probes (default 60)")
    parser.add_argument("--probes", type=int, default=PROBES,
                        help="probe windows after the warm-up (default 2)")
    parser.add_argument("--workers", type=int, default=0,
                        help="worker processes (0 = auto, 1 = serial)")
    parser.add_argument("--out", default=str(DEFAULT_OUT),
                        help="report output folder (default ./audit_reports/spawn_100_seeds)")
    parser.add_argument("--visual-frames", type=int, default=0,
                        help=argparse.SUPPRESS)
    parser.add_argument("--preview", action="store_true",
                        help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def _auto_workers() -> int:
    try:
        cpus = os.cpu_count() or 1
    except Exception:
        cpus = 1
    return max(1, min(12, cpus - 2 if cpus > 3 else cpus))


def run_batch(args) -> int:
    _prepare_headless_env()
    seeds = list(range(args.start_seed, args.start_seed + max(1, args.seeds)))
    floors = parse_floors(args.depths)
    if not floors:
        print("No valid depths given.")
        return 2
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = Path.cwd() / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    trail_seed = seeds[0]
    tasks = []
    for floor in floors:
        for seed in seeds:
            tasks.append({
                "seed": seed, "floor": floor,
                "record_trail": seed == trail_seed,
                "warmup": args.warmup, "probe_window": args.probe_window,
                "probes": args.probes,
            })
    workers = args.workers if args.workers > 0 else _auto_workers()
    total = len(tasks)
    print(f"[spawn-audit] {total} runs = {len(seeds)} seeds x {len(floors)} depths "
          f"({args.warmup:.0f}s warmup + {args.probes} x {args.probe_window:.0f}s probes, "
          f"{workers} worker(s)) -> {out_dir}", flush=True)
    started = time.perf_counter()
    results: list[dict] = []
    if workers > 1 and total > 1:
        try:
            results = _run_pool(tasks, workers, started)
        except Exception as exc:  # pragma: no cover - environment fallback
            print(f"[spawn-audit] parallel pool failed ({exc}); running serially",
                  flush=True)
            results = []
    if not results:
        for index, task in enumerate(tasks, 1):
            results.append(run_task(task))
            if index % 50 == 0 or index == total:
                print(f"[spawn-audit] {index}/{total} runs "
                      f"({time.perf_counter() - started:.1f}s)", flush=True)
    elapsed = time.perf_counter() - started
    from tools.spawn_audit import report
    summary_path = report.write_all(out_dir, results, seeds, floors, elapsed,
                                    args.probe_window, args.warmup)
    total_pass = sum(1 for r in results if r.get("pass"))
    print(f"[spawn-audit] done: {total_pass}/{total} runs pass "
          f"({100.0 * total_pass / max(1, total):.2f}%) in {elapsed:.1f}s", flush=True)
    print(f"[spawn-audit] reports: {summary_path}", flush=True)
    return 0


def _run_pool(tasks: list[dict], workers: int, started: float) -> list[dict]:
    from concurrent.futures import ProcessPoolExecutor, as_completed
    results: list[dict | None] = [None] * len(tasks)
    total = len(tasks)
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(run_task, task): index
                   for index, task in enumerate(tasks)}
        for future in as_completed(futures):
            index = futures[future]
            results[index] = future.result()
            done += 1
            if done % 50 == 0 or done == total:
                print(f"[spawn-audit] {done}/{total} runs "
                      f"({time.perf_counter() - started:.1f}s)", flush=True)
    return results  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Visual inspection mode
# ---------------------------------------------------------------------------
def run_visual(args) -> int:
    import pygame
    from tools.spawn_audit import report
    pygame.init()
    pygame.display.set_caption("SBD Spawn Audit — visual inspection")
    screen = pygame.display.set_mode((1240, 820), pygame.RESIZABLE)
    clock = pygame.time.Clock()
    font = pygame.font.Font(None, 22)
    font_small = pygame.font.Font(None, 17)
    seeds = list(range(args.start_seed, args.start_seed + max(1, args.seeds)))
    floors = parse_floors(args.depths) or list(range(1, 27))
    seed_index = 0
    floor_index = 0
    session = AuditSession(seeds[seed_index], floors[floor_index],
                           record_trail=True)
    session.begin_probe()
    next_kill_at = session.sim_t + max(0.1, args.warmup)
    paused = False
    frames = 0
    running = True

    def reset() -> AuditSession:
        fresh = AuditSession(seeds[seed_index], floors[floor_index],
                             record_trail=True)
        fresh.begin_probe()
        return fresh

    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key in (pygame.K_LEFT, pygame.K_RIGHT,
                                   pygame.K_UP, pygame.K_DOWN, pygame.K_r, pygame.K_n):
                    if event.key == pygame.K_LEFT:
                        floor_index = (floor_index - 1) % len(floors)
                    elif event.key == pygame.K_RIGHT:
                        floor_index = (floor_index + 1) % len(floors)
                    elif event.key == pygame.K_UP:
                        seed_index = (seed_index - 1) % len(seeds)
                    elif event.key == pygame.K_DOWN or event.key == pygame.K_n:
                        seed_index = (seed_index + 1) % len(seeds)
                    session = reset()
                    next_kill_at = session.sim_t + max(0.1, args.warmup)
                elif event.key == pygame.K_k:
                    session.end_probe()
                    session.begin_probe()
                    session.kill_all()
                    next_kill_at = session.sim_t + max(0.1, args.probe_window)
                elif event.key == pygame.K_s:
                    data = session.trail_data()
                    stats = session.build_result()
                    data["title"] = (f"SBD Spawn Audit - seed {session.seed} - "
                                     f"depth {session.floor}")
                    data["subtitle"] = (
                        f"Rooms {stats['baseline_rooms']} -> {stats['target_rooms']} "
                        f"-> {stats['actual_rooms']} | loot {stats['loot_scaled']} | "
                        f"enemies {stats['enemies_initial']} | "
                        f"kills {session.kills_total} | respawns {session.respawns_total}")
                    preview = Path(args.out) / f"preview_depth_{session.floor}_seed_{session.seed}.png"
                    report.render_preview_png(preview, data)
        if not paused:
            session.step(dt if dt > 0 else 0.016)
            if session.sim_t >= next_kill_at:
                session.end_probe()
                session.begin_probe()
                session.kill_all()
                next_kill_at = session.sim_t + max(0.1, args.probe_window)

        screen.fill((16, 14, 12))
        data = session.trail_data()
        data["title"] = f"SBD Spawn Audit — seed {session.seed} — depth {session.floor}"
        data["subtitle"] = (
            f"Godmode + infinite Mind Vision | simulated t={session.sim_t:6.1f}s | "
            f"next kill_all in {max(0.0, next_kill_at - session.sim_t):4.1f}s")
        map_surface = report.draw_map(pygame, data, scale=11)
        screen.blit(map_surface, (10, 10))
        live = session.live_stats()
        level = session.level
        panel_x = 10 + map_surface.get_width() + 14
        y = 26
        lines = [
            ("SBD Spawn Audit — visual inspection", (240, 232, 214), font),
            (f"depth {level.floor}  zone {level.zone.key}", (220, 210, 190), font),
            (f"seed {session.seed}", (220, 210, 190), font),
            ("", (0, 0, 0), font_small),
            (f"rooms: baseline {getattr(level, 'baseline_room_count', 0)} "
             f"/ target {getattr(level, 'target_min_room_count', 0)} "
             f"/ actual {len(level.rooms)}", (210, 226, 190), font_small),
            (f"loot: scaled {getattr(level, 'scaled_loot_count', 0)} "
             f"/ baseline {getattr(level, 'baseline_loot_count', 0)}", (210, 226, 190), font_small),
            (f"enemies: initial {live['initial']}  living {live['living']}", (210, 226, 190), font_small),
            (f"kills (kill_all): {live['kills']}  respawns: {live['respawns']}", (210, 226, 190), font_small),
            ("", (0, 0, 0), font_small),
            (f"tracked enemies: {live['tracked']}", (196, 206, 226), font_small),
            (f"path length: mean {live['mean_path']:.1f}  max {live['max_path']:.1f} tiles",
             (196, 206, 226), font_small),
            (f"max distance from origin room: mean {live['mean_roam']:.1f}  max {live['max_roam']:.1f} tiles",
             (196, 206, 226), font_small),
            (f"max room hops: {live['max_hops']}", (196, 206, 226), font_small),
            (f"stuck flags: {live['stuck']}  invalid-tile flags: {live['invalid']}",
             (226, 196, 180), font_small),
            ("", (0, 0, 0), font_small),
            (f"hero hp {session.player.hp}/{session.player.max_hp} (godmode)", (196, 206, 226), font_small),
            (f"paused: {'yes' if paused else 'no'}", (220, 210, 190), font_small),
            ("", (0, 0, 0), font_small),
            ("LEFT/RIGHT: depth   UP/DOWN: seed", (170, 170, 160), font_small),
            ("SPACE: pause   K: kill_all   R: reset", (170, 170, 160), font_small),
            ("S: save preview PNG   ESC: quit", (170, 170, 160), font_small),
        ]
        for text, color, use_font in lines:
            if text:
                screen.blit(use_font.render(text, True, color), (panel_x, y))
            y += 22 if use_font is font else 18
        pygame.display.flip()
        frames += 1
        if args.visual_frames and frames >= args.visual_frames:
            running = False
    if session.probe_state is not None:
        session.end_probe()
    pygame.quit()
    return 0


def main(argv=None) -> int:
    try:
        multiprocessing.freeze_support()
    except Exception:
        pass
    args = _parse_args(argv)
    if args.visual:
        return run_visual(args)
    return run_batch(args)


if __name__ == "__main__":
    sys.exit(main())
