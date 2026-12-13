"""Seedable dungeon generator for all 26 floors.

Room + corridor layout with doors, pillars (cover), water / lava pools, traps,
loot and one boss arena on floors 5, 10, 15, 20 and 26.  The generator is pure
data; the renderer and engine do not influence it.
"""

from __future__ import annotations

import heapq
import math
import random
from collections import deque

from game.bosses import spawn_boss
from game.config import TILE
from game.core.world import (
    WALL, FLOOR, DOOR, WATER, STAIRS, PILLAR, RUBBLE, LAVA, CHASM,
    STATUE, SOLID, Level, Room, Trap, Chest, BonePile, Bookshelf, Vegetation,
)
from game.data.bestiary import make_monster, maybe_rare_variant
from game.data.items import (
    FOOD_KEYS, GEAR_POOLS, POTION_KEYS, SCROLL_KEYS, SHIELDS, WEAPONS, ARMORS,
    weighted_potion_key,
    ZONE_LOOT, gear_drop, is_potion, is_scroll, item_buy_price, item_category,
    item_visual, upgraded_key, weighted_spawn_count,
)
from game.data.traps import TRAP_TYPES, weighted_trap_key
from game.data.zones import BOSS_FLOORS, boss_for, zone_for

WIDTH = 60
HEIGHT = 44

#: Room-count window of each region, already scaled by the 1.25-1.50 factor.
ROOM_COUNT_RANGES: dict[str, tuple[int, int]] = {
    "sewers": (8, 14),
    "prison": (10, 18),
    "caves": (11, 21),
    "dwarven": (14, 24),
    "hell": (16, 27),
    "final": (1, 6),
}

#: Room target inside the window: base count * factor, factor derived per seed.
ROOM_COUNT_FACTOR = (1.25, 1.50)

#: Special and hidden room types.  Every ordinary floor decorates up to three
#: of its rooms; the type window rotates with depth and the layout inside each
#: room comes from the seed.  Keep this order stable: the window walks it.
SPECIAL_ROOM_TYPES: tuple[str, ...] = (
    "library", "storage", "crypt", "grave", "burned", "minefield",
    "chest_room", "garden", "wells", "altar", "laboratory", "larder",
    "summoning", "hoard", "honeypot", "aquarium", "plant", "platform",
)

# Hard minimum interior size for each boss hall (SPD arena scale).  Only
# masonry turns into floor, and the hall never eats the entrance chamber.
BOSS_ARENA_MIN = {
    "goo": (15, 13),
    "tengu": (15, 15),
    "dm300": (19, 19),
    "dwarf_king": (17, 17),
}


def derive_seed(base_seed: int, depth: int) -> int:
    """One stable 64-bit RNG seed for each (run seed, depth) pair.

    The mix spreads nearby runs apart, so seed 4242 and seed 4243 never share
    a floor layout, while the same pair always rebuilds the same floor.
    """
    value = (int(base_seed) * 0x9E3779B1) ^ (int(depth) * 0x85EBCA77)
    value &= 0xFFFFFFFFFFFFFFFF
    value ^= value >> 33
    value = (value * 0xFF51AFD7ED558CCD) & 0xFFFFFFFFFFFFFFFF
    value ^= value >> 33
    value = (value * 0xC4CEB9FE1A85EC53) & 0xFFFFFFFFFFFFFFFF
    value ^= value >> 33
    return value


def room_count_target(zone, base_seed: int, depth: int) -> int:
    """Scaled room count of one floor: ``round(base * 1.25..1.50)``."""
    low, high = ROOM_COUNT_FACTOR
    roll = random.Random(derive_seed(base_seed, depth) ^ 0x5EED).random()
    factor = low + (high - low) * roll
    target = round(zone.room_count * factor)
    window = ROOM_COUNT_RANGES.get(zone.key)
    if window is not None:
        target = max(window[0], min(window[1], target))
    return target


class DungeonGenerator:
    def __init__(self, seed: int = 1234) -> None:
        self.seed = seed

    def generate(self, floor: int) -> Level:
        zone = zone_for(floor)
        rng = random.Random(derive_seed(self.seed, floor))
        # The final chamber is hand-built: a room roll must never produce a
        # cramped hall with no space for Yog-Dzewa.
        level: Level | None = None
        if boss_for(floor) == "yog_dzewa":
            level = self._generate_final(floor, zone)
        if level is None:
            target = room_count_target(zone, self.seed, floor)
            # Room count is a hard promise: if the normal room size cannot fit
            # the target, the carver packs smaller rooms (tighter margin) until
            # the floor holds the whole scaled count.
            for compact in (1.0, 0.85, 0.72, 0.62, 0.55, 0.48):
                candidate = self._generate_once(floor, zone, rng, compact)
                if candidate is None:
                    continue
                level = candidate
                if len(candidate.rooms) >= target:
                    break
        if level is None:
            # Extremely unlikely fallback: a single big room.
            level = self._fallback(floor, zone)
        self._validate_doors(level)
        self._connect_orphans(level)
        # Special and hidden rooms decorate the finished floor: their own seed
        # stream keeps the base layout (and the merchant chamber) untouched.
        decor_rng = random.Random(derive_seed(self.seed, floor) ^ 0x517EC1A1)
        self._place_special_rooms(decor_rng, level, level.start_room,
                                  level.stairs_room)
        self._clear_torch_overlaps(level)
        self._fill_prop_grid(level)
        return level

    @staticmethod
    def _clear_torch_overlaps(level: Level) -> None:
        """Keep a torch tile exclusive after every other layer has run.

        Carpet runners, loose loot and a late doorway can land on a torch
        after the light itself was placed.  A torch on a non-floor tile is
        dropped, a carpet under it is removed, and floor loot steps aside.
        """
        for tile in list(level.torch_tiles):
            if not level.in_bounds(*tile) or level.tile(*tile) != FLOOR:
                level.torch_tiles.discard(tile)
                level.torches = [
                    spot for spot in level.torches
                    if (int(spot[0] // TILE), int(spot[1] // TILE)) != tile]
                continue
            level.carpets.pop(tile, None)
        for item in list(level.items):
            tile = (int(item.x // TILE), int(item.y // TILE))
            if tile not in level.torch_tiles:
                continue
            for radius in range(1, 7):
                target = next(
                    ((tile[0] + ox, tile[1] + oy)
                     for ox in range(-radius, radius + 1)
                     for oy in range(-radius, radius + 1)
                     if level.in_bounds(tile[0] + ox, tile[1] + oy)
                     and (tile[0] + ox, tile[1] + oy) not in level.torch_tiles
                     and level.tile(tile[0] + ox, tile[1] + oy) == FLOOR),
                    None)
                if target is not None:
                    item.x = (target[0] + 0.5) * TILE
                    item.y = (target[1] + 0.5) * TILE
                    break
            else:
                level.items.remove(item)

    @staticmethod
    def _walkable_region(level: Level, start: tuple[float, float],
                         blocked: set[tuple[int, int]]) -> set[tuple[int, int]]:
        """Every walkable tile reachable from the entrance stair."""
        sx = (int(start[0] // TILE), int(start[1] // TILE))
        seen = {sx}
        queue = deque([sx])
        while queue:
            x, y = queue.popleft()
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) in seen or (nx, ny) in blocked:
                    continue
                if not level.in_bounds(nx, ny):
                    continue
                if level.tile(nx, ny) in SOLID:
                    continue
                seen.add((nx, ny))
                queue.append((nx, ny))
        return seen

    def _connect_orphans(self, level: Level) -> None:
        """Open a route to every walkable pocket the dressing cut off.

        Sealing the merchant chamber can wall off a corridor that other rooms
        used.  Each leftover pocket gets the cheapest one-tile route back to
        the entrance region, so no door and no room is ever stranded.
        """
        room = getattr(level, "shop_room", None)
        blocked = self._shop_blocked(room) if room is not None else set()
        for _ in range(20):
            reached = self._walkable_region(level, level.start, blocked)
            orphan = None
            for ty in range(1, level.h - 1):
                if orphan is not None:
                    break
                for tx in range(1, level.w - 1):
                    if level.tile(tx, ty) in SOLID or (tx, ty) in reached \
                            or (tx, ty) in blocked:
                        continue
                    orphan = (tx, ty)
                    break
            if orphan is None:
                return
            if not self._carve_route(level, orphan, blocked):
                return

    # ------------------------------------------------------------------
    def _generate_once(self, floor: int, zone, rng: random.Random,
                       compact: float = 1.0) -> Level | None:
        tiles = [[WALL for _ in range(WIDTH)] for _ in range(HEIGHT)]
        # Special floor modifiers, rolled once per floor on their own stream so
        # the base layout of a seed never shifts because of them:
        #   * 10% lush: far more water, algae, vines and waterfalls
        #   * 5% oversized: rooms 1.5-2x larger
        # The healing well (2%) is rolled separately in ``_place_well``.
        mod_rng = random.Random(derive_seed(self.seed, floor) ^ 0x9E3779B9)
        lush = mod_rng.random() < 0.10
        room_scale = mod_rng.uniform(1.5, 2.0) if mod_rng.random() < 0.05 else 1.0
        prison = zone.key == "prison"
        boss_key = boss_for(floor)
        # Boss-free floors carry the scaled room count (1.25-1.50x the zone
        # base); a boss floor trades rooms for one big, colonnaded arena.
        target_rooms = round(zone.room_count * 0.75) if boss_key else \
            room_count_target(zone, self.seed, floor)
        rooms = self._carve_rooms(rng, tiles, target_rooms, room_scale, prison,
                                  boss=boss_key is not None, compact=compact)
        if len(rooms) < 4:
            return None

        start_room = rooms[0]
        arena_room = max(rooms, key=lambda r: abs(r.center[0] - start_room.center[0]) +
                                                  abs(r.center[1] - start_room.center[1]))
        stairs_room = arena_room if boss_key else rooms[-1]
        if stairs_room is start_room:
            stairs_room = rooms[-1]
        if boss_key:
            # Widen the boss room into a proper arena before anything else is
            # placed: open ground, room for pillars and a real fight instead
            # of a crowded normal chamber.
            self._expand_arena(tiles, rooms, stairs_room)
            # A boss hall has a hard minimum size: expand it further (only
            # masonry becomes floor) so two staircases and the boss always fit.
            min_w, min_h = BOSS_ARENA_MIN.get(boss_key, (15, 11))
            self._enforce_room_min(tiles, stairs_room, min_w, min_h,
                                   avoid=start_room)

        # corridors connect each room to the previous one
        for index in range(1, len(rooms)):
            self._carve_corridor(rng, tiles, rooms[index - 1].center, rooms[index].center)
        # extra loop corridor for less linear maps (the prison keeps its open
        # halls instead: fewer, wider corridors and fewer pinch points)
        if len(rooms) > 5 and not prison:
            self._carve_corridor(rng, tiles, rooms[1].center, rooms[-2].center)

        # One leaf per doorway: a wide passage never gets a door, and two
        # leaves never stand side by side.
        self._place_doors(rng, tiles, rooms)
        self._place_pillars(rng, tiles, rooms, start_room, stairs_room)
        if boss_key:
            self._place_arena_cover(rng, tiles, stairs_room)
        self._place_water(rng, tiles, rooms, zone, start_room, stairs_room, lush)
        if zone.has_lava:
            self._place_lava(rng, tiles, rooms, start_room, stairs_room)
        # A boss arena is fought on solid ground: no chasm is carved on a
        # mini-boss floor at all, so the hero can never be dropped into the
        # void by a slam while the fight is still on.
        if not boss_key:
            self._place_chasms(rng, tiles, rooms, zone, start_room, stairs_room)

        up_x, up_y = start_room.center
        up_stairs = ((up_x + 0.5) * TILE, (up_y + 0.5) * TILE)
        # Spawn beside the up-stairs so the two markers never overlap.
        start = up_stairs
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1)):
            cx, cy = (up_x + ox + 0.5) * TILE, (up_y + oy + 0.5) * TILE
            if 0 <= up_y + oy < len(tiles) and 0 <= up_x + ox < len(tiles[0]) \
                    and tiles[up_y + oy][up_x + ox] == FLOOR:
                start = (cx, cy)
                break
        stairs = ((stairs_room.center[0] + 0.5) * TILE, (stairs_room.center[1] + 0.5) * TILE)
        level = Level(floor, zone, tiles, rooms, start, stairs, self.seed * 1000 + floor)
        level.stairs_up = up_stairs
        level.stairs_room = stairs_room
        level.start_room = start_room
        level.lush = lush
        level.room_scale = room_scale
        level.small_torches = prison
        level.boss_floor = boss_key is not None
        # The merchant chamber is carved before monsters and props exist, so it
        # is always an empty, reachable room glued to the up-stairs chamber.
        if level.floor in (6, 11, 16, 21):
            self._carve_shop_room(rng, level)

        if not self._connected(level, level.start, level.stairs):
            return None

        self._place_torches(rng, level, rooms)
        self._populate(level, rng, floor, zone, start_room, stairs_room, arena_room)
        self._place_traps(level, rng, floor, start_room)
        if boss_key:
            self._place_boss_arena(rng, level, boss_key, stairs_room)
            # The boss comes last: the arena's rubble, pylons and lava are all
            # placed first, so the spawn search can pick a truly free patch.
            self._place_boss(level, boss_key, stairs_room, floor)
        self._place_loot(level, rng, zone, start_room)
        self._place_props(rng, level, zone, start_room, stairs_room)
        self._place_barricades(rng, level, start_room, stairs_room)
        self._place_cave_mushrooms(rng, level, start_room, stairs_room)
        # Dwarven city dressing (carpets, statues, broken walls, library) and
        # the tall vegetation used by the stealth rule.
        self._place_dwarven_city(rng, level, start_room, stairs_room)
        self._place_vegetation(rng, level, start_room, stairs_room)
        if not self._connected(level, level.start, level.stairs):
            # A statue must never be the reason the stairs become unreachable:
            # the city keeps its dressing, the route keeps its guarantee.
            for tx, ty in level.statues:
                level.tiles[ty][tx] = FLOOR
            level.statues.clear()
        self._place_vault(rng, level, start_room, stairs_room)
        self._place_well(rng, level, start_room, stairs_room)
        self._place_hanging_skeletons(rng, level)
        self._carve_diamond_vault(rng, level)
        self._place_shop(rng, level, zone, start_room, level.shop_room)
        self._seal_shop_entrance(level)
        self._place_demon_spawner(rng, level, zone)
        # Doorways come from several systems (corridor pinches, the merchant
        # room, the diamond vault).  Any leaf that ended up without masonry
        # jambs becomes an open archway, so no door ever stands free in the
        # open with a frame that looks turned 90 degrees.
        self._reframe_doors(level)
        level.update_fov(level.start[0], level.start[1], radius=10, force=True)
        return level

    # ------------------------------------------------------------------
    def _carve_rooms(self, rng: random.Random, tiles, target: int,
                     scale: float = 1.0, open_halls: bool = False,
                     boss: bool = False, compact: float = 1.0) -> list[Room]:
        """Carve ``target`` rooms; ``compact`` shrinks them to fit the count."""
        rooms: list[Room] = []
        attempts = target * 40
        while attempts > 0 and len(rooms) < target:
            attempts -= 1
            if boss:
                # Wide, airy halls: the arena is one of these.
                w = int(rng.randint(11, 16) * scale)
                h = int(rng.randint(9, 13) * scale)
            else:
                w = int(rng.randint(6, 11) * scale)
                h = int(rng.randint(5, 9) * scale)
            if open_halls:
                # Prison halls are wider and less cramped than sewer tunnels.
                w = max(w, 8)
                h = max(h, 7)
            if not boss:
                # Packed floors keep every room at the 6x5 working minimum:
                # water, lava, traps and props all need the inner ring.
                w = max(6, int(round(w * compact)))
                h = max(5, int(round(h * compact)))
            w = max(4, min(w, WIDTH - 6))
            h = max(4, min(h, HEIGHT - 6))
            x = rng.randint(2, WIDTH - w - 3)
            y = rng.randint(2, HEIGHT - h - 3)
            candidate = Room(x, y, w, h)
            margin = 2 if compact >= 0.99 else 1
            if any(self._overlaps(candidate, other, margin=margin) for other in rooms):
                continue
            for ty in range(y, y + h):
                for tx in range(x, x + w):
                    tiles[ty][tx] = FLOOR
            rooms.append(candidate)
        return rooms

    @staticmethod
    def _overlaps(a: Room, b: Room, margin: int = 0) -> bool:
        return not (a.x + a.w + margin <= b.x or b.x + b.w + margin <= a.x or
                    a.y + a.h + margin <= b.y or b.y + b.h + margin <= a.y)

    def _carve_corridor(self, rng: random.Random, tiles, a: tuple[int, int], b: tuple[int, int]) -> None:
        (x1, y1), (x2, y2) = a, b
        if rng.random() < 0.5:
            self._hline(tiles, x1, x2, y1)
            self._vline(tiles, y1, y2, x2)
        else:
            self._vline(tiles, y1, y2, x1)
            self._hline(tiles, x1, x2, y2)

    @staticmethod
    def _hline(tiles, x1: int, x2: int, y: int) -> None:
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for oy in (0, 1):
                if 1 <= y + oy < HEIGHT - 1:
                    tiles[y + oy][x] = FLOOR

    @staticmethod
    def _vline(tiles, y1: int, y2: int, x: int) -> None:
        for y in range(min(y1, y2), max(y1, y2) + 1):
            for ox in (0, 1):
                if 1 <= x + ox < WIDTH - 1:
                    tiles[y][x + ox] = FLOOR

    def _place_doors(self, rng: random.Random, tiles, rooms: list[Room]) -> None:
        """At most one or two doorways, only at one-tile corridor pinches.

        Rooms keep their open arches.  A doorway always fills the second lane
        with masonry, so every door is exactly one tile wide and no two
        leaves ever stand side by side.  Doors are walkable (they open when
        the hero steps on them), so the route to the stairs never changes.
        """
        candidates: list[tuple[int, int, tuple[int, int]]] = []
        for ty in range(1, HEIGHT - 1):
            for tx in range(1, WIDTH - 1):
                if tiles[ty][tx] != FLOOR or self._inside_room(rooms, tx, ty):
                    continue
                up = tiles[ty - 1][tx] != WALL
                down = tiles[ty + 1][tx] != WALL
                left = tiles[ty][tx - 1] != WALL
                right = tiles[ty][tx + 1] != WALL
                if left and right and not (up and down):
                    fill = (tx, ty + 1) if down else (tx, ty - 1)
                elif up and down and not (left and right):
                    fill = (tx + 1, ty) if right else (tx - 1, ty)
                else:
                    continue
                fx, fy = fill
                if tiles[fy][fx] != FLOOR or self._inside_room(rooms, fx, fy):
                    continue
                # A doorway needs masonry on both outer sides of its two
                # lanes.  Without jambs the leaf would stand free in the open
                # and, depending on the corridor, the frame would look turned
                # 90 degrees.  Filling the second lane with WALL closes one
                # side; the far side must already be masonry.
                step_x, step_y = tx - fx, ty - fy
                if (tiles[ty + step_y][tx + step_x] != WALL
                        or tiles[fy - step_y][fx - step_x] != WALL):
                    continue
                candidates.append((tx, ty, fill))

        rng.shuffle(candidates)
        wanted = rng.choice((1, 2))
        placed: list[tuple[int, int]] = []
        for tx, ty, (fx, fy) in candidates:
            if len(placed) >= wanted:
                break
            # Keep the two doorways apart so they read as landmarks.
            if any(abs(tx - ox) + abs(ty - oy) < 6 for ox, oy in placed):
                continue
            # Closing the second lane must never cut a passage: at a junction
            # that lane may be a branch's only way through.  Prove the floor
            # stays connected from the doorway before keeping the wall.
            before = self._reachable(tiles, (tx, ty))
            tiles[fy][fx] = WALL      # close the second corridor lane
            tiles[ty][tx] = DOOR      # the remaining lane becomes the doorway
            after = self._reachable(tiles, (tx, ty))
            if any(tiles[y][x] != WALL and (x, y) not in after
                   for x, y in before):
                tiles[fy][fx] = FLOOR
                tiles[ty][tx] = FLOOR
                continue
            placed.append((tx, ty))

    @staticmethod
    def _reachable(tiles, start: tuple[int, int]) -> set[tuple[int, int]]:
        """Every walkable tile reachable from ``start`` (doors are walkable)."""
        width, height = len(tiles[0]), len(tiles)
        seen = {start}
        stack = [start]
        while stack:
            x, y = stack.pop()
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) in seen or not (0 <= nx < width and 0 <= ny < height):
                    continue
                if tiles[ny][nx] == WALL:
                    continue
                seen.add((nx, ny))
                stack.append((nx, ny))
        return seen

    @staticmethod
    def _vault_exit(level, room: Room):
        """Cut a one-tile exit from a free-standing vault to existing floor."""
        ring = []
        for tx in range(room.x, room.x + room.w):
            ring.append((tx, room.y - 1, 0, -1))
            ring.append((tx, room.y + room.h, 0, 1))
        for ty in range(room.y, room.y + room.h):
            ring.append((room.x - 1, ty, -1, 0))
            ring.append((room.x + room.w, ty, 1, 0))
        best = None
        for tx, ty, ox, oy in ring:
            if not level.in_bounds(tx, ty) or level.tile(tx, ty) != WALL:
                continue
            perp = ((0, 1), (0, -1)) if ox else ((1, 0), (-1, 0))
            jamb = sum(1 for px, py in ((tx + dx, ty + dy) for dx, dy in perp)
                       if level.tile(px, py) == WALL)
            path = []
            nx, ny = tx + ox, ty + oy
            for _ in range(6):
                if not level.in_bounds(nx, ny):
                    break
                tile = level.tile(nx, ny)
                if tile != WALL:
                    break
                path.append((nx, ny))
                nx, ny = nx + ox, ny + oy
            if not path or not level.in_bounds(nx, ny) or \
                    level.tile(nx, ny) == WALL:
                continue
            score = (-jamb, len(path))
            if best is None or score < best[0]:
                best = (score, (tx, ty), path)
        if best is None:
            return None
        _score, door, path = best
        for tx, ty in path:
            level.tiles[ty][tx] = FLOOR
        return door

    @staticmethod
    def _gap_door(level, start: Room, room: Room,
                  fallback: tuple[int, int]) -> tuple[int, int]:
        """Pick a door tile in the one-tile gap between two rooms.

        Corridors may cross that gap, so the first tile is not always flanked
        by masonry.  Scan the whole shared edge and prefer a tile with walls on
        both perpendicular sides: that is the doorway the hinge needs.
        """
        fx, fy = fallback
        if start.y <= fy <= start.y + start.h - 1:
            x = fx
            ys = range(max(room.y, start.y),
                       min(room.y + room.h, start.y + start.h))
            candidates = [(x, y) for y in ys]
            perpendicular = ((0, 1), (0, -1))
        else:
            y = fy
            xs = range(max(room.x, start.x),
                       min(room.x + room.w, start.x + start.w))
            candidates = [(x, y) for x in xs]
            perpendicular = ((1, 0), (-1, 0))
        best = None
        best_jamb = -1
        for tx, ty in candidates:
            if level.tile(tx, ty) != WALL:
                continue
            jamb = sum(1 for ox, oy in perpendicular
                       if level.tile(tx + ox, ty + oy) == WALL)
            if jamb > best_jamb:
                best, best_jamb = (tx, ty), jamb
        return best if best is not None else fallback

    @staticmethod
    def _reframe_doors(level) -> None:
        """Turn every unanchored door into an open archway.

        A door needs masonry on both sides of its opening, or a partner leaf
        with the frame's jamb on the outer side.  Anything else would stand in
        mid-air with its doorway plane turned away from the wall gap, which is
        exactly the "rotated by 90 degrees" door.  Opening it to FLOOR keeps
        the route walkable and never seals a room.
        """
        solid = (WALL, PILLAR, RUBBLE)
        # Removing a leaf can unanchor its partner, so repeat until stable.
        while True:
            changed = False
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    if level.tile(tx, ty) != DOOR:
                        continue
                    jamb_x = (level.tile(tx - 1, ty) in solid and
                              level.tile(tx + 1, ty) in solid)
                    jamb_y = (level.tile(tx, ty - 1) in solid and
                              level.tile(tx, ty + 1) in solid)
                    # A gate leaf is anchored by its partner's outer jamb.
                    anchored = any(
                        level.tile(tx - ox, ty - oy) in solid
                        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if level.tile(tx + ox, ty + oy) == DOOR)
                    if jamb_x or jamb_y or anchored:
                        continue
                    level.tiles[ty][tx] = FLOOR
                    changed = True
            if not changed:
                break

    @staticmethod
    def _inside_room(rooms: list[Room], tx: int, ty: int) -> bool:
        return any(room.x < tx < room.x + room.w - 1
                   and room.y < ty < room.y + room.h - 1 for room in rooms)

    @staticmethod
    def _floor_outside(tiles, room: Room, tx: int, ty: int) -> bool:
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = tx + ox, ty + oy
            if room.contains(nx, ny):
                continue
            if 0 <= ny < HEIGHT and 0 <= nx < WIDTH and tiles[ny][nx] in (FLOOR, DOOR):
                return True
        return False

    @staticmethod
    def _place_pillars(rng: random.Random, tiles, rooms, start_room, stairs_room) -> None:
        for room in rooms:
            if room is start_room or room is stairs_room:
                continue
            if room.w < 8 or room.h < 7:
                continue
            candidates = [
                (room.x + 2, room.y + 2),
                (room.x + room.w - 3, room.y + 2),
                (room.x + 2, room.y + room.h - 3),
                (room.x + room.w - 3, room.y + room.h - 3),
            ]
            rng.shuffle(candidates)
            for tx, ty in candidates[:rng.randint(1, 2)]:
                if tiles[ty][tx] == FLOOR:
                    tiles[ty][tx] = PILLAR

    @staticmethod
    def _place_water(rng, tiles, rooms, zone, start_room, stairs_room,
                     lush: bool = False) -> None:
        if not zone.has_water and not lush:
            return
        pools = 0
        max_pools = 8 if lush else 3
        chance = 0.95 if lush else 0.45
        for room in rooms:
            if room in (start_room, stairs_room) or room.w < 7 or room.h < 5:
                continue
            if rng.random() > chance:
                continue
            cx = rng.randint(room.x + 2, room.x + room.w - 3)
            cy = rng.randint(room.y + 1, room.y + room.h - 2)
            for _ in range(rng.randint(14 if lush else 10, 40 if lush else 26)):
                tiles[cy][cx] = WATER
                cx = max(room.x + 1, min(room.x + room.w - 2, cx + rng.choice((-1, 0, 1))))
                cy = max(room.y + 1, min(room.y + room.h - 2, cy + rng.choice((-1, 0, 1))))
            pools += 1
            if pools >= max_pools:
                break
        # A lush floor is soaked through: the open rooms get broad shallow
        # pools on top of the guaranteed ones above.
        if lush:
            for room in rooms:
                if room is start_room or room.w < 6 or room.h < 5:
                    continue
                cx = rng.randint(room.x + 2, room.x + room.w - 3)
                cy = rng.randint(room.y + 2, room.y + room.h - 3)
                for _ in range(rng.randint(20, 44)):
                    tiles[cy][cx] = WATER
                    cx = max(room.x + 1, min(room.x + room.w - 2,
                                            cx + rng.choice((-1, 0, 1))))
                    cy = max(room.y + 1, min(room.y + room.h - 2,
                                            cy + rng.choice((-1, 0, 1))))
        # The Goo arena always has water for its regeneration mechanic.
        if zone.key == "sewers" and stairs_room.w >= 8:
            cx, cy = stairs_room.center
            for _ in range(30):
                tiles[cy][cx] = WATER
                cx = max(stairs_room.x + 1, min(stairs_room.x + stairs_room.w - 2, cx + rng.choice((-1, 0, 1))))
                cy = max(stairs_room.y + 1, min(stairs_room.y + stairs_room.h - 2, cy + rng.choice((-1, 0, 1))))

    @staticmethod
    def _place_lava(rng, tiles, rooms, start_room, stairs_room) -> None:
        for room in rooms:
            if room in (start_room, stairs_room) or rng.random() > 0.4:
                continue
            cx, cy = rng.randint(room.x + 2, room.x + room.w - 3), rng.randint(room.y + 2, room.y + room.h - 3)
            for _ in range(rng.randint(6, 16)):
                tiles[cy][cx] = LAVA
                cx = max(room.x + 1, min(room.x + room.w - 2, cx + rng.choice((-1, 0, 1))))
                cy = max(room.y + 1, min(room.y + room.h - 2, cy + rng.choice((-1, 0, 1))))

    # ------------------------------------------------------------------
    # Boss arenas
    # ------------------------------------------------------------------
    @staticmethod
    def _expand_arena(tiles, rooms: list[Room], arena: Room) -> None:
        """Grow the boss room outward into free masonry (up to four tiles).

        The result is a spacious hall instead of a normal chamber; the floor is
        carved in place so the room rectangle (used by spawns and by the
        renderer) stays the source of truth.
        """
        def free(candidate: Room) -> bool:
            if candidate.x < 2 or candidate.y < 2:
                return False
            if candidate.x + candidate.w > WIDTH - 2 or \
                    candidate.y + candidate.h > HEIGHT - 2:
                return False
            return not any(DungeonGenerator._overlaps(candidate, other, margin=1)
                           for other in rooms if other is not arena)

        for _ in range(4):
            grew = False
            for dx, dy, dw, dh in ((-1, 0, 1, 0), (1, 0, 1, 0),
                                   (0, -1, 0, 1), (0, 1, 0, 1)):
                candidate = Room(arena.x + (dx if dx < 0 else 0),
                                 arena.y + (dy if dy < 0 else 0),
                                 arena.w + dw, arena.h + dh)
                if not free(candidate):
                    continue
                # Only swallow pure masonry: never absorb another room's wall
                # line or an already carved corridor tile.
                rows = range(candidate.y, candidate.y + candidate.h)
                cols = range(candidate.x, candidate.x + candidate.w)
                if any(not (arena.x <= tx < arena.x + arena.w and
                            arena.y <= ty < arena.y + arena.h)
                       and tiles[ty][tx] != WALL
                       for ty in rows for tx in cols):
                    continue
                arena.x, arena.y, arena.w, arena.h = (candidate.x, candidate.y,
                                                     candidate.w, candidate.h)
                grew = True
                break
            if not grew:
                break
        for ty in range(arena.y, arena.y + arena.h):
            for tx in range(arena.x, arena.x + arena.w):
                tiles[ty][tx] = FLOOR

    @staticmethod
    def _place_arena_cover(rng: random.Random, tiles, arena: Room) -> None:
        """Pillars as tactical cover, kept off the centre spawn and the walls."""
        if arena.w < 10 or arena.h < 9:
            return
        cx, cy = arena.center
        offsets = [(3, 2), (-3, 2), (3, -2), (-3, -2),
                   (4, 4), (-4, 4), (4, -4), (-4, -4)]
        for ox, oy in offsets:
            tx, ty = cx + ox, cy + oy
            if not (arena.x + 1 < tx < arena.x + arena.w - 2 and
                    arena.y + 1 < ty < arena.y + arena.h - 2):
                continue
            if tiles[ty][tx] != FLOOR:
                continue
            if abs(tx - cx) <= 1 and abs(ty - cy) <= 1:
                continue
            tiles[ty][tx] = PILLAR

    @staticmethod
    def _carve_rect(tiles, room: Room) -> None:
        """Turn a room rectangle into plain floor."""
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                tiles[ty][tx] = FLOOR

    @staticmethod
    def _enforce_room_min(tiles, room: Room, min_w: int, min_h: int,
                          avoid: Room | None = None) -> None:
        """Grow a room to at least ``min_w`` x ``min_h`` tiles.

        Only masonry (or a stray chasm) becomes floor, so no corridor is cut
        and no prop is removed.  The rectangle is updated in place, so every
        later spawn uses the enlarged room.  When ``avoid`` is given, the grown
        rectangle slides away from it instead of eating into it.
        """
        if room.w >= min_w and room.h >= min_h:
            return
        cx, cy = room.center
        width = max(room.w, min_w)
        height = max(room.h, min_h)
        x = max(2, min(cx - width // 2, WIDTH - width - 2))
        y = max(2, min(cy - height // 2, HEIGHT - height - 2))
        if avoid is not None:
            best: tuple[int, int, int] | None = None
            for dy in range(-8, 9):
                for dx in range(-8, 9):
                    nx, ny = x + dx, y + dy
                    if nx < 2 or ny < 2 or nx + width > WIDTH - 2 \
                            or ny + height > HEIGHT - 2:
                        continue
                    if DungeonGenerator._overlaps(
                            Room(nx, ny, width, height), avoid, margin=0):
                        continue
                    span = abs(dx) + abs(dy)
                    if best is None or span < best[0]:
                        best = (span, nx, ny)
            if best is not None:
                x, y = best[1], best[2]
        for ty in range(y, y + height):
            for tx in range(x, x + width):
                if tiles[ty][tx] in (WALL, CHASM):
                    tiles[ty][tx] = FLOOR
        room.x, room.y, room.w, room.h = x, y, width, height

    @staticmethod
    def _paint_blob(rng: random.Random, level: Level, room: Room, tile: int,
                    start: tuple[int, int], steps: int,
                    keep_clear_dx: int = 0) -> None:
        """Random-walk a tile blob inside ``room``.

        Tiles too close to the room centre (``keep_clear_dx``) are skipped, so
        a water or lava pool never covers the boss spawn or the dais.
        """
        px, py = start
        for _ in range(steps):
            if (room.contains(px, py) and level.tile(px, py) == FLOOR
                    and abs(px - room.center[0]) >= keep_clear_dx):
                level.tiles[py][px] = tile
            px = max(room.x + 1, min(room.x + room.w - 2,
                                    px + rng.choice((-1, 0, 1))))
            py = max(room.y + 1, min(room.y + room.h - 2,
                                    py + rng.choice((-1, 0, 1))))

    def _place_boss_arena(self, rng: random.Random, level: Level, boss_key: str,
                          arena: Room) -> None:
        """Seed-driven dressing for each boss hall.

        Every decoration is either a tile change (water, lava, rubble) or a
        renderer-only prop.  None of them may seal a route: the arena floor
        stays connected, the boss keeps its spawn tile and both staircases
        keep their clear approach.
        """
        level.arena_room = arena
        cx, cy = arena.center

        if boss_key == "goo":
            # Irregular water patches for the regeneration / ooze-wash rule.
            for _ in range(rng.randint(3, 5)):
                self._paint_blob(
                    rng, level, arena, WATER,
                    (rng.randint(arena.x + 2, arena.x + arena.w - 3),
                     rng.randint(arena.y + 2, arena.y + arena.h - 3)),
                    rng.randint(14, 32))
            # Uneven grass clumps: cover and the sewers' overgrown mood.
            for _ in range(rng.randint(50, 80)):
                tx = rng.randint(arena.x + 1, arena.x + arena.w - 2)
                ty = rng.randint(arena.y + 1, arena.y + arena.h - 2)
                if level.tile(tx, ty) != FLOOR:
                    continue
                if abs(tx - cx) <= 1 and abs(ty - cy) <= 1:
                    continue
                if (tx, ty) in level.vegetation_blocks:
                    continue
                level.vegetation.append(Vegetation(
                    tx=tx, ty=ty, height=rng.uniform(0.94, 1.20)))
                level.vegetation_blocks.add((tx, ty))
        elif boss_key == "tengu":
            # The middle of the prison arena is a hazard zone.  The traps are
            # placed around the central ring so the movement lanes stay clear.
            for ox, oy in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2),
                           (2, 2), (-2, -2)):
                tx, ty = cx + ox, cy + oy
                if level.tile(tx, ty) != FLOOR:
                    continue
                key = rng.choice(("toxic_gas", "confusion_gas", "alarm"))
                data = TRAP_TYPES[key]
                level.traps.append(Trap(
                    (tx + 0.5) * TILE, (ty + 0.5) * TILE, key, data.name,
                    data.dice, data.save_dc, data.damage_type, data.status_key,
                    effect=data.effect))
        elif boss_key == "dm300":
            # Four corner pylons around the hall.
            for tx, ty in ((arena.x + 3, arena.y + 3),
                           (arena.x + arena.w - 4, arena.y + 3),
                           (arena.x + 3, arena.y + arena.h - 4),
                           (arena.x + arena.w - 4, arena.y + arena.h - 4)):
                if arena.contains(tx, ty) and level.tile(tx, ty) == FLOOR:
                    level.pylons.append((tx, ty))
            # Blocked machine core: rubble in the four quadrants around the
            # spawn, with a cross-shaped open lane on each axis so the hero
            # can always reach the centre and both staircases stay reachable.
            for ox in range(-2, 3):
                for oy in range(-2, 3):
                    if ox == 0 or oy == 0:
                        continue
                    tx, ty = cx + ox, cy + oy
                    if arena.contains(tx, ty) and level.tile(tx, ty) == FLOOR:
                        level.tiles[ty][tx] = RUBBLE
        elif boss_key == "dwarf_king":
            # The throne stands at the head of the hall, on the same axis as
            # the entrance; a carpet runner leads the eye from the doorway.
            throne_x, throne_y = cx, arena.y + 2
            if level.tile(throne_x, throne_y) == FLOOR:
                level.throne = (throne_x, throne_y)
            for ty in range(arena.y + 3, arena.y + arena.h - 1):
                for tx in (cx - 1, cx, cx + 1):
                    if level.tile(tx, ty) != FLOOR:
                        continue
                    if self._near_stairs(level, (tx + 0.5) * TILE,
                                         (ty + 0.5) * TILE, 1.4 * TILE):
                        continue
                    level.carpets[(tx, ty)] = "hall"
            for ox in (-6, 6):
                for oy in (-8, -4, 4, 8):
                    tx, ty = cx + ox, cy + oy
                    if arena.contains(tx, ty) and level.tile(tx, ty) == FLOOR:
                        level.tiles[ty][tx] = PILLAR

    # ------------------------------------------------------------------
    # Chasms
    # ------------------------------------------------------------------
    # How many chasm blobs each region gets.  The caves are riddled with them;
    # the dwarven city is engineered and safe, the prison is only cracked, and
    # the demon halls are a little less broken than the caves.
    CHASM_BLOBS = {"sewers": (2, 4), "prison": (1, 2), "caves": (7, 11),
                   "dwarven": (2, 3), "hell": (3, 5), "final": (0, 0)}

    def _place_chasms(self, rng: random.Random, tiles, rooms: list[Room], zone,
                      start_room: Room, stairs_room: Room) -> None:
        low, high = self.CHASM_BLOBS.get(zone.key, (1, 2))
        if high <= 0:
            return
        candidates = [room for room in rooms
                      if room is not start_room and room is not stairs_room]
        if not candidates:
            return
        count = rng.randint(low, high)
        for _ in range(count):
            room = rng.choice(candidates)
            if room.w < 5 or room.h < 5:
                continue
            cx = rng.randint(room.x + 2, room.x + room.w - 3)
            cy = rng.randint(room.y + 2, room.y + room.h - 3)
            size = rng.randint(2, 4)
            for _step in range(size):
                if tiles[cy][cx] in (FLOOR, WATER):
                    tiles[cy][cx] = CHASM
                cx = max(room.x + 1, min(room.x + room.w - 2, cx + rng.choice((-1, 0, 1))))
                cy = max(room.y + 1, min(room.y + room.h - 2, cy + rng.choice((-1, 0, 1))))

    # ------------------------------------------------------------------
    # Diamond vault
    # ------------------------------------------------------------------
    def _free_room_spot(self, rooms: list[Room], w: int, h: int,
                        anchor: tuple[int, int]) -> Room | None:
        """Nearest free rectangular pocket for a sealed side chamber."""
        best: tuple[float, Room] | None = None
        for oy in range(2, HEIGHT - h - 2):
            for ox in range(2, WIDTH - w - 2):
                candidate = Room(ox, oy, w, h)
                if any(self._overlaps(candidate, other, margin=1)
                       for other in rooms):
                    continue
                dist = math.hypot(candidate.center[0] - anchor[0],
                                  candidate.center[1] - anchor[1])
                if best is None or dist < best[0]:
                    best = (dist, candidate)
        return best[1] if best else None

    def _carve_diamond_vault(self, rng: random.Random, level: Level) -> None:
        """A diamond-locked treasure room, rarer than the floor-key chest.

        The vault is a real room with a normal (unlocked) door, so the hero who
        falls into it can always walk out.  The diamond chest waits inside; the
        diamond key is hidden in a bone heap in a *different* room, far from
        both this chest and the floor-key chest.  The combo is rolled at half
        the frequency of the guaranteed floor-key chest.
        """
        if level.zone.key == "final":
            return
        if rng.random() >= 0.5:
            return
        start = level.start_room
        anchor = start.center
        mid_x, mid_y = anchor
        # The vault is a sealed chamber one tile away from the up-stairs room:
        # the single masonry gap between the two becomes its only door.  That
        # door has walls on both perpendicular sides, so it is a real hinged
        # doorway and never a plank floating in a wide carved arch.  Because
        # the corridor is not carved, the room cannot be entered from outside;
        # a 10% chasm fall is the only way in, and the door is the way out.
        options = []
        leaky_options = []
        for w, h in ((7, 6), (6, 6), (6, 5), (5, 5)):
            y = min(max(mid_y - h // 2, 2), HEIGHT - h - 3)
            x = min(max(mid_x - w // 2, 2), WIDTH - w - 3)
            sides = (
                (Room(start.x + start.w + 1, y, w, h),
                 (start.x + start.w, min(max(mid_y, y), y + h - 1))),
                (Room(start.x - 1 - w, y, w, h),
                 (start.x - 1, min(max(mid_y, y), y + h - 1))),
                (Room(x, start.y + start.h + 1, w, h),
                 (min(max(mid_x, x), x + w - 1), start.y + start.h)),
                (Room(x, start.y - 1 - h, w, h),
                 (min(max(mid_x, x), x + w - 1), start.y - 1)),
            )
            for candidate, door in sides:
                if candidate.x < 2 or candidate.y < 2 or \
                        candidate.x + candidate.w > WIDTH - 2 or \
                        candidate.y + candidate.h > HEIGHT - 2:
                    continue
                if any(self._overlaps(candidate, other, margin=0)
                       for other in level.rooms):
                    continue
                # The whole seam between the vault and the up-stairs room must
                # still be masonry, otherwise a corridor has already opened the
                # chamber and the "sealed vault" would leak.  Only then is the
                # one gap tile converted into its hinged door.
                if candidate.x >= start.x + start.w:
                    seam = [(candidate.x - 1, y) for y in range(
                        max(candidate.y, start.y),
                        min(candidate.y + candidate.h, start.y + start.h))]
                elif candidate.x + candidate.w <= start.x:
                    seam = [(candidate.x + candidate.w, y) for y in range(
                        max(candidate.y, start.y),
                        min(candidate.y + candidate.h, start.y + start.h))]
                elif candidate.y >= start.y + start.h:
                    seam = [(x, candidate.y - 1) for x in range(
                        max(candidate.x, start.x),
                        min(candidate.x + candidate.w, start.x + start.w))]
                elif candidate.y + candidate.h <= start.y:
                    seam = [(x, candidate.y + candidate.h) for x in range(
                        max(candidate.x, start.x),
                        min(candidate.x + candidate.w, start.x + start.w))]
                else:
                    continue
                leaks = sum(1 for tx, ty in seam
                            if level.tile(tx, ty) != WALL)
                if leaks:
                    leaky_options.append((leaks, w * h, candidate, door, seam))
                    continue
                options.append((w * h, candidate, door))
        if not options and leaky_options:
            # No pristine seam: pick the seam with the fewest corridor leaks
            # and brick those few tiles up.  The vault stays sealed and its
            # door is genuine; the generator retries if that cut a route.
            leaky_options.sort(key=lambda entry: (entry[0], -entry[1]))
            _leaks, _area, room, door_spot, seam = leaky_options[0]
            for tx, ty in seam:
                level.tiles[ty][tx] = WALL
        elif not options:
            room = self._free_room_spot(level.rooms, 6, 5, anchor)
            if room is None:
                return
            door_spot = None
        else:
            options.sort(key=lambda entry: -entry[0])
            _area, room, door_spot = options[0]
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                level.tiles[ty][tx] = FLOOR
        level.rooms.append(room)
        level.diamond_room = room
        if door_spot is not None:
            door_spot = self._gap_door(level, start, room, door_spot)
            level.tiles[door_spot[1]][door_spot[0]] = DOOR
        else:
            # Lone pocket: cut a straight one-tile exit tunnel until it meets
            # existing floor, with the vault's own door at the mouth.  That
            # guarantees a fallen hero can always walk out (never a trap) and
            # only ever adds floor, so the stairs stay reachable.
            door_spot = self._vault_exit(level, room)
            if door_spot is not None:
                level.tiles[door_spot[1]][door_spot[0]] = DOOR

        chest_spot = self._free_spot(level, room, 12, rng)
        if chest_spot is None:
            chest_spot = ((room.x + 1.5) * TILE, (room.y + 1.5) * TILE)
        # Richer than the floor-key chest: two Scrolls of Upgrade, a Potion of
        # Strength, premium healing and a deep-tier gear piece.
        table = GEAR_POOLS.get(level.zone.key, GEAR_POOLS["sewers"])
        loot = ["greater_heal", "greater_heal", "upgrade_scroll",
                "upgrade_scroll", "strength_potion",
                gear_drop(rng.choice(table), rng, level.floor)]
        chest = Chest(x=chest_spot[0], y=chest_spot[1], loot=loot,
                      gold=max(80, rng.randint(55, 95) * max(1, level.floor // 3)),
                      locked=False, diamond_locked=True, generated=True)
        level.chests.append(chest)
        level.diamond_chest_index = len(level.chests) - 1

        # The diamond key is deliberately *not* in the vault: it waits in a
        # bone heap in another room, as far from this chest and from the
        # floor-key chest as the layout allows.
        # Anchor on the *locked* floor-key chest, not merely the first chest in
        # the list (random unlocked chests are placed earlier).
        floor_chest = next((c for c in level.chests
                            if c is not chest and getattr(c, "locked", False)),
                           None)
        anchors = [(chest.x / TILE, chest.y / TILE)]
        if floor_chest is not None:
            anchors.append((floor_chest.x / TILE, floor_chest.y / TILE))
        candidates = [candidate for candidate in level.rooms
                      if candidate is not room and candidate is not level.start_room
                      and candidate is not level.shop_room]
        if not candidates:
            candidates = [candidate for candidate in level.rooms if candidate is not room]
        pile_spot = None
        if candidates:
            def separation(candidate: Room) -> float:
                cx, cy = candidate.center
                return min(math.hypot(cx - ax, cy - ay) for ax, ay in anchors)
            key_room = max(candidates, key=separation)
            pile_spot = self._free_spot(level, key_room, 10, rng)
            if pile_spot is None:
                pile_spot = ((key_room.center[0] + 0.5) * TILE,
                             (key_room.center[1] + 0.5) * TILE)
        if pile_spot is None:
            pile_spot = level.nearest_walkable(
                level.start[0], level.start[1], rng=rng)
        level.bone_piles.append(BonePile(x=pile_spot[0], y=pile_spot[1],
                                          gold=rng.randint(10, 24),
                                          special_key="diamond_key"))
        for tx, ty in ((room.x, room.y + 1), (room.x + room.w - 1, room.y + room.h - 2)):
            level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
            level.torch_tiles.add((tx, ty))

    # ------------------------------------------------------------------
    # Demon halls spawner
    # ------------------------------------------------------------------
    def _place_demon_spawner(self, rng: random.Random, level: Level, zone) -> None:
        """Hell floors: one chamber with a red portal that keeps birthing
        blood demons (one every 30-45 s, up to a sane cap)."""
        if zone.key != "hell":
            return
        rooms = [room for room in level.rooms
                 if room is not level.start_room and room is not level.stairs_room
                 and room is not level.shop_room]
        if not rooms:
            rooms = [room for room in level.rooms if room is not level.start_room
                     and room is not level.shop_room]
        if not rooms:
            return
        room = max(rooms, key=lambda r: r.w * r.h)
        spot = self._free_spot(level, room, 14, rng)
        if spot is None:
            spot = ((room.center[0] + 0.5) * TILE, (room.center[1] + 0.5) * TILE)
        level.demon_spawn_room = room
        level.demon_portal = spot
        level.demon_spawn_timer = 12.0

    @staticmethod
    def _place_torches(rng: random.Random, level: Level, rooms: list[Room]) -> None:
        prison = getattr(level.zone, "key", "") == "prison"
        for room in rooms:
            for _ in range(rng.randint(1, 2) if prison else rng.randint(1, 3)):
                side = rng.choice(("top", "bottom", "left", "right"))
                if side == "top":
                    tx, ty = rng.randint(room.x, room.x + room.w - 1), room.y
                elif side == "bottom":
                    tx, ty = rng.randint(room.x, room.x + room.w - 1), room.y + room.h - 1
                elif side == "left":
                    tx, ty = room.x, rng.randint(room.y, room.y + room.h - 1)
                else:
                    tx, ty = room.x + room.w - 1, rng.randint(room.y, room.y + room.h - 1)
                if level.tile(tx, ty) == FLOOR and not DungeonGenerator._near_stairs(
                        level, (tx + 0.5) * TILE, (ty + 0.5) * TILE) \
                        and not DungeonGenerator._decorated_tile(level, tx, ty):
                    level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
                    level.torch_tiles.add((tx, ty))

    @staticmethod
    def _decorated_tile(level: Level, tx: int, ty: int) -> bool:
        """True when a torch, prop or decoration already owns this tile."""
        if (tx, ty) in level.torch_tiles:
            return True
        if any(int(t.x // TILE) == tx and int(t.y // TILE) == ty for t in level.traps):
            return True
        if any(bx == tx and by == ty for bx, by, *_rest in level.barricades):
            return True
        if any(bx == tx and by == ty for bx, by, _count in level.mushroom_blocks):
            return True
        if (tx, ty) in level.statues or (tx, ty) in level.carpets:
            return True
        return any(int(o.x // TILE) == tx and int(o.y // TILE) == ty
                   for o in level.chests + level.bone_piles)

    # ------------------------------------------------------------------
    def _populate(self, level: Level, rng: random.Random, floor: int, zone,
                  start_room: Room, stairs_room: Room, arena_room: Room) -> None:
        boss_key = boss_for(floor)
        count = 4 + floor // 2
        if boss_key:
            count = max(4, count // 2)

        # The up-stairs chamber is a refuge: nothing is ever spawned inside it
        # and (see the engine) nothing may follow the hero into it.
        spawn_rooms = [r for r in level.rooms
                       if r is not start_room and r is not stairs_room
                       and r is not level.shop_room]
        if not spawn_rooms:
            spawn_rooms = [r for r in level.rooms if r is not start_room
                           and r is not level.shop_room] or level.rooms

        golems_per_room: dict[int, int] = {}
        for _ in range(count):
            room = rng.choice(spawn_rooms)
            for _try in range(30):
                tx = rng.randint(room.x + 1, room.x + room.w - 2)
                ty = rng.randint(room.y + 1, room.y + room.h - 2)
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                spot = level.snap_to_floor(px, py, 11) if level.can_stand(px, py, 11) \
                    else None
                if spot is None:
                    continue
                px, py = spot
                if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 <= (5 * TILE) ** 2:
                    continue
                key = self._weighted_choice(rng, zone.monsters)
                if key == "golem" and golems_per_room.get(id(room), 0) >= 1:
                    # At most one stone golem per room.
                    continue
                monster = make_monster(key, px, py, floor, elite=rng.random() < 0.12)
                if key == "golem":
                    golems_per_room[id(room)] = golems_per_room.get(id(room), 0) + 1
                # Per-monster RNG keeps the shared generation stream unchanged,
                # so seeds and layouts stay exactly as they were.
                maybe_rare_variant(monster,
                                   random.Random((level.seed or 0) * 1_000_003
                                                 + level.next_uid))
                monster.home = (px, py)
                monster.z = 0.0
                monster.uid = level.next_uid
                level.next_uid += 1
                level.entities.append(monster)
                break

    def _place_boss(self, level: Level, boss_key: str, room: Room, floor: int) -> None:
        """Spawn the floor's boss in ``room`` and lock the descent behind it."""
        cx, cy = room.center
        bx, by = (cx + 0.5) * TILE, (cy + 0.5) * TILE
        boss = spawn_boss(boss_key, bx, by, floor)
        # Bosses are big: prefer the free 5x5 patch nearest the room centre,
        # then a plain snap, and only then keep the centre as a last resort, so
        # a pillar or wall can never swallow the boss and lock the descent.
        spot = self._free_boss_spot(level, room, boss.radius)
        if spot is None:
            # No clean 5x5 patch: clear the rubble and columns around the
            # room centre so the boss always has solid footing.
            cx, cy = room.center
            for ox in range(-2, 3):
                for oy in range(-2, 3):
                    tx, ty = cx + ox, cy + oy
                    if level.in_bounds(tx, ty) and \
                            level.tile(tx, ty) in (RUBBLE, PILLAR, STATUE):
                        level.tiles[ty][tx] = FLOOR
            spot = ((cx + 0.5) * TILE, (cy + 0.5) * TILE)
        if spot is not None:
            boss.x, boss.y = spot
        boss.z = 0.0
        boss.uid = level.next_uid
        level.next_uid += 1
        level.entities.append(boss)
        level.boss = boss
        level.exit_locked = True

    @staticmethod
    def _free_boss_spot(level: Level, room: Room,
                        radius: float) -> tuple[float, float] | None:
        """The free 5x5 patch nearest the room centre (spiral order)."""
        cx, cy = room.center
        solid = (WALL, PILLAR, RUBBLE, STATUE)
        candidates: list[tuple[int, int, int]] = []
        for ty in range(room.y + 2, room.y + room.h - 2):
            for tx in range(room.x + 2, room.x + room.w - 2):
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not level.can_stand(px, py, radius):
                    continue
                free = True
                for ox in range(-2, 3):
                    for oy in range(-2, 3):
                        if level.tile(tx + ox, ty + oy) in solid:
                            free = False
                            break
                    if not free:
                        break
                if free:
                    candidates.append((abs(tx - cx) + abs(ty - cy), tx, ty))
        if not candidates:
            return None
        _dist, tx, ty = min(candidates)
        return (tx + 0.5) * TILE, (ty + 0.5) * TILE

    @staticmethod
    def _weighted_choice(rng: random.Random, table) -> str:
        total = sum(weight for _key, weight in table)
        roll = rng.uniform(0, total)
        upto = 0.0
        for key, weight in table:
            upto += weight
            if roll <= upto:
                return key
        return table[-1][0]

    def _place_traps(self, level: Level, rng: random.Random, floor: int, start_room: Room) -> None:
        # A boss arena is often the only room on the floor (DM-300's hall).
        # It still gets a small trap spread instead of silently ending up with
        # no mechanisms at all; ordinary floors grow from 3 towards 9 traps.
        boss_floor = bool(getattr(level, "boss_floor", False))
        arena = getattr(level, "stairs_room", None)
        candidates = [room for room in level.rooms
                      if room is not level.shop_room
                      and (room is not start_room or len(level.rooms) == 1)
                      and (not boss_floor or room is not arena)]
        if boss_floor and not candidates:
            # A boss hall is fought on ground the generator keeps clear; its
            # own traps come from ``_place_boss_arena`` when the design asks
            # for them (Tengu's centre zone).
            return
        if not candidates:
            candidates = list(level.rooms)
        # Traps stay rare: at most two plates per room, at least two tiles
        # apart, and the whole floor grows from 3 towards 6 instead of 9.
        count = 2 if len(candidates) == 1 else max(3, 2 + floor // 6)

        def traps_in(room: Room) -> int:
            return sum(1 for trap in level.traps
                       if room.contains(int(trap.x // TILE), int(trap.y // TILE)))

        for _ in range(count):
            for _try in range(40):
                room = rng.choice(candidates)
                if traps_in(room) >= 2:
                    continue
                tx = rng.randint(room.x + 1, room.x + room.w - 2)
                ty = rng.randint(room.y + 1, room.y + room.h - 2)
                if level.tile(tx, ty) not in (FLOOR, WATER):
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 < (4 * TILE) ** 2:
                    continue
                if any(abs(t.x - px) < TILE * 2 and abs(t.y - py) < TILE * 2
                       for t in level.traps):
                    continue
                # Depth-gated, weighted table: chance = weight / total weight
                # of every trap whose min_depth this floor has reached.
                key = weighted_trap_key(rng, floor)
                data = TRAP_TYPES[key]
                level.traps.append(Trap(px, py, key, data.name, data.dice,
                                        data.save_dc, data.damage_type,
                                        data.status_key, effect=data.effect))
                break

    def _place_loot(self, level: Level, rng: random.Random, zone, start_room: Room) -> None:
        # The random general-loot table must not add extra potions/scrolls on
        # top of the dedicated 2-7 batches below.
        table = [key for key in ZONE_LOOT.get(zone.key, ZONE_LOOT["sewers"])
                 if not is_potion(key) and not is_scroll(key)]
        # The merchant chamber is counter space, not a treasure room: no loose
        # loot, food, potion, key or strength draught may spawn inside it.
        loot_rooms = [room for room in level.rooms if room is not level.shop_room]
        if not loot_rooms:
            loot_rooms = list(level.rooms)
        # General loot is a little rarer than before (1-2 piles instead of
        # 2-3); the food and antidote guarantees below keep the floor stocked.
        for _ in range(rng.randint(1, 2)):
            room = rng.choice(loot_rooms)
            tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
            if spot is None:
                continue
            key = rng.choice(table)
            level.drop_item(key, item_category(key), spot[0], spot[1])
        # Guaranteed food supply: the 5-5-5 hunger clock needs a steady stream
        # of meals, so every floor scatters three food items on top of the loot
        # table (which also contains food) and the chests below.
        for _ in range(4):
            for _try in range(20):
                room = rng.choice(loot_rooms)
                tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
                ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
                spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
                if spot is not None:
                    level.drop_item(rng.choice(FOOD_KEYS), "consumable",
                                    spot[0], spot[1])
                    break
        # Strength potion: about one every five floors (5, 10, 15, 20, 25).
        # It is kept out of the random potion pool below so this exact cache
        # stays predictable.
        if level.floor % 5 == 0:
            for _try in range(20):
                room = rng.choice(loot_rooms)
                tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
                ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
                spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
                if spot is not None:
                    level.drop_item("strength_potion", "consumable", spot[0], spot[1])
                    break

        # 2-7 potions and 2-7 scrolls, rolled separately and weighted against
        # the high end: 2 is the common floor, 7 the rare jackpot.  A wounded
        # hero always has at least one healing draught in the potion batch.
        potion_count = weighted_spawn_count(rng)
        potions: list[str] = []
        for _ in range(potion_count):
            key = weighted_potion_key(rng)
            if key == "strength_potion":
                # The permanent +1 STR draught belongs to the exact cache on
                # every fifth floor; a random batch must not add a second one
                # to the same floor.
                key = rng.choice(("heal_potion", "small_heal", "might",
                                  "antidote"))
            potions.append(key)
        if potion_count:
            heal_options = [key for key in ("heal_potion", "small_heal",
                                            "greater_heal")]
            potions[0] = rng.choice(heal_options)
        for potion_key in potions:
            self._scatter_consumable(level, loot_rooms, rng, potion_key)

        scroll_count = weighted_spawn_count(rng)
        for _ in range(scroll_count):
            scroll_key = rng.choice(SCROLL_KEYS)
            self._scatter_consumable(level, loot_rooms, rng, scroll_key)

        # One class-independent weapon or armour piece per floor: any hero can
        # find any gear, the class only affects how comfortably it is wielded.
        # Weapons very rarely drop already upgraded (+1/+2/+3).
        gear = GEAR_POOLS.get(zone.key, GEAR_POOLS["sewers"])
        for _try in range(24):
            room = rng.choice(loot_rooms)
            tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
            if spot is not None:
                key = gear_drop(rng.choice(gear), rng, level.floor)
                level.drop_item(key, item_category(key), spot[0], spot[1])
                break

    @staticmethod
    def _scatter_consumable(level: Level, rooms: list[Room], rng: random.Random,
                            key: str) -> None:
        """Drop one consumable on a walkable tile of a random loot room.

        Boss arenas can collapse to a single open room; the final fallback
        guarantees the floor still gets its full potion/scroll batch.
        """
        for _try in range(30):
            room = rng.choice(rooms)
            tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
            if spot is not None:
                level.drop_item(key, "consumable", spot[0], spot[1])
                return
        spot = level.nearest_walkable(level.start[0], level.start[1], rng=rng)
        if spot is not None:
            level.drop_item(key, "consumable", spot[0], spot[1])

    def _place_props(self, rng: random.Random, level: Level, zone,
                     start_room: Room, stairs_room: Room) -> None:
        """Place openable chests and bone piles in the explored rooms."""
        table = ZONE_LOOT.get(zone.key, ZONE_LOOT["sewers"])
        rooms = [room for room in level.rooms
                 if room is not start_room and room is not stairs_room
                 and room is not level.shop_room]
        if not rooms:
            rooms = [room for room in level.rooms if room is not start_room
                     and room is not level.shop_room]
        for room in rooms:
            # A chest or a bone pile is an uncommon find: 45% of the rooms
            # stay empty, the rest roll a chest, a heap, or rarely both.
            if rng.random() < 0.45:
                continue
            roll = rng.random()
            want_chest = roll < 0.45 or 0.90 <= roll < 0.96
            want_pile = 0.45 <= roll < 0.96
            if want_chest:
                spot = self._prop_spot(level, room, rng, 12)
                if spot is not None:
                    px, py = spot
                    loot = [gear_drop(rng.choice(table), rng, level.floor)
                            for _ in range(rng.randint(1, 3))]
                    # Chests are the most reliable meal: nearly every one holds
                    # food, so opening a chest keeps the hunger cycle going.
                    if rng.random() < 0.8:
                        loot.append(rng.choice(FOOD_KEYS))
                    if rng.random() < 0.08:
                        loot.append("upgrade_scroll")
                    # The Ankh is never found as loot: the only way to own
                    # one is to buy it from the merchant (floors 6/11/16/21).
                    level.chests.append(Chest(x=px, y=py, loot=loot,
                                              gold=rng.randint(4, 18) * max(1, level.floor // 3),
                                              # 1% of chests are mimics; the flag is
                                              # set now so the faint reddish-brown
                                              # shell is visible before opening.
                                              mimic=rng.random() < 0.01,
                                              generated=True))
            if want_pile:
                spot = self._prop_spot(level, room, rng, 10)
                if spot is not None:
                    level.bone_piles.append(BonePile(x=spot[0], y=spot[1],
                                                     gold=rng.randint(0, 9)))

    def _prop_spot(self, level: Level, room: Room, rng: random.Random,
                   snap: int) -> tuple[float, float] | None:
        """A free tile for a chest or a heap.

        Stairs, torches, other props and the trap clusters are all avoided,
        so a chest never lands on top of a mechanism or a bone heap.
        """
        for _try in range(24):
            tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, snap)
            if spot is None or self._near_stairs(level, *spot):
                continue
            if (int(spot[0] // TILE), int(spot[1] // TILE)) in level.torch_tiles:
                continue
            px, py = spot
            if any(abs(o.x - px) < TILE * 1.2 and abs(o.y - py) < TILE * 1.2
                   for o in level.chests + level.bone_piles):
                continue
            if any(abs(t.x - px) < TILE * 1.5 and abs(t.y - py) < TILE * 1.5
                   for t in level.traps):
                continue
            return spot
        return None

    # ------------------------------------------------------------------
    @staticmethod
    def _near_stairs(level: Level, px: float, py: float,
                     margin: float = 1.1 * TILE) -> bool:
        """True next to either staircase (nothing decorative belongs there)."""
        for sx, sy in (level.stairs, getattr(level, "stairs_up", level.stairs)):
            if math.hypot(px - sx, py - sy) < margin:
                return True
        return False

    def _place_barricades(self, rng: random.Random, level: Level,
                          start_room: Room, stairs_room: Room) -> None:
        """Three-tile-wide openings get columns / plank barricades.

        Wide room mouths are not fitted with a door: a pair of props closes the
        edges visually while the middle tile stays walkable, so a barricade is
        scenery and never a wall.
        """
        for room in level.rooms:
            if room in (start_room, stairs_room, level.shop_room) or room.w < 7 or room.h < 6:
                continue
            if rng.random() > 0.45:
                continue
            side = rng.choice(("top", "bottom", "left", "right"))
            if side in ("top", "bottom"):
                ty = room.y if side == "top" else room.y + room.h - 1
                tx0 = rng.randint(room.x + 1, max(room.x + 1, room.x + room.w - 4))
                tiles = [(tx0 + i, ty) for i in range(3)]
            else:
                tx = room.x if side == "left" else room.x + room.w - 1
                ty0 = rng.randint(room.y + 1, max(room.y + 1, room.y + room.h - 4))
                tiles = [(tx, ty0 + i) for i in range(3)]
            if any(level.tile(tx, ty) != FLOOR for tx, ty in tiles):
                continue
            if any((tx, ty) in level.torch_tiles for tx, ty in tiles):
                continue
            if any(self._near_stairs(level, (tx + 0.5) * TILE,
                                     (ty + 0.5) * TILE) for tx, ty in tiles):
                continue
            for tx, ty in (tiles[0], tiles[-1]):
                kind = "barricade" if rng.random() < 0.65 else "stone_column"
                level.barricades.append((tx, ty, kind,
                                         rng.uniform(0.85, 1.1)))

    def _place_cave_mushrooms(self, rng: random.Random, level: Level,
                              start_room: Room, stairs_room: Room) -> None:
        """Cave corners grow 3-10 mushrooms per block, never in a diagonal line.

        The block count is kept on the level: standing on a dense (8+) cluster
        gives the hero a 20% chance to stay unnoticed by a monster.
        """
        if level.zone.key != "caves":
            return
        for room in level.rooms:
            if room in (start_room, stairs_room, level.shop_room) or room.w < 5 or room.h < 5:
                continue
            corners = [
                (room.x + 1, room.y + 1),
                (room.x + room.w - 2, room.y + 1),
                (room.x + 1, room.y + room.h - 2),
                (room.x + room.w - 2, room.y + room.h - 2),
            ]
            rng.shuffle(corners)
            for tx, ty in corners[:rng.randint(2, 3)]:
                if level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in {(bx, by) for bx, by, _count in level.mushroom_blocks}:
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                if self._near_stairs(level, (tx + 0.5) * TILE, (ty + 0.5) * TILE):
                    continue
                level.mushroom_blocks.append((tx, ty, rng.randint(3, 10)))

    # ------------------------------------------------------------------
    # Dwarven city: carpets, statues, broken walls, library
    # ------------------------------------------------------------------
    @staticmethod
    def _near_door(level: Level, tx: int, ty: int, radius: int = 2) -> bool:
        for oy in range(-radius, radius + 1):
            for ox in range(-radius, radius + 1):
                if level.tile(tx + ox, ty + oy) == DOOR:
                    return True
        return False

    @staticmethod
    def _walk_path(level: Level, start: tuple[int, int],
                   goal: tuple[int, int]) -> list[tuple[int, int]]:
        """BFS over real walkable tiles (doors included, chasms excluded)."""
        blocked = {WALL, PILLAR, RUBBLE, STATUE, CHASM, LAVA, WATER}
        if level.tile(*start) in blocked or level.tile(*goal) in blocked:
            return []
        seen = {start: None}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            if node == goal:
                path = []
                while node is not None:
                    path.append(node)
                    node = seen[node]
                return list(reversed(path))
            x, y = node
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (x + ox, y + oy)
                if nxt in seen or not level.in_bounds(*nxt):
                    continue
                if level.tile(*nxt) in blocked:
                    continue
                seen[nxt] = node
                queue.append(nxt)
        return []

    def _place_dwarven_city(self, rng: random.Random, level: Level,
                            start_room: Room, stairs_room: Room) -> None:
        if level.zone.key != "dwarven":
            return
        self._place_dwarven_carpets(rng, level, start_room, stairs_room)
        self._place_library(rng, level, start_room, stairs_room)
        self._place_dwarven_statues(rng, level, start_room, stairs_room)
        self._place_broken_walls(rng, level)

    def _place_dwarven_carpets(self, rng: random.Random, level: Level,
                               start_room: Room, stairs_room: Room) -> None:
        """Burgundy runners with a gold border, leading towards the shop."""
        start = start_room.center
        goals: list[tuple[int, int]] = [stairs_room.center]
        if level.shop_room is not None:
            goals.append(level.shop_room.center)
        for goal in goals:
            path = self._walk_path(level, start, goal)
            for index, (tx, ty) in enumerate(path):
                # Leave the doorway tiles bare: a carpet under a swinging leaf
                # reads as a glitch, not as decoration.  Staircases stay bare
                # too, even though their tiles are plain floor.
                if level.tile(tx, ty) != FLOOR:
                    continue
                if self._near_stairs(level, (tx + 0.5) * TILE,
                                     (ty + 0.5) * TILE, 1.1 * TILE):
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                if index % 2:
                    level.carpets[(tx, ty)] = "runner"

        # Ornate halls: the merchant chamber and a few rooms get a full inset
        # carpet with the same deep red / gold language.  The entrance arena
        # stays bare (its portcullis and stairwell need the space).
        halls = []
        if level.shop_room is not None:
            halls.append(level.shop_room)
        others = [room for room in level.rooms
                  if room not in halls and room is not stairs_room
                  and room is not start_room and room.w >= 7 and room.h >= 6]
        rng.shuffle(others)
        halls.extend(others[:2])
        for room in halls:
            if room.w < 6 or room.h < 5:
                continue
            for ty in range(room.y + 1, room.y + room.h - 1):
                for tx in range(room.x + 1, room.x + room.w - 1):
                    if level.tile(tx, ty) != FLOOR:
                        continue
                    if (tx, ty) in level.torch_tiles:
                        continue
                    if self._near_stairs(level, (tx + 0.5) * TILE,
                                         (ty + 0.5) * TILE, 1.1 * TILE):
                        continue
                    level.carpets[(tx, ty)] = "hall"

    def _place_dwarven_statues(self, rng: random.Random, level: Level,
                               start_room: Room, stairs_room: Room) -> None:
        """Small stone dwarves: solid, but sight passes between their parts.

        They stand in a room's geometric centre or along a wall edge, never in
        front of a door and never on the stairs or the merchant floor.
        """
        rooms = [room for room in level.rooms
                 if room not in (start_room, stairs_room)
                 and room is not level.shop_room and room is not level.library_room
                 and room.w >= 6 and room.h >= 6]
        for room in rooms:
            if rng.random() > 0.60:
                continue
            candidates = [room.center,
                          (room.x + 1, room.y + 1),
                          (room.x + room.w - 2, room.y + 1),
                          (room.x + 1, room.y + room.h - 2),
                          (room.x + room.w - 2, room.y + room.h - 2)]
            rng.shuffle(candidates)
            for tx, ty in candidates[:rng.randint(1, 2)]:
                if level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in level.carpets or (tx, ty) in level.torch_tiles:
                    continue
                if self._near_stairs(level, (tx + 0.5) * TILE,
                                     (ty + 0.5) * TILE, 1.6 * TILE):
                    continue
                if self._near_door(level, tx, ty, 2):
                    continue
                if any(abs(cx - tx) <= 1 and abs(cy - ty) <= 1
                       for cx, cy in level.statues):
                    continue
                if any(abs(int(o.x // TILE) - tx) <= 1 and
                       abs(int(o.y // TILE) - ty) <= 1
                       for o in level.chests + level.bone_piles):
                    continue
                level.tiles[ty][tx] = STATUE
                level.statues.append((tx, ty))

    def _place_broken_walls(self, rng: random.Random, level: Level) -> None:
        """Chipped, missing masonry: varied patches, never a repeated stamp."""
        exposed: list[tuple[int, int]] = []
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                if level.tile(tx, ty) != WALL:
                    continue
                if not any(level.tile(tx + ox, ty + oy) in (FLOOR, DOOR, WATER)
                           for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    continue
                exposed.append((tx, ty))
        rng.shuffle(exposed)
        variants = ("chip", "gap", "crumb", "crack", "missing")
        for tx, ty in exposed[:rng.randint(8, 16)]:
            level.broken_walls.append((tx, ty, rng.choice(variants)))

    def _hang_shelves(self, level: Level, room: Room, rng: random.Random,
                      low: int = 4, high: int = 8) -> int:
        """Mount bookshelves on the walls that face into ``room``."""
        shelf_spots: list[tuple[int, int, float, float]] = []
        for tx in range(room.x, room.x + room.w):
            for ty, oy in ((room.y - 1, 1.0), (room.y + room.h, -1.0)):
                if level.tile(tx, ty) == WALL:
                    shelf_spots.append((tx, ty, 0.0, oy))
        for ty in range(room.y, room.y + room.h):
            for tx, ox in ((room.x - 1, 1.0), (room.x + room.w, -1.0)):
                if level.tile(tx, ty) == WALL:
                    shelf_spots.append((tx, ty, ox, 0.0))
        rng.shuffle(shelf_spots)
        placed = 0
        for tx, ty, ox, oy in shelf_spots:
            if placed >= rng.randint(low, high):
                break
            if self._near_door(level, tx, ty, 1):
                continue
            level.bookshelves.append(Bookshelf(tx=tx, ty=ty, ox=ox, oy=oy))
            placed += 1
        return placed

    @staticmethod
    def _room_shelves(level: Level, room: Room) -> list[Bookshelf]:
        """Shelves on the wall ring of ``room``."""
        ring = set(DungeonGenerator._ring_tiles(room))
        return [shelf for shelf in level.bookshelves
                if (shelf.tx, shelf.ty) in ring]

    def _place_library(self, rng: random.Random, level: Level,
                       start_room: Room, stairs_room: Room) -> None:
        """One decorative library per dwarven floor, shelves on its walls."""
        rooms = [room for room in level.rooms
                 if room not in (start_room, stairs_room)
                 and room is not level.shop_room and room.w >= 7 and room.h >= 6]
        if not rooms:
            return
        room = max(rooms, key=lambda r: r.w * r.h)
        level.library_room = room
        placed = self._hang_shelves(level, room, rng)
        if placed and rng.random() < 0.55:
            # One shelf is already alight: touching it sets a creature on fire
            # and the flames creep along the wall to its neighbours.
            rng.choice(self._room_shelves(level, room)).burning = rng.uniform(10.0, 16.0)

    # ------------------------------------------------------------------
    # Tall vegetation
    # ------------------------------------------------------------------
    def _place_vegetation(self, rng: random.Random, level: Level,
                          start_room: Room, stairs_room: Room) -> None:
        """Waist-high grass in caves, the sewers, the city and lush floors.

        The blocks are deliberately clumped (2-3 tiles across) instead of a
        checkerboard, and never cover a staircase, a doorway or a carpet.
        """
        zone = level.zone.key
        if zone not in ("caves", "sewers", "dwarven") and not level.lush:
            return
        base = {"caves": 30, "sewers": 18, "dwarven": 16}.get(zone, 12)
        budget = int(base * (2.2 if level.lush else 1.0))
        rooms = [room for room in level.rooms
                 if room not in (start_room, stairs_room)
                 and room is not level.shop_room and room.w >= 5 and room.h >= 5]
        if not rooms:
            return
        placed = 0
        attempts = 0
        while placed < budget and attempts < budget * 12:
            attempts += 1
            room = rng.choice(rooms)
            cx = rng.randint(room.x + 1, room.x + room.w - 2)
            cy = rng.randint(room.y + 1, room.y + room.h - 2)
            spread = rng.randint(2, 3)
            for oy in range(-(spread // 2), spread // 2 + 1):
                for ox in range(-(spread // 2), spread // 2 + 1):
                    tx, ty = cx + ox, cy + oy
                    if not room.contains(tx, ty):
                        continue
                    if level.tile(tx, ty) != FLOOR:
                        continue
                    if (tx, ty) in level.carpets or (tx, ty) in level.torch_tiles:
                        continue
                    if (tx, ty) in level.vegetation_blocks:
                        continue
                    if self._near_door(level, tx, ty, 1):
                        continue
                    if self._near_stairs(level, (tx + 0.5) * TILE,
                                         (ty + 0.5) * TILE, 1.4 * TILE):
                        continue
                    level.vegetation.append(Vegetation(
                        tx=tx, ty=ty, height=rng.uniform(0.94, 1.18)))
                    level.vegetation_blocks.add((tx, ty))
                    placed += 1
                    if placed >= budget:
                        break
                if placed >= budget:
                    break

    # ------------------------------------------------------------------
    def _free_spot(self, level: Level, room: Room, radius: int,
                   rng: random.Random, tries: int = 40) -> tuple[float, float] | None:
        """A free walkable spot inside ``room`` (no prop already there)."""
        for _try in range(tries):
            tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, radius)
            if spot is None:
                continue
            px, py = spot
            if any(abs(o.x - px) < TILE and abs(o.y - py) < TILE
                   for o in level.chests + level.bone_piles):
                continue
            if self._near_stairs(level, px, py):
                continue
            if (int(px // TILE), int(py // TILE)) in level.torch_tiles:
                continue
            return spot
        return None

    @staticmethod
    def _ring_tiles(room: Room) -> list[tuple[int, int]]:
        """The tiles just outside a room: the wall ring around it."""
        ring: list[tuple[int, int]] = []
        for tx in range(room.x - 1, room.x + room.w + 1):
            ring.append((tx, room.y - 1))
            ring.append((tx, room.y + room.h))
        for ty in range(room.y, room.y + room.h):
            ring.append((room.x - 1, ty))
            ring.append((room.x + room.w, ty))
        return ring

    def _seal_shop_entrance(self, level: Level) -> None:
        """Leave the merchant chamber exactly one one-tile doorway.

        The chamber may end up sharing several tiles with the room beside it.
        Wall every opening cluster except the one nearest the entrance, reduce
        that cluster to a single leaf with masonry jambs, and never cut the
        route to the stairs: if the sealing would do that, the old tiles come
        back and the chamber keeps its archway.
        """
        room = getattr(level, "shop_room", None)
        if room is None:
            return
        # Only ring tiles that open straight into the chamber count as mouths;
        # a corridor turning a corner behind the wall is not an opening.
        ring = []
        for tx, ty in self._ring_tiles(room):
            # Water is walkable too: a flooded ring tile is an opening.
            if not level.in_bounds(tx, ty) or \
                    level.tile(tx, ty) not in (FLOOR, DOOR, WATER):
                continue
            if any(room.contains(tx + ox, ty + oy)
                   for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                ring.append((tx, ty))
        if not ring:
            return
        start_tile = (level.start[0] / TILE, level.start[1] / TILE)
        clusters: list[list[tuple[int, int]]] = []
        left = set(ring)
        while left:
            seed = left.pop()
            cluster = [seed]
            stack = [seed]
            while stack:
                tx, ty = stack.pop()
                for neighbour in ((tx + 1, ty), (tx - 1, ty), (tx, ty + 1), (tx, ty - 1)):
                    if neighbour in left:
                        left.remove(neighbour)
                        cluster.append(neighbour)
                        stack.append(neighbour)
            clusters.append(cluster)

        def distance(tile: tuple[int, int]) -> float:
            return math.hypot(tile[0] - start_tile[0], tile[1] - start_tile[1])

        clusters.sort(key=lambda cluster: min(distance(tile) for tile in cluster))
        entrance = clusters[0]
        doorway = min(entrance, key=distance)

        def wall(tx: int, ty: int) -> None:
            if level.in_bounds(tx, ty) and level.tile(tx, ty) != WALL:
                level.tiles[ty][tx] = WALL

        for cluster in clusters[1:]:
            for tx, ty in cluster:
                wall(tx, ty)
        for tx, ty in entrance:
            if (tx, ty) != doorway:
                wall(tx, ty)
        on_vertical_wall = doorway[0] in (room.x - 1, room.x + room.w)
        for ox, oy in (((0, -1), (0, 1)) if on_vertical_wall else ((-1, 0), (1, 0))):
            wall(doorway[0] + ox, doorway[1] + oy)
        level.tiles[doorway[1]][doorway[0]] = DOOR

        if not self._connected(level, level.start, level.stairs):
            # The chamber was sitting on the only route: cut a fresh bypass
            # around it instead of reopening the chamber on two sides.
            self._carve_route(level,
                              (int(level.stairs[0] // TILE),
                               int(level.stairs[1] // TILE)),
                              self._shop_blocked(room))
        # Masonry on every side: a statue, pillar or rubble squatting in the
        # ring becomes wall, so the chamber never shows an open arch beside
        # its single door.
        for tx, ty in self._ring_tiles(room):
            if (tx, ty) == doorway or not level.in_bounds(tx, ty):
                continue
            if not any(room.contains(tx + ox, ty + oy)
                       for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            if level.tile(tx, ty) != WALL:
                level.tiles[ty][tx] = WALL
            level.statues = [spot for spot in level.statues if spot != (tx, ty)]
        self._clear_shop_floor(level, room)

    @staticmethod
    def _clear_shop_floor(level: Level, room: Room) -> None:
        """The counter holds wares only: no loose loot, trap or prop inside."""
        def inside(obj) -> bool:
            return room.contains(int(obj.x // TILE), int(obj.y // TILE))

        level.items = [item for item in level.items if not inside(item)]
        level.chests = [chest for chest in level.chests if not inside(chest)]
        level.bone_piles = [pile for pile in level.bone_piles if not inside(pile)]
        level.traps = [trap for trap in level.traps if not inside(trap)]
        level.mushroom_blocks = [block for block in level.mushroom_blocks
                                 if not room.contains(block[0], block[1])]
        level.vegetation = [plant for plant in level.vegetation
                            if not room.contains(plant.tx, plant.ty)]
        level.barricades = [piece for piece in level.barricades
                            if not room.contains(piece[0], piece[1])]

    @staticmethod
    def _shop_blocked(room: Room) -> set[tuple[int, int]]:
        """The merchant chamber plus its wall ring: no route may cross it."""
        return {(tx, ty)
                for tx in range(room.x - 1, room.x + room.w + 1)
                for ty in range(room.y - 1, room.y + room.h + 1)}

    def _carve_route(self, level: Level, goal: tuple[int, int],
                     blocked: set[tuple[int, int]]) -> bool:
        """Carve the cheapest one-tile route from the entrance to ``goal``.

        Existing floor costs nothing, masonry one step, and every tile in
        ``blocked`` is off limits.  Returns False when no route exists.
        """
        start = (int(level.start[0] // TILE), int(level.start[1] // TILE))
        queue = [(0, start)]
        cost = {start: 0}
        previous: dict[tuple[int, int], tuple[int, int]] = {}
        while queue:
            spent, (x, y) = heapq.heappop(queue)
            if (x, y) == goal:
                break
            if spent > cost.get((x, y), 1 << 30):
                continue
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if not level.in_bounds(nx, ny) or (nx, ny) in blocked:
                    continue
                tile = level.tile(nx, ny)
                step = 0 if tile in (FLOOR, DOOR, WATER) else 1
                reached = spent + step
                if reached < cost.get((nx, ny), 1 << 30):
                    cost[(nx, ny)] = reached
                    previous[(nx, ny)] = (x, y)
                    heapq.heappush(queue, (reached, (nx, ny)))
        if goal not in cost:
            return False
        node = goal
        while node != start:
            if level.tiles[node[1]][node[0]] not in (STAIRS, DOOR):
                level.tiles[node[1]][node[0]] = FLOOR
            node = previous[node]
        return True

    def _place_vault(self, rng: random.Random, level: Level, start_room: Room,
                     stairs_room: Room) -> None:
        """One locked chest per floor, with its key on the far side.

        The vault is a reward room, never the way forward: the stairs stay
        reachable without the key (the key only unlocks the chest).
        """
        rooms = [room for room in level.rooms
                 if room is not start_room and room is not stairs_room
                 and room is not level.shop_room]
        if not rooms:
            rooms = [room for room in level.rooms if room is not start_room
                     and room is not level.shop_room]
        if not rooms:
            return

        def farthest(anchor: tuple[float, float]) -> Room:
            ax, ay = anchor
            return max(rooms, key=lambda room: ((room.center[0] - ax) ** 2 +
                                                (room.center[1] - ay) ** 2))

        vault_room = farthest(start_room.center)
        chest_spot = self._free_spot(level, vault_room, 12, rng)
        if chest_spot is None:
            return
        table = ZONE_LOOT.get(level.zone.key, ZONE_LOOT["sewers"])
        loot = [gear_drop(rng.choice(table), rng, level.floor)
                for _ in range(rng.randint(2, 3))]
        loot.append("upgrade_scroll")
        if rng.random() < 0.5:
            loot.append(rng.choice(FOOD_KEYS))
        # Every 5th floor (5, 10, 15, 20, 25) the vault holds two Potions of
        # Strength behind its floor-key lock; a third waits in the open.
        if level.floor % 5 == 0:
            loot.extend(("strength_potion", "strength_potion"))
        chest = Chest(x=chest_spot[0], y=chest_spot[1], loot=loot,
                      gold=max(20, rng.randint(14, 30) * max(1, level.floor // 3)),
                      locked=True, key_floor=level.floor)
        level.chests.append(chest)

        # The key waits on the opposite side of the level, far from its chest.
        key_room = farthest((chest.x / TILE, chest.y / TILE))
        key_spot = self._free_spot(level, key_room, 8, rng)
        if key_spot is None:
            key_spot = level.start
        level.drop_item("floor_key", "key", key_spot[0], key_spot[1])

    def _place_well(self, rng: random.Random, level: Level, start_room: Room,
                    stairs_room: Room) -> None:
        """2% per generated floor: a small healing well in its own room."""
        if rng.random() >= 0.02:
            return
        rooms = [room for room in level.rooms
                 if room is not start_room and room is not stairs_room
                 and room is not level.shop_room]
        if not rooms:
            rooms = [room for room in level.rooms if room is not start_room
                     and room is not level.shop_room]
        if not rooms:
            return
        room = rng.choice(rooms)
        spot = self._free_spot(level, room, 12, rng)
        if spot is None:
            return
        level.well = spot

    # ------------------------------------------------------------------
    def _place_hanging_skeletons(self, rng: random.Random, level: Level) -> None:
        """Prison (6-10): shackled skeletons hang upside down from the walls."""
        if level.zone.key != "prison":
            return
        spots: list[tuple[int, int]] = []
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                if level.tile(tx, ty) != WALL:
                    continue
                if (tx * 13 + ty * 7) % 6:
                    continue
                if not any(level.tile(tx + ox, ty + oy) in (FLOOR, DOOR)
                           for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    continue
                spots.append((tx, ty))
        rng.shuffle(spots)
        level.hanging_skeletons = spots[:6]

    # ------------------------------------------------------------------
    # Special and hidden rooms
    # ------------------------------------------------------------------
    @staticmethod
    def _room_floor_tiles(level: Level, room: Room) -> list[tuple[int, int]]:
        """Every plain floor tile inside ``room``."""
        return [(tx, ty)
                for ty in range(room.y, room.y + room.h)
                for tx in range(room.x, room.x + room.w)
                if level.tile(tx, ty) == FLOOR]

    def _special_room_candidates(self, level: Level, start_room: Room,
                                 stairs_room: Room) -> list[Room]:
        """Ordinary rooms that may receive a special decoration."""
        excluded = {id(room) for room in (
            start_room, stairs_room, level.shop_room, level.diamond_room,
            level.library_room, getattr(level, "demon_spawn_room", None))}
        return [room for room in level.rooms
                if id(room) not in excluded and room.w >= 5 and room.h >= 5
                and len(self._room_floor_tiles(level, room)) >= 6]

    def _place_special_rooms(self, rng: random.Random, level: Level,
                             start_room: Room, stairs_room: Room) -> None:
        """Decorate up to three ordinary rooms as special or hidden rooms.

        The type window walks ``SPECIAL_ROOM_TYPES`` with depth, so a run sees
        every type over its 26 floors.  The room choice and everything inside
        the room come from the floor's seed, so the same seed rebuilds the
        same rooms and two seeds never share a layout.
        """
        if level.zone.key == "final":
            return
        free = self._special_room_candidates(level, start_room, stairs_room)
        if not free:
            return
        rng.shuffle(free)
        # An existing healing well already makes its room the wells room.
        if level.well is not None:
            well_room = next((room for room in level.rooms if room.contains(
                int(level.well[0] // TILE), int(level.well[1] // TILE))), None)
            if well_room is not None:
                level.special_rooms["wells"] = well_room
                free = [room for room in free if room is not well_room]
        budget = 1 if level.boss_floor else 3
        # The well's own chamber already counts as a special room, so the
        # floor never grows past the three-room limit.
        budget = max(0, budget - len(level.special_rooms))
        window = (level.floor - 1) * 3
        for step in range(len(SPECIAL_ROOM_TYPES)):
            if budget <= 0 or not free:
                break
            key = SPECIAL_ROOM_TYPES[(window + step) % len(SPECIAL_ROOM_TYPES)]
            if key in level.special_rooms:
                continue
            decorator = getattr(self, f"_decorate_{key}")
            for index, room in enumerate(free):
                if decorator(level, room, rng):
                    level.special_rooms[key] = room
                    free.pop(index)
                    budget -= 1
                    break

    # --- shared decoration helpers -------------------------------------
    @staticmethod
    def _room_torch(level: Level, tx: int, ty: int) -> bool:
        """Light a room tile, unless a prop or another torch owns it."""
        if level.tile(tx, ty) != FLOOR or (tx, ty) in level.torch_tiles:
            return False
        if DungeonGenerator._decorated_tile(level, tx, ty):
            return False
        if (tx, ty) in level.vegetation_blocks or (tx, ty) in level.altars:
            return False
        level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
        level.torch_tiles.add((tx, ty))
        return True

    @staticmethod
    def _solidify_room(level: Level, room: Room) -> None:
        """Fill holes and lava inside a special room with plain floor.

        A shrine, a stone platform or a flooded aquarium must not be cut by a
        chasm or a lava crack: the hero could fall in while reading the room.
        """
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                if level.tile(tx, ty) in (CHASM, LAVA):
                    level.tiles[ty][tx] = FLOOR

    @staticmethod
    def _clear_obstacles(level: Level, room: Room,
                         tx0: int, ty0: int, tx1: int, ty1: int) -> None:
        """Remove pillars, statues and rubble from a small floor patch."""
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                if not room.contains(tx, ty):
                    continue
                if level.tile(tx, ty) in (PILLAR, STATUE, RUBBLE):
                    level.tiles[ty][tx] = FLOOR

    def _room_chest(self, level: Level, room: Room, rng: random.Random,
                    loot: list[str], gold: int) -> Chest | None:
        spot = self._free_spot(level, room, 12, rng, tries=30)
        if spot is None:
            return None
        chest = Chest(x=spot[0], y=spot[1], loot=list(loot), gold=gold,
                      generated=True)
        level.chests.append(chest)
        return chest

    def _room_trap(self, level: Level, room: Room, rng: random.Random,
                   key: str | None = None) -> bool:
        for _try in range(30):
            tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            if level.tile(tx, ty) != FLOOR or (tx, ty) in level.torch_tiles:
                continue
            px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if self._near_stairs(level, px, py):
                continue
            if any(abs(t.x - px) < TILE and abs(t.y - py) < TILE
                   for t in level.traps):
                continue
            if any(abs(o.x - px) < TILE and abs(o.y - py) < TILE
                   for o in level.chests + level.bone_piles):
                continue
            # Even a themed room keeps at most three plates.
            room_traps = sum(1 for trap in level.traps
                             if room.contains(int(trap.x // TILE),
                                              int(trap.y // TILE)))
            if room_traps >= 3:
                return False
            trap_key = key or weighted_trap_key(rng, level.floor)
            data = TRAP_TYPES[trap_key]
            level.traps.append(Trap(px, py, trap_key, data.name, data.dice,
                                    data.save_dc, data.damage_type,
                                    data.status_key, effect=data.effect))
            return True
        return False

    def _room_item(self, level: Level, room: Room, rng: random.Random,
                   key: str, category: str = "consumable") -> bool:
        spot = self._free_spot(level, room, 8, rng, tries=24)
        if spot is None:
            return False
        level.drop_item(key, category, spot[0], spot[1])
        return True

    def _room_monster(self, level: Level, key: str, tx: int, ty: int) -> None:
        monster = make_monster(key, (tx + 0.5) * TILE, (ty + 0.5) * TILE,
                               level.floor)
        monster.home = (monster.x, monster.y)
        monster.z = 0.0
        monster.uid = level.next_uid
        level.next_uid += 1
        level.entities.append(monster)

    def _chest_loot(self, level: Level, rng: random.Random,
                    items: tuple[int, int], *, food: float | None = None,
                    scroll: float | None = None) -> list[str]:
        """Zone loot for one chest, plus optional food or an upgrade scroll."""
        table = ZONE_LOOT.get(level.zone.key, ZONE_LOOT["sewers"])
        loot = [gear_drop(rng.choice(table), rng, level.floor)
                for _ in range(rng.randint(*items))]
        if food is not None and (food >= 1.0 or rng.random() < food):
            loot.append(rng.choice(FOOD_KEYS))
        if scroll is not None and (scroll >= 1.0 or rng.random() < scroll):
            loot.append("upgrade_scroll")
        return loot

    def _chest_cluster(self, level: Level, room: Room, rng: random.Random,
                       *, count: tuple[int, int], items: tuple[int, int],
                       gold: tuple[int, int], food: float | None = None,
                       scroll: float | None = None) -> int:
        """Fill a room with loot chests; return how many were placed."""
        placed = 0
        for _ in range(rng.randint(*count)):
            loot = self._chest_loot(level, rng, items, food=food, scroll=scroll)
            if self._room_chest(level, room, rng, loot,
                                rng.randint(*gold) * max(1, level.floor // 3)):
                placed += 1
        return placed

    def _scatter_crates(self, level: Level, room: Room, rng: random.Random,
                        count: tuple[int, int],
                        scale: tuple[float, float]) -> int:
        """Put wooden crates on free floor tiles; return how many fit."""
        tiles = self._room_floor_tiles(level, room)
        rng.shuffle(tiles)
        limit = rng.randint(*count)
        placed = 0
        for tx, ty in tiles:
            if placed >= limit:
                break
            if (tx, ty) in level.torch_tiles or self._near_door(level, tx, ty, 1):
                continue
            level.barricades.append((tx, ty, "barricade", rng.uniform(*scale)))
            placed += 1
        return placed

    def _grow_vegetation(self, level: Level, room: Room, rng: random.Random,
                         count: tuple[int, int],
                         height: tuple[float, float]) -> int:
        """Plant tall vegetation on free floor tiles; return how many grew."""
        tiles = [tile for tile in self._room_floor_tiles(level, room)
                 if tile not in level.torch_tiles]
        rng.shuffle(tiles)
        limit = rng.randint(*count)
        grown = 0
        for tx, ty in tiles:
            if grown >= limit:
                break
            if (tx, ty) in level.vegetation_blocks:
                continue
            level.vegetation.append(Vegetation(tx=tx, ty=ty,
                                               height=rng.uniform(*height)))
            level.vegetation_blocks.add((tx, ty))
            grown += 1
        return grown

    def _raise_area(self, level: Level, room: Room, cx: int, cy: int,
                    radius: int) -> int:
        """Step a square patch: a high inner ring inside a low outer skirt."""
        top = max(0, radius - 1)
        added = 0
        for ox in range(-radius, radius + 1):
            for oy in range(-radius, radius + 1):
                tx, ty = cx + ox, cy + oy
                if not room.contains(tx, ty) or level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                step = 2 if max(abs(ox), abs(oy)) <= top else 1
                level.dais.append((tx, ty, step))
                added += 1
        return added

    def _flank_torches(self, level: Level, room: Room) -> None:
        """Light the two upper corners of a room."""
        self._room_torch(level, room.x, room.y + 1)
        self._room_torch(level, room.x + room.w - 1, room.y + 1)

    @staticmethod
    def _bone_pile(level: Level, rng: random.Random, tx: int, ty: int,
                   gold: tuple[int, int]) -> None:
        level.bone_piles.append(BonePile(x=(tx + 0.5) * TILE,
                                         y=(ty + 0.5) * TILE,
                                         gold=rng.randint(*gold)))

    def _fill_room_pool(self, level: Level, room: Room, rng: random.Random,
                        fraction: float) -> list[tuple[int, int]]:
        """Flood a seed-grown pool of water inside ``room``."""
        busy = {(int(o.x // TILE), int(o.y // TILE))
                for o in level.chests + level.bone_piles}
        busy |= {(int(t.x // TILE), int(t.y // TILE)) for t in level.traps}
        busy |= {(tx, ty) for tx, ty, _count in level.mushroom_blocks}
        busy |= {(tx, ty) for tx, ty, *_rest in level.barricades}
        busy |= set(level.statues)
        busy |= level.vegetation_blocks
        busy |= {(tx, ty) for tx, ty, _step in level.dais}
        busy |= set(level.altars)
        floors = [tile for tile in self._room_floor_tiles(level, room)
                  if tile not in level.torch_tiles and tile not in busy]
        if len(floors) < 4:
            return []
        target = max(4, min(len(floors), int(len(floors) * fraction)))
        allowed = set(floors)
        start = rng.choice(floors)
        pond = [start]
        seen = {start}
        queue = deque([start])
        while queue and len(pond) < target:
            x, y = queue.popleft()
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (x + ox, y + oy)
                if nxt in allowed and nxt not in seen:
                    seen.add(nxt)
                    pond.append(nxt)
                    queue.append(nxt)
                    if len(pond) >= target:
                        break
        for tx, ty in pond:
            level.tiles[ty][tx] = WATER
        return pond

    # --- the eighteen room types ---------------------------------------
    def _decorate_library(self, level: Level, room: Room,
                          rng: random.Random) -> bool:
        """Book walls: shelves all around, sometimes one already alight."""
        placed = self._hang_shelves(level, room, rng, 4, 9)
        if not placed:
            return False
        if level.library_room is None:
            level.library_room = room
        if rng.random() < 0.5:
            rng.choice(self._room_shelves(level, room)).burning = \
                rng.uniform(9.0, 15.0)
        return True

    def _decorate_storage(self, level: Level, room: Room,
                          rng: random.Random) -> bool:
        """Stacked crates and one supply chest."""
        if not self._scatter_crates(level, room, rng, (4, 8), (0.85, 1.05)):
            return False
        loot = self._chest_loot(level, rng, (1, 3), food=1.0)
        self._room_chest(level, room, rng, loot,
                         rng.randint(10, 30) * max(1, level.floor // 3))
        return True

    def _decorate_crypt(self, level: Level, room: Room,
                        rng: random.Random) -> bool:
        """Burial chamber: bone heaps and shackled skeletons on its walls."""
        tiles = self._room_floor_tiles(level, room)
        rng.shuffle(tiles)
        limit = rng.randint(1, 3)
        placed = 0
        for tx, ty in tiles:
            if placed >= limit:
                break
            if (tx, ty) in level.torch_tiles or self._near_door(level, tx, ty, 1):
                continue
            if any(abs(int(p.x // TILE) - tx) <= 2 and
                   abs(int(p.y // TILE) - ty) <= 2 for p in level.bone_piles):
                continue
            self._bone_pile(level, rng, tx, ty, (3, 17))
            placed += 1
        walls = [tile for tile in self._ring_tiles(room)
                 if level.tile(*tile) == WALL]
        rng.shuffle(walls)
        for tx, ty in walls[:2]:
            if (tx, ty) not in level.hanging_skeletons:
                level.hanging_skeletons.append((tx, ty))
        return placed > 0

    def _decorate_grave(self, level: Level, room: Room,
                        rng: random.Random) -> bool:
        """A tidy graveyard: heaps in a grid, one grave-gift chest."""
        tiles = sorted(self._room_floor_tiles(level, room), key=lambda t: (t[1], t[0]))
        tiles = [tile for tile in tiles if tile not in level.torch_tiles]
        if len(tiles) < 4:
            return False
        step = max(1, len(tiles) // rng.randint(3, 5))
        placed = 0
        for tx, ty in tiles[::step][:3]:
            self._bone_pile(level, rng, tx, ty, (1, 9))
            placed += 1
        loot = self._chest_loot(level, rng, (1, 2))
        self._room_chest(level, room, rng, loot,
                         rng.randint(6, 18) * max(1, level.floor // 3))
        return placed > 0

    def _decorate_burned(self, level: Level, room: Room,
                         rng: random.Random) -> bool:
        """A room the fire already passed through: charred shelves and ash."""
        shelves = self._hang_shelves(level, room, rng, 3, 7)
        for shelf in self._room_shelves(level, room):
            shelf.charred = True
            shelf.burning = 0.0
        limit = rng.randint(2, 4)
        ash = 0
        tiles = self._room_floor_tiles(level, room)
        rng.shuffle(tiles)
        for tx, ty in tiles:
            if ash >= limit:
                break
            if (tx, ty) in level.torch_tiles or (tx, ty) in level.vegetation_blocks:
                continue
            level.vegetation.append(Vegetation(tx=tx, ty=ty, height=0.9,
                                               charred=True))
            level.vegetation_blocks.add((tx, ty))
            ash += 1
        if shelves and rng.random() < 0.4:
            # A late ember still glows in the wreckage.
            self._room_torch(level, room.x + 1, room.y + 1)
        return shelves > 0 or ash > 0

    def _decorate_minefield(self, level: Level, room: Room,
                            rng: random.Random) -> bool:
        """A trap carpet: no loot, no mercy, just a few hidden plates."""
        placed = 0
        for _ in range(rng.randint(4, 6)):
            if self._room_trap(level, room, rng):
                placed += 1
        return placed >= 3

    def _decorate_chest_room(self, level: Level, room: Room,
                             rng: random.Random) -> bool:
        """A cluster of two or three treasure chests."""
        return self._chest_cluster(level, room, rng, count=(2, 3),
                                    items=(1, 2), food=0.5,
                                    gold=(8, 22)) >= 2

    def _decorate_garden(self, level: Level, room: Room,
                         rng: random.Random) -> bool:
        """A tended garden: a small pond ringed with tall plants."""
        pond = self._fill_room_pool(level, room, rng, rng.uniform(0.20, 0.35))
        grown = self._grow_vegetation(level, room, rng, (8, 14), (0.92, 1.16))
        return grown > 0 or bool(pond)

    def _decorate_wells(self, level: Level, room: Room,
                        rng: random.Random) -> bool:
        """The healing well's own chamber: the well and two lamps."""
        spot = self._free_spot(level, room, 12, rng, tries=30)
        if spot is None:
            return False
        level.well = spot
        self._flank_torches(level, room)
        return True

    def _decorate_altar(self, level: Level, room: Room,
                        rng: random.Random) -> bool:
        """A shrine: one raised altar tile flanked by burning lamps."""
        self._solidify_room(level, room)
        centre = room.center
        tile = next(((tx, ty) for tx, ty in self._room_floor_tiles(level, room)
                     if abs(tx - centre[0]) + abs(ty - centre[1]) <= 2),
                    None)
        if tile is None:
            return False
        self._clear_obstacles(level, room, tile[0] - 1, tile[1] - 1,
                              tile[0] + 1, tile[1] + 1)
        level.altars.append(tile)
        # A three-by-three shrine: the altar stone stands on the top step.
        self._raise_area(level, room, tile[0], tile[1], 1)
        self._flank_torches(level, room)
        return True

    def _decorate_laboratory(self, level: Level, room: Room,
                             rng: random.Random) -> bool:
        """A caster's bench: shelves, two stone tables and loose potions."""
        shelves = self._hang_shelves(level, room, rng, 2, 4)
        tiles = [tile for tile in self._room_floor_tiles(level, room)
                 if tile not in level.torch_tiles]
        rng.shuffle(tiles)
        for tx, ty in tiles[:2]:
            level.barricades.append((tx, ty, "stone_column", 0.72))
        drops = 0
        for _ in range(rng.randint(2, 4)):
            if self._room_item(level, room, rng, weighted_potion_key(rng)):
                drops += 1
        return shelves > 0 or drops > 0

    def _decorate_larder(self, level: Level, room: Room,
                         rng: random.Random) -> bool:
        """A food store: crates and a floor full of meals."""
        self._scatter_crates(level, room, rng, (2, 5), (0.8, 1.0))
        food = 0
        for _ in range(rng.randint(3, 5)):
            if self._room_item(level, room, rng, rng.choice(FOOD_KEYS)):
                food += 1
        return food > 0

    def _decorate_summoning(self, level: Level, room: Room,
                            rng: random.Random) -> bool:
        """A ritual circle: summoning plate, skull columns, bone offerings."""
        if level.floor < TRAP_TYPES["summoning"].min_depth:
            return False
        if not self._room_trap(level, room, rng, key="summoning"):
            return False
        corners = [(room.x + 1, room.y + 1),
                   (room.x + room.w - 2, room.y + 1),
                   (room.x + 1, room.y + room.h - 2),
                   (room.x + room.w - 2, room.y + room.h - 2)]
        for tx, ty in corners:
            if level.tile(tx, ty) == FLOOR and (tx, ty) not in level.torch_tiles:
                level.skull_pillars.append((tx, ty))
        for tx, ty in corners[:1]:
            if level.tile(tx, ty) == FLOOR and (tx, ty) not in level.torch_tiles:
                self._bone_pile(level, rng, tx, ty, (0, 6))
        return True

    def _decorate_hoard(self, level: Level, room: Room,
                        rng: random.Random) -> bool:
        """A dragon's leftover hoard: two or three fat chests."""
        return self._chest_cluster(level, room, rng, count=(2, 3),
                                    items=(2, 4), scroll=0.4,
                                    gold=(25, 60)) >= 2

    def _decorate_honeypot(self, level: Level, room: Room,
                           rng: random.Random) -> bool:
        """The too-good room: a rich vault with chests and a trap.

        The red carpet belongs to the dwarven city alone; every other zone
        keeps its own bare floor.
        """
        if level.zone.key == "dwarven":
            for tx, ty in self._room_floor_tiles(level, room):
                if (tx, ty) in level.torch_tiles:
                    continue
                if rng.random() < 0.75:
                    level.carpets[(tx, ty)] = "hall"
        placed = self._chest_cluster(level, room, rng, count=(2, 2),
                                      items=(1, 3), gold=(15, 40))
        # The bait is the loot itself: one hidden trap guards the vault.
        self._room_trap(level, room, rng)
        return placed > 0

    def _decorate_aquarium(self, level: Level, room: Room,
                           rng: random.Random) -> bool:
        """A flooded chamber and the piranhas that live in it."""
        self._solidify_room(level, room)
        # No broken column stands in the middle of the tank: the pool reads as
        # one clean sheet of water.
        self._clear_obstacles(level, room, room.x + 1, room.y + 1,
                              room.x + room.w - 2, room.y + room.h - 2)
        pond = self._fill_room_pool(level, room, rng, rng.uniform(0.45, 0.65))
        if not pond:
            return False
        rng.shuffle(pond)
        for tx, ty in pond[:rng.randint(2, 3)]:
            self._room_monster(level, "piranha", tx, ty)
        return True

    def _decorate_plant(self, level: Level, room: Room,
                        rng: random.Random) -> bool:
        """An overgrown chamber: dense grass and mushroom clusters."""
        grown = self._grow_vegetation(level, room, rng, (12, 20), (0.96, 1.20))
        border = [(tx, ty) for tx, ty in self._room_floor_tiles(level, room)
                  if level.tile(tx, ty) == FLOOR
                  and (tx in (room.x + 1, room.x + room.w - 2)
                       or ty in (room.y + 1, room.y + room.h - 2))]
        for tx, ty in border[:rng.randint(2, 4)]:
            if (tx, ty) not in level.vegetation_blocks \
                    and (tx, ty) not in level.torch_tiles \
                    and level.tile(tx, ty) == FLOOR:
                level.mushroom_blocks.append((tx, ty, rng.randint(4, 9)))
        return grown > 0

    def _decorate_platform(self, level: Level, room: Room,
                           rng: random.Random) -> bool:
        """A raised stone platform: two dais steps and corner columns."""
        self._solidify_room(level, room)
        cx, cy = room.center
        # A pillar left standing in the middle of the platform would split the
        # steps in half: clear the whole 5x5 patch first.
        self._clear_obstacles(level, room, cx - 2, cy - 2, cx + 2, cy + 2)
        added = self._raise_area(level, room, cx, cy, 2)
        for ox, oy in ((-3, -2), (3, -2), (-3, 2), (3, 2)):
            tx, ty = cx + ox, cy + oy
            if not room.contains(tx, ty) or level.tile(tx, ty) != FLOOR \
                    or (tx, ty) in level.torch_tiles:
                continue
            if any(dx == tx and dy == ty for dx, dy, _step in level.dais):
                continue
            level.barricades.append((tx, ty, "stone_column", 1.05))
        return added >= 4

    # ------------------------------------------------------------------
    def _carve_shop_room(self, rng: random.Random, level: Level) -> Room | None:
        """Carve a dedicated merchant chamber right off the entrance room.

        The room is built (and its single doorway cut) after every other prop
        is placed, so it is always empty, always connected to the up-stairs
        and never swallows a chest, a trap or a monster.  A short one-tile
        doorway with a real DOOR tile links it to the start room.
        """
        start = level.start_room
        rooms = level.rooms

        def free(candidate: Room) -> bool:
            if candidate.x < 2 or candidate.y < 2:
                return False
            if candidate.x + candidate.w > WIDTH - 2 or \
                    candidate.y + candidate.h > HEIGHT - 2:
                return False
            return not any(self._overlaps(candidate, other, margin=1)
                           for other in rooms)

        mid_x = start.x + start.w // 2
        mid_y = start.y + start.h // 2
        # Try a full-size chamber first, then shrink until one of the four
        # sides of the entrance room has room for it.
        options: list[tuple[Room, tuple[int, int]]] = []
        for w, h in ((11, 8), (9, 7), (8, 6), (7, 6), (6, 5)):
            y = min(max(start.y, mid_y - h // 2), HEIGHT - h - 3)
            x = min(max(start.x, mid_x - w // 2), WIDTH - w - 3)
            candidates = []
            # Right / left: corridor runs along X, the door tile sits in the
            # one-tile wall column between the two rooms.
            right = Room(start.x + start.w + 1, y, w, h)
            if free(right):
                door_y = min(max(mid_y, right.y), right.y + right.h - 1)
                candidates.append((right, (start.x + start.w, door_y)))
            left = Room(start.x - 1 - w, y, w, h)
            if free(left):
                door_y = min(max(mid_y, left.y), left.y + left.h - 1)
                candidates.append((left, (start.x - 1, door_y)))
            # Above / below: corridor runs along Y.
            below = Room(x, start.y + start.h + 1, w, h)
            if free(below):
                door_x = min(max(mid_x, below.x), below.x + below.w - 1)
                candidates.append((below, (door_x, start.y + start.h)))
            above = Room(x, start.y - 1 - h, w, h)
            if free(above):
                door_x = min(max(mid_x, above.x), above.x + above.w - 1)
                candidates.append((above, (door_x, start.y - 1)))
            if candidates:
                options = candidates
                break
        if not options:
            # No completely free pocket left beside the stairs: take the side
            # with the least overlap and absorb those small rooms into the
            # merchant chamber.  Shop floors must always have their separate
            # room at the entrance stair.
            best = None
            for w, h in ((9, 7), (8, 6), (7, 6), (6, 5)):
                y = min(max(start.y, mid_y - h // 2), HEIGHT - h - 3)
                x = min(max(start.x, mid_x - w // 2), WIDTH - w - 3)
                for candidate, door in (
                        (Room(start.x + start.w + 1, y, w, h),
                         (start.x + start.w, min(max(mid_y, y), y + h - 1))),
                        (Room(start.x - 1 - w, y, w, h),
                         (start.x - 1, min(max(mid_y, y), y + h - 1))),
                        (Room(x, start.y + start.h + 1, w, h),
                         (min(max(mid_x, x), x + w - 1), start.y + start.h)),
                        (Room(x, start.y - 1 - h, w, h),
                         (min(max(mid_x, x), x + w - 1), start.y - 1))):
                    if candidate.x < 2 or candidate.y < 2 or \
                            candidate.x + candidate.w > WIDTH - 2 or \
                            candidate.y + candidate.h > HEIGHT - 2:
                        continue
                    # Never swallow the entrance room: the hero must not be
                    # forced through the merchant's chamber to move on.
                    if self._overlaps(candidate, start, margin=0):
                        continue
                    overlap = sum(1 for other in rooms
                                  if self._overlaps(candidate, other, margin=0))
                    if best is None or overlap < best[0]:
                        best = (overlap, candidate, door)
            if best is not None:
                _overlap, room, (dx, dy) = best
                absorbed = [other for other in rooms
                            if self._overlaps(room, other, margin=0)]
                for other in absorbed:
                    if other in level.rooms:
                        level.rooms.remove(other)
                for ty in range(room.y, room.y + room.h):
                    for tx in range(room.x, room.x + room.w):
                        level.tiles[ty][tx] = FLOOR
                dx, dy = self._gap_door(level, start, room, (dx, dy))
                level.tiles[dy][dx] = DOOR
                level.rooms.append(room)
                level.shop_room = room
                # A merchant chamber under 9x7 cannot keep the 3-5 tile ware
                # ring, so it is widened into the surrounding masonry.
                self._enforce_room_min(level.tiles, room, 9, 7, avoid=start)
                for tx, ty in ((room.x, room.y + 1),
                               (room.x + room.w - 1, room.y + 1)):
                    level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
                    level.torch_tiles.add((tx, ty))
                return room
        if not options:
            # Cramped layout: find any free patch of the map and link it with a
            # short corridor instead of giving up on the merchant room.
            size_options = ((11, 8), (9, 7), (8, 6))
            for w2, h2 in size_options:
                best: tuple[float, Room] | None = None
                for oy in range(2, HEIGHT - h2 - 2):
                    for ox in range(2, WIDTH - w2 - 2):
                        candidate = Room(ox, oy, w2, h2)
                        if not free(candidate):
                            continue
                        dist = math.hypot(candidate.center[0] - mid_x,
                                          candidate.center[1] - mid_y)
                        if best is None or dist < best[0]:
                            best = (dist, candidate)
                if best is None:
                    continue
                room = best[1]
                for ty in range(room.y, room.y + room.h):
                    for tx in range(room.x, room.x + room.w):
                        level.tiles[ty][tx] = FLOOR
                self._carve_corridor(rng, level.tiles, (mid_x, mid_y),
                                     room.center)
                level.rooms.append(room)
                level.shop_room = room
                self._enforce_room_min(level.tiles, room, 9, 7, avoid=start)
                for tx, ty in ((room.x, room.y + 1), (room.x + room.w - 1, room.y + 1)):
                    level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
                    level.torch_tiles.add((tx, ty))
                return room
            return None

        room, (dx, dy) = rng.choice(options)
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                level.tiles[ty][tx] = FLOOR
        # The floor never carries more than two wooden doors: if the corridor
        # pinches already used both, the merchant room gets an open archway
        # instead (still a separate chamber, just without a third leaf).
        dx, dy = self._gap_door(level, start, room, (dx, dy))
        doors = sum(row.count(DOOR) for row in level.tiles)
        level.tiles[dy][dx] = DOOR if doors < 4 else FLOOR
        level.rooms.append(room)
        level.shop_room = room
        # A cramped pocket gets widened to the 9x7 minimum as well.
        self._enforce_room_min(level.tiles, room, 9, 7, avoid=start)
        # Two wall torches light the counter.
        for tx, ty in ((room.x, room.y + 1), (room.x + room.w - 1, room.y + 1)):
            level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
            level.torch_tiles.add((tx, ty))
        return room

    # ------------------------------------------------------------------
    def _place_shop(self, rng: random.Random, level: Level, zone,
                    start_room: Room, shop_room: Room | None = None) -> None:
        """Shopkeeper on floors 6, 11, 16 and 21, in his own chamber.

        The keeper stands in the middle of the merchant room and a wide ring
        of pedestals around him carries a much richer stock: several healing
        and antidote potions, every kind of food, scrolls, wards and a varied
        selection of weapons, armour and shields.  Prices scale with the
        item's power, and the hero can sell his own loot here.
        """
        if level.floor not in (6, 11, 16, 21):
            return
        room = shop_room or start_room
        center = room.center
        keeper = level.snap_to_floor((center[0] + 0.5) * TILE,
                                     (center[1] + 0.5) * TILE, 12)
        if keeper is None:
            keeper = self._free_spot(level, room, 12, rng, tries=40)
        if keeper is None:
            keeper = level.start

        gear = [key for key in dict.fromkeys(
            GEAR_POOLS.get(zone.key, GEAR_POOLS["sewers"]))
            if key not in ("ankh",)]
        essentials = ["small_heal", "small_heal", "heal_potion", "greater_heal",
                      "heal_potion", "antidote", "antidote", "healing_scroll",
                      "holy_water", "ward_draught", "bread", "meat", "fruit",
                      "ration", "ring_ward", "upgrade_scroll", "ankh"]
        # Two bottles of each potion are kept on purpose; only the gear is
        # de-duplicated so two identical pedestals never appear next to each
        # other by accident.
        keys = list(essentials)
        for key in rng.sample(gear, min(4, len(gear))):
            if key not in keys:
                keys.append(key)
        # Upgraded wares: a +1/+2 weapon or armour piece is a separate, much
        # more expensive item, never a plain base copy with a hidden bonus.
        for _ in range(min(4, max(1, len(gear) // 2))):
            base = rng.choice(gear)
            plus = rng.choice((1, 1, 2, 2, 3))
            upgraded = upgraded_key(base, plus)
            if upgraded not in keys:
                keys.append(upgraded)

        # A wide spiral of pedestals around the keeper, always inside the
        # merchant room and never on top of another pedestal.
        # Every pedestal stands 3-5 tiles from the keeper: close enough to read
        # as one stall, far enough that the stock never crowds his tile.
        offsets = [(ox, oy) for ox in range(-5, 6) for oy in range(-5, 6)
                   if 3.0 <= math.hypot(ox, oy) <= 5.0]
        rng.shuffle(offsets)
        used: set[tuple[int, int]] = {(int(keeper[0] // TILE),
                                      int(keeper[1] // TILE))}
        stock: list[dict] = []
        for key in keys:
            spot = None
            while offsets:
                ox, oy = offsets.pop(0)
                tx = int(keeper[0] // TILE) + ox
                ty = int(keeper[1] // TILE) + oy
                if not room.contains(tx, ty):
                    continue
                if (tx, ty) in used:
                    continue
                snapped = level.snap_to_floor((tx + 0.5) * TILE,
                                              (ty + 0.5) * TILE, 8)
                if snapped is None:
                    continue
                # Snapping may move the ware a tile; the measured distance in
                # tiles must stay inside the 3-5 band.
                sx = int(snapped[0] // TILE)
                sy = int(snapped[1] // TILE)
                kx = int(keeper[0] // TILE)
                ky = int(keeper[1] // TILE)
                if not 3.0 <= math.hypot(sx - kx, sy - ky) <= 5.0:
                    continue
                used.add((sx, sy))
                spot = snapped
                break
            if spot is None:
                break
            stock.append({
                "key": key,
                "price": item_buy_price(key, level.floor),
                "sold": False,
                "x": spot[0],
                "y": spot[1],
            })
        if not stock:
            return
        level.shop = {"keeper": (keeper[0], keeper[1]), "stock": stock}
        self._place_shop_decor(rng, level, zone, room)

    @staticmethod
    def _place_shop_decor(rng: random.Random, level: Level, zone, room: Room) -> None:
        """Biome-matched floor style and wall dressing for the shop chamber.

        The renderer keys the shop floor pattern on ``level.shop_style``, and
        the two corner props match the region: crates in the catacombs and the
        mines, carved columns in the dwarven city.
        """
        level.shop_style = zone.key
        corners = [(room.x + 1, room.y + 1),
                   (room.x + room.w - 2, room.y + 1),
                   (room.x + 1, room.y + room.h - 2),
                   (room.x + room.w - 2, room.y + room.h - 2)]
        rng.shuffle(corners)
        kind = "barricade" if zone.key in ("prison", "caves") else "stone_column"
        keeper = level.shop["keeper"]
        keeper_tile = (int(keeper[0] // TILE), int(keeper[1] // TILE))
        placed = 0
        for tx, ty in corners:
            if placed >= 2:
                break
            if level.tile(tx, ty) != FLOOR or (tx, ty) == keeper_tile:
                continue
            level.barricades.append((tx, ty, kind, 0.95))
            placed += 1
        # Wall lamps: two extra torches just inside the counter room.
        for tx in (room.x + 2, room.x + room.w - 3):
            ty = room.y + 1
            if level.tile(tx, ty) == FLOOR:
                level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
                level.torch_tiles.add((tx, ty))

    @staticmethod
    def _shop_price(key: str, floor: int = 1) -> int:
        """Backwards-compatible wrapper around the central item pricing."""
        return item_buy_price(key, floor)

    # ------------------------------------------------------------------
    def _connected(self, level: Level, start: tuple[float, float], goal: tuple[float, float]) -> bool:
        sx, sy = int(start[0] // TILE), int(start[1] // TILE)
        gx, gy = int(goal[0] // TILE), int(goal[1] // TILE)
        seen = {(sx, sy)}
        queue = deque([(sx, sy)])
        while queue:
            x, y = queue.popleft()
            if (x, y) == (gx, gy):
                return True
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) in seen or not level.in_bounds(nx, ny):
                    continue
                if level.tile(nx, ny) in SOLID:
                    continue
                seen.add((nx, ny))
                queue.append((nx, ny))
        return False

    # ------------------------------------------------------------------
    # Final chamber (floor 26)
    # ------------------------------------------------------------------
    # A hand-built, fixed-size hall.  This is the only floor whose arena may
    # not be left to a random roll: the two staircases must stay far apart and
    # Yog-Dzewa always needs a free centre tile.
    FINAL_ARENA = (8, 6, 44, 30)

    @staticmethod
    def _fill_prop_grid(level: Level) -> None:
        """Build the shared tile -> prop view of the dressing layer.

        Torches are written last, so a torch tile can never also claim to hold
        a barricade, statue, shelf, pylon or skull column.
        """
        grid: dict[tuple[int, int], str] = {}
        for tx, ty, kind, _scale in level.barricades:
            grid.setdefault((tx, ty), str(kind).upper())
        for tx, ty in level.statues:
            grid.setdefault((tx, ty), "STATUE")
        for tx, ty in getattr(level, "altars", ()):
            grid.setdefault((tx, ty), "ALTAR")
        for shelf in level.bookshelves:
            grid.setdefault((shelf.tx, shelf.ty), "BOOKSHELF")
        for tx, ty in level.pylons:
            grid.setdefault((tx, ty), "PYLON")
        for tx, ty in level.skull_pillars:
            grid.setdefault((tx, ty), "SKULL_PILLAR")
        for tx, ty, _step in level.dais:
            grid.setdefault((tx, ty),
                            "THRONE" if (tx, ty) == level.throne else "DAIS")
        if level.throne is not None:
            grid[level.throne] = "THRONE"
        for tx, ty in level.torch_tiles:
            grid[(tx, ty)] = "TORCH"
        level.prop_grid = grid

    @staticmethod
    def _validate_doors(level: Level) -> None:
        """Demote every door that is not a clean one-tile doorway.

        A valid leaf sits in a one-tile gap between two opposite walls and has
        no second leaf beside it.  Anything else becomes plain floor, so a
        wide passage or a double doorway can never carry a door.
        """
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                if level.tile(tx, ty) != DOOR:
                    continue
                # A leaf needs open ground on one axis and masonry jambs on
                # the other: a one-tile pinch in a wall.
                horizontal = (level.tile(tx - 1, ty) not in SOLID
                              and level.tile(tx + 1, ty) not in SOLID
                              and level.tile(tx, ty - 1) in SOLID
                              and level.tile(tx, ty + 1) in SOLID)
                vertical = (level.tile(tx, ty - 1) not in SOLID
                            and level.tile(tx, ty + 1) not in SOLID
                            and level.tile(tx - 1, ty) in SOLID
                            and level.tile(tx + 1, ty) in SOLID)
                neighbour = any(level.tile(tx + ox, ty + oy) == DOOR
                                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if neighbour or not (horizontal or vertical):
                    level.tiles[ty][tx] = FLOOR

    def _generate_final(self, floor: int, zone) -> Level | None:
        tiles = [[WALL for _ in range(WIDTH)] for _ in range(HEIGHT)]
        arena = Room(*self.FINAL_ARENA)
        start_room = Room(24, 1, 12, 4)
        stair_room = Room(24, 36, 12, 5)
        # Two side shrines open off the hall, giving the chamber its full room
        # count and extra space around the arena.
        side_left = Room(2, 12, 5, 7)
        side_right = Room(53, 12, 5, 7)
        rng = random.Random(derive_seed(self.seed, floor))
        for room in (arena, start_room, stair_room, side_left, side_right):
            self._carve_rect(tiles, room)
        # One-tile masonry gap between the entrance chamber and the hall, so
        # the doorway is flanked by real jambs on both sides.
        tiles[5][30] = DOOR
        for tx in (7, 52):
            for ty in (14, 15):
                tiles[ty][tx] = FLOOR
        # The exit chamber touches the hall directly: an open archway.
        up_stairs = ((start_room.center[0] + 0.5) * TILE,
                     (start_room.center[1] + 0.5) * TILE)
        down_stairs = ((stair_room.center[0] + 0.5) * TILE,
                       (stair_room.center[1] + 0.5) * TILE)
        start = ((start_room.center[0] + 1.5) * TILE,
                 (start_room.center[1] + 0.5) * TILE)
        level = Level(floor, zone, tiles,
                      [start_room, arena, stair_room, side_left, side_right],
                      start, down_stairs, self.seed * 1000 + floor)
        level.stairs_up = up_stairs
        level.start_room = start_room
        level.stairs_room = arena
        level.arena_room = arena
        level.small_torches = False
        level.boss_floor = True
        level.lush = False
        level.room_scale = 1.0
        cx, cy = arena.center

        # Large, connected lava pools on the flanks.  The walk is kept at least
        # eight tiles from the centre so the approach to Yog-Dzewa stays open.
        for sx, sy in ((arena.x + 4, arena.y + 5),
                       (arena.x + 4, arena.y + arena.h - 8),
                       (arena.x + arena.w - 6, arena.y + 5),
                       (arena.x + arena.w - 6, arena.y + arena.h - 8)):
            self._paint_blob(rng, level, arena, LAVA, (sx, sy),
                             rng.randint(45, 70), keep_clear_dx=8)

        # Tower-high skull columns around the shrine.
        for ox, oy in ((0, -12), (0, 12), (-16, -10), (16, -10),
                       (-16, 10), (16, 10), (-16, 0), (16, 0),
                       (-10, -12), (10, -12), (-10, 12), (10, 12)):
            tx, ty = cx + ox, cy + oy
            if arena.contains(tx, ty) and level.tile(tx, ty) == FLOOR:
                level.skull_pillars.append((tx, ty))

        # The stepped shrine around the eye: two raised rings of dais tiles.
        for ox in range(-4, 5):
            for oy in range(-4, 5):
                ring = max(abs(ox), abs(oy))
                if ring not in (3, 4):
                    continue
                tx, ty = cx + ox, cy + oy
                if arena.contains(tx, ty) and level.tile(tx, ty) == FLOOR:
                    level.dais.append((tx, ty, 1 if ring == 3 else 2))

        for tx, ty in ((arena.x + 1, arena.y + 1),
                       (arena.x + arena.w - 2, arena.y + 1),
                       (arena.x + 1, arena.y + arena.h - 2),
                       (arena.x + arena.w - 2, arena.y + arena.h - 2)):
            level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
            level.torch_tiles.add((tx, ty))

        # Throne-guard demons on the edge of the dais.
        for ox, oy in ((-6, -6), (6, -6), (-6, 6), (6, 6)):
            px, py = (cx + ox + 0.5) * TILE, (cy + oy + 0.5) * TILE
            spot = level.snap_to_floor(px, py, 11)
            if spot is None:
                continue
            guard = make_monster("demon_guard", spot[0], spot[1], floor)
            guard.home = spot
            guard.z = 0.0
            guard.uid = level.next_uid
            level.next_uid += 1
            level.entities.append(guard)

        # Every floor keeps its one locked vault chest (with its key on the
        # far side) and its depth-weighted trap spread.
        self._place_vault(rng, level, start_room, stair_room)
        self._place_traps(level, rng, floor, start_room)
        self._place_boss(level, "yog_dzewa", arena, floor)
        if not self._connected(level, level.start, level.stairs):
            return None
        level.update_fov(level.start[0], level.start[1], radius=12, force=True)
        return level

    def _fallback(self, floor: int, zone) -> Level:
        tiles = [[WALL for _ in range(WIDTH)] for _ in range(HEIGHT)]
        room = Room(6, 6, 20, 14)
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                tiles[ty][tx] = FLOOR
        start = ((room.x + 3.5) * TILE, (room.y + 3.5) * TILE)
        stairs = ((room.x + room.w - 3.5) * TILE, (room.y + room.h - 3.5) * TILE)
        level = Level(floor, zone, tiles, [room], start, stairs, self.seed)
        level.stairs_up = ((room.x + 4.5) * TILE, (room.y + 3.5) * TILE)
        level.stairs_room = room
        level.start_room = room
        # Even the emergency single-room floor keeps the 2-7 potion/scroll
        # promise (and a little food) so no seed can starve a run of cures.
        rng = random.Random(derive_seed(self.seed, floor) ^ 0x991)
        for key in [weighted_potion_key(rng)
                    for _ in range(weighted_spawn_count(rng))]:
            self._scatter_consumable(level, [room], rng, key)
        for _ in range(weighted_spawn_count(rng)):
            self._scatter_consumable(level, [room], rng, rng.choice(SCROLL_KEYS))
        for _ in range(3):
            self._scatter_consumable(level, [room], rng, rng.choice(FOOD_KEYS))
        # Even the emergency floor carries its depth-weighted traps; a bad
        # boss-layout roll must not silently produce a trap-free level.
        self._place_traps(level, rng, floor, room)
        # A boss floor that had to fall back still needs its boss: without one
        # the descent would never unlock and the run could not continue.
        boss_key = boss_for(floor)
        if boss_key:
            self._place_boss(level, boss_key, room, floor)
            level.boss_floor = True
        level.update_fov(start[0], start[1], 12, force=True)
        return level
