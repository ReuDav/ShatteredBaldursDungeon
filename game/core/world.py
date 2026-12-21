"""The dungeon level: tiles, collision, line of sight, hazards and loot.

No pygame here: everything is expressed in world pixels / tile coordinates so
the same level can be simulated headless in tests.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from game.config import TILE
from game.core.dice_and_rules import Dice
from game.core.entities import Entity, Monster
from game.data.bestiary import make_monster

# Tile ids -------------------------------------------------------------------
WALL = 0
FLOOR = 1
DOOR = 2
WATER = 3
STAIRS = 4
PILLAR = 5
RUBBLE = 6
LAVA = 7
# A chasm is a hole in the dungeon floor: it is not standable (so nothing can
# walk over it by accident) but it does not block sight, and the hero can jump
# across or deliberately drop into it.  Chasms are crossed only through the
# explicit "Szakadék" confirmation dialog.
CHASM = 8
# A dwarven statue is solid (you cannot walk through it) but it is carved open
# enough that sight still passes: it blocks movement, never line of sight.
STATUE = 9
# Sewer sludge ("trutyi"): yellow-green/olive muck lying on the floor.  It is
# walkable like shallow water, but it slows every step and conceals the hero;
# it never blocks movement or sight.
SLUDGE = 10

TILE_NAMES = {
    WALL: "fal", FLOOR: "padló", DOOR: "ajtó", WATER: "víz", STAIRS: "lépcső",
    PILLAR: "oszlop", RUBBLE: "törmelék", LAVA: "láva", CHASM: "szakadék",
    STATUE: "törp szobor", SLUDGE: "trutyi",
}

WALKABLE = frozenset({FLOOR, DOOR, WATER, STAIRS, LAVA, SLUDGE})
# Aquatic creatures (piranhas) may stand and move only on water tiles.
WATER_TILES = frozenset({WATER})
SLUDGE_TILES = frozenset({SLUDGE})
# Step interaction: wading in sludge costs more time than plain floor.
SLUDGE_SPEED_FACTOR = 0.55
# Sight interaction: the muck hides the hero (reduced view and aggro range).
SLUDGE_VISION_FACTOR = 0.75
SLUDGE_AGGRO_FACTOR = 0.70
SOLID = frozenset({WALL, PILLAR, RUBBLE, STATUE})
# Sight passes through a statue and sludge: only real masonry is opaque.
OPAQUE = frozenset({WALL, PILLAR, RUBBLE})
# Tiles a jump can carry the hero over (used by pathfinding and the jump check).
CHASM_TILES = frozenset({CHASM})

# Wall-mounted shelves burn for five seconds from each ignition before the
# shelf turns to ash and its own wall cell opens.
BOOKSHELF_BURN_SECONDS = 5.0


@dataclass
class Trap:
    x: float
    y: float
    key: str
    name: str
    dice: Dice
    save_dc: int
    damage_type: str = "physical"
    status_key: str | None = None
    armed: bool = True
    revealed: bool = False
    # Trap behaviour key: fire_small, freeze, alarm, curse, ...  ``damage``
    # alone leaves the plain dice/damage trap.
    effect: str = "damage"
    # Free-form extra payload (reserved for future trap variants).
    power: int = 0
    # Countdown of the triggered flash: 0.75 -> 0 after the mechanism fires.
    trigger_anim: float = 0.0

    @property
    def radius(self) -> int:
        return 14

    @property
    def state(self) -> str:
        """``undiscovered`` | ``discovered`` | ``triggered``."""
        if not self.armed:
            return "triggered"
        return "discovered" if self.revealed else "undiscovered"


@dataclass
class HazardField:
    x: float
    y: float
    radius: float
    duration: float
    dps: float
    damage_type: str
    team: str
    color: tuple[int, int, int]
    status_key: str | None = None
    elapsed: float = 0.0
    tick_accum: float = 0.0

    @property
    def expired(self) -> bool:
        return self.elapsed >= self.duration


@dataclass
class Corpse:
    x: float
    y: float
    monster_key: str
    floor: int
    delay: float
    name: str
    timer: float = 0.0
    # How many times the monster has already risen.  A ghoul rises at most
    # once: its second death is permanent and leaves no new corpse.
    revive_count: int = 0
    # Identity of the monster that left the corpse, so the risen ghoul keeps
    # its persistent-floor identity across save/load.
    uid: int | None = None

    def destroy(self) -> None:
        self.timer = -999.0


@dataclass
class GroundItem:
    x: float
    y: float
    key: str
    category: str
    # Items the player deliberately dropped are never vacuumed up by walking
    # over them: only the dedicated pickup key can take them back.
    dropped: bool = False


@dataclass
class Chest:
    """A 3D chest that can be opened once for loot and gold."""
    x: float
    y: float
    loot: list[str] = field(default_factory=list)
    gold: int = 0
    opened: bool = False
    # A locked chest stays sealed until the floor key (found on the other side
    # of the same floor) is in the backpack.  ``key_floor`` pins the key to its
    # own floor: a key from floor 4 never opens the vault on floor 5.
    locked: bool = False
    key_floor: int = 0
    # A mimic chest is decided when the floor is generated, so its very faint
    # reddish-brown shell is visible *before* the lid is touched.  Opening it
    # spawns the creature exactly on this chest's position.
    mimic: bool = False
    # The diamond vault: a second, richer lock that only the diamond key
    # (found in the bone heap of the vault chamber) opens.  It is deliberately
    # *not* the room's door, so taking the key can never seal the hero in.
    diamond_locked: bool = False
    # Set when the chest turned out to be a mimic: the chest mesh disappears
    # and the creature stands in its place.
    consumed: bool = False
    # Golden Mimic (SPD golden branch: unique treasure, pre-upgraded gear,
    # locked and diamond chests at depth > 1, 1/10 chance).  A golden mimic
    # never needs a key: the creature replaces the lock.
    golden_mimic: bool = False
    # True for chests placed by the dungeon generator: their mimic chance was
    # already rolled once at generation time (SPD 1/20 normal, 1/10 golden),
    # so opening them never rolls again.
    generated: bool = False

    @property
    def global_position(self) -> tuple[float, float]:
        """World-pixel position of the chest (the mimic spawn point)."""
        return (float(self.x), float(self.y))


@dataclass
class BonePile:
    """A bone heap: mostly coins/bones, rarely a hostile wraith."""
    x: float
    y: float
    gold: int = 0
    disturbed: bool = False
    # A guaranteed find hidden in the heap (the diamond key of the vault).
    special_key: str | None = None


@dataclass
class Backpack:
    """The Ankh's green rucksack: the rest of the hero's loot, left behind.

    Dropped on a random walkable tile of the floor when the Ankh revives the
    hero.  Walking up to it (or pressing E) empties it into the backpack; the
    bag itself stays on the floor as an opened green sack.
    """
    x: float
    y: float
    items: list[str] = field(default_factory=list)
    gold: int = 0
    opened: bool = False


@dataclass
class Bookshelf:
    """A dwarven library shelf, mounted on a wall tile facing the room.

    The shelf lives on the masonry (so it never blocks a route).  ``ox``/``oy``
    point at the open floor it faces.  A burning shelf sets fire to anything
    that touches it and, slowly, to the vegetation and shelves beside it.
    """
    tx: int
    ty: int
    ox: float
    oy: float
    burning: float = 0.0
    charred: bool = False

    @property
    def world(self) -> tuple[float, float]:
        return ((self.tx + 0.5 + self.ox * 0.42) * TILE,
                (self.ty + 0.5 + self.oy * 0.42) * TILE)


@dataclass
class Vegetation:
    """A waist/character-high grass block.

    Standing in it gives the hero a 30% chance to stay unnoticed (a separate
    rule from the caves' dense mushroom clusters).  Fire burns it down slowly
    and leaves a charred patch behind.
    """
    tx: int
    ty: int
    height: float = 1.05
    burning: float = 0.0
    charred: bool = False
    # The hero walked through the clump: shown as low trampled grass until it
    # burns.  Visual state only; the concealment rule is unchanged.
    trampled: bool = False


@dataclass
class Room:
    x: int
    y: int
    w: int
    h: int

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2

    def contains(self, tx: int, ty: int) -> bool:
        return self.x <= tx < self.x + self.w and self.y <= ty < self.y + self.h

    @property
    def rect_px(self) -> tuple[int, int, int, int]:
        return self.x * TILE, self.y * TILE, self.w * TILE, self.h * TILE


class Level:
    def __init__(
        self,
        floor: int,
        zone,
        tiles: list[list[int]],
        rooms: list[Room],
        start: tuple[float, float],
        stairs: tuple[float, float],
        seed: int,
    ) -> None:
        self.floor = floor
        self.zone = zone
        self.tiles = tiles
        self.rooms = rooms
        self.start = start
        self.stairs = stairs
        self.stairs_up = start
        self.seed = seed
        self.w = len(tiles[0])
        self.h = len(tiles)
        self.entities: list[Monster] = []
        self.items: list[GroundItem] = []
        self.chests: list[Chest] = []
        self.bone_piles: list[BonePile] = []
        # Ankh death drops: green rucksacks full of the loot the hero lost.
        self.backpacks: list[Backpack] = []
        # Cave mushroom clusters: (tile_x, tile_y, mushroom_count).  Standing on
        # a dense cluster (8+) gives a 20% chance that a monster fails to spot
        # the hero, which makes the caves' corners worth using.
        self.mushroom_blocks: list[tuple[int, int, int]] = []
        # Dwarven city dressing: carpet tiles, solid-but-see-through statues,
        # wall-mounted bookshelves and deliberately broken masonry.
        self.carpets: dict[tuple[int, int], str] = {}
        self.statues: list[tuple[int, int]] = []
        self.bookshelves: list[Bookshelf] = []
        # Rare overlapping statues keep their own collision after the shelf's
        # supporting wall cell becomes floor.
        self._ash_solid_props: set[tuple[int, int]] = set()
        self.broken_walls: list[tuple[int, int, str]] = []
        self.library_room: Room | None = None
        # Tall vegetation: (tile, height) plus a fast lookup set for the AI.
        self.vegetation: list[Vegetation] = []
        self.vegetation_blocks: set[tuple[int, int]] = set()
        self.fire_timer = 0.0
        # Barricades / stone columns / crates.  They are solid scenery: the
        # tile stays FLOOR but the prop blocks movement and sight like a wall.
        self.barricades: list[tuple[int, int, str, float]] = []
        # Solid floor props (barrels, region decorations, crates, columns).
        # Every tile here is an impassable obstacle for movement, pathfinding
        # and line of sight, but the underlying tile stays FLOOR for rendering.
        self.solid_props: set[tuple[int, int]] = set()
        # Planned decor props: (tx, ty, mesh_key, kind, glow).  The generator
        # fills this list so collision and rendering share the same tiles.
        self.decor_props: list[tuple[int, int, str, str, float]] = []
        # Interactive regional signs: planned once per floor and shared by the
        # renderer and the proximity/click handler (see decor_placement).
        self.signs: list[dict] | None = None
        self.traps: list[Trap] = []
        self.hazards: list[HazardField] = []
        self.corpses: list[Corpse] = []
        self.torches: list[tuple[float, float]] = []
        # Tiles that carry a torch.  Every later dressing pass skips these, so
        # a fence, barricade, statue, mushroom or trap never shares the tile.
        self.torch_tiles: set[tuple[int, int]] = set()
        # Shared occupancy view of the dressing layer: tile -> prop name
        # ("TORCH", "STATUE", "PYLON", ...).  Built once per level so the
        # renderer, the tools and the tests can read the same truth.
        self.prop_grid: dict[tuple[int, int], str] = {}
        self.explored: set[tuple[int, int]] = set()
        self.visible: set[tuple[int, int]] = set()
        # Doors start closed: they block line of sight (and the room behind
        # them) until the hero steps onto the tile and opens it.
        self.opened_doors: set[tuple[int, int]] = set()
        # Healing well (2% per floor): a small well in a separate room that
        # restores full HP and purges every debuff once.
        self.well: tuple[float, float] | None = None
        # The dedicated merchant chamber on floors 6 / 11 / 16 / 21.
        self.shop_room: Room | None = None
        self.shop: dict | None = None
        self.shop_door: tuple[int, int] | None = None
        self.well_used = False
        # The diamond vault: a closed side chamber holding a bone heap with the
        # diamond key and a diamond-locked chest.  Falling into a chasm has a
        # 10% chance to drop the hero straight into it.
        self.diamond_room: Room | None = None
        self.diamond_chest_index: int | None = None
        # Demon halls: the red warrior spawner room and its portal.
        self.demon_spawn_room: Room | None = None
        self.demon_portal: tuple[float, float] | None = None
        self.demon_spawn_timer: float = 0.0
        self.demon_spawn_limit = 3
        # Whether this floor is a boss arena (the up-stairs room is a refuge
        # only on ordinary floors, never inside a boss fight).
        self.boss_floor = False
        # Special floor modifiers (rolled by the generator): a lush, wet level
        # (10%), oversized rooms (5%).
        self.lush = False
        self.room_scale = 1.0
        # Prison dressing: wall-mounted, upside-down shackled skeletons.
        self.hanging_skeletons: list[tuple[int, int]] = []
        self.small_torches = False
        self.exit_locked = False
        self.boss = None
        self.boss_defeated = False
        # Special and hidden rooms: room type -> the room it decorates.
        self.special_rooms: dict[str, Room] = {}
        # Standing stone altars (the centre of an altar room).
        self.altars: list[tuple[int, int]] = []
        # Boss-arena dressing: deterministic, seed-driven decorations the
        # renderer draws on top of the tiles (they never block a route).
        self.arena_room: Room | None = None
        self.pylons: list[tuple[int, int]] = []
        self.throne: tuple[int, int] | None = None
        self.skull_pillars: list[tuple[int, int]] = []
        self.dais: list[tuple[int, int, int]] = []
        # Biome key of the merchant chamber's own floor style.
        self.shop_style: str | None = None
        self._last_fov_pos: tuple[float, float] | None = None
        self.lava_timer = 0.0
        self.discovered_corpses: set[int] = set()
        # Monsters killed on this floor.  The entity itself is removed from
        # ``entities`` by the engine cleanup, so this set is the durable record
        # the persistent floor state (and the save) uses to never respawn them.
        self.dead_uids: set[int] = set()
        # Monotonic id for generated monsters; used by the persistent floor
        # state to remember exactly which of them were killed.
        self.next_uid = 0

    # --- tile helpers --------------------------------------------------------
    def in_bounds(self, tx: int, ty: int) -> bool:
        return 0 <= tx < self.w and 0 <= ty < self.h

    def tile(self, tx: int, ty: int) -> int:
        if self.in_bounds(tx, ty):
            return self.tiles[ty][tx]
        return WALL

    def set_tile(self, tx: int, ty: int, value: int) -> None:
        if self.in_bounds(tx, ty):
            self.tiles[ty][tx] = value

    def tile_at_px(self, px: float, py: float) -> int:
        return self.tile(int(px // TILE), int(py // TILE))

    def is_water(self, px: float, py: float) -> bool:
        return self.tile_at_px(px, py) == WATER

    def is_lava(self, px: float, py: float) -> bool:
        return self.tile_at_px(px, py) == LAVA

    def is_sludge(self, px: float, py: float) -> bool:
        return self.tile_at_px(px, py) == SLUDGE

    def is_solid_tile(self, tx: int, ty: int) -> bool:
        """True when the tile is a wall-like obstacle (tile or solid prop)."""
        return (self.tile(tx, ty) in SOLID or (tx, ty) in self.solid_props
                or (tx, ty) in self._ash_solid_props)

    def blocks_sight(self, tx: int, ty: int) -> bool:
        """Walls and solid props block vision; closed doors block it too.

        Walking onto a door tile opens it (see :meth:`update_fov`), so the room
        behind it only becomes visible after the hero actually stepped through.
        A dwarven statue stays see-through (it is carve-work, not masonry).
        """
        tile = self.tile(tx, ty)
        if tile in OPAQUE or (tx, ty) in self.solid_props:
            return True
        return tile == DOOR and (tx, ty) not in self.opened_doors

    def open_door(self, tx: int, ty: int) -> bool:
        if self.tile(tx, ty) != DOOR or (tx, ty) in self.opened_doors:
            return False
        self.opened_doors.add((tx, ty))
        return True

    def is_cover(self, tx: int, ty: int) -> bool:
        return self.blocks_sight(tx, ty)

    def is_solid_px(self, px: float, py: float) -> bool:
        tile = int(px // TILE), int(py // TILE)
        return (tile in self.solid_props or tile in self._ash_solid_props
                or self.tile(*tile) in SOLID)

    def can_stand(self, px: float, py: float, radius: int,
                  allow_chasm: bool = False,
                  allowed: frozenset[int] | set[int] | None = None) -> bool:
        """True when this footprint fits on walkable ground.

        ``allow_chasm`` is used only by a levitating hero: the void is still
        not floor, but the potion lets them glide across it.  ``allowed``
        narrows the footprint to an explicit tile set (piranhas: WATER only).
        """
        for ox, oy in ((-radius, -radius), (radius, -radius), (-radius, radius), (radius, radius)):
            tx = int((px + ox) // TILE)
            ty = int((py + oy) // TILE)
            if (tx, ty) in self.solid_props or (tx, ty) in self._ash_solid_props:
                return False
            tile = self.tile(tx, ty)
            if tile not in WALKABLE and not (allow_chasm and tile == CHASM):
                return False
            if allowed is not None and tile not in allowed:
                return False
        return True

    def can_swim(self, px: float, py: float, radius: int = 0) -> bool:
        """True when the whole footprint sits on water tiles."""
        return self.can_stand(px, py, radius, allowed=WATER_TILES)

    # --- ground snapping ----------------------------------------------------
    # The dungeon is a flat floor at z=0.  Every spawn point is validated with
    # these helpers so nothing (monster, chest, loot, stair) can end up inside
    # a wall or below the walkable surface.
    def ground_height(self, px: float, py: float) -> float:
        """Height of the walkable floor under ``(px, py)``; -1 if solid."""
        tile = int(px // TILE), int(py // TILE)
        if tile in self.solid_props:
            return -1.0
        return 0.0 if self.tile_at_px(px, py) in WALKABLE else -1.0

    def is_on_floor(self, px: float, py: float, radius: int = 11,
                    allowed: frozenset[int] | set[int] | None = None) -> bool:
        if allowed is not None and self.tile_at_px(px, py) not in allowed:
            return False
        return self.ground_height(px, py) >= 0.0 and \
            self.can_stand(px, py, radius, allowed=allowed)

    def snap_to_floor(self, px: float, py: float, radius: int = 11,
                      max_ring: int = 10,
                      allowed: frozenset[int] | set[int] | None = None
                      ) -> tuple[float, float] | None:
        """Nearest walkable tile centre for a spawn point (or None).

        Checks the tile itself first, then expanding tile rings, and finally
        the level start as a last resort so a spawn never lands in masonry.
        An ``allowed`` tile set restricts the search (e.g. water for piranhas)
        and never falls back to a non-allowed start tile.
        """
        if self.is_on_floor(px, py, radius, allowed=allowed):
            return px, py
        tx, ty = int(px // TILE), int(py // TILE)
        best = None
        best_distance = 1e9
        for ring in range(1, max_ring + 1):
            found = False
            for oy in range(-ring, ring + 1):
                for ox in range(-ring, ring + 1):
                    if max(abs(ox), abs(oy)) != ring:
                        continue
                    nx, ny = (tx + ox + 0.5) * TILE, (ty + oy + 0.5) * TILE
                    if not self.is_on_floor(nx, ny, radius, allowed=allowed):
                        continue
                    distance = math.hypot(nx - px, ny - py)
                    if distance < best_distance:
                        best, best_distance = (nx, ny), distance
                        found = True
            if found:
                return best
        if allowed is not None:
            return None
        return self.start if self.is_on_floor(self.start[0], self.start[1], radius) else None

    def ensure_on_floor(self, entity) -> bool:
        """Snap an entity back onto walkable ground.  Returns True if moved."""
        entity.z = max(0.0, float(getattr(entity, "z", 0.0)))
        aquatic = "aquatic" in getattr(entity, "traits", ())
        allowed = WATER_TILES if aquatic else None
        if self.can_stand(entity.x, entity.y, entity.radius, allowed=allowed):
            return False
        spot = self.snap_to_floor(entity.x, entity.y, entity.radius,
                                  allowed=allowed)
        if spot is None:
            if aquatic:
                return False
            spot = self.start
        entity.x, entity.y = spot
        entity.z = 0.0
        return True

    def is_visible_px(self, px: float, py: float) -> bool:
        """Line-of-sight visibility for the current frame (fog of war)."""
        return (int(px // TILE), int(py // TILE)) in self.visible

    # --- line of sight / rays ------------------------------------------------
    def has_los(self, a: tuple[float, float], b: tuple[float, float]) -> bool:
        tx, ty = int(a[0] // TILE), int(a[1] // TILE)
        ex, ey = int(b[0] // TILE), int(b[1] // TILE)
        return self._los_tiles(tx, ty, ex, ey)

    def _los_tiles(self, x0: int, y0: int, x1: int, y1: int) -> bool:
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        steps = 0
        while True:
            if (x, y) != (x0, y0) and (x, y) != (x1, y1):
                if (x, y) in self.solid_props:
                    return False
                tile = self.tile(x, y)
                if tile in OPAQUE:
                    return False
                if tile == DOOR and (x, y) not in self.opened_doors:
                    return False
            if x == x1 and y == y1:
                return True
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy
            steps += 1
            if steps > 256:
                return False

    def raycast(self, px: float, py: float, angle: float, max_dist: float) -> tuple[float, float, float]:
        """Return the first wall/cover hit along a ray (endpoint + distance)."""
        dx = math.cos(angle)
        dy = math.sin(angle)
        traveled = 0.0
        step = 6.0
        while traveled < max_dist:
            test_x = px + dx * traveled
            test_y = py + dy * traveled
            if self.is_solid_px(test_x, test_y):
                return test_x, test_y, traveled
            traveled += step
        return px + dx * max_dist, py + dy * max_dist, max_dist

    # --- field of view -------------------------------------------------------
    def update_fov(self, px: float, py: float, radius: int = 10, force: bool = False) -> None:
        # Stepping onto a door opens it, which instantly widens the view behind
        # it; recompute even when the hero only moved a few pixels.
        door_tile = (int(px // TILE), int(py // TILE))
        if self.open_door(*door_tile):
            force = True
        if not force and self._last_fov_pos is not None:
            if math.hypot(px - self._last_fov_pos[0], py - self._last_fov_pos[1]) < 18:
                return
        self._last_fov_pos = (px, py)
        cx, cy = int(px // TILE), int(py // TILE)
        # Standing in tall grass halves the hero's vision radius (SPD high grass).
        if (cx, cy) in self.vegetation_blocks:
            from game.data.spd_parity import GRASS_VISION_FACTOR
            radius = max(1, int(round(radius * GRASS_VISION_FACTOR)))
        # Sewer sludge hides the hero too: the muck narrows the view around him.
        if self.tile(cx, cy) == SLUDGE:
            radius = max(1, int(round(radius * SLUDGE_VISION_FACTOR)))
        # Walking through tall grass flattens that clump (visual only).
        for veg in self.vegetation:
            if (veg.tx, veg.ty) == (cx, cy) and not veg.trampled:
                veg.trampled = True
                break
        visible: set[tuple[int, int]] = set()
        for ty in range(cy - radius, cy + radius + 1):
            for tx in range(cx - radius, cx + radius + 1):
                if not self.in_bounds(tx, ty):
                    continue
                if (tx - cx) ** 2 + (ty - cy) ** 2 > radius * radius:
                    continue
                if self._los_tiles(cx, cy, tx, ty):
                    visible.add((tx, ty))
        self.visible = visible
        self.explored |= visible

    # --- environment ---------------------------------------------------------
    def update_environment(self, dt: float, engine) -> None:
        """Tick hazards, traps, lava and ghoul corpses.  Called by the engine."""
        player = engine.player

        # Fire spread: a burning bookshelf ignites creatures that touch it,
        # nearby vegetation and (slowly) the next shelf.  Grass burns down at
        # its own pace instead of exploding into a fireball.
        self.update_fires(dt, engine)

        # hazards damage every 0.5 s
        for hazard in list(self.hazards):
            hazard.elapsed += dt
            hazard.tick_accum += dt
            if hazard.tick_accum >= 0.5:
                hazard.tick_accum -= 0.5
                for entity in engine.all_entities():
                    if not entity.alive or entity.team == hazard.team:
                        continue
                    if entity.distance_to((hazard.x, hazard.y)) <= hazard.radius + entity.radius:
                        amount = max(1, int(hazard.dps * 0.5))
                        engine.apply_damage(entity, amount, hazard.damage_type, None, category="damage")
                        if hazard.status_key:
                            engine.try_status(entity, hazard.status_key, dc=13, stat="CON", quiet=True)
            if hazard.expired:
                self.hazards.remove(hazard)

        # lava tiles
        self.lava_timer += dt
        if self.lava_timer >= 0.6:
            self.lava_timer = 0.0
            for entity in engine.all_entities():
                if entity.alive and self.is_lava(entity.x, entity.y):
                    engine.apply_damage(entity, 3, "fire", None, category="damage")
                    engine.try_status(entity, "burn", dc=13, stat="CON", quiet=True)

        # traps (a levitating hero floats over them)
        for trap in self.traps:
            if trap.trigger_anim > 0:
                trap.trigger_anim = max(0.0, trap.trigger_anim - dt)
            if not trap.armed:
                continue
            # A mechanism reveals itself once the hero is close enough to make
            # out the emblem, long before it actually fires.  The check must
            # use line of sight: proximity alone would reveal (and log) traps
            # through walls, closed doors or other opaque cover.
            if (not trap.revealed and player.alive
                    and player.distance_to((trap.x, trap.y)) <= 2.4 * TILE
                    and self.has_los((player.x, player.y), (trap.x, trap.y))):
                trap.revealed = True
                engine.log.add(f"Csapdát fedezel fel: {trap.name}.", "system")
            if player.statuses.has("levitate"):
                continue
            if player.alive and player.distance_to((trap.x, trap.y)) < trap.radius + player.radius * 0.4:
                engine.trigger_trap(trap)

        # corpses: ghouls rise again unless the corpse was destroyed
        for corpse in list(self.corpses):
            corpse.timer += dt
            if corpse.timer >= corpse.delay:
                self.corpses.remove(corpse)
                monster = make_monster(corpse.monster_key, corpse.x, corpse.y, self.floor)
                monster.hp = max(1, int(monster.max_hp * 0.6))
                monster.revive_count = int(corpse.revive_count) + 1
                monster.uid = corpse.uid
                if corpse.uid is not None:
                    self.dead_uids.discard(int(corpse.uid))
                # A revived ghoul must stand on the floor, never inside it.
                self.ensure_on_floor(monster)
                self.entities.append(monster)
                if monster.revive_count >= 1:
                    engine.log.add(
                        f"{corpse.name} másodszor is felkel - ez az utolsó élete! "
                        f"A következő halál végleges.", "combat")
                else:
                    engine.log.add(f"{corpse.name} teteme felkel! Végezz vele "
                                   f"véglegesen (E a tetemnél).", "combat")

    # --- fire and vegetation ------------------------------------------------
    def _ash_bookshelf(self, shelf: Bookshelf) -> None:
        """Burn only the shelf's own wall cell away; keep every other prop."""
        shelf.burning = 0.0
        shelf.charred = True
        if self.tile(shelf.tx, shelf.ty) == WALL:
            pos = (shelf.tx, shelf.ty)
            # A carved statue sharing the cell stays solid for movement, but
            # remains see-through like before.
            if pos in self.statues or self.prop_grid.get(pos) == "STATUE":
                self._ash_solid_props.add(pos)
            self.set_tile(shelf.tx, shelf.ty, FLOOR)
            # A stationary observer must see through the new opening at once.
            self._last_fov_pos = None

    def update_fires(self, dt: float, engine) -> None:
        if dt <= 0.0:
            return
        # The countdown runs with every positive dt, independent of the 0.25 s
        # damage/spread tick.  Only shelves burning at the start of this update
        # are processed: newly spread fire gets its full five seconds.
        active = [shelf for shelf in self.bookshelves if shelf.burning > 0.0]
        for shelf in active:
            shelf.burning -= dt
            if shelf.burning <= 1e-12:
                self._ash_bookshelf(shelf)
        self.fire_timer += dt
        if self.fire_timer < 0.25:
            return
        tick = self.fire_timer
        self.fire_timer = 0.0
        if not self.bookshelves and not self.vegetation:
            return

        def touch(bx: float, by: float) -> None:
            for entity in engine.all_entities():
                if getattr(entity, "fire_immune", False):
                    continue
                if math.hypot(entity.x - bx, entity.y - by) <= TILE * 1.10:
                    engine.apply_damage(entity, 2, "fire", None, show=False,
                                        category="damage")
                    engine.try_status(entity, "burn", dc=12, stat="CON",
                                      quiet=True)

        for shelf in active:
            if shelf.burning <= 0.0:
                continue
            bx, by = shelf.world
            touch(bx, by)
            if engine.rng.random() < 0.30:
                for veg in self.vegetation:
                    if veg.burning > 0 or veg.charred:
                        continue
                    if abs(veg.tx - shelf.tx) + abs(veg.ty - shelf.ty) <= 1:
                        veg.burning = 4.0
                for other in self.bookshelves:
                    if other is shelf or other.burning > 0 or other.charred:
                        continue
                    if abs(other.tx - shelf.tx) + abs(other.ty - shelf.ty) <= 1:
                        other.burning = BOOKSHELF_BURN_SECONDS

        for veg in self.vegetation:
            if veg.burning <= 0.0:
                continue
            veg.burning -= tick
            if veg.burning <= 0.0:
                veg.burning = 0.0
                veg.charred = True
                self.vegetation_blocks.discard((veg.tx, veg.ty))
                continue
            cx = (veg.tx + 0.5) * TILE
            cy = (veg.ty + 0.5) * TILE
            touch(cx, cy)

    def ignite_vegetation(self, tx: int, ty: int, seconds: float = 4.0) -> bool:
        for veg in self.vegetation:
            if (veg.tx, veg.ty) == (tx, ty) and not veg.charred:
                veg.burning = max(veg.burning, float(seconds))
                return True
        return False

    def is_burning_at(self, tx: int, ty: int) -> bool:
        for shelf in self.bookshelves:
            if (shelf.tx, shelf.ty) == (tx, ty) and shelf.burning > 0:
                return True
        for veg in self.vegetation:
            if (veg.tx, veg.ty) == (tx, ty) and veg.burning > 0:
                return True
        return False

    def find_corpse_near(self, px: float, py: float, max_dist: float = 48.0) -> Corpse | None:
        best = None
        best_dist = max_dist
        for corpse in self.corpses:
            dist = math.hypot(corpse.x - px, corpse.y - py)
            if dist <= best_dist:
                best = corpse
                best_dist = dist
        return best

    def add_corpse(self, x: float, y: float, key: str, delay: float, name: str,
                   uid: int | None = None) -> Corpse:
        corpse = Corpse(x=x, y=y, monster_key=key, floor=self.floor, delay=delay,
                        name=name, uid=uid)
        self.corpses.append(corpse)
        return corpse

    def drop_item(self, key: str, category: str, x: float, y: float,
                  dropped: bool = False) -> GroundItem:
        item = GroundItem(x=x, y=y, key=key, category=category, dropped=dropped)
        self.items.append(item)
        return item

    def nearest_walkable(self, px: float, py: float, attempts: int = 200, rng=None) -> tuple[float, float]:
        import random

        rnd = rng or random.Random(self.seed)
        if self.can_stand(px, py, 11):
            return px, py
        for _ in range(attempts):
            x = rnd.uniform(TILE, (self.w - 1) * TILE)
            y = rnd.uniform(TILE, (self.h - 1) * TILE)
            if self.can_stand(x, y, 11):
                return x, y
        return self.start

    def boss_alive(self) -> bool:
        return self.boss is not None and getattr(self.boss, "alive", False)

    def unlock_exit(self) -> None:
        self.exit_locked = False
        self.boss_defeated = True

    # --- persistent floor state ---------------------------------------------
    def snapshot_state(self) -> dict:
        """Capture the mutable state of this floor for revisits and saves.

        The layout is deterministic from the seed, so only the *differences*
        matter: which monsters died, how hurt the survivors are, which chests
        were opened, which piles were disturbed, which traps fired and which
        loot is still lying on the ground.  This is what stops stair farming:
        a revisited floor is restored exactly as it was left.
        """
        dead: list[int] = []
        monsters: list[tuple[int, int, float, float, float, float, int]] = []
        alive_uids: set[int] = set()
        for entity in self.entities:
            uid = getattr(entity, "uid", None)
            if uid is None or getattr(entity, "is_player", False):
                continue
            if not entity.alive:
                dead.append(int(uid))
                continue
            alive_uids.add(int(uid))
            monsters.append((int(uid), int(entity.hp), float(entity.x),
                             float(entity.y), float(entity.facing[0]),
                             float(entity.facing[1]),
                             int(getattr(entity, "revive_count", 0))))
        # A revived ghoul reuses the uid of its old corpse; if the old dead
        # entity is still around, the alive one always wins.
        dead = set(dead) | set(self.dead_uids)
        dead = sorted(uid for uid in dead if uid not in alive_uids)
        state = {
            "floor": self.floor,
            "exit_locked": bool(self.exit_locked),
            "boss_defeated": bool(self.boss_defeated),
            "boss_hp": int(self.boss.hp) if self.boss is not None else -1,
            "boss_alive": bool(getattr(self.boss, "alive", False)),
            "dead": dead,
            "monsters": monsters,
            "chests": [index for index, chest in enumerate(self.chests) if chest.opened],
            "piles": [index for index, pile in enumerate(self.bone_piles) if pile.disturbed],
            "traps": [index for index, trap in enumerate(self.traps) if not trap.armed],
            "trap_states": [(index, trap.state) for index, trap in enumerate(self.traps)
                            if trap.state != "undiscovered"],
            "items": [(item.key, float(item.x), float(item.y),
                       1 if item.dropped else 0) for item in self.items],
            "corpses": [(float(c.x), float(c.y), c.monster_key, float(c.delay),
                         float(c.timer), c.name, int(c.revive_count),
                         -1 if c.uid is None else int(c.uid))
                        for c in self.corpses],
            "opened_doors": sorted(self.opened_doors),
            "well_used": bool(self.well_used),
            "shop_sold": ([index for index, entry in enumerate(self.shop["stock"])
                           if entry.get("sold")] if self.shop else []),
            # Player-sold second-hand wares stay distinct from generated loot:
            # keep the key, buy-back price, sold_by_player and cursed flags.
            "shop_resales": ([
                (index, entry["display_key"],
                 int(entry.get("display_price") or 0),
                 1 if entry.get("sold_by_player") else 0,
                 1 if entry.get("cursed") else 0)
                for index, entry in enumerate(self.shop["stock"])
                if entry.get("display_key")
            ] if self.shop else []),
            "backpacks": [(float(bp.x), float(bp.y), list(bp.items), int(bp.gold),
                          1 if bp.opened else 0) for bp in self.backpacks],
            # Fire is floor state: a shelf that was already reduced to ash must
            # stay ash when the hero climbs back up to this level.
            # First two legacy flags keep their positions; the third is the
            # exact remaining shelf burn time (including sub-tick progress).
            "bookshelves": [(1 if shelf.burning > 0 else 0,
                             1 if shelf.charred else 0, float(shelf.burning))
                            for shelf in self.bookshelves],
            "vegetation": [(1 if veg.burning > 0 else 0, 1 if veg.charred else 0,
                            1 if getattr(veg, "trampled", False) else 0)
                           for veg in self.vegetation],
        }
        return state

    def apply_state(self, state: dict) -> None:
        """Restore a :meth:`snapshot_state` result onto a fresh level."""
        if not state:
            return
        dead = set(int(uid) for uid in state.get("dead", ()))
        self.dead_uids = set(dead)
        saved = {int(row[0]): row for row in state.get("monsters", ())}
        # The boss is kept in the entity list even when dead so level.boss
        # stays a valid reference; the renderer/engine treat it as a corpse.
        for entity in list(self.entities):
            uid = getattr(entity, "uid", None)
            if uid is None:
                continue
            if uid in dead:
                entity.alive = False
                entity.hp = 0
                if self.boss is not None and entity is self.boss:
                    continue
                self.entities.remove(entity)
            elif uid in saved:
                row = saved[uid]
                _uid, hp, x, y, fx, fy = row[:6]
                entity.hp = max(1, min(entity.max_hp, int(hp)))
                entity.x, entity.y, entity.z = float(x), float(y), 0.0
                entity.facing = (float(fx), float(fy))
                if len(row) > 6:
                    entity.revive_count = max(0, int(row[6]))
                    entity.is_permanently_dead = False
        for index in state.get("chests", ()):
            if 0 <= index < len(self.chests):
                self.chests[index].opened = True
        for index in state.get("piles", ()):
            if 0 <= index < len(self.bone_piles):
                self.bone_piles[index].disturbed = True
        # New saves carry the exact discovered/triggered state; older snapshots
        # only have the triggered indices, so keep that as a fallback.
        for index, trap_state in state.get("trap_states", ()):
            if 0 <= index < len(self.traps):
                trap = self.traps[index]
                trap.revealed = trap_state in ("discovered", "triggered")
                trap.armed = trap_state != "triggered"
                trap.trigger_anim = 0.0
        for index in state.get("traps", ()):
            if 0 <= index < len(self.traps):
                self.traps[index].armed = False
                self.traps[index].revealed = True
        self.items = []
        for row in state.get("items", ()):
            key, x, y = row[0], row[1], row[2]
            dropped = bool(row[3]) if len(row) > 3 else False
            from game.data.items import item_category as _category
            self.items.append(GroundItem(x=float(x), y=float(y), key=key,
                                         category=_category(key), dropped=dropped))
        self.corpses = []
        for row in state.get("corpses", ()):
            x, y, key, delay, timer, name = row[:6]
            corpse = Corpse(x=float(x), y=float(y), monster_key=key, floor=self.floor,
                            delay=float(delay), name=name)
            corpse.timer = float(timer)
            corpse.revive_count = int(row[6]) if len(row) > 6 else 0
            if len(row) > 7 and int(row[7]) >= 0:
                corpse.uid = int(row[7])
            self.corpses.append(corpse)
        self.opened_doors = {
            (int(tx), int(ty)) for tx, ty in state.get("opened_doors", ())
            if self.in_bounds(int(tx), int(ty)) and self.tile(int(tx), int(ty)) == DOOR
        }
        self.well_used = bool(state.get("well_used", self.well_used))
        self.backpacks = []
        for row in state.get("backpacks", ()):
            if len(row) < 3:
                continue
            bp = Backpack(x=float(row[0]), y=float(row[1]), items=list(row[2]),
                          gold=int(row[3]) if len(row) > 3 else 0,
                          opened=bool(row[4]) if len(row) > 4 else False)
            self.backpacks.append(bp)
        if self.shop is not None:
            stock = self.shop["stock"]
            for index in state.get("shop_sold", ()):
                if 0 <= index < len(stock):
                    stock[index]["sold"] = True
            for row in state.get("shop_resales", ()):
                if len(row) < 5:
                    continue
                index = int(row[0])
                if index < 0:
                    continue
                key = str(row[1])
                if index >= len(stock):
                    while len(stock) < index:
                        stock.append({"key": key, "price": 0, "sold": True,
                                      "cursed": False, "sold_by_player": False,
                                      "x": None, "y": None})
                    stock.append({"key": key, "price": 0, "sold": True,
                                  "cursed": False, "sold_by_player": False,
                                  "x": None, "y": None})
                entry = stock[index]
                entry["sold"] = True
                entry["display_key"] = key
                entry["display_price"] = max(0, int(row[2]))
                entry["sold_by_player"] = bool(row[3])
                entry["cursed"] = bool(row[4])
        self.exit_locked = bool(state.get("exit_locked", self.exit_locked))
        self.boss_defeated = bool(state.get("boss_defeated", self.boss_defeated))
        if self.boss is not None:
            boss_hp = int(state.get("boss_hp", -1))
            if boss_hp >= 0:
                self.boss.hp = min(self.boss.max_hp, boss_hp)
            if not state.get("boss_alive", True):
                self.boss.alive = False
                self.boss.hp = 0
                self.unlock_exit()
        for shelf, row in zip(self.bookshelves, state.get("bookshelves", ())):
            shelf.charred = bool(row[1])
            if shelf.charred:
                self._ash_bookshelf(shelf)
            elif row[0]:
                # Two-flag snapshots from older versions carry no elapsed time.
                shelf.burning = (max(0.0, min(BOOKSHELF_BURN_SECONDS, float(row[2])))
                                 if len(row) > 2 else BOOKSHELF_BURN_SECONDS)
            else:
                shelf.burning = 0.0
        for veg, row in zip(self.vegetation, state.get("vegetation", ())):
            veg.burning = 4.0 if row[0] else 0.0
            veg.charred = bool(row[1])
            veg.trampled = bool(row[2]) if len(row) > 2 else False
            if veg.charred:
                self.vegetation_blocks.discard((veg.tx, veg.ty))
