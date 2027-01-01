"""The changing prison of floor 10 (SPD's ``PrisonBossLevel``).

``start``  the cell block; Tengu waits, unseen, for somebody to enter his cell.
           Its door is locked; the key lies in one of the four side cells
``cell``   the 7x7 cell: after every wound he jumps and lays new poison traps,
           always leaving one clear way to him
``flash``  at half health he throws a blinding bomb (a short scene)
``pause``  the same prison, but broken: the cell stands open, the way up is gone
``arena``  where the hero came down lies a wide hall; Tengu fights with bombs,
           waves of fire and lightning crystals
``won``    back in the prison; wide steps
           behind the chasm lead down to the caves

No pygame here.  The game only freezes the hero during the scene, moves the
camera and paints the engine's ``screen_flash``.
"""

from __future__ import annotations

import heapq
import math

from game.config import TILE
from game.core import skull_key, traps
from game.core.world import (CHASM, DOOR, FLOOR, WALL,
                             STAIRS, WALKABLE, Room, make_trap)

CELL = Room(7, 24, 7, 7)
CELL_DOOR = (10, 23)
CELL_CENTER = (10, 27)
CORRIDOR_DOOR = (10, 8)
ARENA = Room(2, 1, 17, 15)
ARENA_ENTRY = (10, 3)
#: The way down: two tiles wide, six long, every step lower than the last.
STAIRWELL = (22, 18, 2, 6)
LANDING = (22, 16)

#: The scene, in seconds: he speaks, throws, the bomb rolls, the white-out.
THROW_AT, LAND_AT, BANG_AT, CONTROL_AT = 1.0, 1.7, 2.6, 4.2
WHITE_HOLD, WHITE_FADE = 0.45, 2.4
#: How long new traps stay in plain sight before they sink into the floor.
TRAP_SHOWN = 3.0
#: Sunken traps still glint this close to the hero.
TRAP_GLINT = 1.6 * TILE

#: Tengu's three outfits, by the seed of the floor (see render3d.boss_models).
OUTFITS = ((150, 34, 34), (52, 78, 132), (120, 112, 58))

# SPD's ``endMap``, pasted with its corner at (11, 9).
_END_AT = (11, 9)
_END = (
    "WWDWWWWWWWWWWW", "WeeeWWWWWWWWWW", "WeeeeeeeeWWWWW", "eeeeeeeeeeeeWW",
    "eeeeeeeeeeeeeW", "eeeCCCCCCCCeeW", "eWCCCCCCCCCEEW", "eeeCCCCCCCCEEW",
    "eeeeeCCCCCCEEW", "eeeeeeeWWWCCCW", "WeeeeeWWWWCCCW", "WeeeeWWWWWWCCW",
    "WWWWWWWWWWWCCW", "WWWWWWWWWWWCCW", "WDWWWWWWWWWCCW", "eeeWWWWWWWWCCW",
    "eeeWWWWWWWWCCW", "eeeWWWWWWWWCCW", "eeeWWWWWWWWCCW", "eeeWWWWWWWWCCW",
    "eeeWWWWWWWWCCW", "eeeWWWWWWWWCCW", "WWWWWWWWWWWCCW",
)
_END_TILE = {"W": WALL, "D": WALL, "e": FLOOR, "E": FLOOR, "C": CHASM}


def middle(tile) -> tuple[float, float]:
    return (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE


def tile_of(thing) -> tuple[int, int]:
    return int(thing.x // TILE), int(thing.y // TILE)


def fits(level) -> bool:
    """Is this the reference prison the scene was written for?"""
    return (level.floor == 10 and level.w == 32 and level.h == 32
            and level.tile(*CELL_DOOR) == DOOR
            and all(level.tile(CELL.x + ox, CELL.y + oy) in WALKABLE
                    for oy in range(CELL.h) for ox in range(CELL.w)))


def safe_way(rng, start, goal, cells) -> set[tuple[int, int]]:
    """A winding, never diagonal way from ``start`` to ``goal`` in ``cells``."""
    price = {tile: rng.random() ** 3 * 9.0 + 0.2 for tile in cells}
    best, came = {start: 0.0}, {}
    heap = [(0.0, start)]
    while heap:
        cost, spot = heapq.heappop(heap)
        if spot == goal:
            break
        if cost > best[spot]:
            continue
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            near = (spot[0] + ox, spot[1] + oy)
            if near in price and cost + price[near] < best.get(near, 1e9):
                best[near], came[near] = cost + price[near], spot
                heapq.heappush(heap, (best[near], near))
    way, spot = {start, goal}, goal
    while spot in came:
        spot = came[spot]
        way.add(spot)
    return way


class TenguFight:
    def __init__(self, level, boss) -> None:
        self.level, self.boss = level, boss
        self.state = "start"
        self.base: list | None = None       # the prison as it was built
        self.traps: list = []
        self.trap_clock = 0.0
        self.scene: dict | None = None      # the bomb of half health
        #: Bumped whenever the map is another one: the game then drops every
        #: cached picture of the floor.
        self.layout_version = 0
        self.layout = "start"
        boss.fight = self
        boss.accent_color = OUTFITS[0]      # the red sash
        boss.concealed = True
        self.unlocked = False
        self._told = False
        level.locked_doors.add(CELL_DOOR)
        skull_key.hide_in_cells(level)

    # --- queries ---------------------------------------------------------
    @property
    def scene_running(self) -> bool:
        return self.scene is not None

    def shown_traps(self, player) -> list:
        """Traps the hero can make out right now."""
        if self.trap_clock > 0.0:
            return list(self.traps)
        return [trap for trap in self.traps if trap.trigger_anim > 0.0 or
                player.distance_to((trap.x, trap.y)) <= TRAP_GLINT]

    # --- the fight, step by step -----------------------------------------
    def update(self, engine, dt: float) -> None:
        player = engine.player
        if not player.alive:
            return
        if self.boss.death_done:
            return
        tx, ty = tile_of(player)
        if self.state == "start":
            if ty > CELL_DOOR[1] and CELL.contains(tx, ty):
                self._enter_cell(engine)
            elif not self.unlocked:
                self._try_door(engine)
        elif self.state == "cell":
            self._tick_traps(engine, dt)
            if self.boss.hp <= self.boss.max_hp // 2:
                self._begin_scene(engine)
        elif self.state == "flash":
            self._tick_scene(engine, dt)
        elif self.state == "pause":
            if ty <= CORRIDOR_DOOR[1] and self.scene is None:
                self._enter_arena(engine)
        if self.scene is not None and self.state == "pause":
            self._tick_scene(engine, dt)

    def _unlock(self) -> None:
        self.unlocked = True
        self.level.locked_doors.discard(CELL_DOOR)
        self.level._last_fov_pos = None

    def _try_door(self, engine) -> None:
        """The hero at the locked cell: his key opens it, or he hears what it needs."""
        player = engine.player
        if player.distance_to(middle(CELL_DOOR)) > 1.5 * TILE:
            self._told = False
            return
        # While his own key still lies in a cell, any other one is Goo's.
        lies = skull_key.lies_here(self.level)
        if not lies and player.consume(skull_key.KEY):
            self._unlock()
            engine._sfx("key", 0.9)
            engine.log.add("A szintkulcs elfordult: Tengu cellája nyitva áll.", "loot")
        elif not lies:
            self._unlock()                      # a save from before the key
        elif not self._told:
            self._told = True
            engine.log.add("A cella zárva. Kulcs kell hozzá.", "system")
            engine.add_floating(*middle(CELL_DOOR), "ZÁRVA", (206, 168, 92))

    def _enter_cell(self, engine) -> None:
        level, boss, player = self.level, self.boss, engine.player
        self.unlocked = True
        self.state = "cell"
        # The door falls shut behind his back, not on his heels.
        player.y = max(player.y, CELL.y * TILE + player.radius + 1.0)
        level.locked_doors.add(CELL_DOOR)
        level.opened_doors.discard(CELL_DOOR)
        level._last_fov_pos = None
        spot = max(self._cell_tiles(), key=lambda t: (
            min(3.0, math.hypot(t[0] - player.x / TILE + 0.5, t[1] - player.y / TILE + 0.5)),
            -math.hypot(t[0] - CELL_CENTER[0], t[1] - CELL_CENTER[1])))
        boss.appear(engine, middle(spot))
        engine._sfx("trap", 0.8)
        engine.log.add("A cella ajtaja becsapódik mögötted!", "boss")
        engine.log.add("Tengu: Megvagy!", "boss")

    def _cell_tiles(self) -> list[tuple[int, int]]:
        return [(CELL.x + ox, CELL.y + oy) for oy in range(CELL.h) for ox in range(CELL.w)]

    def cell_jump_spot(self, engine):
        """More than 3.5 tiles from the hero, as in SPD."""
        player = engine.player
        far = [tile for tile in self._cell_tiles()
               if player.distance_to(middle(tile)) > 3.5 * TILE and tile != tile_of(self.boss)]
        return middle(engine.rng.choice(far)) if far else None

    def lay_traps(self, engine) -> None:
        """New poison traps everywhere but on one winding way to Tengu."""
        boss, player, rng = self.boss, engine.player, engine.rng
        half = boss.max_hp / 2.0
        fill = 0.9 - 0.5 * max(0.0, min(1.0, (boss.hp - half) / half))
        cells = set(self._cell_tiles())
        px, py = tile_of(player)
        hero = (min(max(px, CELL.x), CELL.x + CELL.w - 1),
                min(max(py, CELL.y), CELL.y + CELL.h - 1))
        self.way = safe_way(rng, hero, tile_of(boss), cells)
        self.traps = []
        for tile in sorted(cells - self.way):
            x, y = middle(tile)
            if rng.random() >= fill or player.distance_to((x, y)) < 27.0:
                continue
            trap = make_trap("poison_dart", x, y, revealed=True)
            trap.name = "Tengu mérgező csapdája"
            trap.tengu_look = (tile[0] * 5 + tile[1] * 3) % 3
            self.traps.append(trap)
            engine.add_fx("motes", x, y, 0.5, (150, 220, 150))
        self.trap_clock = TRAP_SHOWN

    def _tick_traps(self, engine, dt: float) -> None:
        self.trap_clock = max(0.0, self.trap_clock - dt)
        player = engine.player
        for trap in list(self.traps):
            if trap.trigger_anim > 0.0:
                trap.trigger_anim -= dt
                if trap.trigger_anim <= 0.0:
                    self.traps.remove(trap)
            elif trap.armed and not player.statuses.has("levitate") and \
                    player.distance_to((trap.x, trap.y)) < trap.radius + player.radius * 0.4:
                traps.spring(engine, trap, player)

    # --- the scene -------------------------------------------------------
    def _begin_scene(self, engine) -> None:
        boss, player = self.boss, engine.player
        self.state = "flash"
        boss.hp = boss.max_hp // 2
        self.traps = []
        self._clear_air(engine)
        boss.pending = None
        boss.no_ai = True
        dx, dy = player.x - boss.x, player.y - boss.y
        gap = math.hypot(dx, dy) or 1.0
        boss.facing = (dx / gap, dy / gap)
        self.scene = {"t": 0.0, "from": (boss.x, boss.y), "phase": "talk",
                      "to": (boss.x + dx * 0.5, boss.y + dy * 0.5)}
        engine.log.add("Tengu: Érdekes… Lássuk, elboldogulsz-e nagyobb helyen!", "boss")
        engine.add_floating(boss.x, boss.y - 46, "ÉRDEKES…", (232, 236, 236))

    def _tick_scene(self, engine, dt: float) -> None:
        scene = self.scene
        before, scene["t"] = scene["t"], scene["t"] + dt
        now = scene["t"]

        def passed(mark):
            return before < mark <= now
        if passed(THROW_AT - 0.35):
            engine.play_attack_anim(self.boss, 0.35, 0.4, "special")
        if passed(THROW_AT):
            scene["phase"] = "fly"
            engine._sfx("miss", 0.8)
        if passed(LAND_AT):
            scene["phase"] = "fuse"
        if passed(BANG_AT):
            scene["phase"] = "white"
            self._flash(engine, WHITE_FADE)
            self.boss.concealed = True
            self.apply_layout("pause", engine)
            self.state = "pause"
            engine.log.add("Vakító robbanás! Mire újra látsz, Tengu eltűnt, a "
                           "cella ajtaja pedig nyitva áll.", "boss")
        if now >= CONTROL_AT:
            self.scene = None

    def _flash(self, engine, fade: float) -> None:
        engine.screen_flash((255, 253, 246), WHITE_HOLD, fade)
        engine._sfx("boss_explosion", 1.0)
        engine.trigger_shake(0.7, 0.35)

    def _enter_arena(self, engine) -> None:
        self._flash(engine, 0.9)
        self.apply_layout("arena", engine)
        self.state = "arena"
        self.boss.appear(engine, middle(ARENA_ENTRY))
        engine.log.add("A börtön eltűnt körülötted: tágas csarnokban állsz.", "boss")
        engine.log.add("Tengu: Itt már nem korlátoz semmi!", "boss")

    def arena_jump_spot(self, engine):
        """5-7 tiles from the hero and at least 5 from where he stands."""
        boss, player, level = self.boss, engine.player, self.level
        spots = [middle((tx, ty)) for ty in range(ARENA.y, ARENA.y + ARENA.h)
                 for tx in range(ARENA.x, ARENA.x + ARENA.w)]
        spots = [spot for spot in spots if level.can_stand(*spot, boss.radius)
                 and spot not in {(c["x"], c["y"]) for c in boss.shockers}]
        for near, far, own in ((5.0, 7.5, 5.0), (4.0, 9.0, 3.0), (2.5, 20.0, 1.0)):
            good = [spot for spot in spots
                    if near * TILE <= player.distance_to(spot) <= far * TILE
                    and math.hypot(spot[0] - boss.x, spot[1] - boss.y) >= own * TILE]
            if good:
                return engine.rng.choice(good)
        return None

    def finish(self, engine) -> None:
        """Tengu fell: the prison returns and the way down lies open."""
        came_from = self.state
        skull_key.clear(self.level)
        self.state = "won"
        self.traps = []
        self.scene = None
        boss, player = self.boss, engine.player
        if came_from != "start":
            self._flash(engine, 1.4)
        self.apply_layout("won", engine)
        if came_from in ("arena", "pause"):
            boss.x, boss.y = middle(CELL_CENTER)
            player.x, player.y = middle((10, 25))
            self.level.update_fov(player.x, player.y, force=True)
            engine.hero_moved = True
        boss.concealed = False

    # --- maps ------------------------------------------------------------
    @staticmethod
    def _clear_air(engine) -> None:
        for things in (engine.projectiles, engine.circles, engine.beams,
                       engine.ground_effects, engine.fx, engine.level.hazards):
            things.clear()

    def apply_layout(self, name: str, engine=None) -> None:
        level = self.level
        if self.base is None:
            self.base = [list(row) for row in level.tiles]
            self.base_torches = list(level.torches)
            self.base_props = list(level.decor_props)
            self.base_skeletons = list(level.hanging_skeletons)
            self.base_rooms = list(level.rooms)
        grid = [list(row) for row in self.base]
        props, solid = [], []
        rooms = list(self.base_rooms)
        torches = list(self.base_torches)

        def fill(x, y, w, h, tile):
            for ty in range(y, y + h):
                for tx in range(x, x + w):
                    grid[ty][tx] = tile
        level.start = level.stairs_up = middle((10, 4))
        if name == "pause":
            fill(8, 2, 5, 6, WALL)                  # the entrance is walled up
            grid[7][10] = FLOOR
            grid[8][10] = DOOR
            fill(11, 12, 1, 7, FLOOR)               # the eastern cells broke open
            fill(13, 11, 3, 10, FLOOR)
            grid[15][12] = FLOOR
            level.start = middle((10, 14))
            props = [(11, 13, "tengu_bars", 0), (11, 16, "tengu_bars", 1),
                     (14, 15, "tengu_bars", 2), (15, 12, "tengu_junk", 0),
                     (13, 19, "tengu_junk", 1)]
        elif name == "arena":
            fill(0, 0, level.w, level.h, WALL)
            cx, cy = ARENA.x + ARENA.w / 2.0, ARENA.y + ARENA.h / 2.0
            for ty in range(ARENA.y, ARENA.y + ARENA.h):
                for tx in range(ARENA.x, ARENA.x + ARENA.w):
                    if ((tx + 0.5 - cx) / (ARENA.w / 2.0)) ** 2 + \
                            ((ty + 0.5 - cy) / (ARENA.h / 2.0)) ** 2 <= 1.02:
                        grid[ty][tx] = FLOOR
            rooms = [ARENA]
            level.start = middle((10, 8))
            # Everything that stands here leans on the wall.
            props = [(6, 2, "tengu_rack", 0), (14, 2, "tengu_rack", 1),
                     (3, 11, "tengu_rack", 2), (17, 5, "tengu_junk", 2),
                     (3, 5, "tengu_junk", 0), (17, 11, "tengu_junk", 1)]
            torches = [middle(tile) for tile in ((8, 1), (12, 1), (2, 8), (18, 8),
                                                 (8, 15), (12, 15))]
        elif name == "won":
            for oy, row in enumerate(_END):
                for ox, char in enumerate(row):
                    if _END_AT[1] + oy < level.h:
                        grid[_END_AT[1] + oy][_END_AT[0] + ox] = _END_TILE[char]
            rooms = [*rooms, Room(11, 10, 13, 8)]
            x, y, w, h = STAIRWELL
            fill(x - 1, y, 1, 2, WALL)
            fill(x, y + h, w, level.h - y - h, WALL)
            fill(x, y, w, h, STAIRS)
            level.stairwell = STAIRWELL
            level.stairs = (x + w / 2) * TILE, (y + h - 1) * TILE
            level.landing = (LANDING[0] + 1) * TILE, (LANDING[1] + 0.5) * TILE
            level.stairs_room = rooms[-1]
            torches += [middle((12, 10)), middle((15, 12))]
            props = [(13, 18, "tengu_bars", 1), (12, 14, "tengu_junk", 2)]
        for y, row in enumerate(grid):
            level.tiles[y][:] = row
        kept = [prop for prop in (self.base_props if name in ("pause", "won") else ())
                if grid[prop[1]][prop[0]] == FLOOR
                and self.base[prop[1]][prop[0]] == FLOOR]
        level.solid_props.clear()
        level.decor_props = kept
        solid += [(tx, ty) for tx, ty, *_rest in kept]
        for tx, ty, kind, variant in props:
            if grid[ty][tx] == FLOOR:
                level.decor_props.append((tx, ty, f"{kind}_{variant + 1}", kind, 0.0))
                solid.append((tx, ty))
        level.solid_props.update(solid)
        level.rooms = rooms
        level.torches = [t for t in torches
                         if grid[int(t[1] // TILE)][int(t[0] // TILE)] == FLOOR
                         and (int(t[0] // TILE), int(t[1] // TILE)) not in level.solid_props]
        level.torch_tiles = {(int(x // TILE), int(y // TILE)) for x, y in level.torches}
        level.hanging_skeletons = [s for s in self.base_skeletons
                                   if name != "arena" and grid[s[1]][s[0]] == WALL]
        level.prop_grid = {}
        level.locked_doors.clear()
        level.opened_doors.clear()
        if name == "pause":
            level.opened_doors.add(CELL_DOOR)
        level.explored.clear()
        level.visible.clear()
        level.explored_version += 1
        level.fov_version += 1
        level._last_fov_pos = None
        level.topology_version = int(level.topology_version) + 1
        self.layout = name
        self.layout_version += 1
        if engine is not None:
            self._clear_air(engine)
            player = engine.player
            if not level.can_stand(player.x, player.y, player.radius):
                spot = level.snap_to_floor(player.x, player.y, player.radius)
                player.x, player.y = spot or level.start
            level.update_fov(player.x, player.y, force=True)

    # --- saving ----------------------------------------------------------
    def saved_state(self) -> str:
        """A fight in the cell starts again at its door, with the same wounds."""
        state = {"cell": "start", "flash": "pause"}.get(self.state, self.state)
        return "open" if state == "start" and self.unlocked else state

    def restore(self, state: str) -> None:
        if state == "open":
            self._unlock()
        if state in ("pause", "arena", "won") and state != self.state:
            self.apply_layout(state)
            self.state = state
            boss = self.boss
            boss.concealed = state == "pause"
            if state == "arena":
                boss.x, boss.y = middle(ARENA_ENTRY)
                boss.wake()


def attach(level) -> TenguFight | None:
    """Give a freshly built floor 10 its changing prison."""
    boss = level.boss
    if boss is None or getattr(boss, "boss_key", "") != "tengu" or not fits(level):
        return None
    level.tengu_fight = TenguFight(level, boss)
    return level.tengu_fight
