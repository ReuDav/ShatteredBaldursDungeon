"""Floor 26 - Yog-Dzewa, a Mélység Szeme, and its six fists (SPD rules).

The eye has 1000 health.  Every 300 it loses it pulls a fist out of the dark
and cannot be hurt until that fist is dead: one of each pair (burning/soiled,
rotting/rusted, bright/dark) in random order.  With every fist the hero sees
less far.  When the last fist falls the final hundred begins: a burst of spawn
and a death ray every other second.

A fist within four tiles of the eye is under its protection; it has to be
lured away.  What each of them does is written at its class.
"""

from __future__ import annotations

import math
import random

from game.bosses.base import Boss
from game.config import TILE, YOG_HITBOX_RADIUS, YOG_MODEL_SCALE
from game.core import demon_spawner, traps
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle, Monster
from game.core.world import FLOOR, WATER
from game.data.traps import trap_color

#: Accent colours that pick one of three looks (see render3d.boss_models).
LOOKS = {
    "yog": ((44, 158, 78), (214, 104, 26), (128, 62, 178), (206, 20, 26)),
    "burning": ((255, 214, 70), (255, 120, 40), (250, 240, 150)),
    "soiled": ((96, 150, 52), (150, 122, 60), (176, 60, 60)),
    "rotting": ((206, 200, 160), (110, 150, 50), (150, 80, 110)),
    "rusted": ((168, 92, 48), (96, 100, 110), (130, 116, 70)),
    "bright": ((255, 226, 120), (150, 214, 255), (255, 170, 210)),
    "dark": ((170, 70, 230), (90, 220, 170), (230, 70, 90)),
}

#: The look each fist comes in: the one whose colours lie closest together.
CHOSEN = {"burning": 0, "soiled": 0, "rotting": 0, "rusted": 1, "bright": 0, "dark": 0}
#: The eye by phase: green, orange, violet and, from 100 health down, red.
EYE_OF_PHASE = (0, 0, 1, 2, 3, 3)

#: Within this many tiles of the eye nothing hurts a fist.
WARD_TILES = 4.0
AROUND = tuple((ox, oy) for oy in (-1, 0, 1) for ox in (-1, 0, 1))


class YogFist(Monster):
    kind = "fist"
    fist_key = "fist_burning"
    display_name = "Ököl"
    max_hp = 300
    ac = 3
    speed = 2.4
    radius = 15
    color = (170, 120, 190)
    dice = Dice(2, 8, 5)
    damage_type = "physical"
    status_key = None
    # The burning, soiled, rotting and rusted fist cast now and then; the
    # bright and the dark one shoot all the time and punch only up close.
    shooter = False
    zap_name = ""
    zap_range = 9.0
    ability_note = ""

    def __init__(self, x: float, y: float, floor: int = 26, owner=None,
                 variant: int = 0) -> None:
        self.punch = AttackStyle(
            name=f"{self.display_name} csapása", dice=self.dice, windup=0.45,
            cooldown=1.1, reach=1.9, damage_type=self.damage_type,
            status_key=self.status_key, color=self.color)
        super().__init__(
            x, y,
            name=self.display_name,
            team="enemy",
            max_hp=self.max_hp,
            ac=self.ac,
            thac0=11,
            speed=self.speed,
            radius=self.radius,
            color=self.color,
            sprite=self.fist_key,
            xp=12,
            level=26,
            attack=self.punch,
            scale=1.5,
            aggro_range=26.0,
            preferred_range=1.5,
            ai_kind="melee",
            traits=("fist", "demon"),
        )
        self.accent_color = LOOKS[self.kind][variant % 3]
        self.owner = owner
        self.floor = int(floor)
        self.gas_immune = True
        self.provoked = True
        self.turn_timer = 1.0
        self.zap_timer = 4.0
        self.casting = 0.0
        self.warned = False
        self.engine = None

    # --- protection of the eye -------------------------------------------
    @property
    def warded(self) -> bool:
        eye = self.owner
        return eye is not None and eye.alive and self.distance_to(eye) <= WARD_TILES * TILE

    def damage_multiplier(self) -> float:
        return 0.0 if self.warded else 1.0

    @property
    def invulnerable(self) -> bool:
        return self.warded

    # --- loop -------------------------------------------------------------
    def update_boss(self, dt: float, engine) -> None:
        if not self.alive:
            return
        self.engine = engine
        if self.warded and not self.warned:
            self.warned = True
            engine.log.add("A szem közelében az öklök sebezhetetlenek - csald "
                           "távolabb!", "boss")
        self.each_frame(engine, dt)
        if not self.alive:
            return
        self.turn_timer -= dt
        if self.turn_timer <= 0.0:
            self.turn_timer += 1.0
            self.each_turn(engine)
            if not self.alive:
                return
        if not self.shooter:
            self._cast(engine, dt)

    def each_frame(self, engine, dt: float) -> None:
        pass

    def each_turn(self, engine) -> None:
        pass

    def _cast(self, engine, dt: float) -> None:
        """The ranged attack: every 8-12 seconds, announced by a raised fist."""
        player = engine.player
        if self.casting > 0.0:
            self.casting -= dt
            if self.casting <= 0.0 and self._can_aim(engine):
                engine.add_fx("beam", self.x, self.y, 0.35, self.color,
                              tx=player.x, ty=player.y, width=1.6)
                engine._sfx("lightning" if self.kind == "rusted" else "zap", 0.8)
                engine.log.add(f"{self.name}: {self.zap_name}!", "boss")
                self.zap(engine, player)
            return
        self.zap_timer -= dt
        if self.zap_timer <= 0.0 and self.pending is None and self._can_aim(engine):
            self.zap_timer = engine.rng.uniform(8.0, 12.0)
            self.casting = 0.7
            self.attack_cooldown = max(self.attack_cooldown, 1.2)
            engine.play_attack_anim(self, 0.7, 0.4, "special")
            engine.add_floating(self.x, self.y - 40, self.zap_name.upper(), self.color)

    def _can_aim(self, engine) -> bool:
        player = engine.player
        return player.alive and self.distance_tiles(player) <= self.zap_range and \
            engine.level.has_los((self.x, self.y), (player.x, player.y))

    def zap(self, engine, player) -> None:
        pass

    # --- small helpers ----------------------------------------------------
    def tile(self) -> tuple[int, int]:
        return int(self.x // TILE), int(self.y // TILE)

    def _near_eye(self, spot) -> bool:
        eye = self.owner
        return eye is not None and math.hypot(
            (spot[0] + 0.5) * TILE - eye.x, (spot[1] + 0.5) * TILE - eye.y) <= WARD_TILES * TILE

    def bleed(self, engine, amount: float) -> None:
        """Damage from its own delayed wounds."""
        amount = int(round(amount))
        if amount <= 0:
            return
        Monster.take_damage(self, amount)
        engine.add_floating(self.x, self.y - 30, f"-{amount}", (214, 90, 80))
        if not self.alive:
            engine._on_death(self, engine.player)


class BurningFist(YogFist):
    """Flames all around it; it dries up water.  Zap: sets the hero alight."""
    kind, fist_key = "burning", "fist_burning"
    display_name = "Lángoló Ököl"
    color = (244, 150, 34)
    zap_name = "Tűzlövedék"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fire_immune = True
        self.ring = None

    def _dry(self, engine, tile) -> None:
        level = engine.level
        if level.tile(*tile) != WATER:
            return
        level.tiles[tile[1]][tile[0]] = FLOOR
        level.destroyed_walls.append(tile)      # the record of changed tiles
        level.topology_version = int(level.topology_version) + 1
        x, y = traps._middle(tile)
        engine.add_fx("smoke", x, y, 0.7, (214, 220, 226), radius=0.6)

    def _burning_tiles(self, engine, centre) -> dict:
        level = engine.level
        cells = {}
        for ox, oy in AROUND:
            tile = (centre[0] + ox, centre[1] + oy)
            if traps._passable(level, tile) and level.tile(*tile) != WATER:
                cells[tile] = 3
                level.ignite_tile(*tile)
        return cells

    def each_turn(self, engine) -> None:
        tx, ty = self.tile()
        self._dry(engine, (tx, ty))
        # 1.67 dried tiles on average.
        for _ in range(engine.rng.choice((1, 2, 2))):
            ox, oy = engine.rng.choice(AROUND)
            self._dry(engine, (tx + ox, ty + oy))
        cells = self._burning_tiles(engine, (tx, ty))
        if self.ring is None or self.ring not in engine.ground_effects:
            self.ring = traps.add_field(engine, "fire", (tx, ty), cells, trap_color("burning"))
        else:
            self.ring["cells"] = {**self.ring["cells"], **cells}

    def zap(self, engine, player) -> None:
        tile = traps._tile(player)
        if engine.level.tile(*tile) == WATER:
            self._dry(engine, tile)
        else:
            traps._afflict(engine, player, "burn", 6.0, damage=4)
        cells = self._burning_tiles(engine, tile)
        if cells:
            traps.add_field(engine, "fire", tile, cells, trap_color("burning"))


class SoiledFist(YogFist):
    """Grass grows round it and shields it; burn it down.  Zap: roots."""
    kind, fist_key = "soiled", "fist_soiled"
    display_name = "Mocskos Ököl"
    color = (134, 88, 34)
    zap_name = "Gyökérlövedék"
    GRASS_LIMIT = 70

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fire_immune = True         # it burns, but takes no harm from it

    def grass_around(self, level) -> int:
        tx, ty = self.tile()
        return sum((tx + ox, ty + oy) in level.vegetation_blocks
                   for ox, oy in AROUND if ox or oy)

    def damage_multiplier(self) -> float:
        if self.warded:
            return 0.0
        if self.engine is None:
            return 1.0
        # A sixth always gets through: a hero without fire is never stuck.
        return max(1, 6 - self.grass_around(self.engine.level)) / 6.0

    @property
    def invulnerable(self) -> bool:
        return self.warded

    def _grow(self, engine, centre, count: int) -> None:
        level = engine.level
        spots = [(centre[0] + ox, centre[1] + oy) for ox, oy in AROUND]
        engine.rng.shuffle(spots)
        for tile in spots:
            if count <= 0 or len(level.vegetation_blocks) >= self.GRASS_LIMIT:
                return
            if tile not in level.vegetation_blocks and not self._near_eye(tile) \
                    and not level.is_burning_at(*tile) and level.grow_grass(*tile):
                count -= 1

    def each_turn(self, engine) -> None:
        # 1.33 tufts on average.
        self._grow(engine, self.tile(), engine.rng.choice((1, 1, 2)))

    def zap(self, engine, player) -> None:
        traps._afflict(engine, player, "root", 3.0)
        engine.add_floating(player.x, player.y - 30, "GYÖKEREK", (150, 190, 80))
        self._grow(engine, traps._tile(player), 3)


class RottingFist(YogFist):
    """Wounds only make it bleed; it heals in water.  Zap: toxic gas."""
    kind, fist_key = "rotting", "fist_rotting"
    display_name = "Rothadó Ököl"
    color = (150, 170, 92)
    status_key = "corrosion"
    zap_name = "Mérgező gáz"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.wound = 0.0

    def take_damage(self, amount: int) -> int:
        if amount >= 999 or not self.alive:
            return super().take_damage(amount)
        self.wound = max(self.wound, amount * 0.6)
        return int(amount)

    def each_turn(self, engine) -> None:
        if engine.level.is_water(self.x, self.y) and self.hp < self.max_hp:
            healed = min(self.max_hp // 50, self.max_hp - self.hp)
            self.hp += healed
            engine.add_floating(self.x, self.y - 38, f"+{healed}", (120, 210, 110))
        if self.wound >= 1.0:
            self.wound = engine.rng.uniform(self.wound / 2.0, self.wound)
            self.bleed(engine, self.wound)
        else:
            self.wound = 0.0

    def zap(self, engine, player) -> None:
        traps.add_field(engine, "toxic", traps._tile(player), {traps._tile(player): 55},
                        trap_color("toxic_gas"))


class RustedFist(YogFist):
    """Heavy blows; its own wounds are put off for later.  Zap: cripples."""
    kind, fist_key = "rusted", "fist_rusted"
    display_name = "Rozsdás Ököl"
    color = (128, 126, 128)
    ac = 2
    speed = 2.0
    radius = 17
    dice = Dice(3, 8, 5)
    zap_name = "Bénító rozsda"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.deferred = 0.0

    def take_damage(self, amount: int) -> int:
        if amount >= 999 or not self.alive:
            return super().take_damage(amount)
        self.deferred += amount
        return int(amount)

    def each_turn(self, engine) -> None:
        if self.deferred >= 1.0:
            part = max(1.0, self.deferred * 0.1)
            self.deferred -= part
            self.bleed(engine, part)

    def zap(self, engine, player) -> None:
        traps._afflict(engine, player, "cripple", 4.0)
        engine.add_floating(player.x, player.y - 30, "SÁNTULÁS", (190, 150, 120))


class _ShootingFist(YogFist):
    """Shoots without pause; at half health it vanishes and comes back."""
    shooter = True
    shot_name = ""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.shot = AttackStyle(
            self.shot_name, Dice(2, 6, 8), 0.45, 0.95, 9.0, ranged=True,
            projectile_speed=460.0, damage_type=self.damage_type, color=self.color)
        self.fled = False
        self.attack = self.shot
        self.ai_kind = "ranged"
        self.preferred_range = 5.5

    def each_frame(self, engine, dt: float) -> None:
        player = engine.player
        close = self.distance_tiles(player) < 1.7
        if self.pending is None:
            self.attack = self.punch if close else self.shot
            self.ai_kind = "melee" if close else "ranged"
        if self.warded and self.pending is None:
            # It steps out from under the eye's protection to fight.
            eye = self.owner
            dx, dy = self.x - eye.x, self.y - eye.y
            if math.hypot(dx, dy) < 1.0:
                dx, dy = player.x - eye.x, player.y - eye.y
            way = engine._safe_direction(self, dx, dy)
            if way is not None:
                self.move(engine.level, way[0], way[1], dt)
        if not self.fled and self.hp <= self.max_hp // 2:
            self.fled = True
            self.vanish(engine)

    def clamp_damage(self, amount: float) -> int:
        half = self.max_hp // 2
        if not self.fled and self.hp > half:
            return min(int(amount), self.hp - half)
        return int(amount) if self.fled else 0

    def vanish(self, engine) -> None:
        level, player = engine.level, engine.player
        self.blinding(engine, 1.0)
        for _ in range(200):
            tx, ty = engine.rng.randrange(level.w), engine.rng.randrange(level.h)
            x, y = traps._middle((tx, ty))
            if level.tile(tx, ty) == FLOOR and level.can_stand(x, y, self.radius) \
                    and player.distance_to((x, y)) > 8.0 * TILE and not self._near_eye((tx, ty)) \
                    and level.arena_room is not None and level.arena_room.contains(tx, ty):
                self.x, self.y = x, y
                break
        self.pending = None
        self.ai_path = []
        engine._sfx("teleport", 0.9)
        engine.log.add(f"{self.name} eltűnik, és máshonnan támad tovább!", "boss")

    def blinding(self, engine, power: float) -> None:
        pass


class BrightFist(_ShootingFist):
    """Rays that dazzle; it vanishes and dies in a blinding flash."""
    kind, fist_key = "bright", "fist_bright"
    display_name = "Fényes Ököl"
    color = (250, 246, 226)
    damage_type = "holy"
    shot_name = "Fénysugár"

    def on_projectile_hit(self, engine, target) -> None:
        if target.is_player and not target.statuses.has("blind") and engine.rng.random() < 0.5:
            traps._afflict(engine, target, "blind", 2.5)

    def blinding(self, engine, power: float) -> None:
        engine.screen_flash((255, 252, 240), 0.25, 1.2 * power)
        traps._afflict(engine, engine.player, "blind", 5.0 * power)


class DarkFist(_ShootingFist):
    """Bolts that swallow light; it vanishes and dies in darkness."""
    kind, fist_key = "dark", "fist_dark"
    display_name = "Sötét Ököl"
    color = (96, 62, 116)
    damage_type = "necrotic"
    shot_name = "Sötétség nyila"

    def on_projectile_hit(self, engine, target) -> None:
        if target.is_player and self.owner is not None:
            self.owner.gloom = max(self.owner.gloom, 5.0)

    def blinding(self, engine, power: float) -> None:
        engine.screen_flash((0, 0, 0), 0.5, 1.6 * power)
        if self.owner is not None:
            self.owner.gloom = max(self.owner.gloom, 8.0 * power)


FIST_CLASSES = {cls.kind: cls for cls in (
    BurningFist, SoiledFist, RottingFist, RustedFist, BrightFist, DarkFist)}
FIST_PAIRS = (("burning", "soiled"), ("rotting", "rusted"), ("bright", "dark"))


class YogDzewa(Boss):
    boss_key = "yog_dzewa"
    final_boss = True
    clamp_only_in_godmode = False
    STEP = 300
    LAST_STAND = 100
    #: How far the hero sees: before, and after the first, second, third fist.
    SIGHT = (9, 9, 7, 6, 5, 5)
    MINION_LIMIT = 6

    def __init__(self, x: float, y: float, floor: int = 26) -> None:
        super().__init__(
            x, y,
            name="Yog-Dzewa, a Mélység Szeme",
            sprite="yog",
            max_hp=1000,
            ac=2,
            thac0=12,
            dice=None,
            speed=0.0,
            radius=YOG_HITBOX_RADIUS,
            color=(236, 232, 232),
            scale=YOG_MODEL_SCALE,
            xp=0,
            ai_kind="stationary",
            traits=("aberration", "final"),
        )
        # Floor 26 is the sole Yog-Dzewa encounter: it always ends the run.
        # (Floor 25 is a normal Demon Halls floor and never spawns this boss.)
        self.gas_immune = self.fire_immune = True
        self.accent_color = LOOKS["yog"][0]
        self.fists: list[YogFist] = []
        self.spawned: list[str] = []
        self.order: list[str] = []
        self.phase = 0                  # 0 unaware, 1-4 fists, 5 the last stand
        self.laser_timer = 5.0
        self.summon_timer = 10.0
        self.gloom = 0.0                # seconds of extra darkness
        self.minions: list = []
        self._setup_done = True

    # --- state -------------------------------------------------------------
    @property
    def thresholds(self) -> tuple[int, ...]:
        return tuple(self.max_hp - self.STEP * step for step in (1, 2, 3))

    @property
    def shielded(self) -> bool:
        return any(fist.alive for fist in self.fists)

    def damage_multiplier(self) -> float:
        return 0.0 if self.shielded else 1.0

    def clamp_damage(self, amount: float) -> int:
        """Stop every hit on the next fist threshold (no skipped phases)."""
        if amount <= 0:
            return 0
        self._read_phase()
        if self.phase >= 5:
            return int(amount)
        return max(0, min(int(amount), self.hp - max(
            self.LAST_STAND, self.max_hp - self.STEP * self.phase)))

    def phase_label(self) -> str:
        if self.shielded:
            return "ököl védi: " + ", ".join(f.name for f in self.fists if f.alive)
        return "végső harc" if self.phase >= 5 else f"{max(1, self.phase)}. fázis"

    def _read_phase(self) -> None:
        """First contact, or a loaded game: the wounds tell how far we are."""
        if self.phase == 0:
            self.phase = 1 + sum(self.hp < mark for mark in self.thresholds)

    def _colour_eye(self, engine) -> None:
        """Every phase has its own iris; it flares up when it changes."""
        colour = LOOKS["yog"][EYE_OF_PHASE[min(5, self.phase)]]
        if self.accent_color != colour:
            self.accent_color = colour
            engine.add_burst(self.x, self.y, tuple(min(255, c * 2) for c in colour),
                             life=1.0, radius=2.2)

    def _watch(self, player, dt: float) -> None:
        """The eye rolls after the hero, so its iris is always seen."""
        now = math.atan2(self.facing[1], self.facing[0])
        goal = math.atan2(player.y - self.y, player.x - self.x)
        turn = (goal - now + math.pi) % math.tau - math.pi
        now += max(-3.0 * dt, min(3.0 * dt, turn))
        self.facing = (math.cos(now), math.sin(now))

    # --- fists ---------------------------------------------------------------
    def _next_fist(self, engine) -> str:
        if not self.order:
            rng = random.Random(int(getattr(engine.level, "seed", 0)) * 7 + 1)
            self.order = [rng.choice(pair) for pair in FIST_PAIRS]
            rng.shuffle(self.order)
        return self.order[(self.phase - 1) % 3]

    def spawn_fist(self, engine, kind: str) -> YogFist:
        """It rises beside the eye, on the hero's side."""
        player, level = engine.player, engine.level
        angle = math.atan2(player.y - self.y, player.x - self.x)
        spot = None
        for gap in (2.6, 3.4, 4.2):
            for turn in (0.0, 0.5, -0.5, 1.0, -1.0, 1.8, -1.8, 3.1):
                x = self.x + math.cos(angle + turn) * gap * TILE
                y = self.y + math.sin(angle + turn) * gap * TILE
                if level.can_stand(x, y, FIST_CLASSES[kind].radius) \
                        and player.distance_to((x, y)) > 1.2 * TILE:
                    spot = (x, y)
                    break
            if spot:
                break
        x, y = spot or level.nearest_walkable(self.x, self.y, rng=engine.rng)
        fist = FIST_CLASSES[kind](x, y, level.floor, owner=self,
                                  variant=CHOSEN[kind])
        fist.engine = engine
        engine.spawn_entity(fist)
        self.fists.append(fist)
        self.spawned.append(kind)
        engine.add_fx("smoke", x, y, 1.1, (40, 26, 52), radius=1.6)
        engine.add_burst(x, y, fist.color, life=1.1, radius=2.6)
        engine._sfx("boss_aggro", 0.9)
        engine.log.add(f"Yog-Dzewa sötétségbe burkolózik: {fist.name}! Amíg él, a "
                       "szem sebezhetetlen.", "boss")
        self.laser_timer = max(self.laser_timer, 5.0)
        self.summon_timer = max(self.summon_timer, 5.0)
        return fist

    def _fist_died(self, engine, fist) -> None:
        if hasattr(fist, "blinding"):
            fist.blinding(engine, 1.4)
        if self.phase >= 4:
            self.phase = 5
            self.summon_timer = 0.0
            self.laser_timer = min(self.laser_timer, 2.0)
            engine.log.add("Yog-Dzewa: A remény csak illúzió…", "boss")
            for _ in range(3):
                self._summon(engine)
        else:
            engine.log.add("Az ököl elnémult - Yog-Dzewa újra sebezhető!", "boss")

    # --- loop ----------------------------------------------------------------
    def update_boss(self, dt: float, engine) -> None:
        if not self.alive:
            return
        sees = self.sees_player(engine)
        if self.phase == 0:
            if not sees and self.hp >= self.max_hp:
                return
            self._read_phase()
            engine.log.add("Yog-Dzewa: A remény elhagyott…", "boss")
        self._colour_eye(engine)
        self._watch(engine.player, dt)
        self.gloom = max(0.0, self.gloom - dt)
        sight = self.SIGHT[min(5, self.phase)] - (2 if self.gloom > 0.0 else 0)
        level = engine.level
        if getattr(level, "sight_limit", None) != sight:
            level.sight_limit = max(3, sight)
            level._last_fov_pos = None
        for fist in [fist for fist in self.fists if not fist.alive]:
            self.fists.remove(fist)
            self._fist_died(engine, fist)
        if not self.fists:
            if self.phase < 4 and self.hp <= self.max_hp - self.STEP * self.phase:
                kind = self._next_fist(engine)
                self.phase += 1
                self.spawn_fist(engine, kind)
            elif self.phase == 4:
                self.phase = 5          # a game loaded in the last stand
        self._update_summons(dt, engine)
        if not sees:
            # The eye charges only what it can see; it tries again shortly.
            self.laser_timer = max(0.4, self.laser_timer)
            return
        self.laser_timer -= dt
        if self.laser_timer <= 0.0 and not engine.player.statuses.has("root"):
            self._death_ray(engine)

    def _update_summons(self, dt: float, engine) -> None:
        self.minions = [m for m in self.minions if m.alive]
        self.summon_timer -= dt
        if self.summon_timer > 0.0:
            return
        self._summon(engine)
        self.summon_timer = 3.0 if self.phase >= 5 else \
            engine.rng.uniform(10.0, 15.0) - (self.phase - 1) + (8.0 if self.shielded else 0.0)

    def _summon(self, engine) -> None:
        if len(self.minions) >= self.MINION_LIMIT:
            return
        # Fewer rippers for every demon spawner destroyed on the floors above.
        share = demon_spawner.reinforcement_share(engine.player)
        key = "ripper" if engine.rng.random() < 0.25 * share else "yog_spawn"
        minion = engine.spawn_near(key, self.x, self.y, 3.2, force_in_fov=True)
        if minion is not None:
            minion.provoked = True
            minion.gas_immune = False
            self.minions.append(minion)

    def _death_ray(self, engine) -> None:
        """One ray at the hero, more at the tiles beside him as it weakens."""
        rng, player = engine.rng, engine.player
        self.laser_timer = 2.4 if self.phase >= 5 else \
            rng.uniform(6.0, 9.0) - 0.8 * (self.phase - 1)
        base_angle = math.atan2(player.y - self.y, player.x - self.x)
        # The eye turns to its target before charging, so every laser
        # leaves through its front arc and never backwards.
        self.facing = (math.cos(base_angle), math.sin(base_angle))
        beams = 1 + (self.max_hp - self.hp) // 400
        sides = rng.sample((-1, 1), 2)
        gap = max(2.0, self.distance_tiles(player))
        for index in range(beams):
            # Beside the hero, never closer to him than a safe tile.
            offset = 0.0 if index == 0 else sides[(index - 1) % 2] * math.atan2(1.6, gap)
            engine.spawn_beam(
                self, base_angle + offset, 60 * TILE, 1.7 if self.phase >= 5 else 2.1,
                Dice(4, 10, 3), label="Yog-Dzewa lézersugara", color=(170, 84, 240),
                width=20, damage_type="necrotic", save_dc=16, save_stat="DEX",
            )
        # The charge is announced twice: a warning burst at the eye and a
        # spoken warning, so a 2.1 s telegraph is never a surprise shot.
        engine.add_burst(self.x, self.y, (190, 110, 246), life=0.85, radius=2.4)
        engine.add_floating(self.x, self.y - 46, "TÖLTÉS", (206, 150, 250))
        engine.log.add("Yog-Dzewa lézert tölt - mozdulj ki a sávból!", "boss")

    def on_death(self, engine) -> None:
        engine.level.sight_limit = None
        engine.level._last_fov_pos = None
        for thing in (*self.fists, *self.minions):
            if thing.alive:
                thing.hp, thing.alive = 0, False
                engine.add_burst(thing.x, thing.y, (120, 60, 150), life=0.8, radius=1.4)
        self.fists.clear()
        self.minions.clear()
        engine.log.add("Yog-Dzewa: …", "boss")
        engine.log.add("Yog-Dzewa elesett.", "boss")
