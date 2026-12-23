"""Floor 15 - DM-300, a Bányaóriás (full-scale CavesBossLevel refactor).

Fight structure
---------------
* Dormant until the hero's FOV / line of sight detects at least one of the
  four blue corner crystals.  Entering the floor never starts the fight.
* Four blue crystals sit anchored in the four corner towers of the arena.
  They are inanimate, immovable structures: no evasion, no dodge, no
  sidestep, no knockback and no displacement.  Only the crystal of the
  current shielded phase is vulnerable; the other three take zero damage.
* Each shielded phase (HP thresholds 80 / 60 / 40 / 20 % of max HP) exposes
  exactly one crystal, in a fixed sequential order.  Breaking it ends the
  phase; after the fourth crystal falls the core is vulnerable to the end.
* While shielded, striking a crystal makes DM-300 lock onto the hero's
  current coordinates and pathfind straight at them.  In pursuit it smashes
  blocking walls on a 2.5 s cooldown (permanent tile removal, debris VFX and
  the dedicated wall-break SFX).
* Toxic cloud: fired from DM-300 toward the hero at an 8-10 tile clamped
  range, persists for exactly 10 s, deals 4 HP per second spent on a toxic
  tile and widens in 2.5 s stages: 1 -> 3 -> 4 -> 6 tiles.
* Death: dramatic zero-damage explosion, then the metal gate sinks in a
  cutscene and the north corridor descends into darkness toward Dwarf City.
"""

from __future__ import annotations

import math
import random

from game import config as game_config
from game.bosses.base import Boss
from game.config import TILE
from game.core.boss_diag import (
    verify_dm300_spawn, verify_dm300_toxic_trigger, verify_stone_break_sfx,
)
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle, Monster
from game.core.world import FLOOR, PILLAR, WATER, WALL


class Crystal(Monster):
    """DM-300's blue corner crystal: an inanimate shielded structure.

    * 50 HP (Badder Bosses: 80), 15 damage soft cap per hit while active.
    * Shielded crystals take exactly 0 damage from every source.
    * Never dodges, evades, sidesteps, is knocked back or displaced.
    """

    SOFT_CAP = 15
    TAGS = ("Boss", "Inorganic", "Inanimate", "Immovable")
    BLUE = (110, 190, 255)
    BLUE_ACTIVE = (168, 228, 255)
    BLUE_DIM = (84, 122, 156)

    def __init__(self, x: float, y: float, index: int = 0, floor: int = 15,
                 *, max_hp: int | None = None) -> None:
        if max_hp is None:
            max_hp = 80 if getattr(game_config, "BADDER_BOSSES", False) else 50
        super().__init__(
            x, y,
            name="Kék kristály",
            team="enemy",
            max_hp=int(max_hp),
            ac=14,
            thac0=20,
            speed=0.0,
            radius=14,
            color=self.BLUE,
            sprite="crystal",
            xp=0,
            level=15,
            attack=AttackStyle(
                name="A kristály rezgése",
                dice=Dice(1, 4, 0),
                windup=0.25,
                cooldown=2.0,
                reach=0.0,
                ranged=True,
                damage_type="electric",
                color=self.BLUE,
            ),
            aggro_range=0.0,
            preferred_range=0.0,
            ai_kind="stationary",
            traits=("construct", "inorganic", "inert", "immovable"),
        )
        self.tags = self.TAGS
        self.is_crystal = True
        # Legacy flag: the old pylon checks still recognise a crystal.
        self.is_pylon = True
        self.inanimate = True
        self.can_evade = False
        self.can_be_displaced = False
        self.evasion = 0
        self.armor = 14
        self.accuracy = 20
        self.no_ai = True
        self.immobile = True
        self.index = index
        self.shielded = True
        self.active = False
        self.base_color = self.BLUE
        self.tile = (int(x // TILE), int(y // TILE))

    # --- shield state ----------------------------------------------------
    def set_active(self, value: bool) -> None:
        self.active = bool(value)
        self.shielded = not self.active
        self.color = self.BLUE_ACTIVE if self.active else self.BLUE_DIM

    def damage_multiplier(self) -> float:
        return 0.0 if self.shielded else 1.0

    def clamp_damage(self, amount: float) -> int:
        if self.shielded:
            return 0
        return min(max(0, int(amount)), self.SOFT_CAP)

    def take_damage(self, amount: int) -> int:
        # Explicit guard: a shielded crystal can never lose HP, whatever the
        # caller (God Mode, abilities, hazards) tries to do.
        if self.shielded or amount <= 0:
            return 0
        return super().take_damage(self.clamp_damage(amount))

    def knockback(self, *args, **kwargs) -> bool:
        return False

    def displace(self, *args, **kwargs) -> bool:
        return False


# Legacy name kept for imports; the mechanic is now the blue crystal.
Pylon = Crystal


class DM300(Boss):
    boss_key = "dm300"
    BASE_HP = 300
    BADDER_HP = 400
    STAGE_LABELS = ("1. szakasz", "2. szakasz", "3. szakasz", "4. szakasz",
                    "Záró szakasz")
    # Four shielded phases, one crystal per phase (80 / 60 / 40 / 20 % HP).
    THRESHOLD_FRACTIONS = (0.8, 0.6, 0.4, 0.2)
    CRYSTAL_COUNT = 4
    WALL_BREAK_COOLDOWN = 2.5
    TOXIC_LIFE = 10.0
    TOXIC_STAGE_SECONDS = 2.5
    TOXIC_WIDTHS = (1, 3, 4, 6)
    TOXIC_RANGE_MIN = 8.0
    TOXIC_RANGE_MAX = 10.0
    TOXIC_TICK_DAMAGE = 4
    TOXIC_UNREACHABLE_SECONDS = 5.0
    # The gate cutscene unlocks the exit after the gate has sunk underground
    # and the death explosion has completed.
    defer_exit_unlock = True
    RADIUS = 20

    def __init__(self, x: float, y: float, floor: int = 15) -> None:
        badder = bool(getattr(game_config, "BADDER_BOSSES", False))
        max_hp = self.BADDER_HP if badder else self.BASE_HP
        super().__init__(
            x, y,
            name="DM-300, a Bányaóriás",
            sprite="dm300",
            max_hp=max_hp,
            ac=0,
            thac0=20,
            dice=Dice(2, 6, 13),              # 15-25 melee damage
            reach=2.1,
            windup=0.55,
            cooldown=1.5,
            speed=1.0,
            radius=self.RADIUS,
            color=(150, 160, 170),
            # Proportional: a heavy machine, but not a screen-filling giant.
            scale=1.35,
            xp=30,
            traits=("construct", "inorganic"),
        )
        self.badder_bosses = badder
        self.tags = ("Boss", "Inorganic", "Large")
        self.evasion = 15
        self.armor = 0
        self.accuracy = 20
        self.attack_speed = 1.0
        # Four sequential thresholds, one per blue crystal.
        self.thresholds = tuple(int(round(max_hp * fraction))
                                for fraction in self.THRESHOLD_FRACTIONS)
        self.supercharge_index = 0
        self.crystal_phase_index = 0
        self.supercharged = False
        self.charging = False
        self.ready_to_pursue = False
        self.charge_timer = 0.0
        self.active_crystal: Crystal | None = None
        self.crystals: list[Crystal] = []
        self.crystal_order: list[Crystal] = []
        self.remaining_crystals = self.CRYSTAL_COUNT
        self.pylon_tiles: list[tuple[int, int]] = []
        self.vent_tiles: list[tuple[int, int]] = []
        self.exposed_wires: set[tuple[int, int]] = set()
        self.phase = 1
        self.rockfall_timer = 2.8
        # Toxic cloud trigger: only after 5 s without a hit or reach.
        self.unreachable_timer = 0.0
        self.toxic_triggers = 0
        self.walls_cleared = 0
        self.spawn_info: dict | None = None
        self.shock_timer = 0.6
        self.energy_timer = 0.0
        self.break_timer = 0.0
        self.no_attack = True
        self.immobile = True
        # Sight-gated dormant state: the fight never starts on floor entry.
        self.dormant = True
        self.encounter_started = False
        self.sight_gate_crystal: Crystal | None = None
        self.aggro = False
        # Pursuit state: locked hero coordinates while shielded.
        self.pursuing = False
        self.pursuit_target: tuple[float, float] | None = None
        self.pursuit_locks = 0
        # Pursuit pathfinding cache: the chase direction is recomputed only
        # on a short timer or after the arena topology changes, never every
        # frame.  Wall-break scans are also throttled.
        self._pursuit_dir: tuple[float, float] | None = None
        self._pursuit_dir_timer = 0.0
        self._pursuit_topo = -1
        self.path_queries = 0
        self.wall_break_attempts = 0
        # Last toxic cloud spawned (diagnostics / tests).
        self.toxic_cloud: dict | None = None

    # ------------------------------------------------------------------
    @property
    def shielded(self) -> bool:
        return self.supercharged

    @property
    def no_attack_timer(self) -> float:
        """Legacy alias for the same 5 s unreachable / no-attack clock."""
        return self.unreachable_timer

    @no_attack_timer.setter
    def no_attack_timer(self, value: float) -> None:
        self.unreachable_timer = float(value)

    def damage_multiplier(self) -> float:
        # Dormant (before any blue crystal enters the hero's FOV/LOS) and
        # supercharged: the core cannot be hurt.
        if self.dormant or self.supercharged:
            return 0.0
        return 1.0

    def clamp_damage(self, amount: float) -> int:
        """Stop a hit exactly on the next shielded-phase threshold."""
        if self.dormant or self.supercharged or amount <= 0:
            return 0
        if self.supercharge_index < len(self.thresholds):
            threshold = self.thresholds[self.supercharge_index]
            if self.hp <= threshold:
                return 0
            if self.hp - amount <= threshold:
                return max(0, self.hp - threshold)
        return int(amount)

    def phase_label(self) -> str:
        if self.dormant:
            return "Mozdulatlan"
        if self.supercharged:
            if self.charging:
                return f"TÚLTÖLTÉS - töltés ({self.remaining_crystals}/4 kristály)"
            return f"TÚLTÖLTÉS - aktív kristály ({self.remaining_crystals}/4)"
        return self.STAGE_LABELS[min(len(self.STAGE_LABELS) - 1,
                                     self.supercharge_index)]

    # ------------------------------------------------------------------
    def _read_level_features(self, level) -> None:
        tiles = list(getattr(level, "crystal_tiles", ()) or ()) \
            or list(getattr(level, "pylons", ()) or ())
        if not tiles:
            ctx, cty = int(self.x // TILE), int(self.y // TILE)
            tiles = [(ctx - 6, cty - 6), (ctx + 6, cty - 6),
                     (ctx - 6, cty + 6), (ctx + 6, cty + 6)]
        self.pylon_tiles = tiles
        vents = list(getattr(level, "vents", ()) or ())
        if not vents:
            tx0, ty0 = tiles[0]
            tx1, ty1 = tiles[-1]
            vents = [(tx0 + 2, ty0 + 1), (tx1 - 2, ty0 + 1)]
        self.vent_tiles = vents
        self.exposed_wires = set(getattr(level, "exposed_wires", ()) or ())

    def _attach_crystals(self, engine) -> None:
        level = engine.level
        crystals = dm300_crystals(level)
        if not crystals:
            max_hp = 80 if self.badder_bosses else 50
            spawn = getattr(engine, "spawn_entity", None)
            for index, (tx, ty) in enumerate(self.pylon_tiles[:self.CRYSTAL_COUNT]):
                crystal = Crystal((tx + 0.5) * TILE, (ty + 0.5) * TILE,
                                  index, getattr(level, "floor", 15),
                                  max_hp=max_hp)
                if hasattr(level, "next_uid"):
                    crystal.uid = level.next_uid
                    level.next_uid += 1
                if callable(spawn):
                    spawn(crystal)
                else:
                    level.entities.append(crystal)
            crystals = dm300_crystals(level)
        self.crystals = crystals[:self.CRYSTAL_COUNT]
        self.crystal_order = list(self.crystals)
        for index, crystal in enumerate(self.crystal_order):
            crystal.index = index
            crystal.set_active(False)
        if hasattr(level, "crystals"):
            level.crystals = list(self.crystal_order)
        self.remaining_crystals = sum(1 for c in self.crystal_order if c.alive)

    def setup(self, engine) -> None:
        super().setup(engine)
        self._read_level_features(engine.level)
        self._attach_crystals(engine)
        engine.log.add("DM-300 mozdulatlanul áll a csarnok északi felén. "
                       "A négy kék kristály sötéten izzik a sarkokban.", "boss")

    # --- sight gate ------------------------------------------------------
    def _wake(self, engine, crystal: Crystal | None = None) -> None:
        if not self.dormant:
            return
        self.dormant = False
        self.alerted = True
        self.encounter_started = True
        self.aggro = True
        self.no_attack = False
        self.immobile = False
        self.unreachable_timer = 0.0
        self.sight_gate_crystal = crystal
        engine.boss_encounter_started = True
        level = getattr(engine, "level", None)
        if level is not None:
            level.boss_encounter_started = True
        engine.log.add("A kék kristály fénye a szemébe vág: DM-300 felébred és "
                       "a hős felé fordul!", "boss")
        engine.log.add("[encounter] DM-300 aggro: látótér-aktiválás.", "boss")
        sfx = getattr(engine, "_sfx", None)
        if callable(sfx):
            sfx("boss_aggro", 0.9)
        burst = getattr(engine, "add_burst", None)
        if callable(burst):
            burst(self.x, self.y, (140, 226, 255), life=1.0, radius=2.6)
        shake = getattr(engine, "trigger_shake", None)
        if callable(shake):
            shake(0.6, 0.18)

    # --- shield phases / crystals ---------------------------------------
    def _next_crystal(self) -> Crystal | None:
        index = min(self.supercharge_index, len(self.crystal_order))
        if index < len(self.crystal_order) and self.crystal_order[index].alive:
            return self.crystal_order[index]
        for crystal in self.crystal_order:
            if crystal.alive:
                return crystal
        return None

    def _sync_crystal_counts(self) -> None:
        self.remaining_crystals = sum(1 for c in self.crystal_order if c.alive)

    def _enter_supercharge(self, engine) -> None:
        self.unreachable_timer = 0.0
        crystal = self._next_crystal()
        if crystal is None:
            # No crystal left to guard the core: skip straight to vulnerable.
            self.supercharge_index = len(self.thresholds)
            self.phase = len(self.STAGE_LABELS)
            self.supercharged = False
            return
        threshold = self.thresholds[min(self.supercharge_index,
                                        len(self.thresholds) - 1)]
        self.supercharged = True
        self.charging = True
        self.ready_to_pursue = False
        self.charge_timer = 3.0
        self.speed = 1.0
        self.no_attack = True
        self.immobile = True
        self.hp = min(self.hp, threshold)
        self.shock_timer = 0.55
        self.energy_timer = 0.0
        self.break_timer = 0.0
        self.pursuing = False
        self.pursuit_target = None
        self.active_crystal = crystal
        if hasattr(crystal, "set_active"):
            crystal.set_active(True)
        self._sync_crystal_counts()
        engine.log.add("DM-300 energiát szív a kristályokból és feltölti magát! "
                       f"A(z) {crystal.index + 1}. kék kristály most sebezhető - "
                       "a mag sebezhetetlen, amíg áll.", "boss")
        engine.log.add(f"[encounter] pajzsos fázis {self.supercharge_index + 1}/4, "
                       f"aktív kristály: {crystal.tile}, maradék: "
                       f"{self.remaining_crystals}.", "boss")
        engine.add_floating(self.x, self.y - 44, "TÚLTÖLTÉS", (140, 226, 255))
        if hasattr(engine, "add_burst"):
            engine.add_burst(crystal.x, crystal.y, (140, 226, 255),
                             life=1.0, radius=2.4)

    def _end_supercharge(self, engine) -> None:
        crystal = self.active_crystal
        if crystal is not None and hasattr(crystal, "set_active"):
            crystal.set_active(False)
        self.active_crystal = None
        self.supercharged = False
        self.charging = False
        self.ready_to_pursue = False
        self.charge_timer = 0.0
        self.speed = 1.0
        self.attack_speed = 1.0
        self.no_attack = False
        self.immobile = False
        self.unreachable_timer = 0.0
        self.pursuing = False
        self.pursuit_target = None
        self.supercharge_index = min(len(self.thresholds),
                                     self.supercharge_index + 1)
        self.crystal_phase_index = self.supercharge_index
        self.phase = min(len(self.STAGE_LABELS), self.supercharge_index + 1)
        self.rockfall_timer = 2.2
        self._sync_crystal_counts()
        engine.log.add("A kék kristály összeomlott - DM-300 újra sebezhető!",
                       "boss")
        engine.add_floating(self.x, self.y - 44, "SEBEZHETŐ!", (255, 226, 140))
        if hasattr(engine, "add_burst"):
            engine.add_burst(self.x, self.y, (255, 226, 140), life=1.2,
                             radius=3.2)

    def on_crystal_struck(self, engine, crystal, source=None) -> None:
        """Hero hit a crystal during a shielded phase: lock on and pursue."""
        if self.dormant or not self.supercharged:
            return
        player = getattr(engine, "player", None)
        if player is None:
            return
        if source is not None and not (
                getattr(source, "is_player", False)
                or getattr(source, "team", None) == getattr(player, "team", "player")):
            return
        self.pursuing = True
        self.pursuit_target = (float(player.x), float(player.y))
        self._pursuit_dir = None
        self._pursuit_dir_timer = 0.0
        self._pursuit_topo = -1
        self.pursuit_locks += 1
        self.aggro = True
        self.provoked = True
        self.charging = False
        self.charge_timer = 0.0
        self.ready_to_pursue = True
        self.immobile = True
        self.no_attack = True
        self.speed = 2.0
        engine.log.add("DM-300 a kristályütésre a hős koordinátáira "
                       "zárt: egyenesen feléd tör!", "boss")
        if hasattr(engine, "add_floating"):
            engine.add_floating(self.x, self.y - 44, "CÉLZÁR!", (255, 120, 90))

    def _update_pursuit(self, dt: float, engine) -> None:
        if not self.pursuing or self.pursuit_target is None:
            return
        level = getattr(engine, "level", None)
        if level is None:
            return
        tx, ty = self.pursuit_target
        if math.hypot(tx - self.x, ty - self.y) <= 0.6 * TILE:
            self.pursuing = False
            self._pursuit_dir = None
            return
        topology = int(getattr(level, "topology_version", 0))
        self._pursuit_dir_timer -= dt
        if (self._pursuit_dir is None or self._pursuit_dir_timer <= 0.0
                or topology != self._pursuit_topo):
            direction = None
            chase = getattr(engine, "_chase_direction", None)
            if callable(chase):
                try:
                    direction = chase(self, tx, ty)
                    self.path_queries += 1
                except Exception:
                    direction = None
            if direction is None:
                dx, dy = tx - self.x, ty - self.y
                length = math.hypot(dx, dy) or 1.0
                direction = (dx / length, dy / length)
            self._pursuit_dir = (float(direction[0]), float(direction[1]))
            self._pursuit_dir_timer = 0.25
            self._pursuit_topo = topology
        if self._pursuit_dir is not None and getattr(self, "pending", None) is None:
            self.move(level, self._pursuit_dir[0], self._pursuit_dir[1], dt)
        # Permanent wall clearing on a 2.5 s cooldown during pursuit; a
        # failed probe is throttled to 0.35 s instead of scanning every tick.
        self.break_timer -= dt
        if self.break_timer <= 0.0:
            self.wall_break_attempts += 1
            if self._break_walls(engine, toward=(tx, ty)):
                self.break_timer = self.WALL_BREAK_COOLDOWN
                self._pursuit_dir_timer = 0.0
            else:
                self.break_timer = 0.35

    def _shock_ground(self, engine) -> None:
        """Exposed wires and water tiles hurt everyone except DM-300."""
        level = engine.level
        apply_damage = getattr(engine, "apply_damage", None)
        if not callable(apply_damage):
            return
        rng = getattr(engine, "rng", None)
        tile_fn = getattr(level, "tile", None)
        is_water = getattr(level, "is_water", None)
        wires = self.exposed_wires
        hit = False
        for entity in list(getattr(level, "entities", ())):
            if entity is self or not getattr(entity, "alive", False):
                continue
            if getattr(entity, "is_pylon", False) or getattr(entity, "is_crystal", False):
                continue
            tx, ty = int(entity.x // TILE), int(entity.y // TILE)
            wet = (tx, ty) in wires
            if not wet:
                if callable(tile_fn):
                    try:
                        wet = tile_fn(tx, ty) == WATER
                    except Exception:
                        wet = False
                elif callable(is_water):
                    try:
                        wet = bool(is_water(entity.x, entity.y))
                    except Exception:
                        wet = False
            if not wet:
                continue
            damage = rng.randint(6, 12) if rng is not None else 9
            apply_damage(entity, damage, "electric", self)
            hit = True
        if hit:
            engine.log.add("A vezetékek és a víz áram alatt állnak - "
                           "6-12 sebzés mindenkinek, DM-300 kivételével!",
                           "boss")

    def _break_walls(self, engine, toward: tuple[float, float] | None = None) -> bool:
        """Smash a blocking wall/pillar next to DM-300, permanently."""
        level = engine.level
        player = getattr(engine, "player", None)
        arena = getattr(level, "arena_room", None)
        if player is None or arena is None or not hasattr(level, "tiles"):
            return False
        tx, ty = int(self.x // TILE), int(self.y // TILE)
        aim_x, aim_y = toward if toward is not None else (player.x, player.y)
        dx, dy = aim_x - self.x, aim_y - self.y
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            return False
        gate_tiles = set(getattr(level, "boss_gate_tiles", ()) or ())
        candidates: list[tuple[float, int, int]] = []
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1),
                       (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nx, ny = tx + ox, ty + oy
            if not (0 <= nx < level.w and 0 <= ny < level.h):
                continue
            if not (arena.x + 1 <= nx <= arena.x + arena.w - 2
                    and arena.y + 1 <= ny <= arena.y + arena.h - 2):
                continue
            if (nx, ny) in gate_tiles:
                continue
            try:
                tile = level.tile(nx, ny)
            except Exception:
                continue
            if tile not in (WALL, PILLAR):
                continue
            score = (ox * dx + oy * dy) / (math.hypot(ox, oy) or 1.0)
            if score <= 0:
                continue
            candidates.append((score, nx, ny))
        if not candidates:
            return False
        candidates.sort(reverse=True)
        _score, nx, ny = candidates[0]
        level.tiles[ny][nx] = FLOOR
        solids = getattr(level, "solid_props", None)
        if solids is not None:
            solids.discard((nx, ny))
        destroyed = getattr(level, "destroyed_walls", None)
        if destroyed is not None:
            destroyed.append((nx, ny))
        level.topology_version = int(getattr(level, "topology_version", 0)) + 1
        level._last_fov_pos = None
        wx, wy = (nx + 0.5) * TILE, (ny + 0.5) * TILE
        burst = getattr(engine, "add_burst", None)
        if callable(burst):
            burst(wx, wy, (182, 170, 152), life=0.8, radius=1.5)
            burst(wx, wy, (118, 108, 96), life=0.55, radius=2.1)
        quake = getattr(engine, "spawn_quake", None)
        if callable(quake):
            try:
                quake(wx, wy, radius=1.3, life=0.6)
            except TypeError:
                pass
        self.walls_cleared += 1
        play_wall_break = getattr(engine, "dm300_wall_break_sfx", None)
        if callable(play_wall_break):
            play_wall_break(0.95)
        engine.last_wall_break = {"tile": (nx, ny),
                                  "time": float(getattr(engine, "time", 0.0)),
                                  "cooldown": self.WALL_BREAK_COOLDOWN}
        engine.log.add(f"DM-300 áttöri a falat ({nx}, {ny}) - a kőzet "
                       "végleg eltűnik!", "boss")
        verify_stone_break_sfx(engine)
        return True

    def _rockfall(self, engine) -> None:
        """Normal ability: rockfall marked with red telegraph circles."""
        player = getattr(engine, "player", None)
        if player is None:
            return
        rng = getattr(engine, "rng", None)
        count = rng.randint(3, 5) if rng is not None else 4
        spread = 3.0 * TILE
        snap = getattr(engine.level, "snap_to_floor", None)
        for index in range(count):
            jitter = rng.uniform(-0.3, 0.3) if rng is not None else 0.0
            angle = math.tau * index / count + jitter
            distance = (rng.uniform(0.3, 1.0) if rng is not None else 0.65) * spread
            px = player.x + math.cos(angle) * distance
            py = player.y + math.sin(angle) * distance
            if callable(snap):
                try:
                    spot = snap(px, py, 8)
                except TypeError:
                    spot = snap(px, py)
                if spot is not None:
                    px, py = spot
            delay = rng.uniform(0.75, 1.05) if rng is not None else 0.9
            engine.spawn_circle(
                px, py, 0.95, delay, Dice(2, 6, 4), self,
                label="DM-300 kőomlása", color=(226, 62, 48),
                damage_type="physical",
            )
            quake = getattr(engine, "spawn_quake", None)
            if callable(quake):
                try:
                    quake(px, py, radius=1.1, life=0.5, color=(164, 118, 96))
                except TypeError:
                    pass
        engine.log.add(f"DM-300 kőomlást zúdít - {count} piros jelölő!", "boss")

    # --- toxic cloud -----------------------------------------------------
    def _toxic_cloud(self, engine):
        """Fire a persistent toxic cloud from DM-300 toward the hero.

        8-10 tile clamped range; 10 s lifetime; 4 HP/s on toxic tiles; width
        stages 1 -> 3 -> 4 -> 6 tiles every 2.5 seconds.
        """
        player = getattr(engine, "player", None)
        if player is None:
            return None
        dx, dy = player.x - self.x, player.y - self.y
        distance = math.hypot(dx, dy)
        if distance < 1e-6:
            dx, dy, distance = 1.0, 0.0, 1.0
        tiles_away = distance / TILE
        clamped = min(self.TOXIC_RANGE_MAX,
                      max(self.TOXIC_RANGE_MIN, tiles_away))
        cx = self.x + dx / distance * clamped * TILE
        cy = self.y + dy / distance * clamped * TILE
        level = getattr(engine, "level", None)
        arena = getattr(level, "arena_room", None) if level is not None else None
        if arena is not None:
            cx = min((arena.x + arena.w - 0.5) * TILE,
                     max((arena.x + 0.5) * TILE, cx))
            cy = min((arena.y + arena.h - 0.5) * TILE,
                     max((arena.y + 0.5) * TILE, cy))
        snap = getattr(level, "snap_to_floor", None) if level is not None else None
        if callable(snap):
            try:
                spot = snap(cx, cy, 4)
            except TypeError:
                spot = snap(cx, cy)
            if spot is not None:
                cx, cy = spot
        clouds = getattr(engine, "ground_effects", None)
        if clouds is None:
            return None
        width = self.TOXIC_WIDTHS[0]
        effect = {
            "kind": "toxic_cloud", "life": self.TOXIC_LIFE, "age": 0.0,
            "x": float(cx), "y": float(cy),
            "radius": width * 0.5 * TILE, "width_tiles": width,
            "stages": self.TOXIC_WIDTHS,
            "stage_seconds": self.TOXIC_STAGE_SECONDS,
            "stage": 0, "next_stage_age": self.TOXIC_STAGE_SECONDS,
            "source": self,
            "hero_timer": 0.0, "tick_damage": self.TOXIC_TICK_DAMAGE,
        }
        clouds.append(effect)
        self.toxic_cloud = effect
        burst = getattr(engine, "add_burst", None)
        if callable(burst):
            burst(self.x, self.y, (132, 180, 84), life=0.5, radius=1.0)
            burst(cx, cy, (132, 180, 84), life=0.9, radius=1.6)
        engine.log.add("DM-300 mérgező gázfelhőt lő feléd! A felhő 10 mp-ig "
                       "terjed: 1 -> 3 -> 4 -> 6 csempe.", "boss")
        engine.log.add(f"[toxic] cél={int(cx // TILE), int(cy // TILE)} "
                       f"távolság={clamped:.1f} csempe, 4 HP/mp, 10 mp.", "boss")
        verify_dm300_toxic_trigger(self, engine)
        return effect

    # ------------------------------------------------------------------
    def update_boss(self, dt: float, engine) -> None:
        super().update_boss(dt, engine)
        if not self.alive:
            return
        player = getattr(engine, "player", None)
        level = engine.level

        # 1) Dormant until the hero's FOV / LOS detects a blue crystal.
        if self.dormant:
            self.no_attack = True
            self.aggro = False
            crystal = crystal_in_sight(engine)
            if crystal is not None:
                self._wake(engine, crystal)
            return

        # 2) Shielded phase: one active crystal, pursuit on crystal strikes.
        if self.supercharged:
            crystal = self.active_crystal
            crystal_alive = (crystal is not None and getattr(crystal, "alive", False)
                             and crystal in getattr(level, "entities", ()))
            if not crystal_alive:
                self._end_supercharge(engine)
                return
            threshold = self.thresholds[min(self.supercharge_index,
                                            len(self.thresholds) - 1)]
            if self.hp > threshold:
                self.hp = threshold

            if self.charging:
                self.charge_timer -= dt
                if self.charge_timer <= 0.0:
                    self.charging = False
                    self.ready_to_pursue = True
                    engine.log.add("DM-300 feltöltődött: kristályütésre "
                                   "vadászik, és falakat tör át.", "boss")
                    engine.add_floating(self.x, self.y - 44, "FELTÖLTVE",
                                        (140, 226, 255))

            # Electrical arcs stream from the machine into the active crystal.
            self.energy_timer -= dt
            if self.energy_timer <= 0.0:
                self.energy_timer = 0.12
                spawn_arc = getattr(engine, "spawn_energy_arc", None)
                if callable(spawn_arc):
                    spawn_arc(self.x, self.y, crystal.x, crystal.y,
                              life=0.22, color=(140, 226, 255))
                else:
                    arcs = getattr(engine, "energy_arcs", None)
                    if arcs is not None:
                        arcs.append({
                            "x": self.x, "y": self.y,
                            "tx": crystal.x, "ty": crystal.y,
                            "age": 0.0, "life": 0.22,
                            "color": (140, 226, 255),
                        })
                        if len(arcs) > 36:
                            del arcs[:-36]

            # Wires and water stay electrified during the whole window.
            self.shock_timer -= dt
            if self.shock_timer <= 0.0:
                self.shock_timer = 0.9
                self._shock_ground(engine)

            # Pursuit directly toward the locked hero coordinates.
            if self.pursuing and not self.charging:
                self._update_pursuit(dt, engine)
            return

        # 3) Enter the next shielded phase exactly on its HP threshold.
        if (self.supercharge_index < len(self.thresholds)
                and self.hp <= self.thresholds[self.supercharge_index]):
            self._enter_supercharge(engine)
            return

        if player is None:
            return
        # Toxic cloud trigger: only after 5 consecutive seconds in which
        # DM-300 could not land a hit or reach the hero.  A hit or reach
        # resets both timers.
        reach = getattr(self.attack, "reach", 2.0) if self.attack else 2.0
        reach_px = reach * TILE + self.radius + player.radius
        if math.hypot(player.x - self.x, player.y - self.y) <= reach_px:
            self.unreachable_timer = 0.0
        else:
            self.unreachable_timer += dt
        if self.unreachable_timer + 1e-6 >= self.TOXIC_UNREACHABLE_SECONDS:
            self.unreachable_timer = 0.0
            self.toxic_triggers += 1
            engine.log.add("[toxic] DM-300 5 mp-ig nem érte el a hőst - "
                           "mérgező gázfelhő indul.", "boss")
            self._toxic_cloud(engine)

        if not self.sees_player(engine):
            return

        rng = getattr(engine, "rng", None)
        self.rockfall_timer -= dt
        if self.rockfall_timer <= 0.0:
            self.rockfall_timer = (rng.uniform(2.6, 3.8) if rng is not None
                                   else 3.0)
            self._rockfall(engine)

    def _clear_phase_state(self) -> None:
        if self.active_crystal is not None and hasattr(self.active_crystal, "set_active"):
            self.active_crystal.set_active(False)
        self.active_crystal = None
        self.supercharged = False
        self.charging = False
        self.pursuing = False
        self.pursuit_target = None
        self.dormant = False

    EXPLOSION_DURATION = 1.4

    def begin_death_sequence(self, engine) -> None:
        """Start the ordered DM-300 ending.

        Order: ALL sealing gates sink together in the cutscene -> the death
        explosion runs at the very end of the encounter -> the engine plays
        the one-shot Boss Slain sting after the explosion completes.
        """
        self._clear_phase_state()
        level = getattr(engine, "level", None)
        cutscene = None
        begin = getattr(level, "begin_gate_cutscene", None) if level is not None else None
        if callable(begin):
            cutscene = begin()
        duration = float(cutscene["duration"]) if cutscene else 0.0
        gates = list(getattr(level, "boss_gate_tiles", ()) or ()) if level is not None else []
        engine.boss_cutscene = {
            "kind": "gate_sink",
            "active": bool(cutscene),
            "timer": 0.0,
            "duration": duration,
            "gate_count": len(gates),
            "all_gates_sunk": False,
            "done": not bool(cutscene),
        }
        engine.boss_death_explosion = None
        engine.boss_death_order = []
        engine.boss_death_sequence = {
            "boss": self,
            "stage": "gate_cutscene" if cutscene else "explosion",
            "timer": 0.0,
            "explosion_duration": self.EXPLOSION_DURATION,
            "gate_sink_done": not bool(cutscene),
            "explosion_done": False,
            "boss_slain": False,
            "done": False,
        }
        engine.log.add("DM-300 mozgása megáll. A zárókapuk süllyedni kezdenek...", "boss")
        engine.log.add("[boss] DM-300 halál-sorrend: zárókapu-süllyedés -> "
                       "robbanás -> Boss Slain.", "boss")
        if cutscene:
            engine.log.add("A zárókapu süllyedni kezd a mélybe - a Dwarf City "
                           "felé vezető út megnyílik.", "boss")

    def explode(self, engine) -> None:
        """The dramatic zero-damage death explosion (end of the encounter).

        Bounded VFX only (at most 5 bursts + 1 quake), wrapped so a missing
        or half-initialized engine can never deadlock the ending sequence.
        """
        if engine is None:
            return
        bx, by = self.x, self.y
        burst = getattr(engine, "add_burst", None)
        if callable(burst):
            for index, color in enumerate(((255, 214, 120), (255, 132, 60),
                                           (208, 208, 218), (140, 226, 255),
                                           (140, 226, 255))):
                try:
                    burst(bx, by, color, life=1.2 + 0.15 * index,
                          radius=2.8 + 0.7 * index)
                except Exception:
                    break
        quake = getattr(engine, "spawn_quake", None)
        if callable(quake):
            try:
                quake(bx, by, radius=5.5, life=1.2)
            except TypeError:
                pass
        sfx = getattr(engine, "_sfx", None)
        if callable(sfx):
            sfx("boss_explosion", 1.0)
        shake = getattr(engine, "trigger_shake", None)
        if callable(shake):
            shake(1.2, 0.45)
        engine.log.add("DM-300 felrobban! A robbanás hulláma végigfut a "
                       "csarnokon, de a hőst nem sebzi.", "boss")
        engine.log.add("[boss] DM-300 robbanás végrehajtva az ütközet végén.",
                       "boss")
        try:
            engine.boss_death_explosion = {
                "x": bx, "y": by, "exploded": True, "completed": False,
                "hero_damage": 0, "status_damage": 0,
                "time": float(getattr(engine, "time", 0.0)),
            }
        except Exception:
            pass
        self._drop_reward(engine)

    # Backwards-compatible entry point: the engine calls begin_death_sequence.
    def on_death(self, engine) -> None:
        self.begin_death_sequence(engine)

    def _drop_reward(self, engine) -> None:
        """Boss floors are loot-banned: the wreck drops zero ground loot."""
        level = getattr(engine, "level", None)
        if level is None:
            return
        from game.data.zones import boss_for
        if boss_for(getattr(level, "floor", 15)) is not None or getattr(level, "boss_floor", False):
            return
        rng = getattr(engine, "rng", None)
        if level is None or rng is None or not hasattr(level, "drop_item"):
            return
        table: list[str]
        gear_drop = None
        item_category = None
        try:
            from game.data.items import ZONE_LOOT, gear_drop as _gear_drop
            from game.data.items import item_category as _item_category
            from game.data.zones import zone_for
            table = list(ZONE_LOOT[zone_for(getattr(level, "floor", 15)).key])
            gear_drop = _gear_drop
            item_category = _item_category
        except Exception:
            table = ["heal_potion", "ration"]
        if not table:
            table = ["heal_potion"]
        count = rng.randint(2, 4)
        snap = getattr(level, "snap_to_floor", None)
        floor = getattr(level, "floor", 15)
        for _ in range(count):
            key = rng.choice(table)
            if gear_drop is not None:
                try:
                    key = gear_drop(key, rng, floor)
                except Exception:
                    pass
            if callable(snap):
                try:
                    spot = snap(self.x, self.y, 10)
                except TypeError:
                    spot = snap(self.x, self.y)
            else:
                spot = (self.x, self.y)
            if spot is None:
                spot = (self.x, self.y)
            category = item_category(key) if callable(item_category) else "consumable"
            level.drop_item(key, category, spot[0], spot[1])


# --- Deferred spawn (floor 15) -------------------------------------------
def dm300_crystals(level) -> list[Crystal]:
    crystals = [e for e in getattr(level, "entities", ())
                if getattr(e, "is_crystal", False)]
    if not crystals:
        crystals = list(getattr(level, "crystals", ()) or ())
    crystals = [c for c in crystals if getattr(c, "alive", False)]
    crystals.sort(key=lambda c: getattr(c, "index", 0))
    return crystals


def crystal_in_sight(engine) -> Crystal | None:
    """First living blue crystal the hero's FOV/LOS currently observes."""
    level = getattr(engine, "level", None)
    player = getattr(engine, "player", None)
    if level is None or player is None or not getattr(player, "alive", True):
        return None
    is_visible = getattr(level, "is_visible_px", None)
    has_los = getattr(level, "has_los", None)
    for crystal in dm300_crystals(level):
        seen = (bool(is_visible(crystal.x, crystal.y))
                if callable(is_visible) else False)
        if not seen and callable(has_los):
            seen = (math.hypot(player.x - crystal.x, player.y - crystal.y)
                    <= 10.0 * TILE
                    and bool(has_los((player.x, player.y), (crystal.x, crystal.y))))
        if seen:
            return crystal
    return None


def opposite_spawn_spot(level, player, radius: int, rng: random.Random):
    """Random walkable spot in the quadrant opposite the hero, with checks."""
    arena = getattr(level, "arena_room", None)
    if arena is None or player is None:
        return None, {}
    cx, cy = arena.center
    hx, hy = int(player.x // TILE), int(player.y // TILE)
    dirx = 1 if hx < cx else (-1 if hx > cx else rng.choice((-1, 1)))
    diry = 1 if hy < cy else (-1 if hy > cy else rng.choice((-1, 1)))
    blocked = (set(getattr(level, "crystal_tiles", ()) or ())
               | set(getattr(level, "boss_gate_tiles", ()) or ()))
    has_los = getattr(level, "has_los", None)
    preferred: list[tuple[int, int, float, bool]] = []
    fallback: list[tuple[int, int, float, bool]] = []
    for ty in range(arena.y + 2, arena.y + arena.h - 2):
        for tx in range(arena.x + 2, arena.x + arena.w - 2):
            if ((tx - cx) * dirx < 0 or (ty - cy) * diry < 0
                    or (tx, ty) in blocked):
                continue
            px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if not level.can_stand(px, py, radius):
                continue
            if any(level.tile(tx + ox, ty + oy) != FLOOR
                   or (tx + ox, ty + oy) in level.solid_props
                   for ox in (-1, 0, 1) for oy in (-1, 0, 1)):
                continue
            dist = math.hypot(px - player.x, py - player.y) / TILE
            if not 7.0 <= dist <= 26.0:
                continue
            los = (bool(has_los((px, py), (player.x, player.y)))
                   if callable(has_los) else False)
            (preferred if los else fallback).append((tx, ty, dist, los))
    pool = preferred or fallback
    if not pool:
        return None, {}
    tx, ty, dist, los = rng.choice(pool)
    px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
    info = {
        "hero": (hx, hy), "boss": (tx, ty), "arena_center": (cx, cy),
        "opposite_dir": (dirx, diry), "opposite": True,
        "distance_tiles": round(dist, 2), "los": bool(los),
        "clearance": True, "candidates": len(pool),
    }
    return (px, py), info


def maybe_spawn_dm300(engine, force: bool = False):
    """Spawn DM-300 on floor 15 only after a blue crystal enters sight."""
    level = getattr(engine, "level", None)
    player = getattr(engine, "player", None)
    if level is None or player is None:
        return None
    if getattr(level, "deferred_boss_key", None) != "dm300":
        return None
    if getattr(level, "boss", None) is not None:
        return level.boss
    crystal = crystal_in_sight(engine)
    if crystal is None and not force:
        if not getattr(level, "deferred_spawn_logged", False):
            level.deferred_spawn_logged = True
            engine.log.add("[diag] DM-300 még nincs a szinten: egy kristály "
                           "sincs a hős látóterében -> OK", "system")
        return None
    crystals = dm300_crystals(level)
    if crystal is None and crystals:
        crystal = crystals[0]
    rng = random.Random((int(getattr(level, "seed", 0) or 0) ^ 0xD300) & 0xFFFFFFFF)
    spot, info = opposite_spawn_spot(level, player, DM300.RADIUS, rng)
    if spot is None:
        return None
    boss = DM300(float(spot[0]), float(spot[1]), int(getattr(level, "floor", 15)))
    boss.uid = level.next_uid
    level.next_uid += 1
    level.entities.append(boss)
    level.boss = boss
    level.deferred_boss_key = None
    info = dict(info)
    info["sight_crystal"] = getattr(crystal, "tile", None)
    level.boss_spawn_info = info
    boss.spawn_info = info
    boss.setup(engine)
    engine.log.add("[encounter] DM-300 megjelent a kristály látótérbe "
                   f"kerülésekor: ({info.get('boss')}), ellentétes sarok="
                   f"{info.get('opposite')}, távolság="
                   f"{info.get('distance_tiles', '?')} csempe.", "boss")
    verify_dm300_spawn(info, engine)
    boss._wake(engine, crystal)
    return boss
