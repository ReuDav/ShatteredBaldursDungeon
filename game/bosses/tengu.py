"""Floor 10 - Tengu, az Árnyékmester (SPD Tengu inspired).

* passive until it actually sees the hero (line of sight + sight range)
* keeps distance, throws shuriken and teleports around the arena
* phase 2 lays down telegraphed smoke bombs and summons skeletons
"""

from __future__ import annotations

import math

from game.bosses.base import Boss
from game.config import TILE
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle
from game.core.world import FLOOR, Trap


class Tengu(Boss):
    boss_key = "tengu"
    # Explicit exception: Tengu keeps its existing one-shot God Mode behavior.
    godmode_phase_gated = False
    # The hero must be this close *and* in line of sight before the boss
    # wakes up: entering floor 10, shooting from another room or attacking
    # through a wall is not enough.
    sight_range = 11.0

    def __init__(self, x: float, y: float, floor: int = 10) -> None:
        super().__init__(
            x, y,
            name="Tengu, az Árnyékmester",
            sprite="tengu",
            max_hp=200,
            ac=3,
            thac0=15,
            dice=Dice(1, 6, 2),
            reach=8.5,
            windup=0.7,
            cooldown=1.7,
            speed=3.0,
            radius=14,
            color=(90, 90, 120),
            scale=1.35,
            xp=12,
            traits=("humanoid",),
        )
        self.attack = AttackStyle(
            "Súlyozott suriken", Dice(1, 6, 2), 0.7, 1.7, 8.5,
            ranged=True, projectile_speed=430.0, color=(200, 200, 230),
        )
        self.ai_kind = "ranged"
        self.preferred_range = 5.5
        self.teleport_timer = 6.0
        self.bomb_timer = 7.0
        self.phase_two_done = False
        self.alerted = False
        # The shared AI skips monsters flagged no_ai, so the Tengu cannot
        # land a single suriken before it has perceived the hero.
        self.no_ai = True

    # ------------------------------------------------------------------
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

    def update_boss(self, dt: float, engine) -> None:
        super().update_boss(dt, engine)
        if not self.alive:
            return

        sees = self.sees_player(engine)
        if sees and not self.alerted:
            self.alerted = True
            self.no_ai = False
            # Short grace period: the first shuriken still has a readable
            # telegraph and the hero is never hit the instant they are seen.
            self.attack_cooldown = max(self.attack_cooldown, 0.9)
            engine.log.add("Tengu észrevett: surikenek a homályból!", "boss")

        if self.phase == 1 and self.hp <= self.max_hp * 0.5:
            self.phase = 2
            engine.log.add("Tengu kettéhasad az árnyékban: 2. fázis, füstbombák!", "boss")

        if not sees:
            # Out of sight: hold the fuses at a short, harmless remainder so
            # nothing is primed into an unexplored room.
            self.teleport_timer = max(self.teleport_timer, 0.6)
            self.bomb_timer = max(self.bomb_timer, 0.6)
            return

        if self.phase == 2 and not self.phase_two_done:
            self.phase_two_done = True
            for _ in range(2):
                engine.spawn_near("skeleton", self.x, self.y, 3.0)
            engine.log.add("Tengu két csontvázat idéz a füstből.", "boss")
            self._activate_traps(engine)

        self.teleport_timer -= dt
        if self.teleport_timer <= 0:
            self.teleport_timer = 6.0 if self.phase == 1 else 4.5
            old_x, old_y = self.x, self.y
            engine.spawn_circle(old_x, old_y, 1.2, 0.25, Dice(1, 4), self,
                                label="Tengu füstjele", color=(120, 120, 140),
                                save_dc=None)
            new_x, new_y = self._blink(engine)
            engine.add_floating(old_x, old_y - 20, "ELTŰNT", (170, 170, 200))
            engine.add_floating(new_x, new_y - 20, "TENGU", (200, 200, 230))
            engine.log.add("Tengu eltűnik és máshol bukkan fel.", "boss")

        self.bomb_timer -= dt
        if self.bomb_timer <= 0:
            self.bomb_timer = 7.0 if self.phase == 1 else 5.0
            player = engine.player
            count = 2 if self.phase == 1 else 3
            for index in range(count):
                offset_angle = (index / count) * 6.28318
                ox = math.cos(offset_angle) * 55
                oy = math.sin(offset_angle) * 55
                engine.spawn_circle(
                    player.x + ox, player.y + oy, 1.6, 1.3, Dice(2, 6, 2), self,
                    label="Tengu füstbombája", color=(150, 130, 170),
                    damage_type="fire", save_dc=14, save_stat="DEX",
                )
            engine.log.add("Tengu füstbombákat szór - figyeld a köröket!", "boss")

    def _blink(self, engine) -> tuple[float, float]:
        """Teleport to an arena spot that still sees the hero.

        Blinking behind a wall would stall the fight (the boss holds every
        timer while the hero is out of sight), so the first few candidate
        spots must keep line of sight; the generic teleport is the fallback.
        """
        player = engine.player
        level = engine.level
        los = getattr(level, "has_los", None)
        can_stand = getattr(level, "can_stand", None)
        rng = getattr(engine, "rng", None)
        if callable(los) and callable(can_stand) and rng is not None:
            for _ in range(14):
                angle = rng.uniform(0, math.tau)
                distance = rng.uniform(4.0, 9.0) * 32
                nx = player.x + math.cos(angle) * distance
                ny = player.y + math.sin(angle) * distance
                if can_stand(nx, ny, self.radius) and \
                        los((nx, ny), (player.x, player.y)):
                    self.x, self.y = nx, ny
                    return nx, ny
        return engine.teleport_random(self, min_dist_tiles=4.0,
                                      max_dist_tiles=9.0)

    def on_death(self, engine) -> None:
        """Tengu always leaves its mask on the exact tile where it was killed."""
        level = engine.level
        tx, ty = int(self.x // TILE), int(self.y // TILE)
        cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        if level.can_stand(cx, cy, 4):
            spot = (cx, cy)
        else:
            spot = level.snap_to_floor(self.x, self.y, 8) or (cx, cy)
        level.drop_item("tengu_mask", "consumable", spot[0], spot[1])
        engine.log.add("Tengu maszkja a földre hullik - vedd fel és használd "
                       "a hátizsákból.", "boss")
        engine.add_floating(spot[0], spot[1] - 26, "TENGU MASZKJA",
                            (200, 204, 214))

    def _activate_traps(self, engine) -> None:
        """Phase two: the floor itself becomes hostile (SPD Tengu style)."""
        player = engine.player
        level = engine.level

        def plain_floor(x: float, y: float) -> bool:
            tile_x, tile_y = int(x // TILE), int(y // TILE)
            if (tile_x, tile_y) in getattr(level, "solid_props", ()):
                return False
            tile_at = getattr(level, "tile_at_px", None)
            if callable(tile_at):
                return tile_at(x, y) == FLOOR
            tile_method = getattr(level, "tile", None)
            if callable(tile_method):
                return tile_method(tile_x, tile_y) == FLOOR
            return True

        for index in range(3):
            angle = index * math.tau / 3 + 0.5
            tx = player.x + math.cos(angle) * 2.4 * 32
            ty = player.y + math.sin(angle) * 2.4 * 32
            # Never put a trap on water, lava or a solid prop: snap to a
            # plain floor tile first.
            if not plain_floor(tx, ty):
                spot = level.snap_to_floor(tx, ty, 8)
                if spot is None:
                    continue
                tx, ty = spot
                if not plain_floor(tx, ty):
                    continue
            level.traps.append(
                Trap(tx, ty, "spike", "Tengu tőrcsapdája", Dice(2, 6), 14, "physical")
            )
        engine.log.add("Tengu csapdákat aktivál a talajon - figyelj a lábad alá!", "boss")
