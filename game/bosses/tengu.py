"""Floor 10 - Tengu, az Árnyékmester (rules of SPD's Tengu).

He never walks: he stands, throws stars and, whenever he has lost an eighth of
his health, vanishes in a puff of smoke and appears elsewhere.  One blow can
never carry him over two of these marks.  ``game.core.tengu_fight`` changes the
floor around him; this class only fights.

Below half health he also uses three tools, more of them with every jump:

* smoke bomb: counts 3-2-1, then blows up everything within two tiles,
* wave of fire: a widening front that runs from him over the floor,
* lightning crystal: stays until he dies and strikes once a second along
  ``|``, ``/``, ``_`` and ``\\`` in turn; the next line glows beforehand.
"""

from __future__ import annotations

import math

from game.bosses.base import Boss
from game.config import TILE
from game.core import traps
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle
from game.core.status import make_effect

TURN = 1.0
BOMB, FIRE, CRYSTAL = "bomb", "fire", "crystal"
#: The eight directions in a circle; neighbours in the list are 45 degrees apart.
CIRCLE = ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))
#: Lines of the crystal: | / _ \
AXES = ((0, 1), (1, -1), (1, 0), (1, 1))
CRYSTAL_REACH = 2
CRYSTAL_LIMIT = 5
FUSE = 3.0


def _tile(thing) -> tuple[int, int]:
    return int(thing.x // TILE), int(thing.y // TILE)


class Tengu(Boss):
    boss_key = "tengu"
    # Explicit exception: Tengu keeps its existing one-shot God Mode behavior.
    godmode_phase_gated = False
    clamp_only_in_godmode = False
    # The hero must be this close *and* in line of sight before the boss
    # wakes up: entering floor 10, shooting from another room or attacking
    # through a wall is not enough.
    sight_range = 12.0
    BRACKETS = 8

    def __init__(self, x: float, y: float, floor: int = 10) -> None:
        super().__init__(
            x, y,
            name="Tengu, az Árnyékmester",
            sprite="tengu",
            max_hp=200,
            ac=3,
            thac0=15,
            dice=Dice(1, 6, 2),
            reach=14.0,
            windup=0.55,
            cooldown=1.45,
            speed=0.0,
            radius=14,
            color=(92, 92, 96),
            scale=1.35,
            xp=12,
            traits=("humanoid",),
            ai_kind="stationary",
        )
        self.attack = AttackStyle(
            "Dobócsillag", Dice(1, 6, 2), 0.55, 1.45, 14.0,
            ranged=True, projectile_speed=430.0, color=(214, 220, 226),
        )
        self.fire_immune = True
        self.accent_color = None        # his outfit (render3d.boss_models)
        self.floor = int(floor)
        self.fight = None               # the changing prison, on the real floor
        self.concealed = False
        self.death_done = False
        self.alerted = False
        # The shared AI skips monsters flagged no_ai, so the Tengu cannot
        # land a single suriken before it has perceived the hero.
        self.no_ai = True
        self.bracket = self.BRACKETS
        # Ability bookkeeping, as in SPD.
        self.turn_timer = TURN
        self.ability_cooldown = 2
        self.abilities_used = 0
        self.arena_jumps = 0
        self.last_ability = ""
        self.bombs: list[dict] = []
        self.waves: list[dict] = []
        self.shockers: list[dict] = []

    # --- state -----------------------------------------------------------
    @property
    def dormant(self) -> bool:
        return self.concealed

    def phase_label(self) -> str:
        return "Cella" if self.phase == 1 else "Aréna"

    def damage_multiplier(self) -> float:
        fight = self.fight
        return 0.0 if fight is not None and fight.state in ("flash", "pause") else 1.0

    def _bracket_of(self, hp: float) -> int:
        return int(hp * self.BRACKETS // self.max_hp)

    def clamp_damage(self, amount: float) -> int:
        """No blow crosses two marks, nor half health while he is in his cell."""
        step = self.max_hp / self.BRACKETS
        mark = self._bracket_of(self.hp)
        lowest = math.floor((mark - 1) * step) + 1 if mark >= 1 else 0
        if self.fight is not None and self.fight.state in ("start", "cell"):
            lowest = max(lowest, self.max_hp // 2)
        return max(0, min(int(amount), int(self.hp - lowest)))

    def wake(self) -> None:
        self.alerted = True
        self.no_ai = False
        self.bracket = self._bracket_of(self.hp)
        self.attack_cooldown = max(self.attack_cooldown, 0.9)
        if self.hp <= self.max_hp // 2:
            self.phase = 2

    def appear(self, engine, spot) -> None:
        self.x, self.y = spot
        self.concealed = False
        self.wake()
        self._face(engine)
        engine.add_fx("smoke", self.x, self.y, 0.9, (150, 144, 136), radius=1.0)
        engine._sfx("boss_aggro", 0.8)

    def _face(self, engine) -> None:
        dx, dy = engine.player.x - self.x, engine.player.y - self.y
        length = math.hypot(dx, dy)
        if length > 1e-6:
            self.facing = (dx / length, dy / length)

    def sees_player(self, engine) -> bool:
        player = engine.player
        if player is None or not getattr(player, "alive", True):
            return False
        if self.distance_tiles(player) > self.sight_range:
            return False
        los = getattr(engine.level, "has_los", None)
        if callable(los) and not los((self.x, self.y), (player.x, player.y)):
            return False
        return True

    # --- main loop -------------------------------------------------------
    def update_boss(self, dt: float, engine) -> None:
        super().update_boss(dt, engine)
        if not self.alive or self.concealed:
            return
        self.keep_pace()
        if self.fight is not None and self.fight.scene_running:
            return
        sees = self.sees_player(engine)
        if sees and not self.alerted:
            self.wake()
            engine.log.add("Tengu észrevett!", "boss")
        if not self.alerted:
            return
        if self.phase == 1 and self.hp <= self.max_hp // 2 and self.fight is None:
            self.phase = 2
        self._tick_bombs(engine, dt)
        self._tick_waves(engine, dt)
        self._tick_crystals(engine, dt)
        if self._bracket_of(self.hp) != self.bracket:
            self.bracket = self._bracket_of(self.hp)
            if self.fight is None or self.fight.state == "arena" \
                    or self.hp > self.max_hp // 2:
                self.jump(engine)
                return
        if self.phase == 2 and sees and self.pending is None:
            self.turn_timer -= dt
            if self.turn_timer <= 0.0:
                self.turn_timer = TURN
                if self._ability_ready(engine):
                    self._use_ability(engine)

    def jump(self, engine) -> None:
        fight, old = self.fight, (self.x, self.y)
        in_cell = fight is not None and fight.state == "cell"
        if in_cell:
            spot = fight.cell_jump_spot(engine)
        elif fight is not None:
            spot = fight.arena_jump_spot(engine)
        else:
            spot = self._wild_spot(engine)
        self.pending = None
        self.attack_anim_elapsed = -1.0
        if spot is not None:
            self.x, self.y = spot
        for x, y in (old, (self.x, self.y)):
            engine.add_fx("smoke", x, y, 0.8, (150, 144, 136), radius=0.9)
        engine._sfx("miss", 0.6)
        self._face(engine)
        self.attack_cooldown = max(self.attack_cooldown, 0.6)
        if in_cell:
            fight.lay_traps(engine)
        elif self.phase == 2:
            self.arena_jumps = min(4, self.arena_jumps + 1)

    def _wild_spot(self, engine):
        """Outside his prison he appears wherever he can see the hero."""
        level, player = engine.level, engine.player
        for _ in range(40):
            angle = engine.rng.uniform(0.0, math.tau)
            gap = engine.rng.uniform(4.0, 9.0) * TILE
            x, y = player.x + math.cos(angle) * gap, player.y + math.sin(angle) * gap
            if level.can_stand(x, y, self.radius) and level.has_los((x, y), (player.x, player.y)):
                return x, y
        return None

    # --- choosing an ability ---------------------------------------------
    def _wanted_uses(self) -> int:
        """One, two more with every jump, and one more for jumps 3 and 4."""
        return 1 + 2 * self.arena_jumps + max(0, self.arena_jumps - 2)

    def _ability_ready(self, engine) -> bool:
        behind = self._wanted_uses() - self.abilities_used
        if behind <= 0:
            return False
        self.ability_cooldown -= 1
        if behind >= 4:
            self.ability_cooldown = 0
        elif behind >= 3:
            if self.ability_cooldown < 0 or self.ability_cooldown > 1:
                self.ability_cooldown = 1
        elif self.ability_cooldown < 0:
            self.ability_cooldown = engine.rng.randint(1, 4)
        return self.ability_cooldown == 0

    def _use_ability(self, engine) -> None:
        make = {BOMB: self.throw_bomb, FIRE: self.throw_fire, CRYSTAL: self.throw_crystal}
        order = [BOMB, FIRE, CRYSTAL]
        engine.rng.shuffle(order)
        if self.abilities_used == 0:
            order = [BOMB, FIRE]
        elif self.abilities_used == 1:
            order = [CRYSTAL, FIRE]
        elif order[0] == self.last_ability and engine.rng.random() < 0.9:
            order.append(order.pop(0))
        for name in order:
            if make[name](engine):
                self.last_ability = name
                self.abilities_used += 1
                engine.play_attack_anim(self, 0.25, 0.35, "special")
                self.attack_cooldown = max(self.attack_cooldown, 1.0)
                return

    def _near_hero(self, engine, taken, own_gap: float = 0.0):
        """Free tile beside the hero, the one closest to Tengu."""
        level, (px, py) = engine.level, _tile(engine.player)
        spots = [(px + ox, py + oy) for ox, oy in CIRCLE
                 if traps._passable(level, (px + ox, py + oy))
                 and level.can_stand(*traps._middle((px + ox, py + oy)), 6)
                 and not taken((px + ox, py + oy))
                 and max(abs(px + ox - self.x / TILE + 0.5),
                         abs(py + oy - self.y / TILE + 0.5)) >= own_gap]
        return min(spots, key=lambda t: math.hypot(
            t[0] + 0.5 - self.x / TILE, t[1] + 0.5 - self.y / TILE), default=None)

    def _toss(self, tile) -> dict:
        x, y = traps._middle(tile)
        return {"x": x, "y": y, "tile": tile, "from": (self.x, self.y),
                "fly": 0.45, "variant": (tile[0] * 7 + tile[1] * 3) % 3}

    # --- smoke bomb --------------------------------------------------------
    def throw_bomb(self, engine) -> bool:
        lying = {bomb["tile"] for bomb in self.bombs}
        tile = self._near_hero(engine, lying.__contains__)
        if tile is None:
            return False
        self.bombs.append(dict(self._toss(tile), left=FUSE, said=4,
                               cells=frozenset(traps.reach(engine.level, tile, 2))))
        engine._sfx("miss", 0.8)
        engine.log.add("Tengu füstbombát dobott - futás!", "boss")
        return True

    def _tick_bombs(self, engine, dt: float) -> None:
        for bomb in list(self.bombs):
            if bomb["fly"] > 0.0:
                bomb["fly"] -= dt
                continue
            bomb["left"] -= dt
            count = math.ceil(bomb["left"])
            if 0 < count < bomb["said"]:
                bomb["said"] = count
                engine.add_floating(bomb["x"], bomb["y"] - 18, f"{count}…", (250, 170, 60))
            if bomb["left"] > 0.0:
                continue
            self.bombs.remove(bomb)
            engine._sfx("boss_explosion", 0.8)
            engine.trigger_shake(0.35, 0.28)
            engine.add_fx("blast", bomb["x"], bomb["y"], 0.7, (255, 176, 74),
                          cells=tuple(bomb["cells"]))
            for entity in traps._creatures(engine, bomb["cells"]):
                if entity is not self:
                    traps._hurt(engine, entity, traps._roll(
                        engine, 5 + self.floor, 10 + 2 * self.floor), "physical")

    # --- wave of fire --------------------------------------------------------
    def throw_fire(self, engine) -> bool:
        dx, dy = engine.player.x - self.x, engine.player.y - self.y
        if math.hypot(dx, dy) < 1e-6:
            return False
        way = max(range(8), key=lambda i: (CIRCLE[i][0] * dx + CIRCLE[i][1] * dy)
                  / math.hypot(*CIRCLE[i]))
        wave = {"way": way, "timer": 0.6, "front": {_tile(self)}, "warm": set(),
                "burning": {}, "seen": {_tile(self)}}
        self._advance(engine, wave)
        if not wave["warm"]:
            return False
        self.waves.append(wave)
        engine._sfx("burning", 0.8)
        engine.log.add("Tengu tűzhullámot indít!", "boss")
        return True

    @staticmethod
    def _advance(engine, wave) -> None:
        """The next row: straight on and half a turn to both sides."""
        fresh = set()
        for tx, ty in wave["front"]:
            for turn in (-1, 0, 1):
                ox, oy = CIRCLE[(wave["way"] + turn) % 8]
                near = (tx + ox, ty + oy)
                if near not in wave["seen"] and traps._passable(engine.level, near) \
                        and engine.level.can_stand(*traps._middle(near), 4):
                    fresh.add(near)
        wave["warm"] = fresh
        wave["seen"] |= fresh

    def _tick_waves(self, engine, dt: float) -> None:
        for wave in list(self.waves):
            wave["burning"] = {t: left - dt for t, left in wave["burning"].items()
                               if left > dt}
            wave["timer"] -= dt
            if wave["timer"] <= 0.0:
                wave["timer"] += 0.8
                wave["front"] = wave["warm"]
                for tile in wave["front"]:
                    wave["burning"][tile] = 1.0
                    engine.level.ignite_tile(*tile)
                self._advance(engine, wave)
            for entity in traps._creatures(engine, wave["burning"]):
                if entity is not self and not entity.statuses.has("burn") \
                        and not getattr(entity, "fire_immune", False):
                    if entity.is_player and getattr(entity, "godmode", False):
                        continue
                    entity.statuses.add(make_effect("burn", duration=5.0, damage=3))
                    engine.add_floating(entity.x, entity.y - 30, "ÉGÉS", (240, 140, 60))
            if not (wave["burning"] or wave["warm"]):
                self.waves.remove(wave)

    # --- lightning crystal -------------------------------------------------
    def throw_crystal(self, engine) -> bool:
        def crowded(tile):
            return any(max(abs(tile[0] - c["tile"][0]), abs(tile[1] - c["tile"][1])) < 2
                       for c in self.shockers)
        tile = self._near_hero(engine, crowded, own_gap=2.0)
        if tile is None:
            return False
        if len(self.shockers) >= CRYSTAL_LIMIT:
            old = self.shockers.pop(0)
            engine.add_burst(old["x"], old["y"], (140, 226, 255), life=0.6, radius=0.9)
        self.shockers.append(dict(self._toss(tile), timer=TURN, struck=9.0,
                                  axis=engine.rng.randrange(4), last=0))
        engine._sfx("miss", 0.8)
        engine.log.add("Tengu villámkristályt dobott a földre!", "boss")
        return True

    @staticmethod
    def crystal_line(level, crystal, axis: int) -> list[tuple[int, int]]:
        """Tiles under one line; walls cut it short."""
        (cx, cy), (ox, oy) = crystal["tile"], AXES[axis]
        line = [(cx, cy)]
        for side in (1, -1):
            for step in range(1, CRYSTAL_REACH + 1):
                tile = (cx + ox * step * side, cy + oy * step * side)
                if not traps._passable(level, tile):
                    break
                line.append(tile)
        return line

    def _tick_crystals(self, engine, dt: float) -> None:
        for crystal in self.shockers:
            if crystal["fly"] > 0.0:
                crystal["fly"] -= dt
                continue
            crystal["struck"] += dt
            crystal["timer"] -= dt
            if crystal["timer"] > 0.0:
                continue
            crystal["timer"] += TURN
            crystal["struck"], crystal["last"] = 0.0, crystal["axis"]
            line = set(self.crystal_line(engine.level, crystal, crystal["axis"]))
            crystal["axis"] = (crystal["axis"] + 1) % 4
            if engine.player.distance_to((crystal["x"], crystal["y"])) < 4 * TILE:
                engine._sfx("lightning", 0.45)
            for entity in traps._creatures(engine, line):
                if entity is not self:
                    traps._hurt(engine, entity, 2 + self.floor, "electric")

    # --- the end -----------------------------------------------------------
    def on_death(self, engine) -> None:
        """Tengu always leaves its mask on the exact tile where it was killed."""
        self.death_done = True
        self.bombs, self.waves, self.shockers = [], [], []
        if self.fight is not None:
            self.fight.finish(engine)
        level = engine.level
        cx, cy = traps._middle(_tile(self))
        if level.can_stand(cx, cy, 4):
            spot = (cx, cy)
        else:
            spot = level.snap_to_floor(self.x, self.y, 8) or (cx, cy)
        level.drop_item("tengu_mask", "consumable", spot[0], spot[1],
                        allow_boss=True)
        engine.log.add("Tengu: Végre… szabad vagyok…", "boss")
        engine.log.add("Tengu maszkja a földön - vedd fel.", "boss")
        engine.add_floating(spot[0], spot[1] - 26, "TENGU MASZKJA",
                            (200, 204, 214))
        if self.fight is not None:
            engine.log.add("A lejárat a szakadék túloldalán nyílt meg.", "system")
