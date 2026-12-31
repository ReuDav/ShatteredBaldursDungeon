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
* While shielded, DM-300 charges for three seconds and then hunts the hero
  without a pause to keep them off the active crystal.  Whatever masonry
  stands in the way is smashed, one block every 2.5 s (permanent removal,
  debris VFX and the dedicated wall-break SFX).
* The active crystal defends itself with telegraphed double bolts in a fixed
  order: diagonal, vertical, other diagonal, horizontal.
* Every destroyed crystal makes DM-300 10 % faster and 10 % stronger.
* Toxic jet: when the hero stays out of reach for 5 s, DM-300 shoots a lane
  of gas at them, one tile wide and up to ten tiles long.  It spreads to
  2, 3, 4 and 5 tiles and deals 4 HP every 1.5 s.
* Exposed wires and water are live during the shielded phases: 5-15 damage
  every 1.25 s.  Their sparks drift toward the active crystal.
* Death: a dramatic zero-damage explosion.  The gate cutscene waits until the
  hero comes within ten tiles of the gate; then the hero walks up to it, the
  gate sinks and the corridor descends toward the Dwarf City.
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
    TOXIC_STAGE_SECONDS = 2.0
    TOXIC_WIDTHS = (1, 2, 3, 4, 5)
    TOXIC_RANGE_MIN = 3.0
    TOXIC_RANGE_MAX = 10.0
    TOXIC_TICK_DAMAGE = 4
    TOXIC_TICK_SECONDS = 1.5
    TOXIC_UNREACHABLE_SECONDS = 5.0
    # The gate cutscene unlocks the exit after the gate has sunk underground
    # and the death explosion has completed.
    defer_exit_unlock = True
    # Just under half a tile: one cleared block is a gap the machine can use.
    RADIUS = 15
    BASE_SPEED = 1.0
    HUNT_SPEED = 2.0
    # Close to the active crystal the machine throws everything into the hunt.
    GUARD_TILES = 6.0
    GUARD_SPEED_FACTOR = 1.25
    CRYSTAL_POWER_STEP = 0.10
    SHOCK_DAMAGE = (5, 15)
    SHOCK_INTERVAL = 1.25
    # Bolt axes of the active crystal: diagonal, vertical, diagonal, horizontal.
    CRYSTAL_PATTERN = (math.pi / 4, math.pi / 2, -math.pi / 4, 0.0)
    CRYSTAL_ATTACK_INTERVAL = 2.2
    CRYSTAL_ATTACK_WINDUP = 0.9
    CRYSTAL_ATTACK_RANGE = 8.0
    # The gate cutscene starts once the hero is this close to the gate.
    GATE_CUTSCENE_RANGE = 10.0

    def __init__(self, x: float, y: float, floor: int = 15) -> None:
        badder = bool(getattr(game_config, "BADDER_BOSSES", False))
        max_hp = self.BADDER_HP if badder else self.BASE_HP
        super().__init__(
            x, y,
            name="DM-300, a Bányaóriás",
            sprite="dm300",
            max_hp=max_hp,
            ac=0,
            thac0=16,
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
        self._shock_cooldowns: dict[int, float] = {}
        self.crystals_destroyed = 0
        self.crystal_attack_timer = 0.0
        self.crystal_pattern_index = 0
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
        engine.log.add("DM-300 mozdulatlan - négy kék kristály izzik a sarkokban.", "boss")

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
        engine.log.add("Kék kristály: DM-300 felébred!", "boss")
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
        self.speed = self._scaled_speed(self.BASE_SPEED)
        self.no_attack = True
        self.immobile = True
        self.hp = min(self.hp, threshold)
        self._shock_cooldowns = {}
        self.crystal_attack_timer = self.CRYSTAL_ATTACK_INTERVAL
        self.crystal_pattern_index = 0
        self.break_timer = 0.0
        self.pursuing = False
        self.pursuit_target = None
        self.active_crystal = crystal
        if hasattr(crystal, "set_active"):
            crystal.set_active(True)
        self._sync_crystal_counts()
        # Nothing names the crystal: the sparks on the wires and in the water
        # drift toward it, and following them is the hero's job.
        engine.log.add("DM-300 egy kristályból tölt! A szikrák arra vándorolnak.", "boss")
        engine.log.add(f"[encounter] pajzsos fázis {self.supercharge_index + 1}/4, "
                       f"maradék kristály: {self.remaining_crystals}.", "boss")
        engine.add_floating(self.x, self.y - 44, "TÚLTÖLTÉS", (140, 226, 255))

    def _end_supercharge(self, engine) -> None:
        crystal = self.active_crystal
        if crystal is not None and hasattr(crystal, "set_active"):
            crystal.set_active(False)
        self.active_crystal = None
        self.supercharged = False
        self.charging = False
        self.ready_to_pursue = False
        self.charge_timer = 0.0
        self.crystals_destroyed += 1
        self.damage_scale = 1.0 + self.CRYSTAL_POWER_STEP * self.crystals_destroyed
        self.speed = self._scaled_speed(self.BASE_SPEED)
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
        engine.log.add("Kristály összeomlott - DM-300 sebezhető, de 10%-kal "
                       "gyorsabb és erősebb!", "boss")
        engine.add_floating(self.x, self.y - 44, "SEBEZHETŐ!", (255, 226, 140))
        if hasattr(engine, "add_burst"):
            engine.add_burst(self.x, self.y, (255, 226, 140), life=1.2,
                             radius=3.2)

    def _scaled_speed(self, base: float) -> float:
        return base * (1.0 + self.CRYSTAL_POWER_STEP * self.crystals_destroyed)

    def on_crystal_struck(self, engine, crystal, source=None) -> None:
        """Hero hit a crystal during a shielded phase: hunt them at once."""
        if self.dormant or not self.supercharged:
            return
        player = getattr(engine, "player", None)
        if player is None:
            return
        if source is not None and not (
                getattr(source, "is_player", False)
                or getattr(source, "team", None) == getattr(player, "team", "player")):
            return
        self.pursuit_locks += 1
        if self.pursuing:
            return
        self._begin_hunt(engine)
        engine.log.add("DM-300 zárt rád - egyenesen feléd tör!", "boss")
        if hasattr(engine, "add_floating"):
            engine.add_floating(self.x, self.y - 44, "CÉLZÁR!", (255, 120, 90))

    def _begin_hunt(self, engine) -> None:
        """Shielded and charged: chase and strike the hero until it ends."""
        self.charging = False
        self.charge_timer = 0.0
        self.ready_to_pursue = True
        self.pursuing = True
        self.aggro = True
        self.provoked = True
        self.immobile = False
        self.no_attack = False
        self.speed = self._scaled_speed(self.HUNT_SPEED)

    def _update_pursuit(self, dt: float, engine) -> None:
        """Keep the hunt on the hero's live position, guarding the crystal.

        The engine's monster AI does the walking and the blows; this only sets
        the pace and the target.
        """
        player = getattr(engine, "player", None)
        if not self.pursuing or player is None:
            return
        self.pursuit_target = (float(player.x), float(player.y))
        speed = self._scaled_speed(self.HUNT_SPEED)
        crystal = self.active_crystal
        if crystal is not None and math.hypot(
                player.x - crystal.x, player.y - crystal.y) <= self.GUARD_TILES * TILE:
            speed *= self.GUARD_SPEED_FACTOR
        self.speed = speed

    def _update_wall_breaking(self, dt: float, engine) -> None:
        """Clear one block every 2.5 s while masonry shields the hero."""
        self.break_timer = max(0.0, self.break_timer - dt)
        player = getattr(engine, "player", None)
        if self.break_timer > 0.0 or player is None or self.immobile \
                or not getattr(player, "alive", True):
            return
        self.wall_break_attempts += 1
        # A failed probe is throttled instead of scanning every tick.
        self.break_timer = (self.WALL_BREAK_COOLDOWN
                            if self._break_walls(engine) else 0.25)

    def _update_crystal_attack(self, dt: float, engine) -> None:
        """The active crystal fires double bolts along a turning axis."""
        crystal, player = self.active_crystal, getattr(engine, "player", None)
        spawn_beam = getattr(engine, "spawn_beam", None)
        if crystal is None or player is None or not callable(spawn_beam):
            return
        self.crystal_attack_timer -= dt
        if self.crystal_attack_timer > 0.0:
            return
        if math.hypot(player.x - crystal.x, player.y - crystal.y) \
                > self.CRYSTAL_ATTACK_RANGE * TILE:
            self.crystal_attack_timer = 0.25
            return
        self.crystal_attack_timer = self.CRYSTAL_ATTACK_INTERVAL
        axis = self.CRYSTAL_PATTERN[self.crystal_pattern_index
                                    % len(self.CRYSTAL_PATTERN)]
        self.crystal_pattern_index += 1
        for angle in (axis, axis + math.pi):
            spawn_beam(crystal, angle, self.CRYSTAL_ATTACK_RANGE * TILE,
                       self.CRYSTAL_ATTACK_WINDUP, Dice(2, 6, 2),
                       label="Kristályvillám", color=(140, 226, 255), width=8,
                       damage_type="electric", save_dc=None)

    def _shock_ground(self, engine, dt: float = 0.0) -> None:
        """Live wires and water hurt everyone except DM-300 and its crystals.

        Each creature is hit the moment it touches a live tile and then every
        1.25 seconds for as long as it stays on one.
        """
        level = engine.level
        apply_damage = getattr(engine, "apply_damage", None)
        if not callable(apply_damage):
            return
        for key in list(self._shock_cooldowns):
            self._shock_cooldowns[key] -= dt
            if self._shock_cooldowns[key] <= 0.0:
                del self._shock_cooldowns[key]
        rng = getattr(engine, "rng", None)
        victims = list(getattr(level, "entities", ()))
        player = getattr(engine, "player", None)
        if player is not None and player not in victims:
            victims.append(player)
        for entity in victims:
            if entity is self or not getattr(entity, "alive", False) \
                    or getattr(entity, "is_crystal", False) \
                    or id(entity) in self._shock_cooldowns:
                continue
            statuses = getattr(entity, "statuses", None)
            if statuses is not None and statuses.has("levitate"):
                continue
            tile = (int(entity.x // TILE), int(entity.y // TILE))
            if tile not in self.exposed_wires and level.tile(*tile) != WATER:
                continue
            low, high = self.SHOCK_DAMAGE
            damage = rng.randint(low, high) if rng is not None else (low + high) // 2
            self._shock_cooldowns[id(entity)] = self.SHOCK_INTERVAL
            apply_damage(entity, damage, "electric", None)
            if getattr(entity, "is_player", False):
                engine.add_floating(entity.x, entity.y - 26, f"-{damage}",
                                    (140, 226, 255))
                engine.log.add(f"Áramütés: {damage} sebzés.", "boss")

    def _breakable(self, level, tx: int, ty: int) -> bool:
        """Masonry inside the arena; never the outer shell or the gate."""
        arena = getattr(level, "arena_room", None)
        if arena is None or level.tile(tx, ty) not in (WALL, PILLAR):
            return False
        if not (arena.x <= tx < arena.x + arena.w
                and arena.y < ty < arena.y + arena.h):
            return False
        return all(max(abs(tx - gx), abs(ty - gy)) > 1
                   for gx, gy in getattr(level, "boss_gate_tiles", ()) or ())

    def _blocking_tile(self, level, tx: float, ty: float):
        """First breakable block in the machine's way toward ``(tx, ty)``."""
        dx, dy = tx - self.x, ty - self.y
        distance = math.hypot(dx, dy)
        if distance < 1e-6:
            return None
        ux, uy = dx / distance, dy / distance
        r = float(self.radius)
        reach = min(distance, 1.6 * TILE)
        travelled = 0.0
        while travelled <= reach:
            px, py = self.x + ux * travelled, self.y + uy * travelled
            hits = {(int((px + ox) // TILE), int((py + oy) // TILE))
                    for ox in (-r, 0.0, r) for oy in (-r, 0.0, r)}
            hits = [tile for tile in hits if self._breakable(level, *tile)]
            if hits:
                return min(hits, key=lambda tile: (
                    math.hypot((tile[0] + 0.5) * TILE - px - ux * TILE,
                               (tile[1] + 0.5) * TILE - py - uy * TILE), tile))
            travelled += 6.0
        return None

    def _break_walls(self, engine, toward: tuple[float, float] | None = None) -> bool:
        """Smash the block between DM-300 and the hero, permanently."""
        level = engine.level
        player = getattr(engine, "player", None)
        if player is None or not hasattr(level, "tiles"):
            return False
        aim = toward if toward is not None else (player.x, player.y)
        block = self._blocking_tile(level, *aim)
        if block is None:
            return False
        nx, ny = block
        level.tiles[ny][nx] = FLOOR
        solids = getattr(level, "solid_props", None)
        if solids is not None:
            solids.discard((nx, ny))
        destroyed = getattr(level, "destroyed_walls", None)
        if destroyed is not None:
            destroyed.append((nx, ny))
        level.topology_version = int(getattr(level, "topology_version", 0)) + 1
        level._last_fov_pos = None
        # The old route no longer fits the arena.
        self.ai_path = None
        self.ai_timer = 0.0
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
        engine.log.add(f"DM-300 falat tör: ({nx}, {ny}).", "boss")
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
        engine.log.add(f"DM-300 kőomlás - {count} jelölő.", "boss")

    # --- toxic cloud -----------------------------------------------------
    def _toxic_cloud(self, engine):
        """Shoot a lane of gas from DM-300 after the hero.

        One tile wide and up to ten tiles long; the engine widens it to 2, 3,
        4 and 5 tiles.  Walls do not stop the gas, so hiding is no answer.
        """
        player = getattr(engine, "player", None)
        clouds = getattr(engine, "ground_effects", None)
        if player is None or clouds is None:
            return None
        dx, dy = player.x - self.x, player.y - self.y
        distance = math.hypot(dx, dy)
        if distance < 1e-6:
            dx, dy, distance = 1.0, 0.0, 1.0
        # The jet overshoots the hero by a tile.
        length = min(self.TOXIC_RANGE_MAX,
                     max(self.TOXIC_RANGE_MIN, distance / TILE + 1.0))
        cx = self.x + dx / distance * length * TILE
        cy = self.y + dy / distance * length * TILE
        width = self.TOXIC_WIDTHS[0]
        effect = {
            "kind": "toxic_cloud", "life": self.TOXIC_LIFE, "age": 0.0,
            "x0": float(self.x), "y0": float(self.y),
            "x": float(cx), "y": float(cy), "length_tiles": length,
            "radius": width * 0.5 * TILE, "width_tiles": width,
            "stages": self.TOXIC_WIDTHS,
            "stage_seconds": self.TOXIC_STAGE_SECONDS,
            "stage": 0, "source": self,
            "hero_timer": 0.0, "tick_damage": self.TOXIC_TICK_DAMAGE,
            "tick_seconds": self.TOXIC_TICK_SECONDS,
        }
        clouds.append(effect)
        self.toxic_cloud = effect
        burst = getattr(engine, "add_burst", None)
        if callable(burst):
            burst(self.x, self.y, (132, 180, 84), life=0.5, radius=1.0)
        engine.log.add("DM-300 mérgező gázt lő utánad! A sáv 5 csempéig "
                       "szélesedik.", "boss")
        engine.log.add(f"[toxic] cél={int(cx // TILE), int(cy // TILE)} "
                       f"hossz={length:.1f} csempe, 4 HP/1,5 mp, 10 mp.", "boss")
        verify_dm300_toxic_trigger(self, engine)
        return effect

    def _update_unreachable(self, dt: float, engine) -> None:
        """Five seconds without reaching the hero release the toxic jet."""
        player = getattr(engine, "player", None)
        if player is None:
            return
        reach = getattr(self.attack, "reach", 2.0) if self.attack else 2.0
        reach_px = reach * TILE + self.radius + player.radius
        near = math.hypot(player.x - self.x, player.y - self.y) <= reach_px
        if near and engine.level.has_los((self.x, self.y), (player.x, player.y)):
            self.unreachable_timer = 0.0
        else:
            self.unreachable_timer += dt
        if self.unreachable_timer + 1e-6 >= self.TOXIC_UNREACHABLE_SECONDS:
            self.unreachable_timer = 0.0
            self.toxic_triggers += 1
            engine.log.add("[toxic] DM-300 5 mp-ig nem érte el a hőst - "
                           "mérgező gázfelhő indul.", "boss")
            self._toxic_cloud(engine)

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
                    self._begin_hunt(engine)
                    engine.log.add("DM-300 feltöltve: vadászni kezd rád, és a "
                                   "falakat is áttöri.", "boss")
                    engine.add_floating(self.x, self.y - 44, "FELTÖLTVE",
                                        (140, 226, 255))
            self._shock_ground(engine, dt)
            self._update_crystal_attack(dt, engine)
            if self.pursuing:
                self._update_pursuit(dt, engine)
                self._update_wall_breaking(dt, engine)
                self._update_unreachable(dt, engine)
            return

        # 3) Enter the next shielded phase exactly on its HP threshold.
        if (self.supercharge_index < len(self.thresholds)
                and self.hp <= self.thresholds[self.supercharge_index]):
            self._enter_supercharge(engine)
            return

        if player is None:
            return
        self._update_unreachable(dt, engine)
        self._update_wall_breaking(dt, engine)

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

        Order: the machine blows up -> Boss Slain -> the encounter waits until
        the hero comes within ten tiles of the gate -> the hero walks up to it
        while every sealing gate sinks.  The engine drives the stages.
        """
        self._clear_phase_state()
        level = getattr(engine, "level", None)
        if level is not None:
            # A save made before the gate opens must not bring the boss back.
            level.boss_defeated = True
        engine.boss_cutscene = None
        engine.boss_death_explosion = None
        engine.boss_death_order = ["explosion"]
        engine.boss_death_sequence = {
            "boss": self, "stage": "explosion", "timer": 0.0,
            "explosion_duration": self.EXPLOSION_DURATION,
            "gate_range": self.GATE_CUTSCENE_RANGE,
            "gate_sink_done": False, "explosion_done": False,
            "boss_slain": False, "done": False,
        }
        engine.log.add("[boss] DM-300 halál-sorrend: robbanás -> Boss Slain -> "
                       "zárókapu, ha a hős 10 csempén belül van.", "boss")
        self.explode(engine)

    def explode(self, engine) -> None:
        """The dramatic zero-damage death explosion.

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
        engine.log.add("DM-300 felrobban!", "boss")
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
