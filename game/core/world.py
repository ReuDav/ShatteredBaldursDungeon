"""The dungeon level: tiles, collision, line of sight, hazards and loot.

No pygame here: everything is expressed in world pixels / tile coordinates so
the same level can be simulated headless in tests.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from game.data.plants import PLANTS
from game.config import TILE
from game.core import skull_key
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
# Sewer sludge ("trutyi"): slime puddles on the cobbles.  It is walkable at full
# speed and conceals the hero; it never blocks movement or sight.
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
# Step interaction: 1.0 means the puddles do not slow anybody down.
SLUDGE_SPEED_FACTOR = 1.0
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
WELL_DRAIN_SECONDS = 5.0


@dataclass
class Trap:
    x: float
    y: float
    key: str
    name: str = ""
    # Only the plain spikes of a boss fight roll these dice; what the 31 traps
    # do is in ``game.core.traps``.
    dice: Dice | None = None
    save_dc: int = 0
    damage_type: str = "physical"
    status_key: str | None = None
    armed: bool = True
    revealed: bool = False
    # ``damage`` marks the plain dice trap.
    effect: str = "damage"
    # A pitfall of a weak floor breaks through without warning.
    power: int = 0
    # Jaws and gates wait here until the victim has left, then arm again.
    waiting: bool = False
    # Where a gateway leads, once it has been used.
    gate: tuple[int, int] | None = None
    # Countdown of the triggered flash: 0.75 -> 0 after the mechanism fires.
    trigger_anim: float = 0.0

    @property
    def radius(self) -> int:
        return 14

    @property
    def state(self) -> str:
        """``undiscovered`` | ``discovered`` | ``triggered``."""
        if not self.armed and not (self.waiting and self.trigger_anim <= 0.0):
            return "triggered"
        return "discovered" if self.revealed else "undiscovered"


def make_trap(key: str, x: float = 0.0, y: float = 0.0,
              revealed: bool | None = None) -> Trap:
    """One of the 31 traps; those that cannot hide start in plain sight."""
    from game.data.traps import TRAP_TYPES
    data = TRAP_TYPES[key]
    return Trap(x, y, key, data.name, effect=data.effect,
                revealed=not data.hidden if revealed is None else revealed)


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
    # Set when the item fell into a chasm/void tile instead of landing.
    fallen: bool = False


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
    def rank(self) -> int:
        """0 wooden, 1 gold-locked, 2 diamond-locked (mimics copy the look)."""
        return 2 if self.diamond_locked else 1 if self.locked or self.golden_mimic else 0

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
    # A Kóborló leaves ploughed grass behind (SPD): grey and lower, but it goes
    # on hiding what stands behind it.
    furrowed: bool = False
    # Raised by the Wand of Regrowth: not part of the generated floor.
    grown: bool = False


@dataclass
class Room:
    x: int
    y: int
    w: int
    h: int
    # Stable per-floor room id (1..N), assigned by the generator telemetry.
    room_id: int = field(default=0, compare=False)
    # SPD shape painted into the room, and what has to be furnished there
    # (tile -> grid letter, see game.core.room_shapes).
    shape: str = field(default="", compare=False)
    features: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2

    def contains(self, tx: int, ty: int) -> bool:
        return self.x <= tx < self.x + self.w and self.y <= ty < self.y + self.h

    @property
    def rect_px(self) -> tuple[int, int, int, int]:
        return self.x * TILE, self.y * TILE, self.w * TILE, self.h * TILE

    @property
    def tile_bounds(self) -> tuple[int, int, int, int]:
        """Tile-space bounds ``(tx, ty, width, height)`` of the room."""
        return int(self.x), int(self.y), int(self.w), int(self.h)

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        return self.x, self.y, self.x + self.w, self.y + self.h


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
        # The walkable top surface is the same height for floor and water
        # (the water sheet is a flat quad at this level).  Models anchor to
        # this surface, never to a sunken mesh vertex.
        self.floor_surface_y = 0.0
        self.water_surface_y = 0.0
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
        # Barrels, barricades, banners and carpets on fire: tile -> seconds;
        # and what is left of them: tile -> True for embers, False for dust.
        self.burning_decor: dict[tuple[int, int], float] = {}
        self.burned_decor: dict[tuple[int, int], bool] = {}
        # Corrupted enemies, the stone guardian and wards of the hero.
        self.allies: list = []
        # How far and through what the hero sees (talents change these), the
        # tiles a Látó lövés shows, and the bones a Nekromanta may raise.
        self.hero_sight = 10
        self.grass_sight = False
        # A Kóborló ploughs the grass instead of flattening it.
        self.furrows = False
        # Floor tiles of the weak floor -> steps from its door, while it is built.
        self.abyss = None
        self.scry_tiles: frozenset[tuple[int, int]] = frozenset()
        self.remains: list[tuple[float, float]] = []
        # Junction chambers on the corridors (never counted as rooms) and
        # chambers behind secret doors.
        self.junctions: list[Room] = []
        self.secret_rooms: list[Room] = []
        self.secret_doors: set[tuple[int, int]] = set()
        self.secret_timer = 0.0
        # Plants by tile, and the Lotuses of a strong Wand of Regrowth.
        self.plants: dict[tuple[int, int], str] = {}
        self.lotuses: list[dict] = []
        # Newly trampled tall-grass tiles (tx, ty) waiting for the Dewdrop
        # roll; the game drains this list each frame (no per-frame alloc).
        self.trample_events: list[tuple[int, int]] = []
        # Dewdrops left on the floor because the vial was full (20/20) and the
        # hero was already at full HP.  They stay until collected later.
        self.floor_dewdrops: list[dict] = []
        # Short-lived animation records for items that fell into a chasm.
        self.chasm_falls: list[dict] = []
        # Spawn-placement diagnostics (outside-FOV guards and fallbacks).
        self.spawn_diag: dict = {
            "standard_spawns": 0, "outside_fov": 0, "in_fov": 0,
            "rejected_in_fov": 0, "retries": 0, "fallback": 0,
            "small_floor": 0, "respawn_no_spot": 0,
        }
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
        self.trap_step: tuple[int, int] | None = None   # last tile looked from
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
        # Bumped only when the visibility / explored mask really changes, so
        # render caches can reuse their signature without scanning the set.
        self.fov_version = 0
        self.explored_version = 0
        self.fov_changed_cells = 0
        # Doors start closed: they block line of sight (and the room behind
        # them) until the hero steps onto the tile and opens it.
        self.opened_doors: set[tuple[int, int]] = set()
        # Doors a boss has bolted: nobody passes and nobody sees through.
        self.locked_doors: set[tuple[int, int]] = set()
        #: How far the grate before the way down of floor 5 has swung open (0..1).
        self.gate_open: float | None = None
        #: Steps one walks down (``game.core.stairwell``), and where one comes up.
        self.stairwell: tuple[int, int, int, int] | None = None
        self.landing: tuple[float, float] | None = None
        # Doors the hero bolted himself -> blows they still stand (game.core.bolts).
        self.bolts: dict[tuple[int, int], int] = {}
        # Floor 10: the prison that changes around Tengu.
        self.tengu_fight = None
        # Yog-Dzewa's darkness: the hero sees no farther than this.
        self.sight_limit: int | None = None
        # Healing well (2% per floor): a small well in a separate room that
        # restores full HP and purges every debuff once.
        self.well: tuple[float, float] | None = None
        # "heal" or "wisdom"; it follows from the seed, so no save needs it.
        self.well_kind = "heal"
        # The water of a used well of wisdom seeps away: 1 full, 0 dry.
        self.well_fill = 1.0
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
        # Floor 26: the wall block behind the eye that turns into the stairway.
        self.exit_wall: tuple[int, int] | None = None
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
        # DM-300's four blue corner crystals: socket tiles and live entities.
        self.crystal_tiles: list[tuple[int, int]] = []
        self.crystals: list = []
        self.boss_encounter_started = False
        # DM-300 arena dressing: floor vents, exposed
        # wires, the fixed metal gate tiles and the red carpet strip that is
        # laid down when the gate opens on the boss's death.
        self.vents: list[tuple[int, int]] = []
        self.exposed_wires: list[tuple[int, int]] = []
        self.boss_gate_tiles: list[tuple[int, int]] = []
        # Gate blocks removed after the cutscene (zero remain in the scene).
        self.removed_gate_tiles: list[tuple[int, int]] = []
        self.gate_cutscene_explosions = 0
        self.gate_remnants = 0
        self.boss_carpet_tiles: list[tuple[int, int]] = []
        # Floor 15: DM-300 is not instantiated until a blue crystal is seen.
        self.deferred_boss_key: str | None = None
        self.boss_spawn_info: dict | None = None
        # DM-300 gate cutscene: the metal gate sinks underground, then the
        # exit unlocks and the north corridor darkens toward Dwarf City.
        self.gate_cutscene: dict | None = None
        self.gate_sink = 0.0
        # Flips on for the whole post-death cutscene so the renderer disables
        # boss-floor black fog and depth darkening until control returns.
        self.cutscene_full_visibility = False
        # Escalating darkness opacity per descent-corridor tile (floor 15).
        self.descent_darkness: dict[tuple[int, int], float] = {}
        # Wall tiles DM-300 smashed: permanently removed from the floor.
        self.destroyed_walls: list[tuple[int, int]] = []
        # Bumped whenever a floor tile changes type (DM-300 wall breaking).
        self.topology_version = 0
        self.throne: tuple[int, int] | None = None
        self.skull_pillars: list[tuple[int, int]] = []
        self.dais: list[tuple[int, int, int]] = []
        # Biome key of the merchant chamber's own floor style.
        self.shop_style: str | None = None
        self._last_fov_pos: tuple[float, float] | None = None
        self.lava_timer = 0.0
        # Scroll of Mirror Image: living copies on this floor (max 2).
        self.mirror_images: list = []
        # Scroll of Rage: the shout point, its countdown and the 1.2x spawn
        # multiplier that lasts only on this floor while the rage is active.
        self.rage_point: tuple[float, float] | None = None
        self.rage_timer: float = 0.0
        self.spawn_multiplier: float = 1.0
        self.discovered_corpses: set[int] = set()
        # Monsters killed on this floor.  The entity itself is removed from
        # ``entities`` by the engine cleanup, so this set is the durable record
        # the persistent floor state (and the save) uses to never respawn them.
        self.dead_uids: set[int] = set()
        # Monotonic id for generated monsters; used by the persistent floor
        # state to remember exactly which of them were killed.
        self.next_uid = 0
        # --- Generator telemetry (see game.core.map_profiles)
        # Every level object carries the same fields so the spawn audit and
        # the tests can read the floor budget without importing the generator.
        self.baseline_room_count = int(getattr(zone, "room_count", len(rooms)))
        self.target_min_room_count = int(math.ceil(
            self.baseline_room_count * 1.75))
        self.room_increase_pct = 0.0
        self.room_ids: list[int] = []
        self.room_rule_exempt = False
        self.baseline_loot_count = 0
        self.scaled_loot_count = 0
        self.baseline_enemy_count = 0
        self.scaled_enemy_count = 0
        self.target_enemy_count = 0
        self.room_multiplier = 1.875
        self.loot_multiplier = 1.25
        self.enemy_multiplier = 1.35
        # Room passage connectivity (doorways / openings per room) and chasm
        # parity telemetry, stamped by the generator on the finished floor.
        self.room_door_counts: list[int] = []
        self.rooms_with_2plus_doors = 0
        self.rooms_with_2plus_doors_pct = 0.0
        self.avg_doors_per_room = 0.0
        self.dead_end_ratio = 0.0
        self.chasm_tile_pct = 0.0
        self.chasm_connected_components = 0
        self.chasm_bridge_tiles = 0

    # --- Public generator telemetry (same values in snake_case and the
    # PascalCase names used by the audit/design spec) ----------------------
    @property
    def BaselineRoomCount(self) -> int:
        return int(self.baseline_room_count)

    @property
    def TargetMinRoomCount(self) -> int:
        return int(self.target_min_room_count)

    @property
    def ActualRoomCount(self) -> int:
        return len(self.rooms)

    @property
    def RoomIncreasePercent(self) -> float:
        return float(self.room_increase_pct)

    @property
    def BaselineLootCount(self) -> int:
        return int(self.baseline_loot_count)

    @property
    def ScaledLootCount(self) -> int:
        return int(self.scaled_loot_count)

    @property
    def BaselineEnemyCount(self) -> int:
        return int(self.baseline_enemy_count)

    @property
    def ScaledEnemyCount(self) -> int:
        return int(self.scaled_enemy_count)

    @property
    def RoomsWith2PlusDoors(self) -> int:
        return int(self.rooms_with_2plus_doors)

    @property
    def RoomsWith2PlusDoorsPct(self) -> float:
        return float(self.rooms_with_2plus_doors_pct)

    @property
    def AvgDoorsPerRoom(self) -> float:
        return float(self.avg_doors_per_room)

    @property
    def DeadEndRatio(self) -> float:
        return float(self.dead_end_ratio)

    @property
    def RoomIds(self) -> tuple[int, ...]:
        return tuple(int(room.room_id) for room in self.rooms)

    @property
    def RoomBounds(self) -> tuple[tuple[int, int, int, int, int], ...]:
        """``(room_id, tx, ty, width, height)`` for every room on the floor."""
        return tuple((int(room.room_id), int(room.x), int(room.y),
                      int(room.w), int(room.h)) for room in self.rooms)
    def scaled_spawn_budget(self, base: int) -> int:
        """Spawn count scaled by this floor's multiplier, rounded.

        Boss/miniboss floors never scale their spawn budget: the Scroll of
        Rage's 1.2x multiplier is disabled there.
        """
        if self.boss_floor:
            return max(0, int(base))
        return max(0, int(round(float(base) * float(self.spawn_multiplier))))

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
        The closed DM-300 metal gate blocks sight as well as movement.
        """
        if (tx, ty) in self.boss_gate_tiles and self.exit_locked:
            return True
        tile = self.tile(tx, ty)
        if tile in OPAQUE or (tx, ty) in self.solid_props:
            return True
        return tile == DOOR and (tx, ty) not in self.opened_doors

    def open_door(self, tx: int, ty: int) -> bool:
        if self.tile(tx, ty) != DOOR or (tx, ty) in self.opened_doors \
                or (tx, ty) in self.locked_doors:
            return False
        self.opened_doors.add((tx, ty))
        return True

    def is_cover(self, tx: int, ty: int) -> bool:
        return self.blocks_sight(tx, ty)

    def is_solid_px(self, px: float, py: float) -> bool:
        tile = int(px // TILE), int(py // TILE)
        if tile in self.boss_gate_tiles and self.exit_locked:
            return True
        if tile in self.locked_doors:
            return True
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
            if (tx, ty) in self.boss_gate_tiles and self.exit_locked:
                return False
            if (tx, ty) in self.locked_doors:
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

    def tile_in_active_fov(self, tx: int, ty: int) -> bool:
        """True when the tile is inside the hero's current FOV/LOS set."""
        return (int(tx), int(ty)) in self.visible

    # --- living tall grass: cover, halved sight, trampling ---------------------
    def tall_grass_cover(self, tx: int, ty: int) -> bool:
        """True when a tile sits under living (untrampled) tall grass.

        A living clump covers its own tile.  A trampled tile inside a patch
        keeps the cover while two or more of its eight neighbours are still
        standing: the hero is hidden in the dense reeds, not in one flattened
        spot.  Once everything around him is trampled the cover is gone.
        """
        blocks = self.vegetation_blocks
        if (tx, ty) in blocks:
            return True
        count = 0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if (dx or dy) and (tx + dx, ty + dy) in blocks:
                    count += 1
                    if count >= 2:
                        return True
        return False

    def trample_grass(self, tx: int, ty: int) -> bool:
        """Flatten the living clump on a tile.

        Returns True when a standing clump was flattened just now: its cover
        ends and the tile leaves the live mask at once (dirty mask update,
        no full rebuild).
        """
        blocks = self.vegetation_blocks
        if (tx, ty) not in blocks:
            return False
        for veg in self.vegetation:
            if (veg.tx, veg.ty) != (tx, ty):
                continue
            if self.furrows and not (veg.charred or veg.trampled):
                if veg.furrowed:
                    return False
                veg.furrowed = True             # it stays cover, grey from now on
                self.trample_events.append((tx, ty))
                return True
            blocks.discard((tx, ty))
            if veg.charred or veg.trampled:
                return False
            veg.trampled = True
            self.trample_events.append((tx, ty))
            return True
        # A stale mask entry without a clump object carries no cover.
        blocks.discard((tx, ty))
        return False

    def flatten_grass(self, tx: int, ty: int) -> None:
        """A creature trod the clump down: nothing falls out of it."""
        self.vegetation_blocks.discard((tx, ty))
        for veg in self.vegetation:
            if (veg.tx, veg.ty) == (tx, ty) and not veg.charred:
                veg.trampled = True
        if (tx, ty) in self.visible:
            self._last_fov_pos = None           # look again: the view has opened

    def grass_hides_px(self, viewer_px: float, viewer_py: float,
                       x: float, y: float, vision_tiles: int = 10) -> bool:
        """True when living tall grass hides a target beyond half sight.

        A creature standing in untrampled grass is only seen within half of
        the hero's vision radius: the grass cuts the sight limit in two.
        """
        tx, ty = int(x // TILE), int(y // TILE)
        if self.grass_sight or (tx, ty) not in self.vegetation_blocks:
            return False
        from game.data.spd_parity import GRASS_VISION_FACTOR
        limit = vision_tiles * GRASS_VISION_FACTOR * TILE
        return math.hypot(x - viewer_px, y - viewer_py) > limit

    def target_visible_px(self, viewer_px: float, viewer_py: float,
                          x: float, y: float, vision_tiles: int = 10) -> bool:
        """Fog-of-war visibility of a target, halved inside living grass."""
        return (self.is_visible_px(x, y)
                and not self.grass_hides_px(viewer_px, viewer_py, x, y,
                                            vision_tiles))

    # --- line of sight / rays ------------------------------------------------
    def has_los(self, a: tuple[float, float], b: tuple[float, float],
                grass: bool = True) -> bool:
        """Can one point be seen from the other?

        Tall grass between them hides them from each other, as in SPD, except
        on boss floors.  ``grass=False`` asks about solid things only.
        """
        tx, ty = int(a[0] // TILE), int(a[1] // TILE)
        ex, ey = int(b[0] // TILE), int(b[1] // TILE)
        if grass and (self.boss_floor or (self.grass_sight and self._last_fov_pos is not None and (
                int(self._last_fov_pos[0] // TILE), int(self._last_fov_pos[1] // TILE)) == (tx, ty))):
            grass = False                       # a Vadőr looks right through it
        return self._los_tiles(tx, ty, ex, ey, grass)

    def _los_tiles(self, x0: int, y0: int, x1: int, y1: int, grass: bool = False) -> bool:
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        steps = 0
        blades = self.vegetation_blocks if grass else ()
        while True:
            if (x, y) != (x0, y0) and (x, y) != (x1, y1):
                if (x, y) in blades:
                    return False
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
    def update_fov(self, px: float, py: float, radius: int | None = None,
                   force: bool = False) -> None:
        # Cutscene walks inside the active room keep the previous FOV until
        # the destination is reached (the whole room renders at full detail).
        if not force and getattr(self, "fov_locked", False):
            return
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
        if radius is None:
            radius = self.hero_sight
        if self.sight_limit is not None:
            radius = min(radius, self.sight_limit)
        # Standing in living tall grass halves the hero's vision radius (SPD
        # high grass).  Trampled grass gives no cover and no halving.
        if not self.grass_sight and self.tall_grass_cover(cx, cy):
            from game.data.spd_parity import GRASS_VISION_FACTOR
            radius = max(1, int(round(radius * GRASS_VISION_FACTOR)))
        # Sewer sludge hides the hero too: the muck narrows the view around him.
        if self.tile(cx, cy) == SLUDGE:
            radius = max(1, int(round(radius * SLUDGE_VISION_FACTOR)))
        # Walking over tall grass flattens that clump: the cover ends and the
        # next look around refreshes the dirty mask with the new state.
        if self.trample_grass(cx, cy):
            self._last_fov_pos = None
        visible: set[tuple[int, int]] = set()
        for ty in range(cy - radius, cy + radius + 1):
            for tx in range(cx - radius, cx + radius + 1):
                if not self.in_bounds(tx, ty):
                    continue
                if (tx - cx) ** 2 + (ty - cy) ** 2 > radius * radius:
                    continue
                if self._los_tiles(cx, cy, tx, ty, not self.grass_sight):
                    visible.add((tx, ty))
        visible |= self.scry_tiles
        old = self.visible
        if isinstance(old, set) and old is not visible:
            added = visible - old
            removed = old - visible
            if added or removed:
                # Update only the truly changed cells in place: renderer and
                # minimap hold references to this set.
                old.difference_update(removed)
                old.update(added)
                self.fov_version += 1
                self.fov_changed_cells = len(added) + len(removed)
        else:
            if old != visible:
                self.visible = visible
                self.fov_version += 1
                self.fov_changed_cells = len(visible ^ old) if isinstance(old, set) else len(visible)
        before = len(self.explored)
        self.explored.update(visible)
        if len(self.explored) != before:
            self.explored_version += 1

    # --- environment ---------------------------------------------------------
    def update_environment(self, dt: float, engine) -> None:
        """Tick hazards, traps, lava and ghoul corpses.  Called by the engine."""
        player = engine.player
        self.tick_cutscene(dt, engine)
        if self.tengu_fight is not None:
            self.tengu_fight.update(engine, dt)
        if self.floor == skull_key.GOO_FLOOR:
            skull_key.tend_gate(engine, dt)

        # Fire spread: a burning bookshelf ignites creatures that touch it,
        # nearby vegetation and (slowly) the next shelf.  Grass burns down at
        # its own pace instead of exploding into a fireball.
        self.update_fires(dt, engine)

        if self.well_used and self.well_kind == "wisdom" and self.well_fill > 0.0:
            self.well_fill = max(0.0, self.well_fill - dt / WELL_DRAIN_SECONDS)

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
            if hazard.expired and hazard in self.hazards:
                self.hazards.remove(hazard)

        # lava tiles
        self.lava_timer += dt
        if self.lava_timer >= 0.6:
            self.lava_timer = 0.0
            for entity in engine.all_entities():
                if entity.alive and self.is_lava(entity.x, entity.y):
                    engine.apply_damage(entity, 3, "fire", None, category="damage")
                    engine.try_status(entity, "burn", dc=13, stat="CON", quiet=True)

        # traps (a levitating hero floats over them).  Goo, DM-300 and the
        # Dwarf King floors have a strict zero-trap rule: no triggers at all.
        from game.data.zones import boss_floor_has_no_traps
        if boss_floor_has_no_traps(self.floor) and (
                self.traps or self.chests or self.items or self.bone_piles
                or self.backpacks or self.diamond_room is not None
                or getattr(self, "signs", None)):
            self.sanitize_boss_floor()
        from game.core import traps
        if player.alive and not boss_floor_has_no_traps(self.floor):
            traps.notice(self, engine)
        for trap in (() if boss_floor_has_no_traps(self.floor) else self.traps):
            if trap.trigger_anim > 0:
                trap.trigger_anim = max(0.0, trap.trigger_anim - dt)
            if trap.waiting:
                traps.rearm(engine, trap)
            if not trap.armed:
                continue
            if player.statuses.has("levitate"):
                continue
            if player.alive and player.distance_to((trap.x, trap.y)) < trap.radius + player.radius * 0.4:
                engine.trigger_trap(trap)

        # Secret doors: SPD notices one in five per second at two tiles, a
        # little less with every floor.
        if self.secret_doors and not player.statuses.has("time_bubble"):
            self.secret_timer += dt
            if self.secret_timer >= 1.0:
                self.secret_timer = 0.0
                near = [door for door in self.secret_doors
                        if player.distance_to(((door[0] + 0.5) * TILE,
                                               (door[1] + 0.5) * TILE)) <= 2.0 * TILE
                        and engine.rng.random() < max(0.05, 0.20 - self.floor / 100.0)]
                self.open_secrets(near, engine)

        # corpses: ghouls rise again unless the corpse was destroyed
        for corpse in list(self.corpses):
            corpse.timer += dt
            if corpse.timer >= corpse.delay:
                self.corpses.remove(corpse)
                monster = make_monster(corpse.monster_key, corpse.x, corpse.y, self.floor)
                monster.hp = max(1, int(monster.max_hp * 0.6))
                monster.revive_count = int(corpse.revive_count) + 1
                monster.uid = corpse.uid
                monster.rise_time = engine.time     # it gets up the way it fell
                body = getattr(corpse, "body", None)
                if body is not None:
                    monster.facing = body.facing
                    monster.shown_angle = getattr(body, "shown_angle", None)
                monster.attack_cooldown = max(monster.attack_cooldown, 0.8)
                if corpse.uid is not None:
                    self.dead_uids.discard(int(corpse.uid))
                # A revived ghoul must stand on the floor, never inside it.
                self.ensure_on_floor(monster)
                self.entities.append(monster)
                if monster.revive_count >= 1:
                    engine.log.add(
                        f"{corpse.name} másodszor is felkel - utolsó élet!", "combat")
                else:
                    engine.log.add(f"{corpse.name} teteme felkel! Végezz vele (Ctrl).", "combat")

    def search(self, engine) -> bool:
        """A deliberate search finds every hidden trap and door close by."""
        from game.core import traps
        player = engine.player
        near = (traps.sight_range(player) + 0.6) * TILE
        hidden = [trap for trap in self.traps if trap.armed and not trap.revealed
                  and player.distance_to((trap.x, trap.y)) <= near
                  and self.has_los((player.x, player.y), (trap.x, trap.y))]
        for trap in hidden:
            traps.uncover(engine, trap)
        doors = self.open_secrets(
            [door for door in self.secret_doors if player.distance_to(
                ((door[0] + 0.5) * TILE, (door[1] + 0.5) * TILE)) <= near], engine)
        return bool(hidden) or doors

    def open_secrets(self, doors, engine) -> bool:
        """Turn false walls into open passages, for good."""
        for tx, ty in doors:
            self.secret_doors.discard((tx, ty))
            self.tiles[ty][tx] = FLOOR
            self.destroyed_walls.append((tx, ty))
            self.topology_version = int(self.topology_version) + 1
            x, y = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            engine.add_burst(x, y, (206, 186, 240), life=1.0, radius=1.4)
            engine.add_floating(x, y - 20, "TITKOS AJTÓ", (214, 196, 246))
            engine.log.add("Titkos ajtót találtál!", "loot")
            engine._sfx("secret", 0.8)
            self._last_fov_pos = None
        return bool(doors)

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

    def ignite_tile(self, tx: int, ty: int) -> bool:
        """Set whatever burns on a tile alight; True when something caught."""
        from game.core import wands
        lit = self.ignite_vegetation(tx, ty)
        for shelf in self.bookshelves:
            if (shelf.tx, shelf.ty) == (tx, ty) and not shelf.charred \
                    and shelf.burning <= 0.0:
                shelf.burning = BOOKSHELF_BURN_SECONDS
                lit = True
        if (tx, ty) not in self.burning_decor and wands.burnable_decor(self, (tx, ty)):
            self.burning_decor[(tx, ty)] = wands.DECOR_BURN_SECONDS
            lit = True
        return lit

    def douse_tile(self, tx: int, ty: int) -> None:
        """Frost puts out grass, shelves and furniture on one tile."""
        self.burning_decor.pop((tx, ty), None)
        for thing in (*self.bookshelves, *self.vegetation):
            if (thing.tx, thing.ty) == (tx, ty):
                thing.burning = 0.0

    def crumble_tile(self, tx: int, ty: int) -> None:
        """Disintegration turns burnable things to dust without a flame."""
        from game.core import wands
        for veg in self.vegetation:
            if (veg.tx, veg.ty) == (tx, ty) and not veg.charred:
                veg.charred, veg.burning = True, 0.0
                self.vegetation_blocks.discard((tx, ty))
        for shelf in self.bookshelves:
            if (shelf.tx, shelf.ty) == (tx, ty) and not shelf.charred:
                self._ash_bookshelf(shelf)
        if wands.burnable_decor(self, (tx, ty)):
            wands.remove_decor(self, (tx, ty), ember=False)

    def grow_grass(self, tx: int, ty: int) -> bool:
        from game.core import wands
        return wands.grow(self, (tx, ty))

    def _update_decor_fire(self, dt: float, engine) -> None:
        """Burning furniture scorches its neighbours and leaves embers."""
        from game.core import wands
        for tile, left in list(self.burning_decor.items()):
            before, left = left, left - dt
            cx, cy = (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE
            if int(before * 2.0) != int(left * 2.0):        # twice a second
                engine.add_fx("flames", cx, cy, 0.7, (244, 116, 44))
                for entity in engine.all_entities():
                    if not getattr(entity, "fire_immune", False) and math.hypot(
                            entity.x - cx, entity.y - cy) <= TILE * 1.10:
                        engine.apply_damage(entity, 2, "fire", None, show=False)
                        engine.try_status(entity, "burn", dc=12, stat="CON", quiet=True)
            if left <= 0.0:
                wands.remove_decor(self, tile)
            else:
                self.burning_decor[tile] = left

    def update_fires(self, dt: float, engine) -> None:
        if dt <= 0.0:
            return
        if self.burning_decor:
            self._update_decor_fire(dt, engine)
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

    # --- Ground drop placement: 1 item per tile, overflow, chasm fall ----
    def _ground_item_at(self, tx: int, ty: int) -> bool:
        for item in self.items:
            if (int(item.x // TILE), int(item.y // TILE)) == (tx, ty):
                return True
        return False

    @staticmethod
    def _ring_tiles(tx: int, ty: int, radius: int):
        """Deterministic clockwise ring of tiles around (tx, ty)."""
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if max(abs(dx), abs(dy)) != radius:
                    continue
                yield tx + dx, ty + dy

    def _find_ground_tile(self, tx: int, ty: int, radius: int = 8):
        """Return ``(nx, ny, falls)`` for the nearest free tile.

        A chasm tile is a legal overflow target: the item then falls into the
        pit.  Walls/out-of-bounds tiles are skipped.
        """
        for r in range(1, radius + 1):
            for nx, ny in self._ring_tiles(tx, ty, r):
                if not self.in_bounds(nx, ny):
                    continue
                if self._ground_item_at(nx, ny):
                    continue
                tile = self.tile(nx, ny)
                if tile == CHASM:
                    return nx, ny, True
                if tile in WALKABLE:
                    return nx, ny, False
        return None

    def add_chasm_fall(self, item: GroundItem, tx: int, ty: int) -> None:
        """Record a short chasm-fall animation and resolve the item as lost."""
        item.fallen = True
        self.chasm_falls.append({
            "key": item.key,
            "category": item.category,
            "x": (tx + 0.5) * TILE,
            "y": (ty + 0.5) * TILE,
            "age": 0.0,
            "life": 0.9,
            "dropped": bool(item.dropped),
        })
        if len(self.chasm_falls) > 16:
            del self.chasm_falls[:-16]

    def drop_item(self, key: str, category: str, x: float, y: float,
                  dropped: bool = False,
                  allow_boss: bool = False) -> GroundItem:
        item = GroundItem(x=x, y=y, key=key, category=category, dropped=dropped)
        # Boss floors never carry ground loot, including runtime drops, except
        # for what the boss leaves (allow_boss) and the hero's own things: a
        # thrown weapon that missed must not vanish.
        from game.data.zones import boss_for
        if not allow_boss and not dropped and (boss_for(self.floor) is not None or self.boss_floor):
            return item
        tx, ty = int(x // TILE), int(y // TILE)
        # Out-of-bounds drops and drops onto a chasm fall into the void.
        if not self.in_bounds(tx, ty) or self.tile(tx, ty) == CHASM:
            self.add_chasm_fall(item, tx, ty)
            return item
        # 1 item per tile: occupied or blocked tiles overflow deterministically.
        if self._ground_item_at(tx, ty) or self.tile(tx, ty) not in WALKABLE:
            found = self._find_ground_tile(tx, ty)
            if found is None:
                self.add_chasm_fall(item, tx, ty)
                return item
            nx, ny, falls = found
            if falls:
                self.add_chasm_fall(item, nx, ny)
                return item
            # Snap overflow items to the centre of their new tile.
            item.x = (nx + 0.5) * TILE
            item.y = (ny + 0.5) * TILE
        self.items.append(item)
        return item

    def update_chasm_falls(self, dt: float) -> None:
        falls = self.chasm_falls
        if not falls:
            return
        for index in range(len(falls) - 1, -1, -1):
            record = falls[index]
            record["age"] = float(record.get("age", 0.0)) + dt
            if record["age"] >= float(record.get("life", 0.9)):
                falls.pop(index)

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
        if self.boss is not None:
            return bool(getattr(self.boss, "alive", False))
        # Floor 15: DM-300 is deferred until a blue crystal is seen, but the
        # floor is still a live boss floor (exit locked, stairs hidden).
        return bool(getattr(self, "deferred_boss_key", None) == "dm300"
                    and not getattr(self, "boss_defeated", False))

    # --- boss-floor trap and loot sanitization ------------------------------
    def sanitize_traps(self) -> int:
        """Strict zero-trap rule on EVERY boss floor.

        Removes every trap entity and its decal/state on build and on load.
        Returns the number of removed traps.
        """
        from game.data.zones import boss_floor_has_no_traps
        if not boss_floor_has_no_traps(self.floor):
            return 0
        removed = len(self.traps)
        self.traps.clear()
        return removed

    def sanitize_boss_floor(self) -> dict:
        """Strip all traps, chests, containers and ground loot on boss floors.

        Runs after generation and after every reload/state restore so no
        pre-placed item, drop-on-load or container prop can survive.
        """
        from game.data.zones import boss_for
        if boss_for(self.floor) is None and not self.boss_floor:
            return {"traps": 0, "chests": 0, "items": 0, "containers": 0}
        signs = list(getattr(self, "signs", None) or ())
        # Tengu's mask may lie on floor 10 once he is dead; the skull key of
        # the first two bosses always may.  Nothing else.
        tengu_dead = bool(getattr(self, "boss_defeated", False)
                          or (self.boss is not None
                              and not getattr(self.boss, "alive", True)))
        keep_items = [it for it in self.items if it.key == "skull_key" or it.dropped or
                      (it.key == "tengu_mask" and self.floor == 10 and tengu_dead) or
                      (it.key == "kings_crown" and self.floor == 20 and tengu_dead)]
        removed = {
            "traps": self.sanitize_traps(),
            "chests": len(self.chests),
            "items": len(self.items) - len(keep_items),
            "containers": len(self.bone_piles) + len(self.backpacks),
            "signs": len(signs),
        }
        self.chests.clear()
        self.items[:] = keep_items
        self.bone_piles.clear()
        self.backpacks.clear()
        self.chasm_falls.clear()
        # Boss floors have zero tip signs: no sign meshes, no click colliders
        # and no buzzing star emitters (old saves may carry stale entries).
        try:
            self.signs = []
        except Exception:
            pass
        # Boss floors have no vault/merchant or container locks either.
        self.diamond_room = None
        self.diamond_chest_index = None
        return removed

    # --- DM-300 gate cutscene ----------------------------------------------
    def begin_gate_cutscene(self, duration: float = 2.4) -> dict | None:
        """Start the gate-sink cutscene (exit unlocks when it finishes)."""
        if not self.boss_gate_tiles:
            self.unlock_exit()
            return None
        self.cutscene_full_visibility = True
        self.gate_cutscene = {
            "timer": 0.0, "duration": max(0.2, float(duration)),
            "step": 0, "done": False, "sfx_step": -1,
            "gates": len(self.boss_gate_tiles), "sunk": 0,
            "simultaneous": True,
        }
        self.gate_sink = 0.0
        self._last_fov_pos = None
        return self.gate_cutscene

    def tick_cutscene(self, dt: float, engine=None) -> None:
        """Advance the gate-sink cutscene; unlock the transit at the end.

        The gates only slide straight down: no burst, no explosion and no
        debris.  At the end every gate block is removed from the scene.
        """
        cs = self.gate_cutscene
        if not cs or cs.get("done"):
            return
        cs["timer"] = float(cs.get("timer", 0.0)) + dt
        duration = max(0.05, float(cs.get("duration", 2.4)))
        progress = min(1.0, cs["timer"] / duration)
        self.gate_sink = progress
        step = int(progress * 8)
        if step != cs.get("step"):
            cs["step"] = step
            # The renderer slides only the gate meshes; no full rebuild.
            self._last_fov_pos = None
            if engine is not None:
                sfx = getattr(engine, "_sfx", None)
                if callable(sfx) and step != cs.get("sfx_step"):
                    cs["sfx_step"] = step
                    sfx("gate_sink", 0.7)
        if progress >= 1.0:
            cs["done"] = True
            gates_before = list(self.boss_gate_tiles)
            cs["sunk"] = len(gates_before)
            self.gate_sink = 1.0
            self.gate_cutscene_explosions = 0
            self.unlock_exit()
            # Clean removal: the sunken gate tiles are no longer scene blocks,
            # colliders or renderers.  The unlocked floor/corridor remains.
            self.removed_gate_tiles = gates_before
            self.boss_gate_tiles.clear()
            self.gate_remnants = 0
            cs["removed"] = len(gates_before)
            cs["explosions"] = 0
            cs["remnants"] = 0
            self._last_fov_pos = None
            if engine is not None:
                if getattr(engine, "boss_cutscene", None) is None:
                    engine.boss_cutscene = {
                        "kind": "gate_sink", "active": False,
                        "timer": cs["timer"], "duration": duration, "done": True,
                    }
                elif isinstance(engine.boss_cutscene, dict):
                    engine.boss_cutscene["all_gates_sunk"] = True
                    engine.boss_cutscene["timer"] = cs["timer"]
                    engine.boss_cutscene["duration"] = duration
                log = getattr(engine, "log", None)
                if log is not None:
                    log.add(f"[cutscene] minden zárókapu eltűnt a mélyben "
                            f"({cs['sunk']}/{cs['gates']} egyszerre, "
                            f"robbanás=0, maradék blokk=0).", "boss")
                    log.add("Zárókapu elsüllyedt - a vörös szőnyeg az északkeleti lépcsőhöz vezet.", "boss")
            self.sanitize_boss_floor()

    def open_exit_wall(self) -> None:
        """The block behind Yog-Dzewa gives way to the stairs."""
        if self.exit_wall is not None and self.tile(*self.exit_wall) == WALL:
            self.set_tile(*self.exit_wall, FLOOR)
            self.explored.add(self.exit_wall)
            self.topology_version += 1
            self._last_fov_pos = None

    def unlock_exit(self) -> None:
        was_locked = self.exit_locked
        self.exit_locked = False
        self.open_exit_wall()
        self.boss_defeated = True
        if self.gate_cutscene is not None:
            self.gate_cutscene["done"] = True
        self.gate_sink = min(1.0, float(self.gate_sink))
        # DM-300's metal gate opens and a one-tile-wide red dwarven carpet
        # strip marks the way from the gate toward the stairs.
        if self.boss_carpet_tiles:
            for tile in self.boss_carpet_tiles:
                if self.in_bounds(*tile) and tile not in self.solid_props \
                        and self.tile(*tile) in WALKABLE:
                    self.carpets[tile] = "hall"
        if self.floor == 15 and self.boss_gate_tiles:
            self._build_descent_darkness()
        if was_locked or self.boss_gate_tiles:
            self._last_fov_pos = None

    def _build_descent_darkness(self) -> None:
        """Escalating black-tile opacity along the corridor to the stairs."""
        darkness: dict[tuple[int, int], float] = {}
        if not self.boss_gate_tiles:
            self.descent_darkness = darkness
            return
        gate_row = min(gy for _gx, gy in self.boss_gate_tiles)
        stairs_tx = int(self.stairs[0] // TILE)
        stairs_ty = int(self.stairs[1] // TILE)
        span = max(1, gate_row - stairs_ty)
        for ty in range(0, gate_row + 1):
            for tx in range(0, self.w):
                if self.tile(tx, ty) not in WALKABLE:
                    continue
                # Only the north exit corridor and its 3x3 exit chamber.
                in_corridor = 14 <= tx <= 18
                in_exit = ty <= 2 and 15 <= tx <= 17
                in_carpet = tx == stairs_tx and ty <= gate_row
                if not (in_corridor or in_exit or in_carpet):
                    continue
                if abs(tx - stairs_tx) > 6:
                    continue
                progress = (gate_row - ty) / span
                if ty <= 2:
                    progress = 1.0
                opacity = 0.14 + 0.80 * max(0.0, min(1.0, progress))
                darkness[(tx, ty)] = round(min(0.96, opacity), 3)
        self.descent_darkness = darkness

    def descent_opacity(self, tx: int, ty: int) -> float:
        return float(self.descent_darkness.get((tx, ty), 0.0))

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
            # The amulet's curse is laid on again after a load.
            hp = max(1, round(entity.hp / getattr(entity, "curse_power", 1.0)))
            monsters.append((int(uid), int(hp), float(entity.x),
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
            "raging": [int(e.uid) for e in self.entities
                       if e.alive and getattr(e, "raging", False)
                       and e.uid is not None],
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
            "bolts": sorted((tx, ty, left) for (tx, ty), left in self.bolts.items()),
            "destroyed_walls": [list(tile) for tile in self.destroyed_walls],
            "burned_decor": [(tx, ty, int(ember)) for (tx, ty), ember in
                             sorted({**self.burned_decor,
                                     **dict.fromkeys(self.burning_decor, True)}.items())],
            "grown": [(veg.tx, veg.ty) for veg in self.vegetation
                      if getattr(veg, "grown", False)],
            "plants": sorted((tx, ty, key) for (tx, ty), key in self.plants.items()),
            "lotuses": [(l["tx"], l["ty"], l["level"], l["life"])
                        for l in self.lotuses],
            "arena": (self.tengu_fight.saved_state() if self.tengu_fight else
                      str(self.boss.owed) if getattr(self.boss, "owed", 0) > 0 else
                      "|".join(getattr(self.boss, "lodged", ()))),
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
                            1 if veg.trampled else 2 if veg.furrowed else 0)
                           for veg in self.vegetation],
        }
        return state

    def apply_state(self, state: dict) -> None:
        """Restore a :meth:`snapshot_state` result onto a fresh level."""
        if not state:
            return
        dead = set(int(uid) for uid in state.get("dead", ()))
        if self.deferred_boss_key == "dm300" and not state.get("boss_defeated"):
            # DM-300 itself is never stored, so an interrupted fight starts
            # over: without its crystals the machine could not appear again.
            dead -= {int(c.uid) for c in self.crystals if c.uid is not None}
        self.dead_uids = set(dead)
        saved = {int(row[0]): row for row in state.get("monsters", ())}
        raging = {int(uid) for uid in state.get("raging", ())}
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
                # A floor that is built differently now keeps its own places.
                if entity.can_move_to(self, float(x), float(y)):
                    entity.x, entity.y = float(x), float(y)
                entity.z = 0.0
                entity.facing = (float(fx), float(fy))
                if len(row) > 6:
                    entity.revive_count = max(0, int(row[6]))
                    entity.is_permanently_dead = False
                if uid in raging and hasattr(entity, "start_rage"):
                    entity.start_rage()
        for index in state.get("chests", ()):
            if 0 <= index < len(self.chests):
                self.chests[index].opened = True
        for index in state.get("piles", ()):
            if 0 <= index < len(self.bone_piles):
                self.bone_piles[index].disturbed = True
        # New saves carry the exact discovered/triggered state; older snapshots
        # only have the triggered indices, so keep that as a fallback.
        for entry in state.get("trap_states", ()):
            if not isinstance(entry, (tuple, list)) or len(entry) < 2:
                continue
            index, trap_state = entry[0], entry[1]
            if isinstance(index, int) and 0 <= index < len(self.traps):
                trap = self.traps[index]
                trap.revealed = trap_state in ("discovered", "triggered")
                trap.armed = trap_state != "triggered"
                trap.trigger_anim = 0.0
        for index in state.get("traps", ()):
            if isinstance(index, int) and 0 <= index < len(self.traps):
                self.traps[index].armed = False
                self.traps[index].revealed = True
        self.items = []
        for row in state.get("items", ()):
            key, x, y = row[0], row[1], row[2]
            dropped = bool(row[3]) if len(row) > 3 else False
            from game.data.items import item_category as _category
            if self.is_solid_tile(int(float(x) // TILE), int(float(y) // TILE)):
                x, y = self.snap_to_floor(float(x), float(y), 8, max_ring=60) or (x, y)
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
        self.bolts = {(int(tx), int(ty)): max(1, int(left)) for tx, ty, left in state.get("bolts", ())
                      if self.in_bounds(int(tx), int(ty)) and self.tile(int(tx), int(ty)) == DOOR}
        self.opened_doors -= set(self.bolts)
        self.locked_doors |= set(self.bolts)
        # Permanently cleared walls (DM-300 pursuit) stay cleared on revisit.
        for row in state.get("destroyed_walls", ()):
            try:
                tx, ty = int(row[0]), int(row[1])
            except (TypeError, ValueError, IndexError):
                continue
            if self.in_bounds(tx, ty):
                self.tiles[ty][tx] = FLOOR
                self.solid_props.discard((tx, ty))
                pair = (tx, ty)
                self.secret_doors.discard(pair)
                if pair not in self.destroyed_walls:
                    self.destroyed_walls.append(pair)
        self.sanitize_boss_floor()
        self.well_used = bool(state.get("well_used", self.well_used))
        if self.well_used and self.well_kind == "wisdom":
            self.well_fill = 0.0
        # The DM-300 red carpet strip is part of the arena from the start:
        # it stays visible during the boss fight, the gate-sink cutscene and
        # after the exit unlocks.
        if self.boss_carpet_tiles:
            for tile in self.boss_carpet_tiles:
                if self.in_bounds(*tile) and tile not in self.solid_props \
                        and self.tile(*tile) in WALKABLE:
                    self.carpets[tile] = "hall"
        self.cutscene_full_visibility = False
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
                if self.floor == 15:
                    self.gate_sink = 1.0
                    gates_before = list(self.boss_gate_tiles)
                    self.unlock_exit()
                    self.removed_gate_tiles = gates_before
                    self.boss_gate_tiles.clear()
                    self.gate_remnants = 0
                    self.gate_cutscene_explosions = 0
                else:
                    self.unlock_exit()
        if self.tengu_fight is not None:
            self.tengu_fight.restore(
                "won" if self.boss is not None and not self.boss.alive
                else str(state.get("arena") or ""))
        elif hasattr(self.boss, "owed") and str(state.get("arena") or "").isdigit():
            self.boss.owed = min(self.boss.hp, int(state["arena"]))     # he goes on bleeding
        elif hasattr(self.boss, "lodged"):
            self.boss.lodged = [key for key in str(state.get("arena") or "").split("|") if key]
        if self.deferred_boss_key == "dm300" and self.boss_defeated:
            # The machine is gone; the gate it guarded stands open.
            self.deferred_boss_key = None
            self.gate_sink = 1.0
            gates_before = list(self.boss_gate_tiles)
            self.unlock_exit()
            self.removed_gate_tiles = gates_before
            self.boss_gate_tiles.clear()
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
        from game.core import wands
        if state.get("plants") is not None:     # absent in older saves
            self.plants = {(int(tx), int(ty)): key for tx, ty, key in state["plants"]
                           if key in PLANTS}
            self.lotuses = [dict(tx=int(tx), ty=int(ty), level=int(level),
                                 life=float(life))
                            for tx, ty, level, life in state.get("lotuses", ())]
        for tx, ty, ember in state.get("burned_decor", ()):
            wands.remove_decor(self, (int(tx), int(ty)), ember=bool(ember))
        for tx, ty in state.get("grown", ()):
            # Same order as in the snapshot, behind the floor's own grass.
            veg = Vegetation(int(tx), int(ty))
            veg.grown = True
            self.vegetation.append(veg)
            self.vegetation_blocks.add((veg.tx, veg.ty))
        for veg, row in zip(self.vegetation, state.get("vegetation", ())):
            veg.burning = 4.0 if row[0] else 0.0
            veg.charred = bool(row[1])
            veg.trampled = len(row) > 2 and int(row[2]) == 1
            veg.furrowed = len(row) > 2 and int(row[2]) == 2
            if veg.charred or veg.trampled:
                # Burned or trampled grass carries no cover after a load.
                self.vegetation_blocks.discard((veg.tx, veg.ty))
        # Reloaded saves cannot reintroduce traps, chests or ground loot on
        # boss floors.
        self.sanitize_boss_floor()
