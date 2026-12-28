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
from dataclasses import replace

from game.bosses import spawn_boss
from game.config import TILE
from game.core.world import (
    WALL, FLOOR, DOOR, WATER, WATER_TILES, STAIRS, PILLAR, RUBBLE, LAVA, CHASM,
    SLUDGE, STATUE, SOLID, Level, Room, Trap, Chest, BonePile, Bookshelf, Vegetation,
    BOOKSHELF_BURN_SECONDS,
)
from game.data.bestiary import make_monster, maybe_rare_variant
from game.data import spd_parity as parity
from game.data.items import (
    FOOD_KEYS, GEAR_POOLS, POTION_KEYS, ROLL_SCROLL_KEYS, SCROLL_KEYS, SHIELDS,
    WEAPONS, ARMORS, weighted_food_key, weighted_potion_key, weighted_scroll_key,
    ZONE_LOOT, curse_level, gear_drop, is_cursed, is_potion, is_scroll,
    item_buy_price, item_category, item_visual, split_curse, upgraded_key,
    weighted_spawn_count, with_curse,
)
from game.data.traps import TRAP_TYPES, weighted_trap_key
from game.core import room_shapes
from game.core.alchemy import lab_floor
from game.data.plants import (GARDEN_CHANCE, PLANT_ROOM_CHANCE, SECRET_GARDEN_CHANCE,
                              random_plant, random_seed)
from game.data.wands import SHOP_CHANCE, VAULT_CHANCE, roll_wand
from game.data.zones import BOSS_FLOORS, ZONES, boss_for, zone_for
from game.data.spd_boss_layouts import BOSS_LAYOUTS as SPD_BOSS_LAYOUTS
from game.core.map_profiles import (
    ELITE_CHANCE, ENEMY_MULTIPLIER, LEGACY_ROOM_REFERENCE_FACTOR,
    LOOT_MULTIPLIER, RARE_VARIANT_CHANCE, ROOM_MULTIPLIER, ROOM_MULTIPLIER_RANGE,
    SPD_ITEMS, SPD_MOBS, SPD_ROOMS, SPECIAL_ENEMY_MULTIPLIER, profile_for,
    spd_reference,
)

#: Tiles of an ordinary floor.  Twice SPD's rooms at SPD's room sizes need more
#: ground than the 60x44 of the old small 5x5 rooms.
WIDTH = 72
HEIGHT = 54

#: Target share of rooms with at least two passages (doorways / openings),
#: measured from SPD 3.3.8 deep exports (room_metrics.csv): 52-62% on ordinary
#: floors.  Expandable floors get local loop passages until they reach this.
ROOM_CONNECTIVITY_TARGET_PCT = 56.0
#: Safety cap on the extra loop passages carved for one floor.
MAX_CONNECTIVITY_EXTRA = 16

#: Backwards-compatible alias: the room target is a fixed multiplier now.
ROOM_COUNT_FACTOR = (ROOM_MULTIPLIER, ROOM_MULTIPLIER)

#: Rooms a random pit must not cut: their own pattern is the point.
WHOLE_SHAPES = frozenset((
    "special", "platform", "circle_pit", "circle_basin", "circle_wall", "striped", "plants",
    "grassy_grave", "study", "library_ring", "library_hall", "segmented_library", "statues",
    "ritual", "skulls", "cell_block", "sewer_pipe", "minefield", "burned", "aquarium",
    "suspicious_chest"))
#: Rooms SPD never floods.
DRY_SHAPES = frozenset((
    "special", "platform", "striped", "plants", "grassy_grave", "study", "segmented_library", "burned",
    "minefield", "ritual"))
#: SPD: 2.6 special and 0.7 secret rooms among 10.5.
SPECIAL_ROOM_SHARE = 0.22

#: Special and hidden room types.  Every ordinary floor decorates up to three
#: of its rooms; the type window rotates with depth and the layout inside each
#: room comes from the seed.  Keep this order stable: the window walks it.
SPECIAL_ROOM_TYPES: tuple[str, ...] = (
    "library", "storage", "crypt", "pool", "trap_run", "statue",
    "chest_room", "garden", "wells", "altar", "laboratory", "larder",
    "summoning", "hoard", "honeypot", "sentry", "weak_floor", "island",
)
#: Rooms whose danger lies between the one doorway and the prize.
ONE_WAY_ROOMS = frozenset(("pool", "trap_run", "sentry", "weak_floor", "island"))

#: Behind secret doors; SPD puts 0.72 on an average floor.
SECRET_ROOM_TYPES: tuple[str, ...] = (
    "garden", "larder", "library", "laboratory", "artillery", "hoard", "summoning",
    "maze", "well")
SECRETS_PER_FLOOR = 0.72

#: Keys that may only spawn as loose ground loot (never in a chest or Mimic).
GROUND_ONLY_KEYS: tuple[str, ...] = ("upgrade_scroll", "strength_potion")

#: Every generated corridor keeps only 2/3 of its measured length, rounded
#: down: ``length_new = length - length // 3``.  The removed third becomes a
#: wide open vestibule at the corridor ends instead of a long narrow tunnel.
CORRIDOR_SHORTEN_DIVISOR = 3


def shorten_corridor_length(length: int) -> int:
    """Corridor length after the mandatory 1/3 reduction (rounded down)."""
    if length <= 1:
        return length
    shortened = length - length // CORRIDOR_SHORTEN_DIVISOR
    return max(1, shortened)

#: Items the shopkeeper never sells (Pixel Dungeon rule).
SHOP_FORBIDDEN_KEYS: tuple[str, ...] = ("upgrade_scroll", "strength_potion")

# Hard minimum interior size for each boss hall (SPD arena scale).  Only
# masonry turns into floor, and the hall never eats the entrance chamber.
BOSS_ARENA_MIN = {
    "goo": (15, 13),
    "tengu": (15, 15),
    "dm300": (19, 19),
    "dwarf_king": (17, 17),
}


def _tile_of_obj(pos) -> tuple[int, int]:
    """Tile coordinates of a world-pixel point or a tile pair."""
    if isinstance(pos, tuple) and len(pos) == 2 and all(isinstance(v, int) for v in pos):
        return pos
    return int(pos[0] // TILE), int(pos[1] // TILE)


def _nearest_reference_spot(level: Level, tx: int, ty: int,
                            radius: int) -> tuple[float, float] | None:
    """Nearest standable tile spot without changing the reference terrain."""
    for ring in range(0, max(level.w, level.h)):
        for oy in range(-ring, ring + 1):
            for ox in range(-ring, ring + 1):
                if max(abs(ox), abs(oy)) != ring:
                    continue
                nx, ny = tx + ox, ty + oy
                if not level.in_bounds(nx, ny):
                    continue
                px, py = (nx + 0.5) * TILE, (ny + 0.5) * TILE
                if level.can_stand(px, py, radius):
                    return px, py
    return None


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


def loot_scaled_amount(base: float, rng: random.Random,
                       multiplier: float = LOOT_MULTIPLIER) -> int:
    """Whole-number loot amount with expectation ``base * multiplier``.

    The whole part is kept and the fractional part becomes one extra item
    with exactly that probability, so the long-run average is scaled by the
    multiplier without rounding drift.
    """
    total = float(base) * float(multiplier)
    whole = int(total)
    frac = total - whole
    if frac > 0.0 and rng.random() < frac:
        whole += 1
    return whole


def scaled_elite_chance(multiplier: float = SPECIAL_ENEMY_MULTIPLIER) -> float:
    """Elite roll chance: base chance * special-enemy multiplier (capped)."""
    return min(1.0, ELITE_CHANCE * float(multiplier))


def scaled_rare_chance(multiplier: float = SPECIAL_ENEMY_MULTIPLIER) -> float:
    """Rare-variant roll chance: base chance * special-enemy multiplier."""
    return min(1.0, RARE_VARIANT_CHANCE * float(multiplier))


def room_count_target(zone, base_seed: int, depth: int) -> int:
    """Rooms of one floor: 1.75-2 times what SPD has at that depth.

    The factor is rolled per seed and floor.  The merchant chamber and the
    diamond vault are carved afterwards, so they are taken off the plan here.
    """
    base = spd_reference(SPD_ROOMS, depth)
    low, high = ROOM_MULTIPLIER_RANGE
    factor = random.Random(derive_seed(base_seed, depth) ^ 0x0B00).uniform(low, high)
    return max(math.ceil(base * low), min(math.floor(base * high), round(base * factor)))


def region_quota_floors(base_seed: int, zone_key: str, item_key: str) -> set[int]:
    """The floors of one region that carry a limited drop (SPD LimitedDrops).

    Every 5-floor region gets exactly ``REGION_QUOTA[item_key]`` floors; the
    final one-floor chamber uses ``FINAL_QUOTA``.  The pick comes from its own
    seed stream, so the base layout and the other items stay untouched.
    """
    zone = next((z for z in ZONES if z.key == zone_key), None)
    if zone is None:
        return set()
    # Boss floors are loot-banned, so limited drops are distributed only
    # over the ordinary floors of the region.  The regional totals stay
    # exactly the same.
    floors = [floor for floor in range(zone.start_floor, zone.end_floor + 1)
              if boss_for(floor) is None]
    quota = int(parity.REGION_QUOTA.get(item_key, 0))
    if zone.key == "final":
        quota = int(parity.FINAL_QUOTA.get(item_key, 0))
    if quota <= 0:
        return set()
    rng = random.Random(derive_seed(base_seed, zone.start_floor * 131 + 7)
                        ^ int(parity.QUOTA_STREAMS.get(item_key, 0)))
    return set(rng.sample(floors, min(quota, len(floors))))


def region_quota_plan(base_seed: int, floor: int) -> dict[str, int]:
    """How many copies of each limited drop this floor must carry (0 or 1)."""
    zone = zone_for(floor)
    plan: dict[str, int] = {}
    for item_key in parity.REGION_QUOTA:
        picked = region_quota_floors(base_seed, zone.key, item_key)
        plan[item_key] = 1 if floor in picked else 0
    return plan


class DungeonGenerator:
    def __init__(self, seed: int = 1234) -> None:
        self.seed = seed

    def generate(self, floor: int) -> Level:
        zone = zone_for(floor)
        rng = random.Random(derive_seed(self.seed, floor))
        # The final chamber is hand-built: a room roll must never produce a
        # cramped hall with no space for Yog-Dzewa.
        level: Level | None = None
        if floor == 26:
            level = self._generate_final(floor, zone)
        elif floor in SPD_BOSS_LAYOUTS:
            level = self._generate_spd_boss(floor, zone)
            if level is not None:
                # Reference-layout floors skip the regular tail passes, so
                # enforce torch exclusivity here before the door validation.
                self._clear_torch_overlaps(level)
                self._validate_doors(level)
                level.update_fov(level.start[0], level.start[1], radius=10, force=True)
                self._finalize_telemetry(level, zone, floor)
                return level
        if level is None:
            target = room_count_target(zone, self.seed, floor)
            # A layout may fail (no pocket for the merchant): try again and keep
            # the fullest one.
            low = min(target, math.ceil(spd_reference(SPD_ROOMS, floor)
                                        * ROOM_MULTIPLIER_RANGE[0]))
            for compact in (1.0, 0.85, 0.72, 0.62, 0.55, 0.48):
                candidate = self._generate_once(floor, zone, rng, compact)
                if candidate is None:
                    continue
                if level is None or len(candidate.rooms) > len(level.rooms):
                    level = candidate
                if len(level.rooms) >= low:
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
        self._place_cave_mushrooms(decor_rng, level, level.start_room,
                                   level.stairs_room)
        # A decorated special room may clear the monsters standing in it.
        # Top the non-boss roster back up to the enemy budget so the
        # realized count matches the scaled target on every seed.
        self._top_up_enemies(level, floor)
        # SPD parity: exact regional limited drops and solver potions for
        # every special room on this floor.  Runs after all loot layers.
        self._enforce_spd_parity(decor_rng, level)
        self._limit_bone_piles(decor_rng, level)
        self._remove_fluid_traps(level)
        self._clear_torch_overlaps(level)
        # The 5-5-5 hunger clock needs at least three meals on every floor;
        # late decorations (a shop sealing a room, a special room clearing
        # its tiles) can remove one of the two guaranteed meals, so top up.
        self._ensure_food_supply(decor_rng, level)
        # Final guarantees: no loose loot on or beside a chest / bone pile,
        # every doorway and room entrance stays clear, every room and both
        # stairways remain reachable, and no trap sits on a stairway.
        self._separate_loot_from_containers(decor_rng, level)
        # Solid floor decor (barrels, region props, crates, columns).  Planned
        # after every loot layer so collision and rendering share its tiles
        # and no barrel can cover loot, a chest, a heap or a monster.
        self._place_floor_decor(level)
        self._sweep_solid_decor_overlaps(level)
        self._protect_door_decor(level)
        self._secure_passages(level)
        self._ensure_solid_props_connected(level)
        self._relocate_sealed_objects(level)
        # Late road repairs may have moved or submerged a permanent-upgrade
        # drop: settle every Scroll of Upgrade / Potion of Strength back onto
        # a reachable plain FLOOR tile in a room toward the down-stairs.
        self._normalize_ground_only_loot(level, decor_rng)
        # Relocating a sealed container/item can drop it beside the other kind;
        # settle loose loot away from containers once more after all moves.
        self._separate_loot_from_containers(decor_rng, level)
        # _secure_passages may carve beside a doorway, so the door check runs
        # once more; _validate_doors already drops every door without two
        # real wall jambs, so no _reframe_doors pass is needed after it.
        self._validate_doors(level)
        # Sewer sludge ("trutyi") is painted on finished floor tiles only, so
        # no trap, chest, loot or decoration ever changes its placement rule.
        self._hang_shop_door(level)
        self._restore_alchemy_pot(level, floor)
        self._clear_torch_overlaps(level)
        self._place_sewer_sludge(level)
        self._fill_prop_grid(level)
        # A room the fire already passed through starts with ash shelves: open
        # their own wall cells only after every generation pass has finished,
        # so placement and RNG behaviour stay unchanged.
        for shelf in level.bookshelves:
            if shelf.charred:
                level._ash_bookshelf(shelf)
        self._place_plants(level, floor)
        self._bridge_pockets(level)
        # Late passes may have opened a wall behind a shelf or cut grass away.
        level.bookshelves = [shelf for shelf in level.bookshelves if shelf.charred
                             or level.tile(shelf.tx, shelf.ty) == WALL]
        level.vegetation = [veg for veg in level.vegetation
                            if level.tile(veg.tx, veg.ty) == FLOOR]
        level.vegetation_blocks &= {(veg.tx, veg.ty) for veg in level.vegetation}
        level.statues = [tile for tile in level.statues if level.tile(*tile) == STATUE]
        self._place_secret_rooms(level, floor)
        self._balance_loot(level, floor)
        self._finalize_telemetry(level, zone, floor)
        return level

    @staticmethod
    def _hang_shop_door(level: Level) -> None:
        """The merchant always keeps a door, whatever was rebuilt around him."""
        room = level.shop_room
        if room is None:
            return
        ring = DungeonGenerator._ring_tiles(room)
        mouths = [tile for tile in ring if level.tile(*tile) not in SOLID | {CHASM}
                  and any(room.contains(tile[0] + ox, tile[1] + oy)
                          for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        if tuple(level.shop_door or ()) in mouths:
            # A late corridor may have grazed the chamber: one doorway only.
            for tx, ty in mouths:
                if (tx, ty) != tuple(level.shop_door):
                    level.tiles[ty][tx] = WALL
        for tx, ty in ring:
            if level.tile(tx, ty) != FLOOR:
                continue
            if any(level.tile(tx - ox, ty - oy) == WALL and level.tile(tx + ox, ty + oy) == WALL
                   and level.tile(tx + oy, ty + ox) == level.tile(tx - oy, ty - ox) == FLOOR
                   for ox, oy in ((1, 0), (0, 1))):
                level.tiles[ty][tx] = DOOR

    def _restore_alchemy_pot(self, level: Level, floor: int) -> None:
        """The passes above may drop a pot that stood in the way: put it back.

        The new tile must leave every other reachable tile reachable.
        """
        from game.core.alchemy import pots
        from game.render3d.decor_placement import REGION_DECOR_KEYS, occupied_tiles
        if floor != lab_floor(self.seed, floor) or pots(level):
            return

        def reach(blocked=None) -> set[tuple[int, int]]:
            start = (int(level.start[0] // TILE), int(level.start[1] // TILE))
            seen, queue = {start}, deque([start])
            while queue:
                x, y = queue.popleft()
                for tile in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if tile not in seen and tile != blocked and level.in_bounds(*tile) \
                            and not level.is_solid_tile(*tile):
                        seen.add(tile)
                        queue.append(tile)
            return seen

        open_tiles = reach()
        busy = occupied_tiles(level) | level.vegetation_blocks
        lab = level.special_rooms.get("laboratory")
        others = [room for room in level.rooms if room is not lab
                  and room not in (level.start_room, level.stairs_room, level.shop_room,
                                   level.diamond_room)]
        for room in ([lab] if lab is not None else []) + others:
            cx, cy = room.center
            tiles = [tile for tile in self._room_floor_tiles(level, room)
                     if tile in open_tiles and tile not in busy
                     and not self._near_door(level, *tile, 1)]
            # Out in the corners first, like SPD's.
            tiles.sort(key=lambda t: (-abs(t[0] - cx) - abs(t[1] - cy), t))
            for tile in tiles:
                if len(reach(tile)) == len(open_tiles) - 1:
                    level.decor_props.append((*tile, REGION_DECOR_KEYS["alchemy_pot"],
                                              "alchemy_pot", 0.10))
                    level.solid_props.add(tile)
                    return

    # ------------------------------------------------------------------
    # SPD room shapes
    # ------------------------------------------------------------------
    def _carve_shaped_rooms(self, rng: random.Random, tiles, target: int, zone_key: str,
                            floor: int, scale: float = 1.0, reserve_shop: bool = False) -> list[Room]:
        """Plan SPD's rooms by type and size, then pack them close together.

        Rooms may share a wall.  Each new room takes, out of a handful of free
        places, the one nearest to an earlier room, so corridors stay short.
        The first room holds the up-stairs, the last one the way down.
        """
        specials = max(3, min(6, round(target * SPECIAL_ROOM_SHARE)))
        stairs_table = room_shapes.STAIR_SHAPES.get(zone_key,
                                                    room_shapes.STAIR_SHAPES["sewers"])

        def plan(shape: str) -> tuple[str, int, int]:
            if shape == "special":
                w, h = rng.randint(5, 8), rng.randint(5, 7)
            else:
                w, h = room_shapes.pick_size(rng, shape)
            grow = min(scale, 1.35)
            return shape, min(16, round(w * grow)), min(16, round(h * grow))

        ends = [plan(room_shapes.pick(rng, stairs_table)) for _ in range(2)]
        body = [plan("special") for _ in range(specials)]
        body += [plan(room_shapes.pick_shape(rng, zone_key, floor))
                 for _ in range(max(0, target - 2 - specials))]
        body.sort(key=lambda entry: -entry[1] * entry[2])
        rooms: list[Room] = []
        reserved: list[Room] = []

        def fits(room: Room) -> bool:
            return (room.x >= 2 and room.y >= 2 and room.x + room.w <= WIDTH - 2
                    and room.y + room.h <= HEIGHT - 2
                    and not any(self._overlaps(room, other, margin=1)
                                for other in rooms + reserved))

        def place(entry, far_from: Room | None = None) -> Room | None:
            shape, w, h = entry
            while True:
                spots = []
                for _try in range(220):
                    room = Room(rng.randint(2, WIDTH - w - 2), rng.randint(2, HEIGHT - h - 2),
                                w, h)
                    if not fits(room):
                        continue
                    if far_from is not None:
                        # The way down lies well away from the entrance.
                        gap = -min(34, abs(room.center[0] - far_from.center[0])
                                   + abs(room.center[1] - far_from.center[1]))
                    else:
                        gap = min((max(0, room.x - r.x - r.w, r.x - room.x - room.w)
                                   + max(0, room.y - r.y - r.h, r.y - room.y - room.h)
                                   for r in rooms), default=0)
                    spots.append((gap, len(spots), room))
                    if len(spots) >= 14:
                        break
                if spots:
                    room = min(spots)[2]
                    break
                if w <= 5 and h <= 5:
                    room = next((Room(x, y, 5, 5) for y in range(2, HEIGHT - 7)
                                 for x in range(2, WIDTH - 7) if fits(Room(x, y, 5, 5))), None)
                    if room is None:
                        return None
                    break
                w, h = max(5, w - 1), max(5, h - 1)
            room.shape = shape
            rooms.append(room)
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    tiles[ty][tx] = FLOOR
            return room

        first = place(ends[0])
        if reserve_shop:
            slot = self._shop_slot(first)
            if slot is not None:
                reserved.append(slot)
        last = place(ends[1], far_from=first)
        for entry in body:
            place(entry)
        rooms.remove(last)
        rooms.append(last)
        return rooms

    def _carve_junctions(self, rng: random.Random, tiles, rooms: list[Room],
                         zone_key: str, pocket: Room | None = None) -> list[Room]:
        """A few of SPD's connection rooms between the ordinary ones."""
        junctions: list[Room] = []
        table = room_shapes.JUNCTIONS.get(zone_key, room_shapes.JUNCTIONS["sewers"])
        for _ in range(max(2, round(len(rooms) / 7))):
            for _try in range(120):
                w, h = rng.choice((5, 5, 6, 7)), rng.choice((5, 5, 6, 7))
                room = Room(rng.randint(3, WIDTH - w - 3), rng.randint(3, HEIGHT - h - 3), w, h)
                if any(self._overlaps(room, other, margin=1) for other in
                       rooms + junctions + ([pocket] if pocket is not None else [])):
                    continue
                room.shape = room_shapes.pick(rng, table)
                junctions.append(room)
                for ty in range(room.y, room.y + room.h):
                    for tx in range(room.x, room.x + room.w):
                        tiles[ty][tx] = FLOOR
                break
        return junctions

    def _furnish_shapes(self, rng: random.Random, level: Level) -> None:
        """Bookcases, embers, mines and the prize of each painted room."""
        for room in level.rooms + level.junctions:
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    if level.tile(tx, ty) != STATUE:
                        continue
                    if any(level.tile(tx + ox, ty + oy) == DOOR
                           for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                        level.tiles[ty][tx] = FLOOR     # never before a leaf
                    else:
                        level.statues.append((tx, ty))
            for (tx, ty), letter in room.features.items():
                if letter == "b" and level.tile(tx, ty) == WALL:
                    faces = [(ox, oy) for ox, oy in ((0, 1), (1, 0), (-1, 0), (0, -1))
                             if room.contains(tx + ox, ty + oy)
                             and level.tile(tx + ox, ty + oy) in (FLOOR, WATER)]
                    level.bookshelves += [Bookshelf(tx=tx, ty=ty, ox=float(ox), oy=float(oy))
                                          for ox, oy in faces[:2]]
                if level.tile(tx, ty) != FLOOR or (tx, ty) in level.torch_tiles:
                    continue
                if letter == "e":
                    level.burned_decor[(tx, ty)] = True
                elif letter == "m":
                    data = TRAP_TYPES["explosive"]
                    level.traps.append(Trap((tx + 0.5) * TILE, (ty + 0.5) * TILE, "explosive",
                                            data.name, data.dice, data.save_dc,
                                            data.damage_type, data.status_key,
                                            effect=data.effect))
                elif letter == "g":
                    level.vegetation.append(Vegetation(tx=tx, ty=ty,
                                                       height=rng.uniform(0.94, 1.18)))
                    level.vegetation_blocks.add((tx, ty))
                elif letter == "=" and level.zone.key == "dwarven" \
                        and room.shape in ("hallway", "statues"):
                    level.carpets[(tx, ty)] = "hall"
            self._shape_prize(rng, level, room)

    def _shape_prize(self, rng: random.Random, level: Level, room: Room) -> None:
        """What makes some SPD rooms worth (or not worth) a visit."""
        if room in (level.start_room, level.stairs_room):
            return
        table = ZONE_LOOT.get(level.zone.key, ZONE_LOOT["sewers"])
        cx, cy = room.center
        spot = ((cx + 0.5) * TILE, (cy + 0.5) * TILE)
        clear = level.tile(cx, cy) == FLOOR
        if room.shape == "suspicious_chest" and clear:
            # SPD: one in three is a mimic.
            level.chests.append(Chest(x=spot[0], y=spot[1], gold=rng.randint(6, 16),
                                      loot=[gear_drop(rng.choice(table), rng, level.floor)],
                                      mimic=rng.random() < 1.0 / 3.0, generated=True))
        elif room.shape in ("study", "ritual") and clear:
            level.drop_item(weighted_scroll_key(rng), "consumable", *spot)
        elif room.shape == "grassy_grave":
            graves = [(x, y) for y in range(room.y + 1, room.y + room.h - 1, 2)
                      for x in range(room.x + 1, room.x + room.w - 1, 2)
                      if level.tile(x, y) == FLOOR
                      and (x, y) not in level.vegetation_blocks]
            rng.shuffle(graves)
            for x, y in graves[:rng.randint(2, 3)]:
                level.bone_piles.append(BonePile(x=(x + 0.5) * TILE, y=(y + 0.5) * TILE,
                                                 gold=rng.randint(4, 14)))
        elif room.shape == "aquarium":
            pond = [(x, y) for y in range(room.y, room.y + room.h)
                    for x in range(room.x, room.x + room.w) if level.tile(x, y) == WATER]
            rng.shuffle(pond)
            for tx, ty in pond[:rng.randint(1, 3)]:
                self._room_monster(level, "piranha", tx, ty)

    def _shape_props(self, level: Level) -> list[tuple]:
        """Regional pieces of the painted rooms, as solid floor props."""
        from game.render3d.decor_placement import REGION_DECOR_KEYS, occupied_tiles
        kinds = {"sewers": ("sewer_barrel", "boss_decor_sewer_barrel_v1", 0.0),
                 "prison": ("hanging_cage", REGION_DECOR_KEYS["hanging_cage"], 0.0),
                 "caves": ("stalagmite", REGION_DECOR_KEYS["stalagmite"], 0.0),
                 "dwarven": ("flaming_brazier", REGION_DECOR_KEYS["flaming_brazier"], 0.35),
                 "hell": ("stalagmite", REGION_DECOR_KEYS["stalagmite"], 0.0)}
        kind, key, glow = kinds.get(level.zone.key, kinds["caves"])
        busy = occupied_tiles(level)
        return [(tx, ty, key, kind, glow) for room in level.rooms
                for (tx, ty), letter in room.features.items()
                if letter == "d" and level.tile(tx, ty) == FLOOR and (tx, ty) not in busy]

    def _bridge_pockets(self, level: Level) -> None:
        """Lay a plank to every scrap of floor that pits and statues cut off."""
        fenced = self._shop_blocked(level.shop_room) if level.shop_room else set()
        for _ in range(60):
            seen = self._walkable_region(level, level.start, blocked_tiles=SOLID | {CHASM})
            lost = next(((tx, ty) for ty in range(1, level.h - 1)
                         for tx in range(1, level.w - 1)
                         if (tx, ty) not in seen and not level.is_solid_tile(tx, ty)
                         and level.tile(tx, ty) != CHASM), None)
            if lost is None:
                for entity in level.entities:
                    if level.is_solid_tile(*_tile_of_obj((entity.x, entity.y))):
                        level.ensure_on_floor(entity)
                return
            cost, back, heap = {lost: 0}, {}, [(0, lost)]
            while heap:
                far, tile = heapq.heappop(heap)
                if tile in seen:
                    while tile != lost:
                        tile = back[tile]
                        if level.tile(*tile) in (CHASM, STATUE, PILLAR, WALL):
                            level.tiles[tile[1]][tile[0]] = FLOOR
                            if tile in level.statues:
                                level.statues.remove(tile)
                        if tile in level.solid_props:
                            self._remove_floor_prop(level, *tile)
                    break
                if far != cost[tile]:
                    continue
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    step = (tile[0] + ox, tile[1] + oy)
                    if not (1 <= step[0] < level.w - 1 and 1 <= step[1] < level.h - 1) \
                            or step in fenced:
                        continue
                    kind = level.tile(*step)
                    price = far + (30 if kind == WALL else 4 if level.is_solid_tile(*step)
                                   else 2 if kind == CHASM else 1)
                    if price < cost.get(step, 1 << 30):
                        cost[step], back[step] = price, tile
                        heapq.heappush(heap, (price, step))

    # ------------------------------------------------------------------
    # Secret rooms
    # ------------------------------------------------------------------
    def _place_secret_rooms(self, level: Level, floor: int) -> None:
        """SPD SecretRoom: chambers behind a wall that only looks solid.

        They are cut out of untouched masonry of the finished floor and stay
        out of ``level.rooms``: nothing else on the floor depends on them.
        """
        if floor == 1 or boss_for(floor) is not None or level.boss_floor \
                or level.zone.key == "final":
            return
        rng = random.Random(derive_seed(self.seed, floor) ^ 0x5EC2E7)
        kinds = list(SECRET_ROOM_TYPES)
        rng.shuffle(kinds)
        for kind in kinds[:loot_scaled_amount(SECRETS_PER_FLOOR, rng, ROOM_MULTIPLIER)]:
            sizes = {"maze": (9, 9), "larder": (6, 6), "library": (6, 6)}
            w, h = sizes.get(kind, (rng.randint(4, 6), rng.randint(4, 6)))
            found = self._secret_pocket(level, rng, w, h)
            if found is None:
                continue
            room, door = found
            room.shape = f"secret_{kind}"
            mouth = (min(room.x + w - 1, max(room.x, door[0])) - room.x,
                     min(room.y + h - 1, max(room.y, door[1])) - room.y)
            for ty in range(room.y, room.y + h):
                for tx in range(room.x, room.x + w):
                    level.tiles[ty][tx] = FLOOR
            level.secret_rooms.append(room)
            level.secret_doors.add(door)
            self._furnish_secret(level, rng, room, kind, mouth)

    @staticmethod
    def _secret_pocket(level: Level, rng: random.Random, w: int, h: int):
        """Solid rock for a chamber, and the wall tile that will be its door."""
        for _try in range(500):
            x, y = rng.randint(2, level.w - w - 3), rng.randint(2, level.h - h - 3)
            if any(level.tile(tx, ty) != WALL for ty in range(y - 1, y + h + 1)
                   for tx in range(x - 1, x + w + 1)):
                continue
            doors = [(tx, ty, ox, oy) for tx, ty, ox, oy in
                     [(x + k, y - 1, 0, -1) for k in range(w)]
                     + [(x + k, y + h, 0, 1) for k in range(w)]
                     + [(x - 1, y + k, -1, 0) for k in range(h)]
                     + [(x + w, y + k, 1, 0) for k in range(h)]
                     if level.tile(tx + ox, ty + oy) == FLOOR
                     and (tx + ox, ty + oy) not in level.solid_props
                     and not any(shelf.tx == tx and shelf.ty == ty
                                 for shelf in level.bookshelves)]
            if doors:
                return Room(x, y, w, h), rng.choice(doors)[:2]
        return None

    def _furnish_secret(self, level: Level, rng: random.Random, room: Room, kind: str,
                        mouth: tuple[int, int]) -> None:
        grid = room_shapes.Grid(room.w, room.h, [mouth])
        far = max(((x, y) for y in range(room.h) for x in range(room.w)),
                  key=lambda t: (abs(t[0] - mouth[0]) + abs(t[1] - mouth[1]), t))

        def world(tile):
            return (room.x + tile[0] + 0.5) * TILE, (room.y + tile[1] + 0.5) * TILE

        free = [(x, y) for y in range(room.h) for x in range(room.w)
                if abs(x - mouth[0]) + abs(y - mouth[1]) >= 2]
        rng.shuffle(free)

        def lay(keys) -> None:
            for key in keys:
                level.drop_item(key, item_category(key), *world(free.pop()))

        if kind == "garden":
            for key in ("starflower", "seedpod", "dewcatcher"):
                tile = free.pop()
                level.plants[(room.x + tile[0], room.y + tile[1])] = key
            for x, y in free:
                spot = (room.x + x, room.y + y)
                level.vegetation.append(Vegetation(tx=spot[0], ty=spot[1],
                                                   height=rng.uniform(0.94, 1.18)))
                level.vegetation_blocks.add(spot)
        elif kind == "larder":
            for x, y in ((2, 2), (3, 2), (2, 3), (3, 3)):
                level.tiles[room.y + y][room.x + x] = WATER
                if (x, y) in free:
                    free.remove((x, y))
            lay(weighted_food_key(rng) for _ in range(rng.randint(2, 3)))
        elif kind == "library":
            self._hang_shelves(level, room, rng, 8, 12)
            level.bookshelves = [shelf for shelf in level.bookshelves
                                 if (shelf.tx, shelf.ty) not in level.secret_doors]
            lay(self._common_scroll(rng) for _ in range(rng.randint(2, 3)))
        elif kind == "laboratory":
            lay(self._common_potion(rng) for _ in range(rng.randint(2, 3)))
        elif kind == "artillery":
            thrown = ("throwing_knife", "javelin", "tomahawk", "shuriken", "throwing_hammer")
            lay(rng.choice(thrown) for _ in range(3))
        elif kind == "hoard":
            for tile in free[:4]:
                x, y = world(tile)
                level.bone_piles.append(BonePile(x=x, y=y, gold=rng.randint(15, 35)))
        elif kind == "summoning":
            data = TRAP_TYPES["summoning"]
            for tile in free[:5]:
                if tile != far:
                    level.traps.append(Trap(*world(tile), "summoning", data.name, data.dice,
                                            data.save_dc, data.damage_type, data.status_key,
                                            effect=data.effect))
            self._prize_chest(level, room, rng, far)
        elif kind == "maze":
            room_shapes.PAINTERS["maze"](grid, rng)
            room_shapes.mend(grid)
            for y in range(room.h):
                for x in range(room.w):
                    if grid.get(x, y) == "#":
                        level.tiles[room.y + y][room.x + x] = WALL
            open_tiles = [(x, y) for y in range(room.h) for x in range(room.w)
                          if grid.get(x, y) != "#"]
            self._prize_chest(level, room, rng, max(
                open_tiles, key=lambda t: (abs(t[0] - mouth[0]) + abs(t[1] - mouth[1]), t)))
        elif kind == "well" and level.well is None:
            level.well = world(far)
    # ------------------------------------------------------------------
    # Loot budget
    # ------------------------------------------------------------------
    @staticmethod
    def loot_units(level: Level) -> int:
        """Items as SPD counts them: no keys, no shop wares, one per heap."""
        return (sum("key" not in item.key for item in level.items)
                + sum(sum("key" not in key for key in chest.loot) for chest in level.chests)
                + sum(pile.special_key is None for pile in level.bone_piles))

    def _balance_loot(self, level: Level, floor: int) -> None:
        """Bring the finished floor to 1.25 times SPD's loot of that depth.

        Permanent upgrades, wands, solver potions, the vaults and three meals
        are never touched; the fullest chests give first, then loose finds.
        """
        if boss_for(floor) is not None or level.boss_floor:
            return
        rng = random.Random(derive_seed(self.seed, floor) ^ 0x10D6E7)
        # Floors with two vaults cannot get down to the mark; one find less
        # everywhere keeps the average where it belongs.
        target = loot_scaled_amount(spd_reference(SPD_ITEMS, floor), rng) - 1
        kept = {"upgrade_scroll", "strength_potion", "remove_curse"}
        needed = {parity.SPECIAL_ROOM_SOLVER.get(key) for key in level.special_rooms}
        solvers = {id(item) for item in level.items if item.key in needed
                   or any(room.contains(*_tile_of_obj((item.x, item.y)))
                          for room in level.secret_rooms)}

        def spare(key: str) -> bool:
            return key not in kept and "key" not in key and not key.startswith("wand_")

        themed = list(level.special_rooms.values()) + level.secret_rooms

        def ordinary(thing) -> bool:
            return not any(room.contains(*_tile_of_obj((thing.x, thing.y))) for room in themed)

        def only_one(item) -> bool:
            """The last find of a laboratory, larder, library or island."""
            room = next((room for room in themed
                         if room.contains(*_tile_of_obj((item.x, item.y)))), None)
            return room is not None and sum(
                room.contains(*_tile_of_obj((other.x, other.y))) and "key" not in other.key
                and other.key not in kept for other in level.items) <= 1

        def give_up_one() -> bool:
            """Drop the least missed find; False when only fixed loot is left."""
            for least, locked in ((1, False), (2, True)):
                full = [chest for chest in level.chests
                        if chest.locked == locked and not chest.diamond_locked
                        and len(chest.loot) > least and any(spare(key) for key in chest.loot)]
                if full:
                    chest = max(full, key=lambda c: (len(c.loot), -c.x, -c.y))
                    chest.loot.remove(rng.choice([k for k in chest.loot if spare(k)]))
                    return True
            piles = [pile for pile in level.bone_piles if pile.special_key is None]
            if len(piles) > 1:
                # Themed rooms keep one heap each; the coins move to another heap.
                pile = next((p for p in piles if ordinary(p)), None) or next(
                    (p for p in piles for room in themed
                     if room.contains(*_tile_of_obj((p.x, p.y))) and sum(
                         room.contains(*_tile_of_obj((o.x, o.y))) for o in piles) > 1), None)
                if pile is not None:
                    level.bone_piles.remove(pile)
                    next(p for p in piles if p is not pile).gold += pile.gold
                    return True
            chests = [chest for chest in level.chests
                      if not chest.locked and not chest.diamond_locked
                      and all(spare(key) for key in chest.loot)
                      and (ordinary(chest) or any(
                          room.contains(*_tile_of_obj((chest.x, chest.y))) and sum(
                              room.contains(*_tile_of_obj((o.x, o.y)))
                              for o in level.chests) > 2 for room in themed))]
            if len(chests) > 1:
                level.chests.remove(rng.choice(chests))
                level.diamond_chest_index = next(
                    (k for k, chest in enumerate(level.chests) if chest.diamond_locked),
                    level.diamond_chest_index)
                return True
            meals = [item for item in level.items if item.key in FOOD_KEYS]
            loose = [item for item in level.items
                     if spare(item.key) and id(item) not in solvers
                     and (item.key not in FOOD_KEYS or len(meals) > 3) and not only_one(item)]
            if len(loose) <= 1:
                return False
            level.items.remove(rng.choice(loose))
            return True

        while self.loot_units(level) > target and give_up_one():
            pass
        rooms = [room for room in level.rooms if room is not level.shop_room]
        for _ in range(max(0, target - self.loot_units(level))):
            self._scatter_consumable(level, rooms, rng, rng.choice(
                (self._common_potion(rng), self._common_scroll(rng), random_seed(rng)))
                if rng.random() < 0.9 else weighted_food_key(rng))

    def _place_plants(self, level: Level, floor: int) -> None:
        """SPD's PlantsRoom and gardens, on a stream of their own.

        Runs on the finished floor, so nothing else moves because of it.
        """
        from game.core import plants
        rng = random.Random(derive_seed(self.seed, floor) ^ 0x9A27F3)
        roll = rng.random()
        if level.boss_floor or level.zone.key == "final" or roll >= \
                PLANT_ROOM_CHANCE + GARDEN_CHANCE + SECRET_GARDEN_CHANCE:
            return
        rooms = [room for room in self._special_room_candidates(
                     level, level.start_room, level.stairs_room)
                 if room not in level.special_rooms.values()]
        rng.shuffle(rooms)
        for room in rooms:
            cx, cy = room.center
            spots = [tile for tile in self._room_floor_tiles(level, room)
                     if plants.bare(level, tile)
                     and not self._near_door(level, *tile, 1)]
            spots.sort(key=lambda tile: (abs(tile[0] - cx) + abs(tile[1] - cy), tile))
            # SPD measures rooms with their walls.
            long, short = max(room.w, room.h) + 2, min(room.w, room.h) + 2
            if roll < PLANT_ROOM_CHANCE:
                # No Firebloom: it would burn the room's own grass down.
                count = 4 if short >= 11 else 2 if long >= 9 else 1
                keys = [random_plant(rng, exclude=("firebloom",)) for _ in range(count)]
            elif roll < PLANT_ROOM_CHANCE + GARDEN_CHANCE:
                keys = ["sungrass"]
            else:
                keys = ["starflower", "seedpod", "dewcatcher"]
            chosen: list[tuple[int, int]] = []
            for tile in spots:
                if len(chosen) < len(keys) and all(
                        max(abs(tile[0] - x), abs(tile[1] - y)) >= 2 for x, y in chosen):
                    chosen.append(tile)
            if len(chosen) < len(keys):
                continue
            for key, tile in zip(keys, chosen):
                plants.settle(level, key, tile)
            for tx, ty in spots:        # tall grass around them
                if (tx, ty) in level.vegetation_blocks or (tx, ty) in level.plants:
                    continue
                if any(max(abs(tx - x), abs(ty - y)) == 1 for x, y in chosen):
                    level.vegetation.append(Vegetation(
                        tx=tx, ty=ty, height=rng.uniform(0.94, 1.18)))
                    level.vegetation_blocks.add((tx, ty))
            return

    def _finalize_telemetry(self, level: Level, zone, floor: int) -> None:
        """Stamp room ids and the room, loot and enemy telemetry.

        The baselines are SPD's own averages for the depth (map_profiles).
        Boss floors hard-clear loot: both loot fields are 0 there.
        """
        for index, room in enumerate(level.rooms):
            room.room_id = index + 1
        level.room_ids = [room.room_id for room in level.rooms]
        plain = boss_for(floor) is None and floor < 25
        baseline_rooms = (round(spd_reference(SPD_ROOMS, floor)) if plain
                          else int(getattr(zone, "room_count", len(level.rooms)) or 1))
        actual_rooms = len(level.rooms)
        level.baseline_room_count = baseline_rooms
        level.target_min_room_count = math.ceil(
            spd_reference(SPD_ROOMS, floor) * ROOM_MULTIPLIER_RANGE[0]) if plain else baseline_rooms
        level.room_increase_pct = round(
            (actual_rooms - baseline_rooms) * 100.0 / baseline_rooms, 2)
        # Fixed hand-mirrored layouts (boss arenas and the floor 25 SPD
        # reference mask, plus the hand-built final chamber) keep their room
        # count: the room rule applies to the ordinary floors.
        level.room_rule_exempt = bool(
            getattr(level, "spd_reference", False)
            or floor in SPD_BOSS_LAYOUTS or boss_for(floor) is not None)
        level.room_multiplier = ROOM_MULTIPLIER
        level.loot_multiplier = LOOT_MULTIPLIER
        level.enemy_multiplier = ENEMY_MULTIPLIER
        boss_floor = boss_for(floor) is not None or bool(
            getattr(level, "boss_floor", False))
        if boss_floor:
            # Hard override: boss floors carry 0 chests and 0 ground loot.
            level.baseline_loot_count = 0
            level.scaled_loot_count = 0
        else:
            loot = self.loot_units(level)
            level.scaled_loot_count = int(loot)
            level.baseline_loot_count = int(round(loot / max(1e-9,
                                                             LOOT_MULTIPLIER)))
        # Non-boss enemies (boss floors keep the boss/crystals/guards only).
        enemies = [e for e in level.entities
                   if getattr(e, "team", "") == "enemy"
                   and getattr(e, "alive", True)
                   and not getattr(e, "is_boss", False)
                   and not getattr(e, "is_crystal", False)
                   and not getattr(e, "is_player", False)]
        for enemy in enemies:
            home = getattr(enemy, "home", None) or (enemy.x, enemy.y)
            enemy.spawn_x = float(home[0])
            enemy.spawn_y = float(home[1])
            enemy.origin_room_id = self._room_id_at_px(level, home[0], home[1])
        level.scaled_enemy_count = len(enemies)
        if boss_floor:
            level.baseline_enemy_count = len(enemies)
        else:
            level.baseline_enemy_count = int(round(
                len(enemies) / max(1e-9, ENEMY_MULTIPLIER)))
        # SPD room-connectivity and chasm parity telemetry (finished floor).
        passage_counts = self._room_passage_counts(level.tiles, level.rooms)
        level.room_door_counts = list(passage_counts)
        room_total = len(passage_counts)
        level.rooms_with_2plus_doors = sum(1 for c in passage_counts if c >= 2)
        level.rooms_with_2plus_doors_pct = round(
            100.0 * level.rooms_with_2plus_doors / max(1, room_total), 2)
        level.avg_doors_per_room = round(
            sum(passage_counts) / max(1, room_total), 3)
        level.dead_end_ratio = round(
            sum(1 for c in passage_counts if c <= 1) / max(1, room_total), 3)
        chasm_pct, chasm_components, bridge_tiles = self._chasm_stats(level.tiles)
        level.chasm_tile_pct = round(chasm_pct, 3)
        level.chasm_connected_components = int(chasm_components)
        level.chasm_bridge_tiles = int(bridge_tiles)

    @staticmethod
    def _room_id_at_px(level: Level, px: float, py: float) -> int:
        tx, ty = int(px // TILE), int(py // TILE)
        for room in level.rooms:
            if room.contains(tx, ty):
                return int(getattr(room, "room_id", 0))
        return 0

    # ------------------------------------------------------------------
    # SPD room-connectivity / chasm parity helpers and telemetry
    # ------------------------------------------------------------------
    @staticmethod
    def _room_passage_counts(tiles, rooms: list[Room]) -> list[int]:
        """Passages (doorways / openings) of every room on the tile grid.

        A passage is one connected group of outside walkable cells touching
        the room perimeter.  A two-tile wide arch still counts as one passage;
        two separate openings on the same side count as two, exactly like
        SPD's per-room door count.
        """
        height = len(tiles)
        width = len(tiles[0])
        counts: list[int] = []
        for room in rooms:
            cells: set[tuple[int, int]] = set()
            for tx in range(room.x, room.x + room.w):
                for ty in (room.y - 1, room.y + room.h):
                    if (0 <= tx < width and 0 <= ty < height
                            and tiles[ty][tx] not in SOLID
                            and tiles[ty][tx] != CHASM):
                        cells.add((tx, ty))
            for ty in range(room.y, room.y + room.h):
                for tx in (room.x - 1, room.x + room.w):
                    if (0 <= tx < width and 0 <= ty < height
                            and tiles[ty][tx] not in SOLID
                            and tiles[ty][tx] != CHASM):
                        cells.add((tx, ty))
            passages = 0
            while cells:
                passages += 1
                stack = [cells.pop()]
                while stack:
                    x, y = stack.pop()
                    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                        if (nx, ny) in cells:
                            cells.remove((nx, ny))
                            stack.append((nx, ny))
            counts.append(passages)
        return counts

    def _raise_room_connectivity(self, rng: random.Random, tiles,
                                 rooms: list[Room], closed: set[int] = frozenset()) -> None:
        """Carve local loop passages toward the SPD 2+ door share.

        Only pairs of rooms that are not already geometrically adjacent are
        tried.  Each attempt is kept only when it raises the number of rooms
        with at least two passages; otherwise the tiles are restored, so the
        existing layout stays byte-for-byte safe on failed attempts.
        """
        if len(rooms) < 3:
            return
        target = max(1, int(math.ceil(len(rooms) * ROOM_CONNECTIVITY_TARGET_PCT / 100.0)))
        tried: set[tuple[int, int]] = set()
        added = 0
        while added < MAX_CONNECTIVITY_EXTRA:
            counts = self._room_passage_counts(tiles, rooms)
            two_plus = sum(1 for c in counts if c >= 2)
            if two_plus >= target:
                break
            dead = [i for i, c in enumerate(counts) if c <= 1 and i not in closed]
            if not dead:
                break
            pairs: list[tuple[int, int, int]] = []
            for i in dead:
                for j in range(len(rooms)):
                    if i == j or j in closed or (min(i, j), max(i, j)) in tried:
                        continue
                    a, b = rooms[i], rooms[j]
                    if self._overlaps(a, b, margin=1):
                        continue
                    gap = (abs(a.center[0] - b.center[0])
                           + abs(a.center[1] - b.center[1]))
                    # Prefer linking two dead ends (two rooms become 2+ at once).
                    score = gap - (4 if j in dead else 0)
                    pairs.append((score, min(i, j), max(i, j)))
            if not pairs:
                break
            pairs.sort()
            best_pair = None
            for _score, i, j in pairs[:24]:
                tried.add((i, j))
                snapshot = [list(row) for row in tiles]
                self._carve_corridor(rng, tiles, rooms[i].center, rooms[j].center, rooms)
                after = self._room_passage_counts(tiles, rooms)
                after_two = sum(1 for c in after if c >= 2)
                if after_two > two_plus:
                    best_pair = (i, j)
                    added += 1
                    break
                tiles[:] = [list(row) for row in snapshot]
            if best_pair is None:
                break

    @staticmethod
    def _chasm_stats(tiles) -> tuple[float, int, int]:
        """Chasm tile share (%), 4-neighbour connected components, bridge tiles."""
        height = len(tiles)
        width = len(tiles[0])
        cells = {(x, y) for y in range(height) for x in range(width)
                 if tiles[y][x] == CHASM}
        total_chasm = len(cells)
        components = 0
        while cells:
            components += 1
            stack = [cells.pop()]
            while stack:
                x, y = stack.pop()
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if (nx, ny) in cells:
                        cells.remove((nx, ny))
                        stack.append((nx, ny))
        total = max(1, width * height)
        bridge_tiles = 0
        return 100.0 * total_chasm / total, components, bridge_tiles

    def _top_up_enemies(self, level: Level, floor: int) -> None:
        """Re-spawn monsters cleared by special rooms up to the budget.

        ``_place_special_rooms`` may clear the monsters standing in a room it
        decorates.  This pass tops the non-boss roster back up to
        ``level.target_enemy_count`` (the ENEMY_MULTIPLIER-scaled budget), on
        legal floor tiles outside the opening FOV and outside the up-stairs
        refuge, using its own deterministic stream so the base layout and the
        loot rolls stay untouched.  Boss floors never get extra enemies.
        """
        if boss_for(floor) is not None or getattr(level, "boss_floor", False):
            return
        target = int(getattr(level, "target_enemy_count", 0) or 0)
        if target <= 0:
            return

        def enemy_count() -> int:
            return sum(1 for e in level.entities
                       if getattr(e, "team", "") == "enemy"
                       and getattr(e, "alive", True)
                       and not getattr(e, "is_boss", False)
                       and not getattr(e, "is_crystal", False))

        missing = target - enemy_count()
        if missing < 0:
            # Piranhas, statues and turrets of the special rooms count too:
            # as many ordinary creatures stay away.
            own = [room for room in (*level.special_rooms.values(),
                                     *(r for r in level.rooms if r.shape == "aquarium"))]
            common = [e for e in level.entities if getattr(e, "team", "") == "enemy"
                      and not getattr(e, "is_boss", False)
                      and not any(room.contains(*_tile_of_obj((e.x, e.y))) for room in own)]
            random.Random(derive_seed(self.seed, floor) ^ 0xE4E1A8).shuffle(common)
            for monster in common[:max(0, min(-missing, len(common) - 5))]:
                level.entities.remove(monster)
        if missing <= 0:
            return
        rng = random.Random(derive_seed(self.seed, floor) ^ 0xE4E1A7)
        fov_tiles = self._initial_fov_tiles(level)
        refuge_tiles: set[tuple[int, int]] = set()
        for room in (getattr(level, "start_room", None),
                     getattr(level, "stairs_room", None)):
            if room is None:
                continue
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    refuge_tiles.add((tx, ty))
        special_rects = list(getattr(level, "special_rooms", {}).values())
        for extra_room in (getattr(level, "shop_room", None),
                           getattr(level, "diamond_room", None)):
            if extra_room is not None:
                special_rects.append(extra_room)
        spots: list[tuple[float, float]] = []
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                if (tx, ty) in fov_tiles or (tx, ty) in refuge_tiles:
                    continue
                # Special rooms keep their own spawns only (aquarium piranhas);
                # the top-up never drops a random monster inside them.
                if any(room.contains(tx, ty) for room in special_rects):
                    continue
                if level.tile(tx, ty) != FLOOR:
                    continue
                if ((tx, ty) in level.torch_tiles
                        or (tx, ty) in level.solid_props):
                    continue
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 <= (5 * TILE) ** 2:
                    continue
                if not level.can_stand(px, py, 11):
                    continue
                if self._near_stairs(level, px, py) or self._near_door(level, tx, ty, 1):
                    continue
                if self._spawn_overlap(level, px, py):
                    continue
                spots.append((px, py))
        rng.shuffle(spots)
        elite_chance = scaled_elite_chance()
        rare_chance = scaled_rare_chance()
        added = 0
        for px, py in spots:
            if added >= missing:
                break
            if self._spawn_overlap(level, px, py):
                continue
            tx, ty = int(px // TILE), int(py // TILE)
            if (tx, ty) in level.solid_props or (tx, ty) in level.torch_tiles:
                continue
            key = parity.weighted_monster_key(rng, floor)
            monster = make_monster(key, px, py, floor,
                                   elite=rng.random() < elite_chance)
            if "aquatic" in getattr(monster, "traits", ()):
                continue
            if key == "golem":
                room_id = self._room_id_at_px(level, px, py)
                if any(getattr(e, "template_key", "") == "golem"
                       and self._room_id_at_px(level, e.x, e.y) == room_id
                       for e in level.entities
                       if getattr(e, "team", "") == "enemy"):
                    continue
            maybe_rare_variant(monster,
                               random.Random((level.seed or 0) * 1_000_003
                                             + level.next_uid),
                               chance=rare_chance)
            monster.home = (px, py)
            monster.z = 0.0
            monster.uid = level.next_uid
            level.next_uid += 1
            level.entities.append(monster)
            added += 1

    def _place_sewer_sludge(self, level: Level) -> None:
        """Scatter olive/yellow-green sludge patches on ordinary sewer floors.

        Sludge is walkable, slows every step and hides the hero from distant
        monsters (see ``game.core.world``).  It favours tiles beside water and
        never touches doorways, stairs, loot, traps, props or special rooms.
        """
        if level.zone.key != "sewers" or getattr(level, "boss_floor", False):
            return
        rng = random.Random(derive_seed(self.seed, level.floor) ^ 0x5A1D6E)
        blocked: set[tuple[int, int]] = set()

        def block_around(tx: int, ty: int, radius: int = 1) -> None:
            for oy in range(-radius, radius + 1):
                for ox in range(-radius, radius + 1):
                    blocked.add((tx + ox, ty + oy))

        for pos in (level.start, level.stairs, level.stairs_up):
            block_around(int(pos[0] // TILE), int(pos[1] // TILE))
        for ty in range(level.h):
            for tx in range(level.w):
                if level.tile(tx, ty) == DOOR:
                    block_around(tx, ty)
        blocked.update(level.solid_props)
        blocked.update((p[0], p[1]) for p in getattr(level, "decor_props", ()))
        blocked.update((p[0], p[1]) for p in getattr(level, "barricades", ()))
        blocked.update((t.tx, t.ty) for t in level.bookshelves)
        blocked.update((v.tx, v.ty) for v in getattr(level, "vegetation", ()))
        blocked.update(level.altars)
        blocked.update(level.statues)
        blocked.update(level.torch_tiles)
        for trap in level.traps:
            blocked.add((int(trap.x // TILE), int(trap.y // TILE)))
        for chest in level.chests:
            blocked.add((int(chest.x // TILE), int(chest.y // TILE)))
        for pile in level.bone_piles:
            blocked.add((int(pile.x // TILE), int(pile.y // TILE)))
        for item in level.items:
            blocked.add((int(item.x // TILE), int(item.y // TILE)))
        for special in getattr(level, "special_rooms", {}).values():
            for ty in range(special.y, special.y + special.h):
                for tx in range(special.x, special.x + special.w):
                    blocked.add((tx, ty))
        if level.shop_room is not None:
            for ty in range(level.shop_room.y, level.shop_room.y + level.shop_room.h):
                for tx in range(level.shop_room.x, level.shop_room.x + level.shop_room.w):
                    blocked.add((tx, ty))
        candidates = {
            (tx, ty) for ty in range(2, level.h - 2)
            for tx in range(2, level.w - 2)
            if level.tile(tx, ty) == FLOOR
            and (tx, ty) not in blocked
            and (tx, ty) not in level.carpets
        }
        if not candidates:
            return
        water_adjacent = [
            spot for spot in candidates
            if any(level.tile(spot[0] + ox, spot[1] + oy) == WATER
                   for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        ]
        rest = sorted(candidates)
        rng.shuffle(water_adjacent)
        rng.shuffle(rest)
        target = min(len(candidates), rng.randint(14, 28))
        placed: set[tuple[int, int]] = set()
        seeds = water_adjacent + rest
        for sx, sy in seeds:
            if len(placed) >= target:
                break
            if (sx, sy) in placed or (sx, sy) not in candidates:
                continue
            cluster = [(sx, sy)]
            size = rng.randint(2, 5)
            while len(cluster) < size:
                bx, by = cluster[rng.randrange(len(cluster))]
                options = [
                    (bx + ox, by + oy)
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if (bx + ox, by + oy) in candidates
                    and (bx + ox, by + oy) not in placed
                    and (bx + ox, by + oy) not in cluster
                ]
                if not options:
                    break
                cluster.append(options[rng.randrange(len(options))])
            for tx, ty in cluster:
                if len(placed) >= target:
                    break
                if level.tile(tx, ty) != FLOOR:
                    continue
                level.tiles[ty][tx] = SLUDGE
                placed.add((tx, ty))

    def _ensure_food_supply(self, rng: random.Random, level: Level) -> None:
        """Guarantee at least three food items on the finished floor."""
        loot_rooms = [room for room in level.rooms if room is not level.shop_room]
        if not loot_rooms:
            loot_rooms = list(level.rooms)
        have = sum(1 for item in level.items
                   if getattr(item, "key", "") in FOOD_KEYS)
        while have < 3:
            self._scatter_consumable(level, loot_rooms, rng,
                                     weighted_food_key(rng))
            have += 1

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
        # Containers and plates of the themed rooms stay where they are: there the
        # light gives way.
        for thing in (*level.chests, *level.bone_piles, *level.traps):
            tile = _tile_of_obj((thing.x, thing.y))
            if tile in level.torch_tiles:
                level.torch_tiles.discard(tile)
                level.torches = [spot for spot in level.torches
                                 if (int(spot[0] // TILE), int(spot[1] // TILE)) != tile]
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
                         blocked: set[tuple[int, int]] = frozenset(),
                         blocked_tiles: set[int] | frozenset[int] = SOLID
                         ) -> set[tuple[int, int]]:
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
                if (level.tile(nx, ny) in blocked_tiles
                        or (nx, ny) in level.solid_props):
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
        profile = profile_for(floor)
        # Boss-free floors carry the scaled room count (1.25-1.50x the zone
        # base); a boss floor trades rooms for one big, colonnaded arena.
        target_rooms = round(zone.room_count * 0.75) if boss_key else \
            room_count_target(zone, self.seed, floor)
        junctions: list[Room] = []
        if not boss_key:
            # The merchant's chamber and the diamond vault come on top later.
            low = math.ceil(spd_reference(SPD_ROOMS, floor) * ROOM_MULTIPLIER_RANGE[0])
            shop = floor in (6, 11, 16, 21)
            planned = max(low, target_rooms - 1) - shop
            rooms = self._carve_shaped_rooms(rng, tiles, planned, zone.key, floor,
                                             room_scale, reserve_shop=shop)
            pocket = self._shop_slot(rooms[0]) if shop else None
            junctions = self._carve_junctions(rng, tiles, rooms, zone.key, pocket)
        else:
            rooms = self._carve_rooms(
                rng, tiles, target_rooms, room_scale, prison, boss=True, compact=compact,
                reserve_arena=BOSS_ARENA_MIN.get(boss_key), profile=profile)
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
            if not self._enforce_room_min(
                    tiles, stairs_room, min_w, min_h,
                    avoid=[r for r in rooms if r is not stairs_room]):
                return None

        # Sewer layouts link each room to its nearest earlier room: parallel
        # short passages and real junctions replace one long zig-zag corridor.
        if profile is not None and getattr(profile, "nearest_links", False):
            linked = [rooms[0]]
            linked_pairs: set[frozenset[int]] = set()
            for room in rooms[1:]:
                parent = min(
                    [other for other in linked if other.shape != "special"],
                    key=lambda other: abs(other.center[0] - room.center[0])
                    + abs(other.center[1] - room.center[1]))
                self._carve_corridor(rng, tiles, parent.center,
                                     room.center, rooms + junctions)
                linked_pairs.add(frozenset((id(parent), id(room))))
                linked.append(room)
            # Local loops only: connect the closest room pairs that are not
            # already linked, so branches appear without long cross-map
            # corridors.
            pairs = []
            for i in range(len(rooms)):
                for j in range(i + 1, len(rooms)):
                    if frozenset((id(rooms[i]), id(rooms[j]))) in linked_pairs \
                            or "special" in (rooms[i].shape, rooms[j].shape):
                        continue
                    gap = (abs(rooms[i].center[0] - rooms[j].center[0])
                           + abs(rooms[i].center[1] - rooms[j].center[1]))
                    pairs.append((gap, i, j))
            pairs.sort()
            loops = max(0, getattr(profile, "extra_loops", 0))
            added = 0
            for gap, i, j in pairs:
                if added >= loops or gap > 16:
                    break
                self._carve_corridor(rng, tiles, rooms[i].center,
                                     rooms[j].center, rooms + junctions)
                added += 1
            # Every junction ties its nearest two or three rooms together.
            for hub in junctions:
                near = sorted((r for r in rooms if r.shape != "special"), key=lambda r: abs(r.center[0] - hub.center[0])
                              + abs(r.center[1] - hub.center[1]))
                for room in near[:rng.randint(2, 3)]:
                    self._carve_corridor(rng, tiles, hub.center, room.center,
                                         rooms + junctions)
        else:
            for index in range(1, len(rooms)):
                self._carve_corridor(rng, tiles, rooms[index - 1].center,
                                     rooms[index].center, rooms)
            # extra loop corridors for less linear maps (the prison keeps its
            # open halls instead: fewer, wider corridors and fewer pinch
            # points).  The loop count comes from the depth profile.
            if len(rooms) > 5 and not prison:
                for loop_index in range(profile.extra_loops):
                    left = rooms[1 + (loop_index % max(1, len(rooms) - 4))]
                    right = rooms[-2 - (loop_index % max(1, len(rooms) - 4))]
                    if left is not right:
                        self._carve_corridor(rng, tiles, left.center,
                                             right.center, rooms)

        # SPD parity: ordinary floors get local loop passages so the share of
        # rooms with at least two openings matches the 52-62% SPD pattern.
        # Fixed boss/SPD/final layouts are never touched.
        if not boss_key and floor not in (25, 26) and floor not in SPD_BOSS_LAYOUTS:
            self._raise_room_connectivity(
                rng, tiles, rooms, {i for i, room in enumerate(rooms) if room.shape == "special"})

        # One leaf per doorway: a wide passage never gets a door, and two
        # leaves never stand side by side.
        self._place_doors(rng, tiles, rooms + junctions)
        if boss_key:
            self._place_pillars(rng, tiles, rooms, start_room, stairs_room)
        else:
            # The doorways are known now: paint every room's SPD shape.
            for room in rooms + junctions:
                if room.shape in room_shapes.PAINTERS:
                    room_shapes.paint(tiles, room, room.shape, rng,
                                      keep_middle=room in (start_room, stairs_room))
        if boss_key:
            self._place_arena_cover(rng, tiles, stairs_room)
        # A boss arena is fought on solid ground: no chasm is carved on a
        # mini-boss floor at all, so the hero can never be dropped into the
        # void by a slam while the fight is still on.  Chasms are carved
        # before water pools, so pools fill the remaining dry floor instead
        # of blocking the chasm growth (the reference maps have both).
        if not boss_key:
            self._place_chasms(rng, tiles, [r for r in rooms if r.shape not in WHOLE_SHAPES],
                               zone, start_room, stairs_room, profile=profile)
        self._place_water(rng, tiles, [r for r in rooms if r.shape not in DRY_SHAPES],
                          zone, start_room, stairs_room, lush, profile=profile)
        if zone.has_lava:
            self._place_lava(rng, tiles, rooms, start_room, stairs_room)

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
        level.junctions = junctions
        level.lush = lush
        level.room_scale = room_scale
        level.small_torches = prison
        level.boss_floor = boss_key is not None
        # The merchant chamber is carved before monsters and props exist, so it
        # is always an empty, reachable room glued to the up-stairs chamber.
        if level.floor in (6, 11, 16, 21):
            self._carve_shop_room(rng, level)
        if level.floor in (6, 11, 16, 21) and level.shop_room is None:
            # The merchant chamber could not get a walled 9x7 pocket beside
            # the entrance; retry the layout instead of carving through walls.
            return None

        if not self._connected(level, level.start, level.stairs):
            return None

        self._place_torches(rng, level, rooms)
        self._furnish_shapes(rng, level)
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
        # Dwarven city dressing (carpets, statues, broken walls, library) and
        # the tall vegetation used by the stealth rule.
        self._place_dwarven_city(rng, level, start_room, stairs_room)
        self._place_vegetation(rng, level, start_room, stairs_room)
        if zone.key == "sewers" and not boss_key:
            self._place_sewer_corridor_grass(level)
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
        # A corridor or orphan route may still have run along a room side.
        # Seal any opening wider than a real two-lane corridor mouth, so each
        # room keeps a continuous masonry ring around its whole perimeter.
        self._repair_room_rings(level)
        # Doorways come from several systems (corridor pinches, the merchant
        # room, the diamond vault).  Any leaf that ended up without masonry
        # jambs becomes an open archway, so no door ever stands free in the
        # open with a frame that looks turned 90 degrees.
        self._reframe_doors(level)
        level.update_fov(level.start[0], level.start[1], radius=10, force=True)
        return level

    # ------------------------------------------------------------------
    @staticmethod
    def _arena_slot(start: Room, w: int, h: int) -> Room | None:
        """Reserved boss-hall footprint in the corner farthest from the start."""
        if w > WIDTH - 6 or h > HEIGHT - 6:
            return None
        corners = ((2, 2), (WIDTH - w - 3, 2),
                   (2, HEIGHT - h - 3), (WIDTH - w - 3, HEIGHT - h - 3))
        best: tuple[float, Room] | None = None
        for x, y in corners:
            slot = Room(x, y, w, h)
            if DungeonGenerator._overlaps(slot, start, margin=2):
                continue
            dist = (abs(slot.center[0] - start.center[0]) +
                    abs(slot.center[1] - start.center[1]))
            if best is None or dist > best[0]:
                best = (dist, slot)
        return best[1] if best is not None else None

    @staticmethod
    def _shop_slot(start: Room) -> Room | None:
        """Reserved 9x7 walled pocket beside the entrance room.

        The merchant chamber is carved late, so the room packer has to keep
        this rectangle (plus its masonry ring) free.  One side of the entrance
        always fits; the pocket sits exactly one wall tile away from it.
        """
        w, h = 9, 7
        mid_x, mid_y = start.center
        y = min(max(mid_y - h // 2, 2), HEIGHT - h - 3)
        right_x = start.x + start.w + 1
        if right_x + w <= WIDTH - 2:
            return Room(right_x, y, w, h)
        left_x = start.x - 1 - w
        if left_x >= 2:
            return Room(left_x, y, w, h)
        x = min(max(mid_x - w // 2, 2), WIDTH - w - 3)
        below_y = start.y + start.h + 1
        if below_y + h <= HEIGHT - 2:
            return Room(x, below_y, w, h)
        above_y = start.y - 1 - h
        if above_y >= 2:
            return Room(x, above_y, w, h)
        return None

    def _carve_rooms(self, rng: random.Random, tiles, target: int,
                     scale: float = 1.0, open_halls: bool = False,
                     boss: bool = False, compact: float = 1.0,
                     reserve_shop: bool = False,
                     reserve_arena: tuple[int, int] | None = None,
                     profile=None) -> list[Room]:
        """Carve ``target`` rooms; ``compact`` shrinks them to fit the count."""
        rooms: list[Room] = []
        reserved: list[Room] = []
        w_low, w_high = profile.room_w if profile is not None else (5, 7)
        h_low, h_high = profile.room_h if profile is not None else (5, 6)

        def place(candidate: Room, margin: int) -> bool:
            if any(self._overlaps(candidate, other, margin=margin)
                   for other in rooms + reserved):
                return False
            for ty in range(candidate.y, candidate.y + candidate.h):
                for tx in range(candidate.x, candidate.x + candidate.w):
                    tiles[ty][tx] = FLOOR
            rooms.append(candidate)
            if len(rooms) == 1:
                if reserve_shop:
                    slot = self._shop_slot(candidate)
                    if slot is not None:
                        reserved.append(slot)
                if reserve_arena is not None:
                    aw, ah = reserve_arena
                    slot = self._arena_slot(candidate, aw, ah)
                    if slot is not None:
                        reserved.append(slot)
            return True

        def grid_fill(fw: int, fh: int) -> None:
            # Systematic packing (5x5 + 1-tile masonry gap) for a hard
            # room minimum: a dense grid still fits every target room, even
            # with the reserved shop pocket, when random packing fragments.
            for step_x, step_y in ((fw + 1, fh + 1), (1, 1)):
                if len(rooms) >= target:
                    return
                for y in range(2, HEIGHT - fh - 2, step_y):
                    if len(rooms) >= target:
                        return
                    for x in range(2, WIDTH - fw - 2, step_x):
                        if len(rooms) >= target:
                            return
                        place(Room(x, y, fw, fh), 1)

        # Final compact stage: pure systematic packing at the working minimum.
        if compact <= 0.5:
            grid_fill(5, 5)
            return rooms

        attempts = target * (80 if reserve_shop or reserve_arena else 40)
        while attempts > 0 and len(rooms) < target:
            attempts -= 1
            # Reference maps are wall-heavy: ordinary rooms are compact
            # (5-7 x 5-6).  A boss floor uses the same small rooms and grows
            # only its arena later via _expand_arena / _enforce_room_min.
            w = int(rng.randint(w_low, w_high) * scale)
            h = int(rng.randint(h_low, h_high) * scale)
            if open_halls:
                # Prison halls stay a little wider than sewer tunnels.
                w = max(w, 6)
                h = max(h, 5)
            # Packed floors keep every room at the 5x5 working minimum:
            # water, lava, traps and props all need the inner ring.
            w = max(5, int(round(w * compact)))
            h = max(5, int(round(h * compact)))
            w = max(4, min(w, WIDTH - 6))
            h = max(4, min(h, HEIGHT - 6))
            x = rng.randint(2, WIDTH - w - 3)
            y = rng.randint(2, HEIGHT - h - 3)
            candidate = Room(x, y, w, h)
            margin = 2 if compact >= 0.99 else 1
            if any(self._overlaps(candidate, other, margin=margin)
                   for other in rooms + reserved):
                continue
            place(candidate, margin)
        if len(rooms) < target:
            # Random packing fragmented the free space before the target was
            # reached: finish with the systematic grid fill.
            fw = max(5, min(int(round(w_low * compact)), 7))
            fh = max(5, min(int(round(h_low * compact)), 7))
            grid_fill(fw, fh)
            if len(rooms) < target:
                grid_fill(5, 5)
        return rooms

    @staticmethod
    def _overlaps(a: Room, b: Room, margin: int = 0) -> bool:
        return not (a.x + a.w + margin <= b.x or b.x + b.w + margin <= a.x or
                    a.y + a.h + margin <= b.y or b.y + b.h + margin <= a.y)

    def _carve_corridor(self, rng: random.Random, tiles, a: tuple[int, int],
                        b: tuple[int, int], rooms: list[Room] | None = None) -> None:
        """Carve a walled corridor between two room centres.

        With ``rooms`` given, the route is planned on the tile grid: open
        floor is free, plain masonry costs one step, and a room's own wall
        ring costs a lot.  That makes corridors tunnel through masonry in a
        single narrow passage rather than cutting long openings along a room
        side or carving across another chamber.  The corridor is widened to
        two lanes wherever there is safe masonry for it, so walls stay whole
        and every doorway keeps real jambs.  Without ``rooms`` (the merchant
        fallback) the old L-shaped two-lane cut is kept.
        """
        flip = rng.random() < 0.5
        if rooms is None:
            (x1, y1), (x2, y2) = a, b
            if flip:
                self._hline(tiles, x1, x2, y1)
                self._vline(tiles, y1, y2, x2)
            else:
                self._vline(tiles, y1, y2, x1)
                self._hline(tiles, x1, x2, y2)
            return
        path = self._route_corridor(tiles, a, b, rooms)
        if not path:
            (x1, y1), (x2, y2) = a, b
            if flip:
                self._hline(tiles, x1, x2, y1)
                self._vline(tiles, y1, y2, x2)
            else:
                self._vline(tiles, y1, y2, x1)
                self._hline(tiles, x1, x2, y2)
            return
        # One-tile wall ring around each room: never shave a long opening
        # along it, and never widen a corridor into it.
        ring: set[tuple[int, int]] = set()
        inside: set[tuple[int, int]] = set()
        for room in rooms:
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    inside.add((tx, ty))
            for tx in range(room.x - 1, room.x + room.w + 1):
                ring.add((tx, room.y - 1))
                ring.add((tx, room.y + room.h))
            for ty in range(room.y, room.y + room.h):
                ring.add((room.x - 1, ty))
                ring.add((room.x + room.w, ty))
        ring -= inside
        for tx, ty in path:
            if tiles[ty][tx] == WALL:
                tiles[ty][tx] = FLOOR
        self._shorten_corridor(tiles, path, inside, ring)

    @staticmethod
    def _shorten_corridor(tiles, path, inside: set[tuple[int, int]],
                          ring: set[tuple[int, int]]) -> None:
        """Shorten the narrow part of a corridor by 1/3 (rounded down).

        The route itself is carved whole first, so connectivity never breaks.
        The removed third of each outside-room stretch is then opened up into
        a wide (three-tile) vestibule at the corridor ends: the long one-tile
        tunnel shrinks to ``length - length // 3`` tiles and more of the floor
        becomes open space.  Room wall rings stay untouched, so door jambs and
        the one-tile corridor mouths keep their masonry.
        """
        spans: list[tuple[int, int]] = []
        index = 0
        while index < len(path):
            if path[index] in inside:
                index += 1
                continue
            start = index
            while index < len(path) and path[index] not in inside:
                index += 1
            spans.append((start, index))
        for start, end in spans:
            length = end - start
            if length < 4:
                continue
            target = shorten_corridor_length(length)
            excess = length - target
            if excess <= 0:
                continue
            # Remove tiles from both ends of the corridor, staying one tile
            # away from the room mouth so the ring wall stays intact.
            indices: list[int] = []
            half = excess // 2
            for k in range(half):
                candidate = start + 1 + k
                if candidate < end - 1:
                    indices.append(candidate)
            for k in range(excess - half):
                candidate = end - 2 - k
                if candidate > start and candidate not in indices:
                    indices.append(candidate)
            for position in indices:
                cx, cy = path[position]
                prev = path[position - 1] if position > 0 else (cx, cy)
                nxt = path[position + 1] if position + 1 < len(path) else (cx, cy)
                # A stretch running along X is widened in Y and vice versa.
                if prev[1] == nxt[1] and prev[0] != nxt[0]:
                    offsets = ((0, -1), (0, 1))
                elif prev[0] == nxt[0] and prev[1] != nxt[1]:
                    offsets = ((-1, 0), (1, 0))
                else:
                    offsets = ((0, -1), (0, 1), (-1, 0), (1, 0))
                for ox, oy in offsets:
                    wx, wy = cx + ox, cy + oy
                    if not (2 <= wx < WIDTH - 2 and 2 <= wy < HEIGHT - 2):
                        continue
                    if (wx, wy) in inside or (wx, wy) in ring:
                        continue
                    if tiles[wy][wx] == WALL:
                        tiles[wy][wx] = FLOOR
        # Reference maps keep corridors narrow (one tile): the room ring
        # stays intact and the floor share stays close to the measured maps.

    @staticmethod
    def _route_corridor(tiles, a: tuple[int, int], b: tuple[int, int],
                        rooms: list[Room]) -> list[tuple[int, int]]:
        """Cheapest 4-neighbour path from ``a`` to ``b`` (see above)."""
        inside: set[tuple[int, int]] = set()
        ring: set[tuple[int, int]] = set()
        for room in rooms:
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    inside.add((tx, ty))
            for tx in range(room.x - 1, room.x + room.w + 1):
                ring.add((tx, room.y - 1))
                ring.add((tx, room.y + room.h))
            for ty in range(room.y, room.y + room.h):
                ring.add((room.x - 1, ty))
                ring.add((room.x + room.w, ty))
        ring -= inside
        start, goal = tuple(a), tuple(b)
        # SPD's special rooms have a single doorway: nobody walks through them.
        shut = {(tx, ty) for room in rooms
                if room.shape == "special" and not room.contains(*start)
                and not room.contains(*goal)
                for ty in range(room.y - 1, room.y + room.h + 1)
                for tx in range(room.x - 1, room.x + room.w + 1)}
        dist = {start: 0}
        prev: dict[tuple[int, int], tuple[int, int]] = {}
        heap = [(abs(start[0] - goal[0]) + abs(start[1] - goal[1]), 0, start)]
        while heap:
            _priority, cost, cell = heapq.heappop(heap)
            if cost != dist.get(cell):
                continue
            if cell == goal:
                break
            cx, cy = cell
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + ox, cy + oy
                if not (1 <= nx < WIDTH - 1 and 1 <= ny < HEIGHT - 1):
                    continue
                nxt = (nx, ny)
                if nxt in shut:
                    step = 60
                elif nxt in inside or tiles[ny][nx] != WALL:
                    step = 1
                elif nxt in ring:
                    step = 25
                else:
                    step = 3
                new_cost = cost + step
                if new_cost < dist.get(nxt, 1 << 30):
                    dist[nxt] = new_cost
                    prev[nxt] = cell
                    # Manhattan distance is an admissible A* heuristic: every
                    # step costs at least one, so the search stays near the
                    # straight line instead of flooding the whole floor.
                    priority = new_cost + abs(nx - goal[0]) + abs(ny - goal[1])
                    heapq.heappush(heap, (priority, new_cost, nxt))
        if goal not in dist:
            return []
        path = [goal]
        while path[-1] != start:
            path.append(prev[path[-1]])
        path.reverse()
        return path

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
                if left and right and not up and not down:
                    # A one-tile corridor already has masonry jambs on both
                    # sides; the leaf can sit straight in it.
                    candidates.append((tx, ty, None))
                    continue
                if up and down and not left and not right:
                    candidates.append((tx, ty, None))
                    continue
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
        for tx, ty, fill in candidates:
            if len(placed) >= wanted:
                break
            # Keep the two doorways apart so they read as landmarks.
            if any(abs(tx - ox) + abs(ty - oy) < 6 for ox, oy in placed):
                continue
            # Closing the second lane must never cut a passage: at a junction
            # that lane may be a branch's only way through.  Prove the floor
            # stays connected from the doorway before keeping the wall.
            before = self._reachable(tiles, (tx, ty))
            if fill is not None:
                fx, fy = fill
                tiles[fy][fx] = WALL  # close the second corridor lane
            tiles[ty][tx] = DOOR      # the remaining lane becomes the doorway
            after = self._reachable(tiles, (tx, ty))
            if any(tiles[y][x] != WALL and (x, y) not in after
                   for x, y in before):
                if fill is not None:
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
    def _doorway_count(tiles) -> int:
        """Number of separate DOOR positions (adjacent leaves count once)."""
        left = {(tx, ty) for ty, row in enumerate(tiles)
                for tx, value in enumerate(row) if value == DOOR}
        count = 0
        while left:
            count += 1
            stack = [left.pop()]
            while stack:
                x, y = stack.pop()
                for neighbour in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if neighbour in left:
                        left.remove(neighbour)
                        stack.append(neighbour)
        return count

    @staticmethod
    def _repair_room_rings(level) -> None:
        """Seal overly wide openings in every room's perimeter wall.

        Rooms may open to a corridor through a one- or two-tile mouth, but a
        long shaved strip would read as a wall-less room.  Any run wider than
        two tiles on one side becomes solid masonry again; ``_connect_orphans``
        later reopens a proper doorway if that seal stranded a pocket.
        """
        for room in level.rooms:
            sides = (
                [(tx, room.y - 1) for tx in range(room.x, room.x + room.w)],
                [(tx, room.y + room.h) for tx in range(room.x, room.x + room.w)],
                [(room.x - 1, ty) for ty in range(room.y, room.y + room.h)],
                [(room.x + room.w, ty) for ty in range(room.y, room.y + room.h)],
            )
            for side in sides:
                run: list[tuple[int, int]] = []
                for tx, ty in side + [(-1, -1)]:
                    is_open = (level.in_bounds(tx, ty)
                               and level.tile(tx, ty) != WALL)
                    if is_open:
                        run.append((tx, ty))
                        continue
                    if len(run) > 2:
                        for rx, ry in run:
                            level.tiles[ry][rx] = WALL
                    run = []

    @staticmethod
    def _reframe_doors(level) -> None:
        """Turn every unanchored door into an open archway.

        A door needs masonry on both sides of its opening, or a partner leaf
        with the frame's jamb on the outer side.  Anything else would stand in
        mid-air with its doorway plane turned away from the wall gap, which is
        exactly the "rotated by 90 degrees" door.  Opening it to FLOOR keeps
        the route walkable and never seals a room.
        """
        solid = (WALL,)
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
                     lush: bool = False, profile=None) -> None:
        # The depth profile decides how many pools a floor gets.  Reference
        # maps show water in every region (sewers 6-7%, prison 5-6%, caves
        # 5-6%, dwarven 4-6%, hell 3%), so the profile can enable pools even
        # in zones whose base config has no water.
        profile_pools = profile.water_pools[1] if profile is not None else 0
        if not zone.has_water and not lush and profile_pools <= 0:
            return
        pools = 0
        if lush:
            max_pools = 8
            chance = 0.95
            size_low, size_high = 14, 40
        elif profile is not None:
            max_pools = max(0, profile.water_pools[1])
            chance = profile.water_chance
            size_low, size_high = profile.water_size
            if max_pools <= 0:
                max_pools = 0
        else:
            max_pools = 3
            chance = 0.45
            size_low, size_high = 10, 26
        for room in rooms:
            if room in (start_room, stairs_room) or room.w < 5 or room.h < 5:
                continue
            if rng.random() > chance:
                continue
            cx = rng.randint(room.x, room.x + room.w - 1)
            cy = rng.randint(room.y, room.y + room.h - 1)
            for _ in range(rng.randint(size_low, size_high)):
                if tiles[cy][cx] == FLOOR:
                    tiles[cy][cx] = WATER
                cx = max(room.x, min(room.x + room.w - 1, cx + rng.choice((-1, 0, 1))))
                cy = max(room.y, min(room.y + room.h - 1, cy + rng.choice((-1, 0, 1))))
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
        # Sewer corridors carry shallow water patches too: corridors are not
        # just dry stone passages between the open rooms.
        if zone.key == "sewers":
            def inside_room(tx: int, ty: int) -> bool:
                return any(room.x <= tx < room.x + room.w
                           and room.y <= ty < room.y + room.h for room in rooms)

            def near_door(tx: int, ty: int) -> bool:
                return any(0 <= ty + oy < HEIGHT and 0 <= tx + ox < WIDTH
                           and tiles[ty + oy][tx + ox] == DOOR
                           for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))

            corridor = [(tx, ty) for ty in range(1, HEIGHT - 1)
                        for tx in range(1, WIDTH - 1)
                        if tiles[ty][tx] == FLOOR
                        and not inside_room(tx, ty)
                        and not near_door(tx, ty)]
            rng.shuffle(corridor)
            placed = 0
            for tx, ty in corridor:
                if placed >= 14:
                    break
                if tiles[ty][tx] != FLOOR or near_door(tx, ty):
                    continue
                tiles[ty][tx] = WATER
                placed += 1
                cx, cy = tx, ty
                for _step in range(rng.randint(1, 3)):
                    ox, oy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
                    nx, ny = cx + ox, cy + oy
                    if not (1 <= nx < WIDTH - 1 and 1 <= ny < HEIGHT - 1):
                        break
                    if tiles[ny][nx] != FLOOR or inside_room(nx, ny) or near_door(nx, ny):
                        break
                    tiles[ny][nx] = WATER
                    placed += 1
                    cx, cy = nx, ny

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
                          avoid: Room | list[Room] | None = None,
                          search_radius: int | None = None,
                          require_cover: bool = False) -> bool:
        """Grow a room to at least ``min_w`` x ``min_h`` tiles.

        Only masonry (or a stray chasm) becomes floor, so no corridor is cut
        and no prop is removed.  The rectangle is updated in place, so every
        later spawn uses the enlarged room.  The grown rectangle keeps at least
        one masonry tile between itself and every room in ``avoid``; the search
        prefers the smallest shift from the old position, so a shop or arena
        grows away from its doorway instead of swallowing the wall gap.
        """
        if room.w >= min_w and room.h >= min_h:
            return True
        avoids = [] if avoid is None else (
            [avoid] if isinstance(avoid, Room) else list(avoid))
        avoids = [other for other in avoids if other is not room]
        width = max(room.w, min_w)
        height = max(room.h, min_h)
        radius = 12 if search_radius is None else search_radius
        candidates: list[tuple[int, int, int, int]] = []
        for ny in range(2, HEIGHT - height - 1):
            for nx in range(2, WIDTH - width - 1):
                dx, dy = nx - room.x, ny - room.y
                if abs(dx) > radius or abs(dy) > radius:
                    continue
                grown = Room(nx, ny, width, height)
                if any(DungeonGenerator._overlaps(grown, other, margin=1)
                       for other in avoids):
                    continue
                covers = int(nx <= room.x and ny <= room.y and
                             nx + width >= room.x + room.w and
                             ny + height >= room.y + room.h)
                # Prefer a rectangle that still contains the old room (so the
                # doorway stays on the same side), then the smallest shift.
                candidates.append((0 if covers else 1,
                                   abs(dx) + abs(dy), nx, ny))
        if not candidates and search_radius is None:
            # Global search (boss halls): the nearest valid pocket anywhere on
            # the map is better than a rectangle that overlaps another room.
            for ny in range(2, HEIGHT - height - 1):
                for nx in range(2, WIDTH - width - 1):
                    grown = Room(nx, ny, width, height)
                    if any(DungeonGenerator._overlaps(grown, other, margin=1)
                           for other in avoids):
                        continue
                    candidates.append((1,
                                       abs(nx - room.x) + abs(ny - room.y),
                                       nx, ny))
        if not candidates:
            return False
        candidates.sort()
        if require_cover and candidates[0][0] != 0:
            return False
        _cover, _shift, x, y = candidates[0]
        for ty in range(y, y + height):
            for tx in range(x, x + width):
                if tiles[ty][tx] in (WALL, CHASM):
                    tiles[ty][tx] = FLOOR
        room.x, room.y, room.w, room.h = x, y, width, height
        return True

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
            for _ in range(rng.randint(110, 160)):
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
                if self._near_stairs(level, (tx + 0.5) * TILE,
                                     (ty + 0.5) * TILE):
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

    @staticmethod
    def _tiles_connected(tiles, start: tuple[int, int], goal: tuple[int, int]) -> bool:
        """BFS on raw tiles: start and goal stay connected after a chasm."""
        blocked = {WALL, PILLAR, RUBBLE, STATUE, CHASM, LAVA}
        if tiles[start[1]][start[0]] in blocked or tiles[goal[1]][goal[0]] in blocked:
            return False
        seen = {start}
        queue = deque([start])
        while queue:
            x, y = queue.popleft()
            if (x, y) == goal:
                return True
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) in seen or not (0 <= ny < len(tiles) and 0 <= nx < len(tiles[0])):
                    continue
                if tiles[ny][nx] in blocked:
                    continue
                seen.add((nx, ny))
                queue.append((nx, ny))
        return False

    @staticmethod
    def _repair_chasm_connectivity(tiles, blob_set: set[tuple[int, int]],
                                   start: tuple[int, int], room: Room,
                                   anchors: set[tuple[int, int]] | None = None) -> bool:
        """Keep a chasm blob, restoring only the tiles needed for a path.

        A corridor can pass through a room, so a blob may cut another room
        off.  Cut-off dry floor pockets inside the blob's own room are
        absorbed into the chasm; otherwise a 0-1 BFS finds the cheapest path
        through blob tiles back to the reachable region and only those tiles
        are restored to floor.  Returns False only if no repair is possible
        (the caller then reverts the blob).
        """
        solid = {WALL, PILLAR, RUBBLE, STATUE, LAVA}
        walkable_blocked = solid | {CHASM}
        anchors = anchors or set()
        while True:
            reached = DungeonGenerator._walkable_reached(tiles, start)
            total = sum(1 for row in tiles for value in row
                        if value not in walkable_blocked)
            if len(reached) == total:
                return True
            unreachable = [
                (tx, ty)
                for ty in range(len(tiles))
                for tx in range(len(tiles[ty]))
                if tiles[ty][tx] not in walkable_blocked
                and (tx, ty) not in reached
            ]
            if all(room.x <= tx < room.x + room.w
                   and room.y <= ty < room.y + room.h
                   and tiles[ty][tx] == FLOOR
                   and (tx, ty) not in anchors
                   for tx, ty in unreachable):
                for tx, ty in unreachable:
                    tiles[ty][tx] = CHASM
                    blob_set.add((tx, ty))
                continue
            dist = {cell: 0 for cell in reached}
            parent: dict[tuple[int, int], tuple[int, int]] = {}
            queue = deque(reached)
            target = None
            while queue:
                cell = queue.popleft()
                if cell not in reached and tiles[cell[1]][cell[0]] != CHASM:
                    target = cell
                    break
                cx, cy = cell
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + ox, cy + oy
                    if not (0 <= ny < len(tiles) and 0 <= nx < len(tiles[0])):
                        continue
                    tile = tiles[ny][nx]
                    if tile in solid:
                        continue
                    if tile == CHASM and (nx, ny) not in blob_set:
                        continue
                    weight = 1 if (nx, ny) in blob_set else 0
                    neighbour = (nx, ny)
                    new_dist = dist[cell] + weight
                    if new_dist >= dist.get(neighbour, 1 << 30):
                        continue
                    dist[neighbour] = new_dist
                    parent[neighbour] = cell
                    if weight == 0:
                        queue.appendleft(neighbour)
                    else:
                        queue.append(neighbour)
            if target is None:
                return False
            current = target
            while current in parent:
                if current in blob_set:
                    tiles[current[1]][current[0]] = FLOOR
                    blob_set.discard(current)
                current = parent[current]

    @staticmethod
    def _walkable_reached(tiles, start: tuple[int, int]) -> set[tuple[int, int]]:
        """BFS over every non-solid tile reachable from ``start``."""
        blocked = {WALL, PILLAR, RUBBLE, STATUE, CHASM, LAVA}
        if tiles[start[1]][start[0]] in blocked:
            return set()
        seen = {start}
        queue = deque([start])
        while queue:
            x, y = queue.popleft()
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) in seen or not (0 <= ny < len(tiles) and 0 <= nx < len(tiles[0])):
                    continue
                if tiles[ny][nx] in blocked:
                    continue
                seen.add((nx, ny))
                queue.append((nx, ny))
        return seen

    @staticmethod
    def _all_walkable_connected(tiles, start: tuple[int, int]) -> bool:
        """True when every walkable tile is reachable from ``start``.

        A chasm blob must never cut a room corner into a sealed pocket, or
        loot placed there later would be unreachable.
        """
        blocked = {WALL, PILLAR, RUBBLE, STATUE, CHASM, LAVA}
        if tiles[start[1]][start[0]] in blocked:
            return False
        total = sum(1 for row in tiles for value in row if value not in blocked)
        seen = DungeonGenerator._walkable_reached(tiles, start)
        return len(seen) == total

    @staticmethod
    def _grow_chasm_blob(rng: random.Random, tiles, room: Room,
                         desired: int,
                         anchors: set[tuple[int, int]] | None = None) -> list[tuple[int, int]]:
        """Grow one contiguous chasm blob inside a room.

        Only dry floor is consumed (existing water pools, doors and stairs
        stay intact).  The blob grows like a randomized flood fill, which
        gives compact lakes of holes instead of scattered single tiles.  A
        cut-off pocket inside the same room is absorbed by the caller.
        """
        x0, y0 = room.x, room.y
        x1, y1 = room.x + room.w - 1, room.y + room.h - 1
        if x1 < x0 or y1 < y0:
            return []
        anchors = anchors or set()
        start = None
        for _ in range(8):
            tx = rng.randint(x0, x1)
            ty = rng.randint(y0, y1)
            if tiles[ty][tx] == FLOOR and (tx, ty) not in anchors:
                start = (tx, ty)
                break
        if start is None:
            pooled = [(tx, ty) for ty in range(y0, y1 + 1)
                      for tx in range(x0, x1 + 1)
                      if tiles[ty][tx] == FLOOR and (tx, ty) not in anchors]
            if not pooled:
                return []
            start = rng.choice(pooled)
        blob = [start]
        blob_set = {start}
        queued = {start}
        frontier: list[tuple[int, int]] = []

        def queue_neighbours(cell: tuple[int, int]) -> None:
            cx, cy = cell
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + ox, cy + oy
                if not (x0 <= nx <= x1 and y0 <= ny <= y1):
                    continue
                if (nx, ny) in queued or (nx, ny) in anchors or tiles[ny][nx] != FLOOR:
                    continue
                queued.add((nx, ny))
                frontier.append((nx, ny))

        queue_neighbours(start)
        while len(blob) < desired and frontier:
            cell = frontier.pop(rng.randrange(len(frontier)))
            if cell in blob_set:
                continue
            blob.append(cell)
            blob_set.add(cell)
            queue_neighbours(cell)
        return blob

    def _place_chasms(self, rng: random.Random, tiles, rooms: list[Room], zone,
                      start_room: Room, stairs_room: Room, profile=None) -> None:
        """Carve contiguous chasms until the measured regional share is met.

        The target tile count comes from the depth profile's ``measured``
        CHASM percentage (``WIDTH * HEIGHT * pct / 100``), so every depth
        follows its own depth_01-depth_25 reference share.  Blobs are placed
        across different rooms in a shuffled cycle and every committed blob
        is checked with ``_all_walkable_connected``: a chasm may never seal
        off a walkable pocket, a door or the stairs.
        """
        if profile is not None:
            low, high = profile.chasm_blobs
            size_low, size_high = profile.chasm_size
            pct = (float(profile.measured.get("CHASM", 0.0))
                   * getattr(profile, "chasm_scale", 1.0))
            # Late special-room solidification (_solidify_room) turns some
            # chasm tiles back into floor, so target a little higher to keep
            # the finished floor at the measured regional share.
            pct *= 1.18
        else:
            low, high = self.CHASM_BLOBS.get(zone.key, (1, 2))
            size_low, size_high = 2, 4
            pct = 3.0 if zone.key != "final" else 0.0
        if high <= 0 or pct <= 0.0:
            return
        candidates = [room for room in rooms
                      if room is not start_room and room is not stairs_room
                      and room.w >= 5 and room.h >= 5]
        if not candidates:
            return
        # Every ordinary room keeps one dry floor anchor (its centre), so a
        # room can never become an all-chasm void with no walkable tile.
        anchors: set[tuple[int, int]] = set()
        for room in candidates:
            cx, cy = room.center
            if tiles[cy][cx] == FLOOR:
                anchors.add((cx, cy))
            else:
                for ty in range(room.y, room.y + room.h):
                    for tx in range(room.x, room.x + room.w):
                        if tiles[ty][tx] == FLOOR:
                            anchors.add((tx, ty))
                            break
                    else:
                        continue
                    break
        map_area = sum(len(row) for row in tiles)
        # The pits of the chasm shapes already count towards the share.
        target = int(round(map_area * pct / 100.0)) - sum(row.count(CHASM) for row in tiles)
        if target <= 0:
            return
        avg = (size_low + size_high) / 2.0
        blobs = max(low, min(high, int(round(target / max(1.0, avg)))))
        remaining = target
        order: list[Room] = []
        attempts = 0
        # A blob that seals something off is put back: do not try for ever.
        max_attempts = blobs + 14
        while remaining > 0 and attempts < max_attempts:
            attempts += 1
            if not order:
                order = list(candidates)
                rng.shuffle(order)
            room = order.pop()
            desired = rng.randint(size_low, size_high)
            desired = min(desired, remaining)
            blob = self._grow_chasm_blob(rng, tiles, room, desired, anchors)
            if not blob:
                continue
            blob_set = set(blob)
            for tx, ty in blob_set:
                tiles[ty][tx] = CHASM
            # A chasm blob must never seal off a walkable pocket: loot and
            # stairs behind a ring of holes would be unreachable.  Only the
            # minimal bridge tiles are restored; the rest of the blob stays.
            if not self._repair_chasm_connectivity(
                    tiles, blob_set, start_room.center, room, anchors):
                for tx, ty in blob_set:
                    tiles[ty][tx] = FLOOR
                continue
            remaining -= len(blob_set)

    # ------------------------------------------------------------------
    # Diamond vault
    # ------------------------------------------------------------------
    def _free_room_spot(self, rooms: list[Room], w: int, h: int,
                        anchor: tuple[int, int],
                        level: Level | None = None) -> Room | None:
        """Nearest free walled pocket for a sealed side chamber."""
        best: tuple[float, Room] | None = None
        for oy in range(2, HEIGHT - h - 2):
            for ox in range(2, WIDTH - w - 2):
                candidate = Room(ox, oy, w, h)
                if any(self._overlaps(candidate, other, margin=1)
                       for other in rooms):
                    continue
                if level is not None:
                    ring = []
                    for tx in range(candidate.x - 1, candidate.x + w + 1):
                        ring.append((tx, candidate.y - 1))
                        ring.append((tx, candidate.y + h))
                    for ty in range(candidate.y, candidate.y + h):
                        ring.append((candidate.x - 1, ty))
                        ring.append((candidate.x + w, ty))
                    if any(level.tile(tx, ty) != WALL for tx, ty in ring):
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
        # Sparse-door budget: two dungeon doorways + the vault door + the
        # merchant door on shop floors.  A floor that already carries three
        # doorways skips the diamond vault, so the fifth door never appears.
        if DungeonGenerator._doorway_count(level.tiles) >= 3:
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
                if any(self._overlaps(candidate, other, margin=1)
                       for other in level.rooms):
                    continue
                if level.floor in (6, 11, 16, 21):
                    slot = self._shop_slot(start)
                    if slot is not None and self._overlaps(candidate, slot, margin=1):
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
                # The vault must be surrounded by real masonry on every side
                # (the seam included): a corridor that already touched its
                # footprint would leave an open, wall-less room.  Only then is
                # the seam tile converted into the hinged door.
                ring = []
                for tx in range(candidate.x - 1, candidate.x + w + 1):
                    ring.append((tx, candidate.y - 1))
                    ring.append((tx, candidate.y + h))
                for ty in range(candidate.y, candidate.y + h):
                    ring.append((candidate.x - 1, ty))
                    ring.append((candidate.x + w, ty))
                if any(level.tile(tx, ty) != WALL for tx, ty in ring):
                    continue
                options.append((w * h, candidate, door, seam))
        if not options:
            room = self._free_room_spot(level.rooms, 6, 5, anchor, level=level)
            if room is None:
                return
            if level.floor in (6, 11, 16, 21):
                slot = self._shop_slot(start)
                if slot is not None and self._overlaps(room, slot, margin=1):
                    return
            door_spot = None
        else:
            options.sort(key=lambda entry: -entry[0])
            _area, room, door_spot, _seam = options[0]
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
        # Richer than the floor-key chest: premium healing, a ward and a
        # deep-tier gear piece.  The Scroll of Upgrade and the Potion of
        # Strength never spawn in this (or any) chest: they are ground-only.
        table = GEAR_POOLS.get(level.zone.key, GEAR_POOLS["sewers"])
        loot = ["greater_heal", "ring_ward" if rng.random() < 0.5 else "holy_water",
                gear_drop(rng.choice(table), rng, level.floor)]
        # One vault in three holds a wand in place of the gear piece (SPD's
        # crystal vault: wand, ring or artifact).  Its own stream keeps the
        # rest of the floor as it was.
        wand_rng = random.Random(derive_seed(level.seed + 7340611, level.floor))
        if wand_rng.random() < VAULT_CHANCE:
            loot[-1] = roll_wand(wand_rng)
        # SPD diamond/locked chest: never a normal Mimic; depth > 1 gives a
        # 1/10 Golden Mimic.
        golden = self._roll_locked_mimic(
            random.Random(derive_seed(level.seed + 5099341,
                                      len(level.chests) + 1)), level)
        chest = Chest(x=chest_spot[0], y=chest_spot[1], loot=loot,
                      gold=max(80, rng.randint(55, 95) * max(1, level.floor // 3)),
                      locked=False, diamond_locked=True, generated=True,
                      mimic=golden, golden_mimic=golden)
        level.chests.append(chest)
        level.diamond_chest_index = len(level.chests) - 1

        # _ensure_room_keys places the diamond key in a bone heap in another
        # room, so it never sits inside the locked vault.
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
    @staticmethod
    def _initial_fov_tiles(level: Level, radius: int = 10) -> set[tuple[int, int]]:
        """The hero's opening FOV/LOS set, before any floor spawn happens."""
        cx, cy = int(level.start[0] // TILE), int(level.start[1] // TILE)
        tiles: set[tuple[int, int]] = set()
        for ty in range(cy - radius, cy + radius + 1):
            for tx in range(cx - radius, cx + radius + 1):
                if not level.in_bounds(tx, ty):
                    continue
                if (tx - cx) ** 2 + (ty - cy) ** 2 > radius * radius:
                    continue
                if level._los_tiles(cx, cy, tx, ty):
                    tiles.add((tx, ty))
        return tiles

    @staticmethod
    def _spawn_overlap(level: Level, px: float, py: float,
                       gap: float = 22.0) -> bool:
        """True when another living entity already stands at the spot."""
        return any(getattr(entity, "alive", True)
                   and math.hypot(entity.x - px, entity.y - py) < gap
                   for entity in level.entities)

    def _outside_fov_floor_spot(self, level: Level, rng: random.Random,
                                fov_tiles: set[tuple[int, int]],
                                excluded: set[tuple[int, int]] | None = None
                                ) -> tuple[float, float] | None:
        """Any legal walkable floor tile outside the opening FOV."""
        excluded = excluded or set()
        candidates: list[tuple[float, float]] = []
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                if (tx, ty) in fov_tiles or (tx, ty) in excluded or level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in level.solid_props or (tx, ty) in level.torch_tiles:
                    continue
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 <= (5 * TILE) ** 2:
                    continue
                if not level.can_stand(px, py, 11):
                    continue
                if self._near_stairs(level, px, py) or self._near_door(level, tx, ty, 1):
                    continue
                if self._spawn_overlap(level, px, py):
                    continue
                candidates.append((px, py))
        if not candidates:
            return None
        # Deterministic fallback pick: does not consume the shared RNG stream.
        return candidates[(level.next_uid * 7 + level.floor * 13) % len(candidates)]

    def _populate(self, level: Level, rng: random.Random, floor: int, zone,
                  start_room: Room, stairs_room: Room, arena_room: Room) -> None:
        boss_key = boss_for(floor)
        if boss_key:
            # Boss halls host the boss alone: no ordinary escort, patrol or
            # summonable helper is generated on a boss/miniboss floor.
            return
        diag = getattr(level, "spawn_diag", None)
        if diag is None:
            diag = {}
            level.spawn_diag = diag
        for key in ("standard_spawns", "outside_fov", "in_fov",
                    "rejected_in_fov", "retries", "fallback", "small_floor"):
            diag.setdefault(key, 0)
        fov_tiles = self._initial_fov_tiles(level)
        diag["initial_fov_tiles"] = len(fov_tiles)
        # Baseline: what SPD puts on this depth, a fifth of it as corridor
        # patrols.  ENEMY_MULTIPLIER
        # scales the whole non-boss budget; probabilistic rounding keeps the
        # long-run mean exact (like loot_scaled_amount).  The floor-local
        # spawn multiplier (Scroll of Rage: 1.2x) applies afterwards.
        base_total = spd_reference(SPD_MOBS, floor)
        base_patrol = base_total / 5.0
        level.baseline_enemy_count = int(round(base_total))
        scaled_total = loot_scaled_amount(base_total, rng, ENEMY_MULTIPLIER)
        scaled_total = level.scaled_spawn_budget(scaled_total)
        level.target_enemy_count = int(scaled_total)
        patrol_count = (max(1, int(round(scaled_total * base_patrol / base_total)))
                        if scaled_total > 0 else 0)
        count = max(0, scaled_total - patrol_count)
        # Special enemies are scaled by their own multiplier, never by the
        # room count: elite and rare-variant rolls use these chances.
        elite_chance = scaled_elite_chance()
        rare_chance = scaled_rare_chance()

        # The up-stairs chamber is a refuge: nothing is ever spawned inside it
        # and (see the engine) nothing may follow the hero into it.
        spawn_rooms = [r for r in level.rooms
                       if r is not start_room and r is not stairs_room
                       and r is not level.shop_room]
        if not spawn_rooms:
            spawn_rooms = [r for r in level.rooms if r is not start_room
                           and r is not level.shop_room] or level.rooms
        # The fallback spawn must also respect the up-stairs refuge: it may
        # never drop a monster into the start or stairs chamber.
        refuge_tiles = {
            (tx, ty)
            for room in (start_room, stairs_room)
            for ty in range(room.y, room.y + room.h)
            for tx in range(room.x, room.x + room.w)
        }

        golems_per_room: dict[int, int] = {}
        for _ in range(count):
            room = rng.choice(spawn_rooms)
            placed = False
            for _try in range(30):
                tx = rng.randint(room.x + 1, room.x + room.w - 2)
                ty = rng.randint(room.y + 1, room.y + room.h - 2)
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                spot = level.snap_to_floor(px, py, 11) if level.can_stand(px, py, 11) \
                    else None
                if spot is None:
                    continue
                px, py = spot
                tx, ty = int(px // TILE), int(py // TILE)
                # Standard spawns never land inside the hero's opening FOV/LOS.
                if (tx, ty) in fov_tiles:
                    diag["rejected_in_fov"] += 1
                    diag["retries"] += 1
                    continue
                if self._spawn_overlap(level, px, py):
                    diag["retries"] += 1
                    continue
                if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 <= (5 * TILE) ** 2:
                    continue
                key = parity.weighted_monster_key(rng, floor)
                if key == "golem" and golems_per_room.get(id(room), 0) >= 1:
                    # At most one stone golem per room.
                    continue
                monster = make_monster(key, px, py, floor, elite=rng.random() < elite_chance)
                if key == "golem":
                    golems_per_room[id(room)] = golems_per_room.get(id(room), 0) + 1
                # Per-monster RNG keeps the shared generation stream unchanged,
                # so seeds and layouts stay exactly as they were.
                maybe_rare_variant(monster,
                                   random.Random((level.seed or 0) * 1_000_003
                                                 + level.next_uid),
                                   chance=rare_chance)
                monster.home = (px, py)
                monster.z = 0.0
                monster.uid = level.next_uid
                level.next_uid += 1
                level.entities.append(monster)
                diag["outside_fov"] += 1
                placed = True
                break
            if not placed:
                # Retry once on any legal floor tile outside the FOV.  On a
                # tiny floor with no such tile, record a diagnostic and skip;
                # never relax the guard to an in-FOV tile.
                spot = self._outside_fov_floor_spot(level, rng, fov_tiles,
                                                   refuge_tiles)
                if spot is None:
                    diag["small_floor"] += 1
                    continue
                px, py = spot
                key = parity.weighted_monster_key(rng, floor)
                if key == "golem" and golems_per_room.get(id(room), 0) >= 1:
                    key = parity.weighted_monster_key(rng, floor)
                monster = make_monster(key, px, py, floor, elite=rng.random() < elite_chance)
                if key == "golem":
                    golems_per_room[id(room)] = golems_per_room.get(id(room), 0) + 1
                maybe_rare_variant(monster,
                                   random.Random((level.seed or 0) * 1_000_003
                                                 + level.next_uid),
                                   chance=rare_chance)
                monster.home = (px, py)
                monster.z = 0.0
                monster.uid = level.next_uid
                level.next_uid += 1
                level.entities.append(monster)
                diag["fallback"] += 1
                diag["outside_fov"] += 1
        # Patrol spread: some monsters start on corridor / open floor tiles
        # outside the rooms, so the floor never reads as room-only clusters.
        # A dedicated RNG stream keeps the room spawns and layout untouched.
        if not boss_key and count > 0:
            patrol_rng = random.Random(derive_seed(self.seed, floor) ^ 0x9A7B01)
            room_tiles = {(tx, ty) for room in level.rooms
                          for ty in range(room.y, room.y + room.h)
                          for tx in range(room.x, room.x + room.w)}
            start_tile = _tile_of_obj(level.start)
            corridor_spots = []
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    if (tx, ty) in room_tiles:
                        continue
                    if level.tile(tx, ty) != FLOOR:
                        continue
                    if (tx, ty) in level.torch_tiles or (tx, ty) in fov_tiles:
                        continue
                    px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                    if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 <= (5 * TILE) ** 2:
                        continue
                    if self._near_stairs(level, px, py):
                        continue
                    if self._near_door(level, tx, ty, 1):
                        continue
                    if not level.can_stand(px, py, 11):
                        continue
                    corridor_spots.append((tx, ty))
            placed = 0

            def place_patrol(tx: int, ty: int) -> bool:
                nonlocal placed
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not level.can_stand(px, py, 11):
                    return False
                if any(getattr(e, "is_player", False) is False
                       and abs(e.x - px) < TILE and abs(e.y - py) < TILE
                       for e in level.entities if getattr(e, "team", "") == "enemy"):
                    return False
                if (tx, ty) in fov_tiles:
                    diag["rejected_in_fov"] += 1
                    return False
                if self._spawn_overlap(level, px, py):
                    diag["retries"] += 1
                    return False
                key = parity.weighted_monster_key(patrol_rng, floor)
                monster = make_monster(key, px, py, floor,
                                       elite=patrol_rng.random() < elite_chance)
                maybe_rare_variant(monster,
                                   random.Random((level.seed or 0) * 1_000_003
                                                 + level.next_uid),
                                   chance=rare_chance)
                monster.home = (px, py)
                monster.z = 0.0
                monster.uid = level.next_uid
                level.next_uid += 1
                level.entities.append(monster)
                diag["outside_fov"] += 1
                placed += 1
                return True

            # Corridor/open-tile patrols first; when a dense layout
            # leaves too few corridor tiles, the same patrol budget continues
            # on free room floor tiles (still outside the opening FOV, never
            # in the start/stairs refuge) so the enemy budget is kept.
            patrol_rng.shuffle(corridor_spots)
            for tx, ty in corridor_spots:
                if placed >= patrol_count:
                    break
                place_patrol(tx, ty)
            if placed < patrol_count:
                room_spots: list[tuple[int, int]] = []
                for room in spawn_rooms:
                    for ty in range(room.y + 1, room.y + room.h - 1):
                        for tx in range(room.x + 1, room.x + room.w - 1):
                            if (tx, ty) in refuge_tiles or (tx, ty) in fov_tiles:
                                continue
                            if level.tile(tx, ty) != FLOOR:
                                continue
                            if ((tx, ty) in level.torch_tiles
                                    or (tx, ty) in level.solid_props):
                                continue
                            px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                            if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 <= (5 * TILE) ** 2:
                                continue
                            if self._near_stairs(level, px, py) or self._near_door(level, tx, ty, 1):
                                continue
                            room_spots.append((tx, ty))
                patrol_rng.shuffle(room_spots)
                for tx, ty in room_spots:
                    if placed >= patrol_count:
                        break
                    place_patrol(tx, ty)
        diag["standard_spawns"] = int(diag.get("outside_fov", 0)) + int(diag.get("in_fov", 0))

    def _place_boss(self, level: Level, boss_key: str, room: Room, floor: int,
                    spot_tile: tuple[int, int] | None = None,
                    keep_tiles: bool = False) -> None:
        """Spawn the floor's boss in ``room`` and lock the descent behind it."""
        if boss_key == "dm300":
            # Floor 15: DM-300 is NOT instantiated at floor build time.  The
            # four blue crystals exist first; the engine spawns the boss
            # opposite the hero only after a crystal enters FOV/LOS.
            level.exit_locked = True
            level.boss = None
            level.deferred_boss_key = "dm300"
            level.boss_encounter_started = False
            return
        cx, cy = room.center
        bx, by = (cx + 0.5) * TILE, (cy + 0.5) * TILE
        boss = spawn_boss(boss_key, bx, by, floor)
        spot = None
        if spot_tile is not None:
            tx, ty = spot_tile
            px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if level.can_stand(px, py, boss.radius):
                spot = (px, py)
            else:
                # Reference floors never reshape the fixed terrain: use the
                # nearest standing spot instead of clearing tiles.
                spot = _nearest_reference_spot(level, tx, ty, boss.radius)
        # Bosses are big: prefer the free 5x5 patch nearest the room centre,
        # then a plain snap, and only then keep the centre as a last resort, so
        # a pillar or wall can never swallow the boss and lock the descent.
        if spot is None:
            spot = self._free_boss_spot(level, room, boss.radius)
        if spot is None and not keep_tiles:
            # No clean 5x5 patch: clear the rubble and columns around the
            # room centre so the boss always has solid footing.
            tx, ty = room.center
            for ox in range(-2, 3):
                for oy in range(-2, 3):
                    nx, ny = tx + ox, ty + oy
                    if level.in_bounds(nx, ny) and \
                            level.tile(nx, ny) in (RUBBLE, PILLAR, STATUE):
                        level.tiles[ny][nx] = FLOOR
            spot = ((tx + 0.5) * TILE, (ty + 0.5) * TILE)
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
        # Strict zero-trap rule: Goo (5), DM-300 (15) and the Dwarf King (20)
        # boss floors never generate traps at all.
        from game.data.zones import boss_floor_has_no_traps
        if boss_floor_has_no_traps(floor):
            level.sanitize_traps()
            return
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
            # A boss hall is fought on ground the generator keeps clear; if
            # no room is left, the fallback below still guarantees one safe
            # FLOOR trap on the floor.
            candidates = []
        elif not candidates:
            candidates = list(level.rooms)
        # Traps stay rare: at most two plates per room, at least two tiles
        # apart, and the whole floor grows from 3 towards 6 instead of 9.
        count = 2 if len(candidates) == 1 else max(3, 2 + floor // 6)

        def traps_in(room: Room) -> int:
            return sum(1 for trap in level.traps
                       if room.contains(int(trap.x // TILE), int(trap.y // TILE)))

        if candidates:
            for _ in range(count):
                for _try in range(40):
                    room = rng.choice(candidates)
                    if traps_in(room) >= 2:
                        continue
                    tx = rng.randint(room.x + 1, room.x + room.w - 2)
                    ty = rng.randint(room.y + 1, room.y + room.h - 2)
                    if level.tile(tx, ty) != FLOOR:
                        continue
                    if (tx, ty) in level.torch_tiles:
                        continue
                    px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                    if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 < (4 * TILE) ** 2:
                        continue
                    if self._near_stairs(level, px, py):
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
        if not level.traps:
            # At least one safe FLOOR mechanism on every floor, even when
            # water flooded every candidate room of a boss level.
            fallback = [room for room in level.rooms
                        if room is not level.shop_room] or list(level.rooms)
            for _try in range(120):
                room = rng.choice(fallback)
                tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
                ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
                if level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 < (4 * TILE) ** 2:
                    continue
                if self._near_stairs(level, px, py):
                    continue
                key = weighted_trap_key(rng, floor)
                data = TRAP_TYPES[key]
                level.traps.append(Trap(px, py, key, data.name, data.dice,
                                        data.save_dc, data.damage_type,
                                        data.status_key, effect=data.effect))
                break

    def _place_loot(self, level: Level, rng: random.Random, zone, start_room: Room) -> None:
        """SPD 3.3.8 parity floor loot.

        ``RegularLevel.createItems`` drops 3 / 4 / 5 items (60 / 30 / 10%).
        Each item is drawn from the SPD category deck (potion / scroll / food /
        gear).  The healer draught replacement, the two guaranteed meals and
        the one gear piece per floor keep the SBD hunger and gear rules alive;
        the limited drops (3 Scrolls of Upgrade, 2 Potions of Strength and 1
        Scroll of Remove Curse per region) are enforced afterwards in
        ``_enforce_spd_parity``.
        """
        # The merchant chamber is counter space, not a treasure room: no loose
        # loot, food, potion, key or strength draught may spawn inside it.
        loot_rooms = [room for room in level.rooms if room is not level.shop_room]
        if not loot_rooms:
            loot_rooms = list(level.rooms)
        gear = GEAR_POOLS.get(zone.key, GEAR_POOLS["sewers"])
        # Loot is scaled by LOOT_MULTIPLIER on its own deterministic stream,
        # independent of the room count.  The stream is replayed by
        # _floor_loot_deck, so the category deck stays a pure function of
        # (seed, floor).
        scale_rng = random.Random(derive_seed(self.seed, level.floor) ^ 0x10071)
        n_items = loot_scaled_amount(weighted_spawn_count(rng), scale_rng)
        if level.room_scale > 1.0:
            # SPD Feeling.LARGE: two extra items.
            n_items += parity.SPD_LARGE_ITEM_BONUS
        # SPD Generator category deck: the picked category loses one weight
        # point, the deck refills (and swaps to its second deck) after 24
        # draws.  Replaying the prior floors from the run seed makes the deck
        # state a pure function of (seed, floor), so a floor can be rebuilt
        # alone and still matches the sequential run.
        deck = self._floor_loot_deck(level.floor)
        for _ in range(n_items):
            category = deck.draw()
            if category == "potion":
                key = weighted_potion_key(rng)
                if key == "strength_potion":
                    # The permanent +1 STR draught belongs to the regional
                    # limited drop; the random batch never adds another one.
                    key = rng.choice(("heal_potion", "small_heal", "might",
                                      "antidote"))
                self._scatter_consumable(level, loot_rooms, rng, key)
            elif category == "scroll":
                self._scatter_consumable(level, loot_rooms, rng,
                                         weighted_scroll_key(rng))
            elif category == "food":
                self._scatter_consumable(level, loot_rooms, rng,
                                         weighted_food_key(rng))
            elif category == "wand":
                self._scatter_consumable(level, loot_rooms, rng, roll_wand(rng))
            elif category == "seed":
                self._scatter_consumable(level, loot_rooms, rng, random_seed(rng))
            else:
                self._scatter_gear(level, loot_rooms, rng, rng.choice(gear),
                                   level.floor)
        # Guaranteed food supply: the 5-5-5 hunger clock needs a steady stream
        # of meals, so two weighted foods land on every floor (scaled).
        for _ in range(loot_scaled_amount(2, scale_rng)):
            for _try in range(20):
                room = rng.choice(loot_rooms)
                tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
                ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
                spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
                if (spot is not None and not self._near_containers(level, *spot)
                        and (int(spot[0] // TILE), int(spot[1] // TILE))
                        not in level.torch_tiles):
                    level.drop_item(weighted_food_key(rng), "consumable",
                                    spot[0], spot[1])
                    break
        # One class-independent weapon or armour piece per floor (scaled): any
        # hero can find any gear, the class only affects how comfortably it is
        # wielded.
        for _ in range(loot_scaled_amount(1, scale_rng)):
            self._scatter_gear(level, loot_rooms, rng, rng.choice(gear), level.floor)

    def _floor_loot_deck(self, floor: int) -> parity.CategoryDeck:
        """Category deck at the start of ``floor`` (deterministic replay)."""
        rng = random.Random(derive_seed(self.seed, 0x0DEC) ^ floor)
        deck = parity.CategoryDeck(rng)
        for prior in range(1, floor):
            count_rng = random.Random(derive_seed(self.seed, prior) ^ 0x5D0C)
            scale_rng = random.Random(derive_seed(self.seed, prior) ^ 0x10071)
            draws = loot_scaled_amount(parity.weighted_item_count(count_rng),
                                       scale_rng)
            for _ in range(draws):
                deck.draw()
        return deck

    # --- SPD parity: chest mimic / golden-mimic rolls ----------------------
    def _roll_golden_mimic(self, rng: random.Random, level: Level,
                           loot) -> bool:
        """SPD golden branch: unique/pre-upgraded item -> 1/10 Golden Mimic.

        A unique SBD treasure stands in for the SPD artifact (50%), a
        pre-upgraded gear piece follows ``Random.Int(4 - level) == 0``.  The
        branch only turns into a Golden Mimic on depth > 1, at 1/10 chance.
        """
        if level.floor <= 1:
            return False
        chance = parity.golden_branch_chance(loot)
        if chance <= 0.0 or rng.random() >= chance:
            return False
        return rng.random() < parity.GOLDEN_MIMIC_CHANCE

    def _roll_prop_chest_mimic(self, rng: random.Random, level: Level,
                               loot) -> tuple[bool, bool]:
        """``(mimic, golden)`` for an ordinary generated chest.

        The roll uses its own deterministic stream keyed by the floor seed and
        chest index, so a layout tweak does not shift the 5% mimic statistics
        of the whole dungeon (the main ``rng`` keeps its other uses).
        """
        if hasattr(level, "seed") and hasattr(level, "chests"):
            roll_rng = random.Random(derive_seed(level.seed + 5332173,
                                                len(level.chests) + 1))
        else:
            roll_rng = rng
        if roll_rng.random() < parity.SPD_MIMIC_CHANCE:
            return True, False
        if self._roll_golden_mimic(roll_rng, level, loot):
            return True, True
        return False, False

    @staticmethod
    def _roll_locked_mimic(rng: random.Random, level: Level) -> bool:
        """SPD locked/golden chest: depth > 1, 1/10 Golden Mimic, never normal."""
        return level.floor > 1 and rng.random() < parity.GOLDEN_MIMIC_CHANCE

    def _scatter_gear(self, level: Level, rooms: list[Room], rng: random.Random,
                      key: str, floor: int) -> None:
        """Drop one piece of gear (with the SPD pre-upgrade/curse/enchant roll)."""
        for _try in range(24):
            room = rng.choice(rooms)
            tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
            if (spot is not None and not self._near_containers(level, *spot)
                    and (int(spot[0] // TILE), int(spot[1] // TILE))
                    not in level.torch_tiles):
                rolled = gear_drop(key, rng, floor)
                level.drop_item(rolled, item_category(rolled), spot[0], spot[1])
                return

    # --- SPD parity: regional quotas and special-room solver potions ------
    @staticmethod
    def _key_spots(level: Level, key: str) -> list[tuple[str, object, int | None]]:
        """Every generated copy of ``key`` on the floor (loose items + chests)."""
        spots: list[tuple[str, object, int | None]] = []
        for item in level.items:
            if getattr(item, "key", "") == key:
                spots.append(("item", item, None))
        for chest in level.chests:
            for index, loot_key in enumerate(list(getattr(chest, "loot", ()))):
                if loot_key == key:
                    spots.append(("chest", chest, index))
        return spots

    def _enforce_spd_parity(self, rng: random.Random, level: Level) -> None:
        """Exact regional limited drops plus one solver potion per special room.

        * Scroll of Upgrade: exactly 3 per 5-floor region (1 on floor 26).
        * Potion of Strength: exactly 2 per 5-floor region.
        * Scroll of Remove Curse: exactly 1 per 5-floor region.
        * Every special obstacle room guarantees its solver potion on the
          same floor (storage -> Liquid Flame, burned -> Frost, minefield and
          summoning -> Purity, aquarium -> Invisibility, platform and hoard ->
          Levitation).
        Extra copies from any earlier layer are removed, missing copies are
        added, so the regional total is exact for every seed.
        """
        plan = region_quota_plan(self.seed, level.floor)
        loot_rooms = [room for room in level.rooms if room is not level.shop_room]
        if not loot_rooms:
            loot_rooms = list(level.rooms)
        # Ground-only rule: strip the permanent-upgrade items from every
        # container (locked, diamond, ordinary chest or Mimic) before the
        # quota is settled, so they can only exist as loose floor loot.
        self._strip_ground_only_from_chests(level)
        for key in ("upgrade_scroll", "strength_potion", "remove_curse"):
            target = int(plan.get(key, 0))
            spots = self._key_spots(level, key)
            if len(spots) > target:
                # Remove loose items first, ordinary chests next, the locked
                # floor-key chest last.
                spots.sort(key=lambda spot: 0 if spot[0] == "item" else (
                    2 if getattr(spot[1], "locked", False) else 1))
                for kind, obj, _idx in spots[:len(spots) - target]:
                    if kind == "item":
                        if obj in level.items:
                            level.items.remove(obj)
                    elif key in obj.loot:
                        obj.loot.remove(key)
            for _ in range(target - len(self._key_spots(level, key))):
                if key in GROUND_ONLY_KEYS:
                    self._scatter_toward_stairs(level, rng, key)
                else:
                    self._scatter_consumable(level, loot_rooms, rng, key)
        for room_key in level.special_rooms:
            solver = parity.SPECIAL_ROOM_SOLVER.get(room_key)
            if solver and not self._key_spots(level, solver):
                self._scatter_consumable(level, loot_rooms, rng, solver)
        self._ensure_room_keys(rng, level)

    # --- SPD parity: room-specific guaranteed keys -------------------------
    @staticmethod
    def _room_at(level: Level, px: float, py: float) -> Room | None:
        """The room that contains a world-pixel position, if any."""
        tx, ty = int(px // TILE), int(py // TILE)
        for room in level.rooms:
            if room.contains(tx, ty):
                return room
        return None

    def _other_room_for_key(self, level: Level, *chests: Chest) -> Room | None:
        """Farthest room from every lock; excludes the first lock's room."""
        chest_room = self._room_at(level, chests[0].x, chests[0].y)
        candidates = [room for room in level.rooms
                      if room is not chest_room and room is not level.shop_room]
        if not candidates:
            candidates = [room for room in level.rooms if room is not chest_room]
        if not candidates:
            return None

        def separation(room: Room) -> float:
            return min((room.center[0] - c.x / TILE) ** 2 +
                       (room.center[1] - c.y / TILE) ** 2 for c in chests)
        return max(candidates, key=separation)

    def _ensure_room_keys(self, rng: random.Random, level: Level) -> None:
        """Every lock gets its key in another room, as far away as possible.

        ``floor_key`` waits as a loose item, ``diamond_key`` inside a bone
        heap.  ``_ensure_room_keys`` is the only place that places them and
        records the chosen rooms in ``level.key_rooms``.
        """
        key_rooms: dict[str, Room | None] = {}
        for chest in level.chests:
            if getattr(chest, "diamond_locked", False):
                key, pile = "diamond_key", True
            elif getattr(chest, "locked", False):
                key, pile = "floor_key", False
            else:
                continue
            chest_room = self._room_at(level, chest.x, chest.y)
            existing = [self._room_at(level, item.x, item.y)
                        for item in level.items
                        if getattr(item, "key", "") == key]
            if pile:
                existing += [self._room_at(level, p.x, p.y)
                             for p in level.bone_piles
                             if getattr(p, "special_key", None) == key]
            existing = [room for room in existing
                        if room is not None and room is not chest_room]
            if existing:
                key_rooms[key] = existing[0]
                continue
            locks = [chest]
            if pile:
                floor_chest = next(
                    (c for c in level.chests
                     if c is not chest and getattr(c, "locked", False)), None)
                if floor_chest is not None:
                    locks.append(floor_chest)
            target = self._other_room_for_key(level, *locks)
            if target is None:
                spot = level.start
            else:
                spot = self._free_spot(level, target, 10 if pile else 8, rng)
                if spot is None:
                    spot = ((target.center[0] + 0.5) * TILE,
                            (target.center[1] + 0.5) * TILE)
            if pile:
                level.bone_piles.append(
                    BonePile(x=spot[0], y=spot[1], gold=rng.randint(10, 24),
                             special_key=key))
            else:
                level.drop_item(key, "key", spot[0], spot[1])
            key_rooms[key] = target
        level.key_rooms = key_rooms
    @staticmethod
    def _strip_ground_only_from_chests(level: Level) -> None:
        """Remove ground-only items from every container on the floor.

        The Scroll of Upgrade and the Potion of Strength must never wait in a
        Mimic, a floor-key chest or a diamond chest: they are ground loot.
        """
        for chest in level.chests:
            loot = getattr(chest, "loot", None)
            if loot:
                chest.loot = [key for key in loot if key not in GROUND_ONLY_KEYS]
            mimic_loot = getattr(chest, "mimic_loot", None)
            if mimic_loot:
                chest.mimic_loot = [key for key in mimic_loot
                                    if key not in GROUND_ONLY_KEYS]

    def _normalize_ground_only_loot(self, level: Level,
                                    rng: random.Random) -> None:
        """Keep all ground-only items loose, on FLOOR, toward the stairs."""
        self._strip_ground_only_from_chests(level)
        start = getattr(level, "start_room", None)
        stairs = getattr(level, "stairs_room", None)
        anchor = stairs.center if stairs is not None else _tile_of_obj(level.stairs)
        start_anchor = (start.center if start is not None
                        else _tile_of_obj(level.start))
        side_rooms = {id(room) for room in self._stairs_side_rooms(level)}
        for key in GROUND_ONLY_KEYS:
            missing = 0
            for item in list(level.items):
                if getattr(item, "key", "") != key:
                    continue
                tile = (int(item.x // TILE), int(item.y // TILE))
                room = next((r for r in level.rooms if r.contains(*tile)), None)
                valid = (level.tile(*tile) == FLOOR
                         and room is not None and room is not start
                         and (id(room) in side_rooms or len(level.rooms) <= 2))
                if valid:
                    continue
                level.items.remove(item)
                missing += 1
            for _ in range(missing):
                self._scatter_toward_stairs(level, rng, key)

    @staticmethod
    def _stairs_side_rooms(level: Level) -> list[Room]:
        """Rooms on the side of the down-stairs (next floor entrance)."""
        start = getattr(level, "start_room", None)
        stairs = getattr(level, "stairs_room", None)
        anchor = stairs.center if stairs is not None else _tile_of_obj(level.stairs)
        start_center = (start.center if start is not None
                        else _tile_of_obj(level.start))
        excluded = {id(getattr(level, "shop_room", None)),
                    id(getattr(level, "diamond_room", None))}
        rooms = [room for room in level.rooms if id(room) not in excluded]
        if not rooms:
            rooms = list(level.rooms)

        def distance(room: Room, point: tuple[int, int]) -> int:
            return (abs(room.center[0] - point[0])
                    + abs(room.center[1] - point[1]))

        toward = [room for room in rooms
                  if room is not start
                  and distance(room, anchor) < distance(room, start_center)]
        if not toward:
            ordered = sorted((room for room in rooms if room is not start),
                             key=lambda room: distance(room, anchor))
            if not ordered:
                ordered = sorted(rooms, key=lambda room: distance(room, anchor))
            toward = ordered[:max(1, min(2, len(ordered)))]
        return toward

    def _scatter_toward_stairs(self, level: Level, rng: random.Random,
                               key: str) -> bool:
        """Drop a ground-only item in a room toward the down-stairs.

        The item must lie on a plain FLOOR tile (not in water, on a solid
        prop, on a trap, next to a container or on a stair/door tile), so it
        is always visible, reachable loose ground loot.
        """
        rooms = self._stairs_side_rooms(level)
        solid = self._solid_decor_tiles(level)
        reachable = self._walkable_region(level, level.start,
                                          blocked_tiles=SOLID | {CHASM})
        trap_tiles = {(int(t.x // TILE), int(t.y // TILE))
                      for t in level.traps}
        item_tiles = {(int(i.x // TILE), int(i.y // TILE))
                      for i in level.items}

        def try_place(tx: int, ty: int, relaxed: bool = False) -> bool:
            if not level.in_bounds(tx, ty) or level.tile(tx, ty) != FLOOR:
                return False
            if (tx, ty) not in reachable:
                return False
            if (tx, ty) in level.torch_tiles or (tx, ty) in solid:
                return False
            if (tx, ty) in trap_tiles or (tx, ty) in item_tiles:
                return False
            px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if self._near_containers(level, px, py):
                return False
            if not level.can_stand(px, py, 8):
                return False
            if not relaxed:
                if self._near_stairs(level, px, py):
                    return False
                if self._near_door(level, tx, ty, 1):
                    return False
            level.drop_item(key, "consumable", px, py)
            return True

        for _try in range(120):
            room = rng.choice(rooms)
            tx = rng.randint(room.x, room.x + room.w - 1)
            ty = rng.randint(room.y, room.y + room.h - 1)
            if try_place(tx, ty):
                return True
        # Deterministic sweep of the target rooms' reachable plain FLOOR
        # tiles (boss arenas, tightly furnished rooms).
        for room in rooms:
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    if try_place(tx, ty):
                        return True
        # Dense layouts can fill the two nearest rooms with special-room
        # furniture, traps or solid props: widen the sweep to every other
        # room, then to the whole reachable floor, nearest the stairs first.
        stair_tile = _tile_of_obj(level.stairs)

        def distance(tile: tuple[int, int]) -> int:
            return abs(tile[0] - stair_tile[0]) + abs(tile[1] - stair_tile[1])

        others = sorted(
            (room for room in level.rooms
             if room is not getattr(level, "start_room", None)
             and room is not getattr(level, "shop_room", None)),
            key=lambda room: distance(room.center))
        candidates: list[tuple[int, int]] = []
        for room in others:
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    candidates.append((tx, ty))
        candidates.sort(key=distance)
        for tx, ty in candidates:
            if try_place(tx, ty, relaxed=True):
                return True
        floor_tiles = [(tx, ty) for ty in range(1, level.h - 1)
                       for tx in range(1, level.w - 1)]
        floor_tiles.sort(key=distance)
        for tx, ty in floor_tiles:
            if try_place(tx, ty, relaxed=True):
                return True
        return False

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
            if spot is None:
                continue
            tile = _tile_of_obj(spot)
            if (not DungeonGenerator._near_containers(level, *spot)
                    and tile not in level.torch_tiles
                    and tile not in DungeonGenerator._solid_decor_tiles(level)):
                before = len(level.items)
                level.drop_item(key, "consumable", spot[0], spot[1])
                # A full tile can overflow into a chasm (item lost): only stop
                # when the consumable really landed as a ground item.
                if len(level.items) > before:
                    return True
        # Deterministic fallback: any free, walkable, item-free floor tile.
        # ``drop_item`` can reject a spot (occupied tile overflowing into a
        # chasm), so only report success when the item really entered the floor.
        for room in rooms:
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                    if not level.can_stand(px, py, 8):
                        continue
                    if level._ground_item_at(tx, ty):
                        continue
                    if (DungeonGenerator._near_containers(level, px, py)
                            or (tx, ty) in level.torch_tiles
                            or (tx, ty) in DungeonGenerator._solid_decor_tiles(level)):
                        continue
                    before = len(level.items)
                    level.drop_item(key, "consumable", px, py)
                    if len(level.items) > before:
                        return True
        # Last resort: any item-free walkable tile on the whole map.
        for ty in range(level.h):
            for tx in range(level.w):
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not level.can_stand(px, py, 8):
                    continue
                if level._ground_item_at(tx, ty):
                    continue
                before = len(level.items)
                level.drop_item(key, "consumable", px, py)
                if len(level.items) > before:
                    return True
        return False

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
        # Decoupled container quota: the number of furnished rooms comes from
        # the SPD reference room count (zone.room_count * the 1.41 legacy
        # reference factor) and LOOT_MULTIPLIER, NOT from the current
        # room count.  The rooms are picked seed-deterministically, so more
        # rooms never inflate the floor's chest/bone-pile total.
        reference_rooms = max(1.0, zone.room_count * LEGACY_ROOM_REFERENCE_FACTOR)
        furnished = int(math.floor(0.55 * LOOT_MULTIPLIER
                                   * max(1.0, reference_rooms - 3.0) + 0.5))
        rng.shuffle(rooms)
        for room in rooms[:min(len(rooms), furnished)]:
            # Among the selected rooms a chest, a heap, both or (rarely)
            # neither is rolled with the original conditional probabilities.
            roll = rng.random()
            want_chest = roll < 0.45 or 0.90 <= roll < 0.96
            want_pile = 0.45 <= roll < 0.96
            if want_chest:
                spot = self._prop_spot(level, room, rng, 12)
                if spot is not None:
                    px, py = spot
                    # Chest content is scaled by LOOT_MULTIPLIER as well: the
                    # gear count roll keeps its 1..3 range with a scaled mean
                    # and the food drop chance is scaled (0.8 -> 1.0 max).
                    content_count = loot_scaled_amount(rng.randint(1, 3), rng)
                    loot = [gear_drop(rng.choice(table), rng, level.floor)
                            for _ in range(content_count)]
                    # Chests are the most reliable meal: nearly every one holds
                    # food, so opening a chest keeps the hunger cycle going.
                    food_chance = min(1.0, 0.8 * LOOT_MULTIPLIER)
                    if rng.random() < food_chance:
                        loot.append(weighted_food_key(rng))
                    # No random upgrade scroll here: the Scroll of Upgrade is
                    # a regional limited drop (3 per 5 floors).
                    # The Ankh is never found as loot: the only way to own
                    # one is to buy it from the merchant (floors 6/11/16/21).
                    # SPD mimic rule: 1/20 normal Mimic; a chest with a
                    # unique treasure or pre-upgraded gear also enters the
                    # golden branch (1/10 Golden Mimic on depth > 1).  The
                    # flag is set now so the faint reddish-brown shell is
                    # visible before opening.
                    mimic, golden = self._roll_prop_chest_mimic(rng, level, loot)
                    level.chests.append(Chest(x=px, y=py, loot=loot,
                                              gold=rng.randint(4, 18) * max(1, level.floor // 3),
                                              mimic=mimic, golden_mimic=golden,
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
            tile = _tile_of_obj(spot)
            if (tile in level.torch_tiles
                    or tile in self._solid_decor_tiles(level)):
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
    def _near_containers(level: Level, px: float, py: float,
                         margin: float = 1.05 * TILE) -> bool:
        """True on or beside a chest / bone pile (loose loot belongs away)."""
        return any(abs(o.x - px) <= margin and abs(o.y - py) <= margin
                   for o in list(level.chests) + list(level.bone_piles))

    def _separate_loot_from_containers(self, rng: random.Random,
                                       level: Level) -> None:
        """Move any loose floor loot off and away from chests and bone piles.

        Chests and bone heaps carry only their own content; no extra random
        food, potion, scroll or gear may sit on their tile or the eight tiles
        around them.  Quota items keep their identity (and exact count), only
        their spot changes.
        """
        if not level.items or not (level.chests or level.bone_piles):
            return

        solid_decor = self._solid_decor_tiles(level)

        def valid(px: float, py: float, item) -> bool:
            tx, ty = int(px // TILE), int(py // TILE)
            if not level.in_bounds(tx, ty):
                return False
            if (level.tile(tx, ty) not in (FLOOR, WATER)
                    or self._near_containers(level, px, py)
                    or (tx, ty) in level.torch_tiles
                    or (tx, ty) in solid_decor
                    or self._near_stairs(level, px, py)):
                return False
            if level.shop_room is not None and level.shop_room.contains(tx, ty):
                return False
            if any(abs(t.x - px) <= TILE * 1.05 and
                   abs(t.y - py) <= TILE * 1.05 for t in level.traps):
                return False
            return not any(other is not item and abs(other.x - px) < TILE * 0.5
                           and abs(other.y - py) < TILE * 0.5
                           for other in level.items)

        def find_spot(item, coords) -> tuple[float, float] | None:
            for tx, ty in coords:
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if valid(px, py, item):
                    return px, py
            return None

        for item in list(level.items):
            if not self._near_containers(level, item.x, item.y):
                continue
            origin = self._room_at(level, item.x, item.y)
            rooms = [room for room in level.rooms
                     if room is not level.shop_room]
            rng.shuffle(rooms)
            if origin in rooms:
                rooms.remove(origin)
                rooms.insert(0, origin)
            spot = None
            for room in rooms:
                coords = [(tx, ty)
                          for ty in range(room.y + 1, room.y + room.h - 1)
                          for tx in range(room.x + 1, room.x + room.w - 1)]
                rng.shuffle(coords)
                spot = find_spot(item, coords)
                if spot is not None:
                    break
            if spot is None:
                spot = find_spot(item, ((tx, ty)
                                        for ty in range(1, level.h - 1)
                                        for tx in range(1, level.w - 1)))
            if spot is not None:
                item.x, item.y = spot

    # ------------------------------------------------------------------
    # Solid floor decor, bone-pile limit, fluid-trap ban
    # ------------------------------------------------------------------
    @staticmethod
    def _solid_decor_tiles(level: Level) -> set[tuple[int, int]]:
        """All tiles carrying impassable decoration, including unmerged lists."""
        tiles = set(level.solid_props) | set(level.skull_pillars) | set(level.pylons)
        tiles.update((p[0], p[1]) for p in level.barricades)
        if level.throne is not None:
            tiles.add(level.throne)
        return tiles

    @staticmethod
    def _clear_floor_props(level: Level, protected: set[tuple[int, int]]) -> None:
        """Remove every solid/soft floor prop from the tiles in ``protected``."""
        level.solid_props -= protected
        level.barricades = [p for p in level.barricades
                            if (p[0], p[1]) not in protected]
        level.decor_props = [p for p in level.decor_props
                             if (p[0], p[1]) not in protected]
        level.pylons = [p for p in level.pylons if p not in protected]
        level.skull_pillars = [p for p in level.skull_pillars
                               if p not in protected]
        level.altars = [p for p in level.altars if p not in protected]
        if level.throne in protected:
            level.throne = None
        level.vegetation = [v for v in level.vegetation
                            if (v.tx, v.ty) not in protected]
        level.vegetation_blocks -= protected
        level.mushroom_blocks = [m for m in level.mushroom_blocks
                                 if (m[0], m[1]) not in protected]

    @staticmethod
    def _remove_floor_prop(level: Level, tx: int, ty: int) -> None:
        """Remove every solid/soft floor prop from one tile (tile unchanged)."""
        DungeonGenerator._clear_floor_props(level, {(tx, ty)})

    def _place_floor_decor(self, level: Level) -> None:
        """Plan and mark solid floor props after every other layer."""
        from game.render3d.decor_placement import plan_floor_decor
        shape_props = self._shape_props(level)
        props = plan_floor_decor(
            level, needs_pot=level.floor == lab_floor(self.seed, level.floor))
        taken = {(p[0], p[1]) for p in props}
        props += [prop for prop in shape_props if (prop[0], prop[1]) not in taken]
        level.decor_props = props
        solid = self._solid_decor_tiles(level)
        solid.update((tx, ty) for tx, ty, *_rest in props)
        level.solid_props = solid

    def _limit_bone_piles(self, rng: random.Random, level: Level) -> None:
        """At most one bone pile per room; extra piles move to empty rooms."""
        def tile_of(pile: BonePile) -> tuple[int, int]:
            return _tile_of_obj((pile.x, pile.y))

        for room in level.rooms:
            inside = [p for p in level.bone_piles
                      if room.contains(*tile_of(p))]
            if len(inside) <= 1:
                continue
            inside.sort(key=lambda p: 0 if getattr(p, "special_key", None) else 1)
            for pile in inside[1:]:
                targets = [other for other in level.rooms
                           if other is not room
                           and other is not level.shop_room
                           and not any(other.contains(*tile_of(q))
                                       for q in level.bone_piles
                                       if q is not pile)]
                rng.shuffle(targets)
                for other in targets:
                    spot = self._prop_spot(level, other, rng, 10)
                    if spot is None:
                        continue
                    pile.x, pile.y = spot
                    break
                else:
                    level.bone_piles.remove(pile)

    def _sweep_solid_decor_overlaps(self, level: Level) -> None:
        """Remove any solid decoration that covers loot, a container or a trap."""
        occupied: set[tuple[int, int]] = {
            _tile_of_obj(level.start), _tile_of_obj(level.stairs),
            _tile_of_obj(level.stairs_up),
        }
        for obj in (list(level.chests) + list(level.bone_piles)
                    + list(level.items) + list(level.traps)):
            occupied.add(_tile_of_obj((obj.x, obj.y)))
        for spot in sorted(level.solid_props):
            tx, ty = spot
            if spot in occupied or level.tile(tx, ty) != FLOOR:
                self._remove_floor_prop(level, tx, ty)

    def _relocate_sealed_objects(self, level: Level) -> None:
        """Move loot out of tiny pockets sealed by chasms and statues."""
        seen = self._walkable_region(level, level.start,
                                     blocked_tiles=SOLID | {CHASM})
        diamond_room = getattr(level, "diamond_room", None)
        containers = [*level.chests, *level.bone_piles]
        objects = [*level.items, *containers]
        container_ids = {id(obj) for obj in containers}
        occupied = {_tile_of_obj(level.start), _tile_of_obj(level.stairs),
                    _tile_of_obj(level.stairs_up)}
        occupied |= self._solid_decor_tiles(level)
        occupied.update(level.altars)
        occupied.update(level.statues)
        occupied.update(level.torch_tiles)
        occupied.update((v.tx, v.ty) for v in level.vegetation)
        occupied.update(_tile_of_obj((t.x, t.y)) for t in level.traps)
        occupied.update(_tile_of_obj((obj.x, obj.y)) for obj in objects)

        for obj in objects:
            old = _tile_of_obj((obj.x, obj.y))
            if old in seen:
                continue
            if diamond_room is not None and diamond_room.contains(*old):
                continue
            origin = self._room_at(level, obj.x, obj.y)
            is_container = id(obj) in container_ids
            candidates: list[tuple[int, int, int, int]] = []
            for tx, ty in seen:
                tile = (tx, ty)
                if level.tile(tx, ty) != FLOOR or tile in occupied:
                    continue
                if level.shop_room is not None and level.shop_room.contains(tx, ty):
                    continue
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                near_other = any(
                    other is not obj
                    and abs(other.x - px) < TILE * 1.2
                    and abs(other.y - py) < TILE * 1.2
                    for other in containers)
                if is_container and near_other:
                    continue
                if not is_container and self._near_containers(level, px, py):
                    continue
                if any(abs(t.x - px) < TILE * 1.5
                       and abs(t.y - py) < TILE * 1.5 for t in level.traps):
                    continue
                priority = 0 if origin is not None and origin.contains(tx, ty) else 1
                distance = abs(tx - old[0]) + abs(ty - old[1])
                candidates.append((priority, distance, tx, ty))
            if not candidates:
                continue
            candidates.sort()
            _priority, _distance, tx, ty = candidates[0]
            occupied.discard(old)
            obj.x = (tx + 0.5) * TILE
            obj.y = (ty + 0.5) * TILE
            occupied.add((tx, ty))

    @staticmethod
    def _remove_fluid_traps(level: Level) -> None:
        """Move any trap off water, lava, chasm or sludge onto nearby FLOOR.

        Relocating (instead of deleting) keeps the floor's trap count, so a
        flooded boss arena still has its mechanism; the fluid itself stays
        trap-free.
        """
        occupied = {(int(t.x // TILE), int(t.y // TILE)) for t in level.traps}
        protected = {_tile_of_obj(level.start), _tile_of_obj(level.stairs),
                     _tile_of_obj(level.stairs_up)}
        keep: list[Trap] = []
        for trap in level.traps:
            tx, ty = int(trap.x // TILE), int(trap.y // TILE)
            if level.tile(tx, ty) not in (WATER, LAVA, CHASM, SLUDGE):
                keep.append(trap)
                continue
            spot = None
            for radius in range(1, 9):
                options = []
                for oy in range(-radius, radius + 1):
                    for ox in range(-radius, radius + 1):
                        if max(abs(ox), abs(oy)) != radius:
                            continue
                        nx, ny = tx + ox, ty + oy
                        if not level.in_bounds(nx, ny):
                            continue
                        if level.tile(nx, ny) != FLOOR:
                            continue
                        if (nx, ny) in occupied or (nx, ny) in level.solid_props:
                            continue
                        if (nx, ny) in protected:
                            continue
                        if level.shop_room is not None and level.shop_room.contains(nx, ny):
                            continue
                        px, py = (nx + 0.5) * TILE, (ny + 0.5) * TILE
                        if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 < (3 * TILE) ** 2:
                            continue
                        if any(abs(t.x - px) < TILE * 1.5
                               and abs(t.y - py) < TILE * 1.5 for t in keep):
                            continue
                        options.append((nx, ny))
                if options:
                    options.sort()
                    spot = options[0]
                    break
            if spot is None:
                continue
            nx, ny = spot
            trap.x = (nx + 0.5) * TILE
            trap.y = (ny + 0.5) * TILE
            occupied.add(spot)
            keep.append(trap)
        level.traps = keep

    def _protect_door_decor(self, level: Level) -> None:
        """No decoration may sit on a door or on its entry/exit tiles."""
        protected: set[tuple[int, int]] = set()
        for ty in range(level.h):
            for tx in range(level.w):
                if level.tile(tx, ty) != DOOR:
                    continue
                for oy in (-1, 0, 1):
                    for ox in (-1, 0, 1):
                        if level.in_bounds(tx + ox, ty + oy):
                            protected.add((tx + ox, ty + oy))
        if not protected:
            return
        self._clear_floor_props(level, protected)

    def _ensure_solid_props_connected(self, level: Level) -> None:
        """Drop solid decor that would seal off any walkable pocket."""
        blocked = SOLID | {CHASM}
        directions = ((1, 0), (-1, 0), (0, 1), (0, -1))
        for _ in range(len(level.solid_props) + 4):
            seen = self._walkable_region(level, level.start,
                                         blocked_tiles=blocked)
            unreachable = {(tx, ty)
                           for ty in range(1, level.h - 1)
                           for tx in range(1, level.w - 1)
                           if (tx, ty) not in seen
                           and level.tile(tx, ty) not in blocked}
            if not unreachable:
                return
            cut = next(
                ((tx, ty) for tx, ty in sorted(level.solid_props)
                 if any((tx + ox, ty + oy) in unreachable
                        for ox, oy in directions)),
                None)
            if cut is None:
                return
            self._remove_floor_prop(level, *cut)

    @staticmethod
    def _clear_passage_obstacle(level: Level, tx: int, ty: int) -> None:
        """Turn a solid/chasm obstacle on a protected lane back into floor."""
        if not level.in_bounds(tx, ty):
            return
        if level.tile(tx, ty) in (CHASM, PILLAR, STATUE, RUBBLE):
            level.tiles[ty][tx] = FLOOR
        if (tx, ty) in level.statues:
            level.statues = [spot for spot in level.statues if spot != (tx, ty)]
        DungeonGenerator._remove_floor_prop(level, tx, ty)

    def _secure_passages(self, level: Level) -> None:
        """Guarantee clear doorways, entrances, stairs and reachable rooms."""
        blocked = SOLID | {CHASM}
        protected: set[tuple[int, int]] = set()
        bridge_room = level.special_rooms.get("water_bridge")

        def protect(tx: int, ty: int) -> None:
            if level.in_bounds(tx, ty):
                protected.add((tx, ty))
                # The water-bridge room's chasm (around its 1-tile L strip)
                # is intentional: doorway protection must not carve floor
                # tiles back into the void.  Its reachability was already
                # validated by the bridge decorator.
                if bridge_room is not None and bridge_room.contains(tx, ty):
                    return
                self._clear_passage_obstacle(level, tx, ty)

        for sx, sy in (level.stairs, level.stairs_up):
            self._clear_passage_obstacle(level, int(sx // TILE), int(sy // TILE))
        for ty in range(level.h):
            for tx in range(level.w):
                if level.tile(tx, ty) != DOOR:
                    continue
                up_down = (level.tile(tx, ty - 1) in SOLID and
                           level.tile(tx, ty + 1) in SOLID)
                left_right = (level.tile(tx - 1, ty) in SOLID and
                              level.tile(tx + 1, ty) in SOLID)
                if up_down != left_right:
                    axes = ((-1, 0), (1, 0)) if up_down else ((0, -1), (0, 1))
                else:
                    axes = tuple((ox, oy) for ox, oy in
                                 ((1, 0), (-1, 0), (0, 1), (0, -1))
                                 if level.tile(tx + ox, ty + oy) not in blocked)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        protect(tx + dx, ty + dy)
                for ox, oy in axes:
                    for dist in (1, 2):
                        protect(tx + ox * dist, ty + oy * dist)
        for room in level.rooms:
            boundary = ([(tx, room.y) for tx in range(room.x, room.x + room.w)] +
                        [(tx, room.y + room.h - 1)
                         for tx in range(room.x, room.x + room.w)] +
                        [(room.x, ty)
                         for ty in range(room.y + 1, room.y + room.h - 1)] +
                        [(room.x + room.w - 1, ty)
                         for ty in range(room.y + 1, room.y + room.h - 1)])
            for tx, ty in boundary:
                openings = [(ox, oy) for ox, oy in
                            ((1, 0), (-1, 0), (0, 1), (0, -1))
                            if not room.contains(tx + ox, ty + oy)
                            and level.in_bounds(tx + ox, ty + oy)
                            and level.tile(tx + ox, ty + oy)
                            in (FLOOR, DOOR, WATER, STAIRS)]
                if not openings:
                    continue
                protect(tx, ty)
                for ox, oy in openings:
                    protect(tx + ox, ty + oy)
                    protect(tx - ox, ty - oy)
        level.traps = [trap for trap in level.traps
                       if not self._near_stairs(level, trap.x, trap.y)]

        start_tile = (int(level.start[0] // TILE), int(level.start[1] // TILE))
        stair_tiles = [(int(pos[0] // TILE), int(pos[1] // TILE))
                       for pos in (level.stairs, level.stairs_up)]
        for _ in range(len(level.rooms) + 4):
            self._clear_passage_obstacle(level, *start_tile)
            seen = self._walkable_region(level, level.start,
                                         blocked_tiles=blocked)
            unreachable = [
                room for room in level.rooms
                if not any((tx, ty) in seen
                           for ty in range(room.y, room.y + room.h)
                           for tx in range(room.x, room.x + room.w))]
            missing_stairs = [tile for tile in stair_tiles if tile not in seen]
            if not unreachable and not missing_stairs:
                break
            if unreachable:
                target_room = unreachable[0]
                target, keep_shop = (target_room.center,
                                     target_room is not level.shop_room)
            else:
                target, keep_shop = missing_stairs[0], True
            shop = level.shop_room
            blocked_route = (self._shop_blocked(shop)
                             if shop is not None and keep_shop else set())
            self._carve_route(level, target, blocked_route)

    @staticmethod
    def _near_stairs(level: Level, px: float, py: float,
                     margin: float = 1.1 * TILE) -> bool:
        """True next to either staircase (nothing decorative belongs there)."""
        for sx, sy in (level.stairs, level.stairs_up):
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
        from game.render3d.decor_placement import occupied_tiles
        profile = profile_for(level.floor)
        busy = occupied_tiles(level)
        for room in level.rooms:
            if room in (start_room, stairs_room, level.shop_room) or room.w < 7 or room.h < 6:
                continue
            if rng.random() > profile.barricade_chance:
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
            if any((tx, ty) in busy for tx, ty in tiles):
                continue
            if any(self._near_door(level, tx, ty, 1) for tx, ty in tiles):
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
        profile = profile_for(level.floor)
        bridge_room = level.special_rooms.get("water_bridge")
        for room in level.rooms:
            if room in (start_room, stairs_room, level.shop_room) or room.w < 5 or room.h < 5:
                continue
            # Never grow mushrooms in (or carve) the water-bridge chasm room.
            if room is bridge_room:
                continue
            corners = [
                (room.x + 1, room.y + 1),
                (room.x + room.w - 2, room.y + 1),
                (room.x + 1, room.y + room.h - 2),
                (room.x + room.w - 2, room.y + room.h - 2),
            ]
            rng.shuffle(corners)
            placed = 0
            for tx, ty in corners:
                if placed >= rng.randint(*profile.mushroom_corners):
                    break
                if level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in {(bx, by) for bx, by, _count in level.mushroom_blocks}:
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                if self._near_stairs(level, (tx + 0.5) * TILE, (ty + 0.5) * TILE):
                    continue
                level.mushroom_blocks.append((tx, ty, rng.randint(3, 10)))
                placed += 1
            if placed:
                continue
            border = [(tx, ty) for ty in range(room.y + 1, room.y + room.h - 1)
                      for tx in range(room.x + 1, room.x + room.w - 1)
                      if tx in (room.x + 1, room.x + room.w - 2)
                      or ty in (room.y + 1, room.y + room.h - 2)]
            rng.shuffle(border)
            for tx, ty in border:
                if level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                if self._near_stairs(level, (tx + 0.5) * TILE, (ty + 0.5) * TILE):
                    continue
                level.mushroom_blocks.append((tx, ty, rng.randint(3, 10)))
                break
            else:
                for tx, ty in border:
                    if level.tile(tx, ty) in (WATER, CHASM):
                        level.tiles[ty][tx] = FLOOR
                        level.mushroom_blocks.append((tx, ty, rng.randint(3, 10)))
                        break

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
        blocked = {WALL, PILLAR, RUBBLE, STATUE, CHASM, LAVA}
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
        self._place_library(rng, level, start_room, stairs_room)
        self._place_dwarven_statues(rng, level, start_room, stairs_room)
        self._place_dwarven_carpets(rng, level, start_room, stairs_room)
        self._place_broken_walls(rng, level)

    def _place_dwarven_carpets(self, rng: random.Random, level: Level,
                               start_room: Room, stairs_room: Room) -> None:
        """Burgundy runners with a gold border, leading towards the shop."""
        start = start_room.center
        goals: list[tuple[int, int]] = [stairs_room.center]
        if level.shop_room is not None:
            goals.append(level.shop_room.center)
        extra_rooms = sorted(
            (room for room in level.rooms
             if room not in (start_room, stairs_room, level.shop_room,
                             level.library_room)),
            key=lambda room: room.w * room.h, reverse=True)
        goals.extend(room.center for room in extra_rooms[:8])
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
                level.carpets[(tx, ty)] = "runner"

        # Ornate halls: the merchant chamber and the other rooms get a full
        # inset carpet with the same deep red / gold language.  The stair
        # tiles themselves stay bare (the hall loop skips them below).
        halls = []
        if level.shop_room is not None:
            halls.append(level.shop_room)
        others = [room for room in level.rooms
                  if room not in halls
                  and room.w >= 5 and room.h >= 5]
        rng.shuffle(others)
        halls.extend(others[:12])
        for room in halls:
            if room.w < 5 or room.h < 5:
                continue
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    if level.tile(tx, ty) != FLOOR:
                        continue
                    if (tx, ty) in level.carpets or (tx, ty) in level.torch_tiles:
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
                 and room.w >= 5 and room.h >= 5]

        def place(tx: int, ty: int) -> bool:
            if level.tile(tx, ty) != FLOOR:
                return False
            if (tx, ty) in level.carpets or (tx, ty) in level.torch_tiles:
                return False
            if self._near_stairs(level, (tx + 0.5) * TILE,
                                 (ty + 0.5) * TILE, 1.6 * TILE):
                return False
            if self._near_door(level, tx, ty, 2):
                return False
            if any(abs(cx - tx) <= 1 and abs(cy - ty) <= 1
                   for cx, cy in level.statues):
                return False
            if any(abs(int(o.x // TILE) - tx) <= 1 and
                   abs(int(o.y // TILE) - ty) <= 1
                   for o in level.chests + level.bone_piles):
                return False
            # Never bury a loose loot item under a solid statue.
            if any(abs(int(o.x // TILE) - tx) <= 1 and
                   abs(int(o.y // TILE) - ty) <= 1
                   for o in level.items):
                return False
            level.tiles[ty][tx] = STATUE
            level.statues.append((tx, ty))
            return True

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
                place(tx, ty)
        if not level.statues:
            # The city always shows at least one dwarf statue, even on a
            # rerolled layout where every 60% roll came up empty.
            for room in rooms:
                for tx, ty in (room.center,
                               (room.x + 1, room.y + 1),
                               (room.x + room.w - 2, room.y + 1),
                               (room.x + 1, room.y + room.h - 2),
                               (room.x + room.w - 2, room.y + room.h - 2)):
                    if place(tx, ty):
                        return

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
        if placed == 0 and shelf_spots:
            tx, ty, ox, oy = shelf_spots[0]
            level.bookshelves.append(Bookshelf(tx=tx, ty=ty, ox=ox, oy=oy))
            placed = 1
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
                 and room is not level.shop_room and room.w >= 5 and room.h >= 5]
        if not rooms:
            return
        room = max(rooms, key=lambda r: r.w * r.h)
        level.library_room = room
        placed = self._hang_shelves(level, room, rng)
        if placed and rng.random() < 0.55:
            # One shelf is already alight: touching it sets a creature on fire
            # and the flames creep along the wall to its neighbours.
            rng.uniform(10.0, 16.0)  # preserve the original RNG draw/order
            rng.choice(self._room_shelves(level, room)).burning = BOOKSHELF_BURN_SECONDS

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
        profile = profile_for(level.floor)
        if profile.grass_budget <= 0 and not level.lush:
            return
        base = profile.grass_budget if profile.grass_budget > 0 else 24
        budget = int(base * (2.4 if level.lush else 1.0))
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
                    if (tx, ty) in level.torch_tiles:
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

    def _place_sewer_corridor_grass(self, level: Level) -> None:
        """Grass tufts on the sewers' corridor tiles (not only in rooms)."""
        corridor_rng = random.Random(derive_seed(self.seed, level.floor)
                                     ^ 0xC0FFEE)
        rooms = level.rooms

        def inside_room(tx: int, ty: int) -> bool:
            return any(room.x <= tx < room.x + room.w
                       and room.y <= ty < room.y + room.h for room in rooms)

        occupied = {(int(trap.x // TILE), int(trap.y // TILE))
                    for trap in level.traps}
        occupied |= {(int(obj.x // TILE), int(obj.y // TILE))
                     for obj in (*level.chests, *level.bone_piles, *level.items)}
        occupied |= {(p[0], p[1]) for p in level.barricades}
        occupied |= level.torch_tiles | level.vegetation_blocks
        occupied |= self._solid_decor_tiles(level)
        candidates = [(tx, ty)
                      for ty in range(1, level.h - 1)
                      for tx in range(1, level.w - 1)
                      if level.tile(tx, ty) == FLOOR
                      and not inside_room(tx, ty)
                      and (tx, ty) not in occupied
                      and not self._near_door(level, tx, ty, 1)
                      and not self._near_stairs(level, (tx + 0.5) * TILE,
                                                (ty + 0.5) * TILE)]
        corridor_rng.shuffle(candidates)
        placed = 0
        for tx, ty in candidates:
            if placed >= 18:
                break
            if level.tile(tx, ty) != FLOOR or (tx, ty) in occupied:
                continue
            if level.tile(tx + 1, ty) == WATER or level.tile(tx - 1, ty) == WATER \
                    or level.tile(tx, ty + 1) == WATER or level.tile(tx, ty - 1) == WATER:
                # Keep a few corridor tufts right at a wet edge too.
                if corridor_rng.random() < 0.55:
                    continue
            level.vegetation.append(Vegetation(
                tx=tx, ty=ty, height=corridor_rng.uniform(0.92, 1.12)))
            level.vegetation_blocks.add((tx, ty))
            occupied.add((tx, ty))
            placed += 1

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
            if not room.contains(int(px // TILE), int(py // TILE)):
                continue
            if self._near_containers(level, px, py):
                continue
            if self._near_stairs(level, px, py):
                continue
            tile = _tile_of_obj((px, py))
            if (tile in level.torch_tiles
                    or tile in self._solid_decor_tiles(level)):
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
            if not any(room.contains(tx + ox, ty + oy)
                       for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            # A corner tile that only touches the chamber is a dead end, not
            # an opening: it needs a walkable neighbour outside the room too.
            if not any(level.in_bounds(tx + ox, ty + oy)
                       and not room.contains(tx + ox, ty + oy)
                       and level.tile(tx + ox, ty + oy) in (FLOOR, DOOR, WATER)
                       for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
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

        def valid_door(tile: tuple[int, int]) -> bool:
            tx, ty = tile
            horizontal = (level.tile(tx - 1, ty) not in SOLID
                          and level.tile(tx + 1, ty) not in SOLID
                          and level.tile(tx, ty - 1) == WALL
                          and level.tile(tx, ty + 1) == WALL)
            vertical = (level.tile(tx, ty - 1) not in SOLID
                        and level.tile(tx, ty + 1) not in SOLID
                        and level.tile(tx - 1, ty) == WALL
                        and level.tile(tx + 1, ty) == WALL)
            return horizontal or vertical

        def cluster_key(cluster: list[tuple[int, int]]):
            valid = [tile for tile in cluster if valid_door(tile)]
            pool = valid or cluster
            return (0 if valid else 1, min(distance(tile) for tile in pool))

        clusters.sort(key=cluster_key)
        entrance = clusters[0]
        valid = [tile for tile in entrance if valid_door(tile)]
        doorway = min(valid or entrance, key=distance)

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
        # Protect every room's masonry ring: the orphan route may cross it at
        # one doorway, but must never shave a long opening along a room side.
        ring: set[tuple[int, int]] = set()
        for room in level.rooms:
            for tx in range(room.x - 1, room.x + room.w + 1):
                ring.add((tx, room.y - 1))
                ring.add((tx, room.y + room.h))
            for ty in range(room.y, room.y + room.h):
                ring.add((room.x - 1, ty))
                ring.add((room.x + room.w, ty))
        for room in level.rooms:
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    ring.discard((tx, ty))
        bridge_room = level.special_rooms.get("water_bridge")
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
                if bridge_room is not None and bridge_room.contains(nx, ny):
                    # Never carve into the water-bridge chasm: the 1-tile L
                    # strip is the room's only footing and must stay intact.
                    if tile not in (FLOOR, DOOR, WATER):
                        continue
                if tile in (FLOOR, DOOR, WATER):
                    step = 0
                elif tile == WALL and (nx, ny) in ring:
                    step = 30
                else:
                    step = 1
                reached = spent + step
                if reached < cost.get((nx, ny), 1 << 30):
                    cost[(nx, ny)] = reached
                    previous[(nx, ny)] = (x, y)
                    heapq.heappush(queue, (reached, (nx, ny)))
        if goal not in cost:
            return False
        node = goal
        while node != start:
            self._remove_floor_prop(level, node[0], node[1])
            if level.tiles[node[1]][node[0]] not in (STAIRS, DOOR, WATER):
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

        ordered = sorted(
            rooms,
            key=lambda room: ((room.center[0] - start_room.center[0]) ** 2
                              + (room.center[1] - start_room.center[1]) ** 2),
            reverse=True)
        vault_room = ordered[0]
        chest_spot = None
        for candidate in ordered:
            spot = self._free_spot(level, candidate, 12, rng)
            if spot is None:
                self._solidify_room(level, candidate)
                for ty in range(candidate.y, candidate.y + candidate.h):
                    for tx in range(candidate.x, candidate.x + candidate.w):
                        if level.tile(tx, ty) == WATER:
                            level.tiles[ty][tx] = FLOOR
                spot = self._free_spot(level, candidate, 12, rng)
            if spot is not None:
                vault_room = candidate
                chest_spot = spot
                break
        if chest_spot is None:
            # Last resort: a plain floor tile of the farthest room, so every
            # floor still carries its one locked chest.
            for ty in range(vault_room.y + 1, vault_room.y + vault_room.h - 1):
                for tx in range(vault_room.x + 1, vault_room.x + vault_room.w - 1):
                    px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                    if (level.tile(tx, ty) == FLOOR
                            and (tx, ty) not in level.torch_tiles
                            and not self._near_stairs(level, px, py)):
                        chest_spot = (px, py)
                        break
                if chest_spot is not None:
                    break
        if chest_spot is None:
            return
        table = ZONE_LOOT.get(level.zone.key, ZONE_LOOT["sewers"])
        loot = [gear_drop(rng.choice(table), rng, level.floor)
                for _ in range(rng.randint(2, 3))]
        # Ground-only rule: neither the Scroll of Upgrade nor the Potion of
        # Strength may sit inside the locked chest.
        loot.append(rng.choice(("healing_scroll", "holy_water", "ward_draught")))
        if rng.random() < 0.5:
            loot.append(weighted_food_key(rng))
        # Strength draughts are regional limited drops (2 per 5-floor region);
        # ``_enforce_spd_parity`` places them and strips any extra copy.
        # SPD locked chest: never a normal Mimic; depth > 1 gives a 1/10
        # Golden Mimic (the chest still counts as the floor's locked chest,
        # but as a golden mimic it needs no key to wake up).
        golden = self._roll_locked_mimic(
            random.Random(derive_seed(level.seed + 5099341,
                                      len(level.chests) + 1)), level)
        chest = Chest(x=chest_spot[0], y=chest_spot[1], loot=loot,
                      gold=max(20, rng.randint(14, 30) * max(1, level.floor // 3)),
                      locked=True, key_floor=level.floor, generated=True,
                      mimic=golden, golden_mimic=golden)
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
        rooms = [room for room in level.rooms
                 if id(room) not in excluded and room.w >= 5 and room.h >= 5
                 and len(self._room_floor_tiles(level, room)) >= 3]
        # The layout keeps plain rooms for this; painted shapes stay as they are.
        planned = [room for room in rooms if room.shape == "special"]
        return planned or [room for room in rooms if not room.shape]

    @staticmethod
    def _room_monster_ids(level: Level, room: Room) -> set[int]:
        """Ids of ordinary enemies already standing inside ``room``."""
        return {id(entity) for entity in level.entities
                if getattr(entity, "team", "") == "enemy"
                and room.contains(int(entity.x // TILE),
                                  int(entity.y // TILE))}

    @staticmethod
    def _drop_entities(level: Level, ids: set[int]) -> None:
        if ids:
            level.entities = [entity for entity in level.entities
                              if id(entity) not in ids]

    def _special_room_order(self, level: Level) -> list[str]:
        """SPD: one shuffled queue per run, walked from floor to floor."""
        queue = [key for key in SPECIAL_ROOM_TYPES if key != "laboratory"]
        random.Random(derive_seed(self.seed, 0x5BEC)).shuffle(queue)
        start = (level.floor - 1) * 4 % len(queue)
        queue = queue[start:] + queue[:start]
        # Exactly one laboratory in every region, on its 3rd or 4th floor.
        if level.floor == lab_floor(self.seed, level.floor):
            queue.insert(0, "laboratory")
        return queue

    def _place_special_rooms(self, rng: random.Random, level: Level,
                             start_room: Room, stairs_room: Room) -> None:
        """Furnish the rooms the layout planned as special.

        The types come from the run's shuffled queue, so a run sees every type
        over its 26 floors.  The room choice and everything inside
        the room come from the floor's seed, so the same seed rebuilds the
        same rooms and two seeds never share a layout.
        """
        if level.zone.key == "final":
            return
        free = self._special_room_candidates(level, start_room, stairs_room)
        if not free:
            return
        # Prefer rooms with the fewest chasm tiles: decoration is reliable
        # there, the chasm-heavy rooms keep their pits intact, and
        # _solidify_room does not erase the measured chasm share.  Shuffling
        # first keeps the choice seed-driven among rooms with equal chasms.
        rng.shuffle(free)
        free.sort(key=lambda room: sum(
            1 for ty in range(room.y, room.y + room.h)
            for tx in range(room.x, room.x + room.w)
            if level.tile(tx, ty) == CHASM))
        # An existing healing well already makes its room the wells room.
        if level.well is not None:
            well_room = next((room for room in level.rooms if room.contains(
                int(level.well[0] // TILE), int(level.well[1] // TILE))), None)
            if well_room is not None:
                # This room skips the decorator loop below, so clear its
                # ordinary monsters here as well.
                self._drop_entities(level, self._room_monster_ids(level, well_room))
                level.special_rooms["wells"] = well_room
                free = [room for room in free if room is not well_room]
        budget = 1 if level.boss_floor else len(free) + len(level.special_rooms)
        # The well's own chamber already counts as a special room.
        budget = max(0, budget - len(level.special_rooms))
        for key in self._special_room_order(level):
            if budget <= 0 or not free:
                break
            if key in level.special_rooms:
                continue
            decorator = getattr(self, f"_decorate_{key}")
            for index, room in enumerate(free):
                # Ordinary monsters and containers were placed before special
                # rooms are chosen.  Clear them for the decorator; if it does
                # not fit, put the containers back.
                ordinary = self._room_monster_ids(level, room)
                removed_chests = [c for c in level.chests
                                  if room.contains(int(c.x // TILE),
                                                  int(c.y // TILE))
                                  and not getattr(c, "locked", False)
                                  and not getattr(c, "diamond_locked", False)]
                removed_piles = [p for p in level.bone_piles
                                 if room.contains(int(p.x // TILE),
                                                 int(p.y // TILE))
                                 and not getattr(p, "special_key", None)]
                level.chests = [c for c in level.chests
                                if c not in removed_chests]
                level.bone_piles = [p for p in level.bone_piles
                                    if p not in removed_piles]
                if decorator(level, room, rng):
                    self._drop_entities(level, ordinary)
                    level.special_rooms[key] = room
                    free.pop(index)
                    budget -= 1
                    break
                level.chests.extend(removed_chests)
                level.bone_piles.extend(removed_piles)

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
        # SPD 1/20 Mimic plus the golden branch for unique/pre-upgraded loot.
        mimic, golden = self._roll_prop_chest_mimic(rng, level, loot)
        chest = Chest(x=spot[0], y=spot[1], loot=list(loot), gold=gold,
                      mimic=mimic, golden_mimic=golden, generated=True)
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
        if monster.is_aquatic and not level.can_swim(
                monster.x, monster.y, monster.radius):
            spot = level.snap_to_floor(monster.x, monster.y, monster.radius,
                                       max_ring=12, allowed=WATER_TILES)
            if spot is None:
                return
            monster.x, monster.y = spot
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
            loot.append(weighted_food_key(rng))
        if scroll is not None and (scroll >= 1.0 or rng.random() < scroll):
            # The Scroll of Upgrade is ground-only; a special chest instead
            # holds a useful ordinary scroll or ward.
            loot.append(rng.choice(("healing_scroll", "holy_water",
                                    "ward_draught")))
        return loot

    def _chest_cluster(self, level: Level, room: Room, rng: random.Random,
                       *, count: tuple[int, int], items: tuple[int, int],
                       gold: tuple[int, int], food: float | None = None,
                       scroll: float | None = None) -> int:
        """Fill a room with loot chests; return how many were placed."""
        self._solidify_room(level, room)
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
        from game.render3d.decor_placement import occupied_tiles
        busy = occupied_tiles(level)
        tiles = self._room_floor_tiles(level, room)
        rng.shuffle(tiles)
        limit = rng.randint(*count)
        placed = 0
        for tx, ty in tiles:
            if placed >= limit:
                break
            if ((tx, ty) in level.torch_tiles or (tx, ty) in busy
                    or self._near_door(level, tx, ty, 1)):
                continue
            level.barricades.append((tx, ty, "barricade", rng.uniform(*scale)))
            busy.add((tx, ty))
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
                   gold: tuple[int, int]) -> bool:
        """Place a bone pile, at most one per room."""
        px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        room = DungeonGenerator._room_at(level, px, py)
        if room is not None and any(
                room.contains(int(p.x // TILE), int(p.y // TILE))
                for p in level.bone_piles):
            return False
        level.bone_piles.append(BonePile(x=px, y=py, gold=rng.randint(*gold)))
        return True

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
            rng.uniform(9.0, 15.0)  # preserve the original RNG draw/order
            rng.choice(self._room_shelves(level, room)).burning = \
                BOOKSHELF_BURN_SECONDS
        return True

    def _decorate_storage(self, level: Level, room: Room,
                          rng: random.Random) -> bool:
        """Stacked crates and one supply chest."""
        self._solidify_room(level, room)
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
            if not self._bone_pile(level, rng, tx, ty, (3, 17)):
                continue
            placed += 1
        walls = [tile for tile in self._ring_tiles(room)
                 if level.tile(*tile) == WALL]
        rng.shuffle(walls)
        for tx, ty in walls[:2]:
            if (tx, ty) not in level.hanging_skeletons:
                level.hanging_skeletons.append((tx, ty))
        return placed > 0

    def _decorate_chest_room(self, level: Level, room: Room,
                             rng: random.Random) -> bool:
        """A cluster of two or three treasure chests."""
        return self._chest_cluster(level, room, rng, count=(2, 3),
                                    items=(1, 2), food=0.5,
                                    gold=(8, 22)) >= 2

    # --- one doorway, one danger, one prize (SPD SpecialRoom) ------------------
    def _one_way(self, level: Level, room: Room):
        """The room's grid, its single doorway and the way in; None if open."""
        if self._room_passage_counts(level.tiles, [room])[0] != 1:
            return None
        self._solidify_room(level, room)
        self._clear_obstacles(level, room, room.x, room.y, room.x + room.w - 1,
                              room.y + room.h - 1)
        grid = room_shapes.Grid(room.w, room.h, room_shapes.mouths_of(level.tiles, room))
        return (grid, grid.mouths[0], grid.inward_dir(grid.mouths[0])) if grid.mouths else None

    @staticmethod
    def _far_end(grid, mouth, way) -> tuple[int, int]:
        """The tile opposite the doorway, in the middle of the far wall."""
        if way[0]:
            return (grid.w - 1 if way[0] > 0 else 0), grid.h // 2
        return grid.w // 2, (grid.h - 1 if way[1] > 0 else 0)

    @staticmethod
    def _common_potion(rng: random.Random) -> str:
        """Any potion but the Strength of the regional quota."""
        key = weighted_potion_key(rng)
        return "heal_potion" if key == "strength_potion" else key

    @staticmethod
    def _common_scroll(rng: random.Random) -> str:
        """Any scroll but the Remove Curse of the regional quota."""
        key = weighted_scroll_key(rng)
        return "identify" if key == "remove_curse" else key

    def _prize_chest(self, level: Level, room: Room, rng: random.Random,
                     tile: tuple[int, int]) -> None:
        table = GEAR_POOLS.get(level.zone.key, GEAR_POOLS["sewers"])
        level.chests.append(Chest(
            x=(room.x + tile[0] + 0.5) * TILE, y=(room.y + tile[1] + 0.5) * TILE,
            loot=[gear_drop(rng.choice(table), rng, level.floor),
                  self._common_potion(rng) if rng.random() < 0.5
                  else self._common_scroll(rng)],
            gold=rng.randint(12, 30) * max(1, level.floor // 3), generated=True))

    def _decorate_pool(self, level: Level, room: Room, rng: random.Random) -> bool:
        """SPD PoolRoom: piranhas between the doorway and the chest."""
        found = self._one_way(level, room)
        if found is None:
            return False
        grid, mouth, way = found
        prize = self._far_end(grid, mouth, way)
        depth_of = (lambda x, y: abs(x - mouth[0])) if way[0] else \
            (lambda x, y: abs(y - mouth[1]))
        water = [(x, y) for y in range(grid.h) for x in range(grid.w)
                 if depth_of(x, y) >= 1 and (x, y) != prize
                 and (room.x + x, room.y + y) not in level.torch_tiles]
        for x, y in water:
            level.tiles[room.y + y][room.x + x] = WATER
        self._prize_chest(level, room, rng, prize)
        rng.shuffle(water)
        for x, y in water[:3]:
            self._room_monster(level, "piranha", room.x + x, room.y + y)
        return True

    def _decorate_trap_run(self, level: Level, room: Room, rng: random.Random) -> bool:
        """SPD TrapsRoom: a visible carpet of plates, or a pit, before the prize."""
        found = self._one_way(level, room)
        if found is None:
            return False
        grid, mouth, way = found
        prize = self._far_end(grid, mouth, way)
        key = weighted_trap_key(rng, level.floor)
        data = TRAP_TYPES[key]
        for y in range(grid.h):
            for x in range(grid.w):
                deep = abs(x - mouth[0]) if way[0] else abs(y - mouth[1])
                last = (grid.w if way[0] else grid.h) - 1
                if deep in (0, last) or (room.x + x, room.y + y) in level.torch_tiles:
                    continue
                trap = Trap((room.x + x + 0.5) * TILE, (room.y + y + 0.5) * TILE, key,
                            data.name, data.dice, data.save_dc, data.damage_type,
                            data.status_key, effect=data.effect)
                trap.revealed = True
                level.traps.append(trap)
        self._prize_chest(level, room, rng, prize)
        return True

    def _decorate_weak_floor(self, level: Level, room: Room, rng: random.Random) -> bool:
        """SPD WeakFloorRoom: past the first step the ground gives way."""
        if boss_for(level.floor + 1) is not None or level.floor >= 24:
            return False
        found = self._one_way(level, room)
        if found is None:
            return False
        grid, mouth, way = found
        data = TRAP_TYPES["pitfall"]
        prize = self._far_end(grid, mouth, way)
        for y in range(grid.h):
            for x in range(grid.w):
                deep = abs(x - mouth[0]) if way[0] else abs(y - mouth[1])
                if deep >= 1 and (x, y) != prize \
                        and (room.x + x, room.y + y) not in level.torch_tiles:
                    level.traps.append(Trap(
                        (room.x + x + 0.5) * TILE, (room.y + y + 0.5) * TILE, "pitfall",
                        data.name, data.dice, data.save_dc, data.damage_type,
                        data.status_key, effect=data.effect))
        level.bone_piles.append(BonePile(x=(room.x + prize[0] + 0.5) * TILE,
                                         y=(room.y + prize[1] + 0.5) * TILE,
                                         gold=rng.randint(20, 40)))
        return True

    def _decorate_sentry(self, level: Level, room: Room, rng: random.Random) -> bool:
        """SPD SentryRoom: a turret covers the walk to the chest and back."""
        found = self._one_way(level, room)
        if found is None:
            return False
        grid, mouth, way = found
        prize = self._far_end(grid, mouth, way)
        side = (prize[0], 0 if rng.random() < 0.5 else grid.h - 1) if way[0] else \
            (0 if rng.random() < 0.5 else grid.w - 1, prize[1])
        # Columns between the lanes: duck behind them between two shots.
        for step in range(2, (grid.w if way[0] else grid.h) - 1, 2):
            x, y = (mouth[0] + way[0] * step, grid.h // 2) if way[0] else \
                (grid.w // 2, mouth[1] + way[1] * step)
            if grid.inside(x, y) and (x, y) not in (prize, side, mouth):
                level.tiles[room.y + y][room.x + x] = PILLAR
        self._prize_chest(level, room, rng, prize)
        self._room_monster(level, "dm100", room.x + side[0], room.y + side[1])
        turret = level.entities[-1]
        turret.name, turret.sprite = "Őrszem", "pylon"
        turret.ai_kind, turret.speed = "stationary", 0.0
        turret.can_be_displaced = False
        turret.attack = replace(turret.attack, name="Villám", ranged=True, reach=8.0,
                                projectile_speed=340.0, windup=0.7, cooldown=2.2,
                                damage_type="lightning")
        turret.aggro_range = 9.0
        turret.max_hp = turret.hp = 60 + 12 * level.floor
        turret.xp, turret.loot, turret.gold = 0, [], 0
        return True

    def _decorate_statue(self, level: Level, room: Room, rng: random.Random) -> bool:
        """SPD StatueRoom: a statue that wakes up beside you, blade included."""
        spot = self._free_spot(level, room, 14, rng)
        if spot is None:
            return False
        table = GEAR_POOLS.get(level.zone.key, GEAR_POOLS["sewers"])
        weapons = [key for key in table if key in WEAPONS] or list(table)
        self._room_monster(level, "gnoll_brute", *_tile_of_obj(spot))
        statue = level.entities[-1]
        statue.name, statue.sprite, statue.color = "Élő szobor", "dwarf_statue", (150, 146, 138)
        statue.max_hp = statue.hp = 15 + 5 * level.floor        # SPD Statue
        statue.aggro_range, statue.xp, statue.gold = 1.8, 0, 0
        statue.raging = True                    # stone does not get angry twice
        statue.loot = [gear_drop(rng.choice(weapons), rng, level.floor)]
        return True

    def _decorate_island(self, level: Level, room: Room, rng: random.Random) -> bool:
        """SPD RunestoneRoom: scrolls on an island, one plank across."""
        found = self._one_way(level, room)
        if found is None or min(room.w, room.h) < 5:
            return False
        grid, mouth, way = found
        for y in range(grid.h):
            for x in range(grid.w):
                if x in (0, grid.w - 1) or y in (0, grid.h - 1):
                    level.tiles[room.y + y][room.x + x] = CHASM
        for x, y in ((mouth[0] + way[0] * k, mouth[1] + way[1] * k) for k in (0, 1)):
            level.tiles[room.y + y][room.x + x] = FLOOR
        placed = sum(self._room_item(level, room, rng, weighted_scroll_key(rng))
                     for _ in range(rng.randint(2, 3)))
        return placed > 0

    def _decorate_garden(self, level: Level, room: Room,
                         rng: random.Random) -> bool:
        """A tended garden: a small pond ringed with tall plants."""
        self._solidify_room(level, room)
        pond = self._fill_room_pool(level, room, rng, rng.uniform(0.20, 0.35))
        grown = self._grow_vegetation(level, room, rng, (8, 14), (0.92, 1.16))
        return grown > 0 or bool(pond)

    def _decorate_wells(self, level: Level, room: Room,
                        rng: random.Random) -> bool:
        """The healing well's own chamber: the well and two lamps."""
        self._solidify_room(level, room)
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
        floor_tiles = self._room_floor_tiles(level, room)
        # Keep the shrine off the boundary ring: _secure_passages protects the
        # room openings there and would strip an altar sitting on the rim.
        interior = [(tx, ty) for tx, ty in floor_tiles
                    if room.x < tx < room.x + room.w - 1
                    and room.y < ty < room.y + room.h - 1]
        pool = interior or floor_tiles
        tile = min(pool, key=lambda t: (abs(t[0] - centre[0])
                                        + abs(t[1] - centre[1]), t[1], t[0]),
                   default=None)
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
        self._solidify_room(level, room)
        from game.render3d.decor_placement import occupied_tiles
        busy = occupied_tiles(level)
        shelves = self._hang_shelves(level, room, rng, 2, 4)
        tiles = [tile for tile in self._room_floor_tiles(level, room)
                 if tile not in level.torch_tiles and tile not in busy
                 and not self._near_door(level, tile[0], tile[1], 1)]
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
        self._solidify_room(level, room)
        self._scatter_crates(level, room, rng, (2, 5), (0.8, 1.0))
        food = 0
        for _ in range(rng.randint(3, 5)):
            if self._room_item(level, room, rng, rng.choice(FOOD_KEYS)):
                food += 1
        return food > 0

    def _decorate_summoning(self, level: Level, room: Room,
                            rng: random.Random) -> bool:
        """A ritual circle: summoning plate, skull columns, bone offerings."""
        self._solidify_room(level, room)
        if level.floor < TRAP_TYPES["summoning"].min_depth:
            return False
        if not self._room_trap(level, room, rng, key="summoning"):
            return False
        corners = [(room.x + 1, room.y + 1),
                   (room.x + room.w - 2, room.y + 1),
                   (room.x + 1, room.y + room.h - 2),
                   (room.x + room.w - 2, room.y + room.h - 2)]
        from game.render3d.decor_placement import occupied_tiles
        busy = occupied_tiles(level)
        for tx, ty in corners:
            if (level.tile(tx, ty) == FLOOR and (tx, ty) not in level.torch_tiles
                    and (tx, ty) not in busy
                    and not self._near_door(level, tx, ty, 1)):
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
                           for other in rooms + level.junctions)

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
            # No walled pocket beside the stairs on this layout roll: let the
            # generator retry instead of absorbing rooms or breaking walls.
            return None
        room, (dx, dy) = rng.choice(options)
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                level.tiles[ty][tx] = FLOOR
        # The merchant chamber always gets its hinged door in the one-tile
        # masonry gap beside the entrance room.
        dx, dy = self._gap_door(level, start, room, (dx, dy))
        level.tiles[dy][dx] = DOOR
        level.rooms.append(room)
        level.shop_room = room
        # A cramped pocket gets widened to the 9x7 minimum as well, away
        # from every other room so the shop keeps its masonry walls.
        if not self._enforce_room_min(
                level.tiles, room, 9, 7,
                avoid=[r for r in level.rooms + level.junctions if r is not room],
                require_cover=True):
            level.rooms.remove(room)
            level.shop_room = None
            level.shop_door = None
            return None
        level.shop_door = (int(dx), int(dy))
        # Two wall torches light the counter.
        for tx, ty in ((room.x, room.y + 1), (room.x + room.w - 1, room.y + 1)):
            level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
            level.torch_tiles.add((tx, ty))
        return room

    # ------------------------------------------------------------------
    def _place_shop(self, rng: random.Random, level: Level, zone,
                    start_room: Room, shop_room: Room | None = None) -> None:
        """Shopkeeper on floors 6, 11, 16 and 21, in his own chamber.

        The keeper stands in the middle of the merchant room and the wares
        line the room edge, one pedestal per free perimeter tile: the stock
        is capped by what fits along the edge.  The Ankh is always stocked.
        The Scroll of Upgrade and the Potion of Strength are never sold.
        Generated stock is ALWAYS curse-free: the keeper only ever carries a
        cursed item when the hero sells one back to him.  Prices follow the
        Pixel Dungeon price table (see ``game.data.items``).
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

        # Shop wares are always clean and fully identified: strip any curse
        # defensively before the pool is sampled so a data change can never
        # put cursed goods on the merchant's pedestals.
        gear = [key for key in dict.fromkeys(
            split_curse(key)[0]
            for key in GEAR_POOLS.get(zone.key, GEAR_POOLS["sewers"]))
            if key not in ("ankh",) and not is_cursed(key)]
        # The Scroll of Upgrade and the Potion of Strength are never sold.
        # The first pedestals always hold the essentials (Ankh, food, healing,
        # antidote, holy water), so a shop is never useless even when the room
        # edge has only a few free tiles.  The Ankh is kept first so the edge
        # capacity can never cut it from the offer.
        essentials = ["ankh", "small_heal", "heal_potion", "antidote", "bread",
                      "meat", "fruit", "ration", "holy_water", "heal_potion",
                      "antidote"]
        keys = [key for key in essentials if key not in SHOP_FORBIDDEN_KEYS
                and not is_cursed(key)]
        # The Horned Helmet is a shop staple in its clean variants: plain and
        # blessed (+1..+3).  Cursed variants are never generated or sold.
        horned = ["horned_helmet", "horned_helmet+1", "horned_helmet+2",
                  "horned_helmet+3"]
        for key in horned:
            if (key not in keys and key not in SHOP_FORBIDDEN_KEYS
                    and not is_cursed(key)):
                keys.append(key)
        # At least one weapon, plus a blessed copy of it.  Never cursed.
        weapon_pool = [key for key in gear if key in WEAPONS
                       and not is_cursed(key)]
        if weapon_pool:
            weapon = rng.choice(weapon_pool)
            for candidate in (weapon,
                              upgraded_key(weapon, rng.choice((1, 2)))):
                if (candidate not in keys and candidate not in SHOP_FORBIDDEN_KEYS
                        and not is_cursed(candidate)):
                    keys.append(candidate)
        # Two bottles of each potion are kept on purpose; only the gear is
        # de-duplicated so two identical pedestals never appear next to each
        # other by accident.
        gear_sample = rng.sample(gear, min(len(gear), max(8, len(gear))))
        for key in gear_sample:
            if (key not in keys and key not in SHOP_FORBIDDEN_KEYS
                    and not is_cursed(key)):
                keys.append(key)
        # Upgraded wares: a +1..+3 piece is a separate, more expensive item,
        # never a plain base copy with a hidden bonus.  No cursed rolls exist.
        upgrade_count = min(8, max(4, len(gear) // 2))
        attempts = 0
        while upgrade_count > 0 and attempts < 60:
            attempts += 1
            base = rng.choice(gear)
            plus = rng.choice((1, 1, 2, 2, 3))
            candidate = upgraded_key(base, plus)
            if (candidate not in keys and candidate not in SHOP_FORBIDDEN_KEYS
                    and not is_cursed(candidate)):
                keys.append(candidate)
                upgrade_count -= 1

        # Stock capacity is the room edge: one pedestal per free perimeter
        # tile (plain floor, not a torch, not beside the shop door).  The
        # keeper sells exactly as many wares as fit along the room edge.
        keeper_tile = (int(keeper[0] // TILE), int(keeper[1] // TILE))
        edge_tiles: list[tuple[int, int]] = []
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                on_edge = (tx in (room.x, room.x + room.w - 1)
                           or ty in (room.y, room.y + room.h - 1))
                if not on_edge or (tx, ty) == keeper_tile:
                    continue
                if level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in level.torch_tiles:
                    continue
                if self._near_door(level, tx, ty, 1):
                    continue
                if (tx, ty) in self._solid_decor_tiles(level):
                    continue
                edge_tiles.append((tx, ty))
        rng.shuffle(edge_tiles)
        # Final defensive filter: no generated stock entry may be cursed.
        keys = [key for key in keys if key not in SHOP_FORBIDDEN_KEYS
                and not is_cursed(key) and curse_level(key) == 0]
        keys = keys[:len(edge_tiles)]
        if edge_tiles and "ankh" not in keys:
            keys = (["ankh"] + keys)[:len(edge_tiles)]
        # SPD's rare pedestal: one shop in ten offers a plain wand.
        wand_rng = random.Random(derive_seed(level.seed + 7340612, level.floor))
        if len(keys) > 1 and wand_rng.random() < SHOP_CHANCE:
            keys = [keys[0], roll_wand(wand_rng, 0), *keys[1:]][:len(edge_tiles)]
        stock: list[dict] = []
        for key, (tx, ty) in zip(keys, edge_tiles):
            if (key in SHOP_FORBIDDEN_KEYS or is_cursed(key)
                    or curse_level(key) > 0):
                continue
            stock.append({
                "key": key,
                "price": item_buy_price(key, level.floor),
                "sold": False,
                "cursed": False,
                "sold_by_player": False,
                "x": (tx + 0.5) * TILE,
                "y": (ty + 0.5) * TILE,
            })
        if not stock:
            return
        door = getattr(level, "shop_door", None)
        facing = (0.0, 1.0)
        if door is not None:
            dx = (door[0] + 0.5) * TILE - keeper[0]
            dy = (door[1] + 0.5) * TILE - keeper[1]
            length = (dx * dx + dy * dy) ** 0.5
            if length > 1e-6:
                facing = (dx / length, dy / length)
        level.shop = {"keeper": (keeper[0], keeper[1]), "stock": stock,
                      "door": door, "keeper_facing": facing}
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
            if DungeonGenerator._near_door(level, tx, ty, 1):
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
                if level.is_solid_tile(nx, ny):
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
                # A leaf needs open ground on one axis and real masonry jambs
                # on the other: a one-tile pinch in a wall.
                horizontal = (level.tile(tx - 1, ty) not in SOLID
                              and level.tile(tx + 1, ty) not in SOLID
                              and level.tile(tx, ty - 1) == WALL
                              and level.tile(tx, ty + 1) == WALL)
                vertical = (level.tile(tx, ty - 1) not in SOLID
                            and level.tile(tx, ty + 1) not in SOLID
                            and level.tile(tx - 1, ty) == WALL
                            and level.tile(tx + 1, ty) == WALL)
                neighbour = any(level.tile(tx + ox, ty + oy) == DOOR
                                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if neighbour or not (horizontal or vertical):
                    level.tiles[ty][tx] = FLOOR

    # ------------------------------------------------------------------
    # SPD 3.3.8 reference boss floors (depths 5, 10, 15, 20 and 25)
    # ------------------------------------------------------------------
    @staticmethod
    def _spd_rooms(spec, tiles) -> list[Room]:
        """Room rectangles recovered from the reference floor's floor masks."""
        w, h = spec.width, spec.height
        walk = {FLOOR, WATER, STAIRS}
        seen: set[tuple[int, int]] = set()
        rooms: list[Room] = []
        for ty in range(h):
            for tx in range(w):
                if (tx, ty) in seen or tiles[ty][tx] not in walk:
                    continue
                queue = deque([(tx, ty)])
                seen.add((tx, ty))
                xs = []
                ys = []
                while queue:
                    cx, cy = queue.popleft()
                    xs.append(cx)
                    ys.append(cy)
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + ox, cy + oy
                        if (nx, ny) in seen or not (0 <= nx < w and 0 <= ny < h):
                            continue
                        if tiles[ny][nx] not in walk:
                            continue
                        seen.add((nx, ny))
                        queue.append((nx, ny))
                if len(xs) >= 4:
                    x0, x1 = min(xs), max(xs)
                    y0, y1 = min(ys), max(ys)
                    if x1 - x0 + 1 >= 3 and y1 - y0 + 1 >= 3:
                        rooms.append(Room(x0, y0, x1 - x0 + 1, y1 - y0 + 1))
        if len(rooms) < 4:
            # A single open hall: split the map into four quadrants so the
            # room bookkeeping (loot, keys, FOV) always has usable rooms.
            mid_x, mid_y = w // 2, h // 2
            rooms = [Room(0, 0, mid_x, mid_y),
                     Room(mid_x, 0, w - mid_x, mid_y),
                     Room(0, mid_y, mid_x, h - mid_y),
                     Room(mid_x, mid_y, w - mid_x, h - mid_y)]
        return rooms

    def _place_reference_torches(self, rng: random.Random, level: Level) -> None:
        """Wall-side torches on plain floor, without changing any tile."""
        spots: list[tuple[int, int]] = []
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                if level.tile(tx, ty) != FLOOR:
                    continue
                if (tx, ty) in (level.start_room.center, level.stairs_room.center):
                    continue
                if not any(level.tile(tx + ox, ty + oy) == WALL
                           for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    continue
                if any(abs(tx - sx) + abs(ty - sy) < 3 for sx, sy in level.torch_tiles):
                    continue
                spots.append((tx, ty))
        rng.shuffle(spots)
        for tx, ty in spots[:12]:
            level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
            level.torch_tiles.add((tx, ty))

    def _place_reference_locked_chest(self, rng: random.Random, level: Level,
                                      zone) -> None:
        """The guaranteed locked vault chest and its far-away floor key.

        Uses only existing, reachable floor tiles so the reference terrain
        stays intact; the key always lands in a different room object.
        """
        reachable = self._walkable_region(level, level.start,
                                          blocked_tiles=SOLID | {CHASM})
        trap_tiles = {(int(t.x // TILE), int(t.y // TILE)) for t in level.traps}

        def usable(tx: int, ty: int) -> bool:
            if not (0 <= tx < level.w and 0 <= ty < level.h):
                return False
            if (tx, ty) not in reachable or level.tile(tx, ty) != FLOOR:
                return False
            if (tx, ty) in level.torch_tiles or (tx, ty) in level.solid_props:
                return False
            if (tx, ty) in trap_tiles:
                return False
            px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if not level.can_stand(px, py, 12):
                return False
            if self._near_stairs(level, px, py, 2.5 * TILE):
                return False
            if any(abs(t[0] - px) < 1.5 * TILE and abs(t[1] - py) < 1.5 * TILE
                   for t in level.chests + level.bone_piles):
                return False
            return True

        tiles = [(tx, ty) for ty in range(level.h) for tx in range(level.w)
                 if usable(tx, ty)]
        if not tiles:
            return
        start_tile = _tile_of_obj(level.start)
        ctx, cty = max(tiles, key=lambda t: (
            (t[0] - start_tile[0]) ** 2 + (t[1] - start_tile[1]) ** 2))
        chest_pos = ((ctx + 0.5) * TILE, (cty + 0.5) * TILE)
        chest_room = self._room_at(level, chest_pos[0], chest_pos[1]) or level.start_room
        table = ZONE_LOOT.get(zone.key, ZONE_LOOT["sewers"])
        loot = [gear_drop(rng.choice(table), rng, level.floor)
                for _ in range(rng.randint(2, 3))]
        loot.append(rng.choice(("healing_scroll", "holy_water", "ward_draught")))
        if rng.random() < 0.5:
            loot.append(weighted_food_key(rng))
        level.chests.append(Chest(
            x=chest_pos[0], y=chest_pos[1], loot=loot,
            gold=max(20, rng.randint(14, 30) * max(1, level.floor // 3)),
            locked=True, key_floor=level.floor, generated=True,
            mimic=False, golden_mimic=False))
        key_candidates = []
        for t in tiles:
            if (t[0] - ctx) ** 2 + (t[1] - cty) ** 2 < 25:
                continue
            room = self._room_at(level, (t[0] + 0.5) * TILE,
                                 (t[1] + 0.5) * TILE)
            if room is not None and room is not chest_room:
                key_candidates.append((t, room))
        if key_candidates:
            (ktx, kty), key_room = max(
                key_candidates,
                key=lambda entry: (entry[0][0] - ctx) ** 2
                + (entry[0][1] - cty) ** 2)
        else:
            far_tiles = [t for t in tiles
                         if (t[0] - ctx) ** 2 + (t[1] - cty) ** 2 >= 25]
            if not far_tiles:
                far_tiles = [t for t in tiles if t != (ctx, cty)]
            if not far_tiles:
                return
            ktx, kty = max(far_tiles, key=lambda t: (
                (t[0] - ctx) ** 2 + (t[1] - cty) ** 2))
            # One large reference hall: add a small key room around the key
            # so the room-key invariant (key never in the chest's room) holds.
            key_room = Room(max(0, min(level.w - 3, ktx - 1)),
                            max(0, min(level.h - 3, kty - 1)), 3, 3)
            level.rooms.insert(0, key_room)
            chest_room = self._room_at(level, chest_pos[0], chest_pos[1]) \
                or level.start_room
        level.drop_item("floor_key", "key", (ktx + 0.5) * TILE,
                        (kty + 0.5) * TILE)
        if not hasattr(level, "key_rooms"):
            level.key_rooms = {}
        level.key_rooms["floor_key"] = key_room

    @staticmethod
    def _dm300_routes_ok(level: Level,
                         targets: list[set[tuple[int, int]]]) -> bool:
        """True when dry floor still reaches every target from the start.

        Water is treated as blocked here, so a seeded blob can never cut the
        hero off from a corner pylon, the metal gate, the boss or the stairs.
        """
        start = _tile_of_obj(level.start)
        blocked_tiles = {WATER, PILLAR, STATUE, WALL, RUBBLE, LAVA, CHASM,
                         SLUDGE}
        solids = getattr(level, "solid_props", ()) or ()
        seen = {start}
        queue = deque([start])
        while queue:
            tx, ty = queue.popleft()
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = tx + ox, ty + oy
                if (nx, ny) in seen or not level.in_bounds(nx, ny):
                    continue
                if (nx, ny) in solids:
                    continue
                if level.tile(nx, ny) in blocked_tiles:
                    continue
                seen.add((nx, ny))
                queue.append((nx, ny))
        return all(seen & target for target in targets)

    def _dress_dm300_arena(self, rng: random.Random, level: Level,
                           arena: Room,
                           boss_tile: tuple[int, int] | None = None) -> None:
        """Seed-variable water blocks and exposed iron X wires.

        The octagonal arena, corner pylon sockets, symmetric pillars/statues,
        vents and gate stay fixed; only these floor features scatter over
        valid floor tiles.  Water blobs are path-checked against the start,
        the gate, the boss and all four pylons, and never land on a staircase,
        gate, pylon, vent, torch, chest, boss spawn or the central plaza.
        """
        reserved: set[tuple[int, int]] = set()
        reserved.update(level.boss_gate_tiles)
        reserved.update(level.pylons)
        reserved.update(level.vents)
        reserved.update(level.torch_tiles)
        reserved.update(level.solid_props)
        reserved.update(level.carpets)
        for tx, ty, *_rest in getattr(level, "barricades", ()):
            reserved.add((tx, ty))
        for trap in getattr(level, "traps", ()):
            reserved.add(_tile_of_obj((trap.x, trap.y)))
        for px, py in level.pylons:
            # Keep a clear 3x3 apron around every corner pylon tower.
            for ox in range(-1, 2):
                for oy in range(-1, 2):
                    reserved.add((px + ox, py + oy))
        for sx, sy in (_tile_of_obj(level.start), _tile_of_obj(level.stairs)):
            for ox in range(-2, 3):
                for oy in range(-2, 3):
                    reserved.add((sx + ox, sy + oy))
        for chest in level.chests:
            reserved.add(_tile_of_obj((chest.x, chest.y)))
        for pile in level.bone_piles:
            reserved.add(_tile_of_obj((pile.x, pile.y)))
        if boss_tile is None:
            boss_tile = (_tile_of_obj((level.boss.x, level.boss.y))
                         if level.boss else arena.center)
        # Keep the open central plaza (5x5 around DM-300) completely clear.
        for ox in range(-2, 3):
            for oy in range(-2, 3):
                reserved.add((boss_tile[0] + ox, boss_tile[1] + oy))

        valid = [
            (tx, ty)
            for ty in range(arena.y + 1, arena.y + arena.h - 1)
            for tx in range(arena.x + 1, arena.x + arena.w - 1)
            if level.in_bounds(tx, ty)
            and level.tile(tx, ty) == FLOOR
            and (tx, ty) not in reserved
        ]
        if not valid:
            return
        valid_set = set(valid)
        rng.shuffle(valid)

        # Route targets: stairs, gate, boss plaza and a dry tile beside each
        # corner pylon (the pylon tile itself is a solid pedestal).
        gate_target = set(level.boss_gate_tiles)
        stairs_target = {_tile_of_obj(level.stairs)}
        boss_target = {(boss_tile[0], boss_tile[1])}
        pylon_targets: list[set[tuple[int, int]]] = []
        for px, py in level.pylons:
            pylon_targets.append({
                (px + ox, py + oy) for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if level.in_bounds(px + ox, py + oy)
                and level.tile(px + ox, py + oy) == FLOOR
                and (px + ox, py + oy) not in level.solid_props
            })
        route_targets = [stairs_target, boss_target] + pylon_targets
        if gate_target:
            route_targets.append(gate_target)

        # Water blocks: 3-4 small blobs of 4-7 tiles, each path-checked.
        water: set[tuple[int, int]] = set()
        want_blobs = rng.randint(3, 4)
        placed_blobs = 0
        for _attempt in range(want_blobs * 8):
            if placed_blobs >= want_blobs:
                break
            remaining = [spot for spot in valid if spot not in water]
            if not remaining:
                break
            seed = rng.choice(remaining)
            target = rng.randint(4, 7)
            blob = [seed]
            while len(blob) < target:
                bx, by = rng.choice(blob)
                options = [
                    (bx + ox, by + oy)
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if (bx + ox, by + oy) in valid_set
                    and (bx + ox, by + oy) not in water
                    and (bx + ox, by + oy) not in blob
                ]
                if not options:
                    break
                blob.append(rng.choice(options))
            if len(blob) < 3:
                continue
            for tx, ty in blob:
                level.tiles[ty][tx] = WATER
            if self._dm300_routes_ok(level, route_targets):
                water.update(blob)
                placed_blobs += 1
            else:
                for tx, ty in blob:
                    level.tiles[ty][tx] = FLOOR

        # Exposed iron X wires: 30-38 markers spread over dry floor, never on
        # water, reserved tiles or next to each other (Manhattan spacing >= 3,
        # so there is always a dry step between two live tiles).
        dry = [spot for spot in valid if spot not in water]
        wires: list[tuple[int, int]] = []
        wire_target = min(len(dry), rng.randint(30, 38))
        for spot in dry:
            if len(wires) >= wire_target:
                break
            if all(abs(spot[0] - wx) + abs(spot[1] - wy) >= 3
                   for wx, wy in wires):
                wires.append(spot)
        level.exposed_wires = sorted(wires)

        if not self._dm300_routes_ok(level, route_targets):
            # Defensive fallback: a dry safety floor if a future change ever
            # breaks a route target; keeps the arena playable.
            for tx, ty in water:
                level.tiles[ty][tx] = FLOOR
            level.exposed_wires = []

    @staticmethod
    def _spawn_dm300_crystals(level: Level, spec) -> None:
        """Spawn ONLY the four blue corner crystals of floor 15."""
        from game.bosses.dm300 import Crystal
        crystals = []
        for index, (tx, ty) in enumerate(spec.pylons[:4]):
            crystal = Crystal((tx + 0.5) * TILE, (ty + 0.5) * TILE,
                              index, level.floor)
            crystal.z = 0.0
            crystal.set_active(False)
            crystal.uid = level.next_uid
            level.next_uid += 1
            level.entities.append(crystal)
            crystals.append(crystal)
        level.crystals = crystals
        boss = getattr(level, "boss", None)
        if boss is not None and hasattr(boss, "crystal_order"):
            boss.crystals = list(crystals)
            boss.crystal_order = list(crystals)
            boss.remaining_crystals = len(crystals)

    def _generate_spd_boss(self, floor: int, zone) -> Level | None:
        """Build a boss floor from the 100-seed SPD reference mask."""
        spec = SPD_BOSS_LAYOUTS[floor]
        is_boss_floor = boss_for(floor) is not None
        tiles = [[WALL for _ in range(spec.width)] for _ in range(spec.height)]
        grass: list[tuple[int, int]] = []
        gate_tiles: list[tuple[int, int]] = []
        shelf_cells: list[tuple[int, int]] = []
        for ty, row in enumerate(spec.rows):
            for tx, ch in enumerate(row):
                if ch == "W":
                    tile = WALL
                elif ch == "B":
                    # Reference bookshelf cells: masonry wall plus a real
                    # Bookshelf entity (mesh, collider, occlusion, placement).
                    tile = WALL
                    shelf_cells.append((tx, ty))
                elif ch == "C":
                    # Chasm cells are masonry here: a boss hall never holds
                    # a chasm.
                    tile = WALL
                elif ch == "A":
                    tile = WATER
                elif ch == "D":
                    tile = DOOR
                elif ch == "P":
                    tile = PILLAR
                elif ch == "T":
                    tile = STATUE
                elif ch == "G":
                    tile = FLOOR
                    grass.append((tx, ty))
                elif ch == "=":
                    # DM-300's fixed metal gate: floor tile, blocked while the
                    # boss lives and opened (with the red carpet) on death.
                    tile = FLOOR
                    gate_tiles.append((tx, ty))
                else:  # '.', 'S' entrance/exit markers become floor
                    tile = FLOOR
                tiles[ty][tx] = tile
        sx, sy = spec.start
        gx, gy = spec.stairs
        # The stair markers are world-pixel anchors (the renderer paints the
        # staircases when the boss falls); the tile stays walkable floor.
        tiles[sy][sx] = FLOOR
        tiles[gy][gx] = FLOOR

        rooms = self._spd_rooms(spec, tiles)
        arena = Room(*spec.arena)
        if arena not in rooms:
            rooms.append(arena)
        start_room = next((r for r in rooms if r.contains(sx, sy)), None)
        if start_room is None:
            start_room = Room(sx, sy, 1, 1)
            rooms.insert(0, start_room)
        if not is_boss_floor:
            # Floor 25 is a normal progression floor: the refuge is only the
            # small entrance chamber around the up-stairs, not the whole hall.
            start_room = Room(max(0, sx - 2), max(0, sy - 2), 5, 4)
        start = ((sx + 0.5) * TILE, (sy + 0.5) * TILE)
        stairs = ((gx + 0.5) * TILE, (gy + 0.5) * TILE)
        level = Level(floor, zone, tiles, rooms, start, stairs,
                      self.seed * 1000 + floor)
        level.stairs_up = start
        level.start_room = start_room
        level.stairs_room = arena if is_boss_floor else start_room
        level.arena_room = arena if is_boss_floor else None
        level.small_torches = zone.key == "prison"
        level.boss_floor = is_boss_floor
        level.room_scale = 1.0
        level.lush = random.Random(
            derive_seed(self.seed, floor) ^ 0x9E3779B9).random() < 0.10
        level.spd_reference = True
        # Reference bookshelves (depth_20): real wall-mounted Bookshelf props
        # on the B cells, facing the nearest open floor tile. The wall cell
        # stays solid masonry, so collision, light and sight parity hold.
        for tx, ty in shelf_cells:
            ox, oy = self._shelf_facing(tiles, tx, ty, spec.width, spec.height)
            level.bookshelves.append(Bookshelf(tx=tx, ty=ty, ox=ox, oy=oy))

        rng = random.Random(derive_seed(self.seed, floor))
        self._place_reference_torches(rng, level)
        self._place_hanging_skeletons(rng, level)

        # Reference-specific prop dressing (never mutates the terrain mask).
        if spec.boss_key == "goo":
            for tx, ty in grass:
                veg = Vegetation(tx=tx, ty=ty,
                                 height=0.94 + 0.26 * ((tx * 7 + ty * 13) % 5) / 4.0)
                level.vegetation.append(veg)
                level.vegetation_blocks.add((tx, ty))
        elif spec.boss_key == "dm300":
            level.pylons = list(spec.pylons)
            level.crystal_tiles = list(spec.pylons)
            level.vents = list(spec.vents)
            level.boss_gate_tiles = list(gate_tiles or spec.gate)
            # The four corner crystal tiles stay walkable floor: ONLY the four
            # blue Crystal entities anchor there (no sand crystal props, no
            # static socket colliders or spawners).
            # One-tile-wide red carpet strip: stairs -> north corridor -> gate.
            # It is laid from the start so it is visible during the fight,
            # the gate-sink cutscene and after the exit opens.
            if level.boss_gate_tiles:
                gate_row = min(gy for _gx, gy in level.boss_gate_tiles)
                carpet_x = spec.stairs[0]
                strip: list[tuple[int, int]] = []
                for ty in range(spec.stairs[1], gate_row + 1):
                    if (level.in_bounds(carpet_x, ty)
                            and level.tile(carpet_x, ty) == FLOOR
                            and (carpet_x, ty) not in level.solid_props):
                        strip.append((carpet_x, ty))
                level.boss_carpet_tiles = strip
                # The dwarven carpet blocks around the gate stay visible for
                # the whole encounter: boss fight, cutscene and after.
                for tile in strip:
                    level.carpets[tile] = "hall"
            # The reference torch scatter runs before this branch: keep the
            # fixed mechanics tiles (pylon sockets, vents, gate, carpet strip
            # and the boss's 3x3 patch) free of torches so nothing covers the
            # arena features.
            protected = set(level.pylons) | set(level.vents) \
                | set(level.boss_gate_tiles) | set(level.boss_carpet_tiles)
            protected.add(spec.stairs)
            protected.add(spec.start)
            for cx_t, cy_t in level.pylons:
                for ox in range(-1, 2):
                    for oy in range(-1, 2):
                        protected.add((cx_t + ox, cy_t + oy))
            for ox in range(-1, 2):
                for oy in range(-1, 2):
                    protected.add((spec.boss_tile[0] + ox, spec.boss_tile[1] + oy))
                    protected.add((spec.start[0] + ox, spec.start[1] + oy))
            level.torch_tiles.difference_update(protected)
            level.torches = [
                (tx, ty) for tx, ty in level.torches
                if (int(tx // TILE), int(ty // TILE)) not in protected
            ]
            self._dress_dm300_arena(rng, level, arena, spec.boss_tile)
        elif spec.boss_key == "dwarf_king":
            # The throne element sits at the Dwarf King's own reference tile
            # (the head of the upper hall). The king spawns on this exact
            # tile and stays pinned to it while his throne shield is active.
            tx, ty = spec.boss_tile
            if level.tile(tx, ty) == FLOOR:
                level.throne = (tx, ty)
            else:
                spot = _nearest_reference_spot(level, tx, ty, 16)
                if spot is not None:
                    level.throne = (int(spot[0] // TILE), int(spot[1] // TILE))
            for ty_c in range(39, 44):
                for tx_c in (6, 7, 8):
                    if level.tile(tx_c, ty_c) == FLOOR and (tx_c, ty_c) != level.throne:
                        level.carpets[(tx_c, ty_c)] = "hall"
            start_anchor = Room(sx, sy, 1, 1)
            self._place_dwarven_carpets(rng, level, start_anchor, arena)
            if level.throne is not None:
                level.carpets.pop(level.throne, None)
            self._place_broken_walls(rng, level)
            # The northern dwarven doorway (closest to the stairs) is the
            # gate that sinks in the Dwarf King's half-side death cutscene.
            doors = [(tx, ty) for ty, row in enumerate(spec.rows)
                     for tx, ch in enumerate(row) if ch == "D"]
            if doors:
                level.dwarf_gate_tile = min(
                    doors, key=lambda t: abs(t[1] - spec.stairs[1]))
        elif spec.boss_key == "halls":
            # Floor 25: final Demon Halls floor before Yog-Dzewa, rebuilt
            # from the depth_25 reference maps. Seeded water pools are the
            # reference's main hazard (about 15% water per map).
            self._paint_reference_water(rng, level, spec)

        # Boss floors have zero traps and zero loot/containers; ordinary
        # reference floors (25) keep their full trap, chest and loot spread.
        if not is_boss_floor:
            self._place_traps(level, rng, floor, start_room)
            self._place_reference_locked_chest(rng, level, zone)
            self._place_loot(level, rng, zone, start_room)
            self._enforce_spd_parity(rng, level)
            self._ensure_food_supply(rng, level)
        self._fill_prop_grid(level)

        # The boss is the only generated enemy on the boss floors; DM-300's
        # four blue corner crystals are spawned as inanimate structures.
        # Floor 25 is a normal Demon Halls floor: it gets the regular roster
        # and traps, zero boss entity and zero Yog-Dzewa trigger.
        if is_boss_floor:
            self._place_boss(level, spec.boss_key, arena, floor,
                             spot_tile=spec.boss_tile, keep_tiles=True)
            if spec.boss_key == "dm300":
                self._spawn_dm300_crystals(level, spec)
        else:
            level.boss = None
            level.exit_locked = False
            level.boss_floor = False
            self._populate(level, rng, floor, zone, start_room, start_room,
                           start_room)
        # Strict zero-trap/zero-loot rule on EVERY boss floor.
        level.sanitize_boss_floor()
        if not self._connected(level, level.start, level.stairs):
            return None
        level.update_fov(level.start[0], level.start[1], radius=10, force=True)
        return level

    @staticmethod
    def _shelf_facing(tiles, tx: int, ty: int, w: int, h: int) -> tuple[float, float]:
        """Direction from a wall shelf cell toward the nearest open floor."""
        for ring in range(1, 5):
            for oy in range(-ring, ring + 1):
                for ox in range(-ring, ring + 1):
                    if max(abs(ox), abs(oy)) != ring:
                        continue
                    nx, ny = tx + ox, ty + oy
                    if 0 <= nx < w and 0 <= ny < h and tiles[ny][nx] == FLOOR:
                        length = math.hypot(ox, oy) or 1.0
                        return (ox / length, oy / length)
        return (0.0, 1.0)

    def _paint_reference_water(self, rng: random.Random, level: Level, spec) -> None:
        """Seeded depth_25 water pools with start/stairs and routes kept clear."""
        area = Room(4, 6, spec.width - 8, spec.height - 10)
        sx, sy = spec.start
        gx, gy = spec.stairs
        for _ in range(14):
            px = rng.randint(area.x + 2, area.x + area.w - 3)
            py = rng.randint(area.y + 2, area.y + area.h - 3)
            if abs(px - sx) <= 2 and abs(py - sy) <= 2:
                continue
            if abs(px - gx) <= 2 and abs(py - gy) <= 2:
                continue
            self._paint_blob(rng, level, area, WATER, (px, py),
                             rng.randint(10, 18))
        # Never flood the entrance chamber, the stairs' approach or a torch.
        for cx, cy in ((sx, sy), (gx, gy)):
            for oy in range(-1, 2):
                for ox in range(-1, 2):
                    nx, ny = cx + ox, cy + oy
                    if level.in_bounds(nx, ny) and level.tile(nx, ny) == WATER:
                        level.tiles[ny][nx] = FLOOR
        for tx, ty in getattr(level, "torch_tiles", ()):
            if level.in_bounds(tx, ty) and level.tile(tx, ty) == WATER:
                level.tiles[ty][tx] = FLOOR
        if not self._connected(level, level.start, level.stairs):
            for ty in range(level.h):
                for tx in range(level.w):
                    if level.tiles[ty][tx] == WATER:
                        level.tiles[ty][tx] = FLOOR
        level.reference_water_tiles = sum(row.count(WATER) for row in level.tiles)

    def _generate_final(self, floor: int, zone) -> Level | None:
        tiles = [[WALL for _ in range(WIDTH)] for _ in range(HEIGHT)]
        arena = Room(*self.FINAL_ARENA)
        start_room = Room(24, 1, 12, 4)
        # One masonry row separates the exit chamber from the arena; its
        # single opening is a real archway between solid wall blocks.
        stair_room = Room(24, 37, 12, 5)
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
        # The exit chamber opens off the hall through one walled archway.
        tiles[36][30] = FLOOR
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

        # Floor 26 is a boss floor: zero chests, zero loose loot, zero traps.
        self._place_boss(level, "yog_dzewa", arena, floor)
        level.sanitize_boss_floor()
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
        # A boss floor that had to fall back still needs its boss: without one
        # the descent would never unlock and the run could not continue.
        boss_key = boss_for(floor)
        if boss_key:
            self._place_boss(level, boss_key, room, floor)
            level.boss_floor = True
        else:
            self._place_traps(level, rng, floor, room)
        level.sanitize_boss_floor()
        level.update_fov(start[0], start[1], 12, force=True)
        return level
