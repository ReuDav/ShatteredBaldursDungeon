"""Floor 5 - Goo, a Nyálkatömeg.

* melee + corrosive acid
* charged "pump up" slam: the blob swells, a 2-tile danger circle appears,
  and the hero can step out of it or break line of sight to cancel it
* black, faintly translucent body; it heals exactly every 1.25 s in water,
  which also washes corrosion off the player
"""

from __future__ import annotations

import math

from game.bosses.base import Boss
from game.core import skull_key
from game.core.dice_and_rules import Dice


class Goo(Boss):
    boss_key = "goo"
    # Explicit exception: Goo keeps its existing one-shot God Mode behavior.
    godmode_phase_gated = False

    # Hard timing rules.  The regeneration never runs faster than one step
    # per interval, and the pump-up charge is a fixed, telegraphed duration.
    GOO_REGEN_INTERVAL_SEC = 1.25
    PUMP_CHARGE_SEC = 1.6
    PUMP_RADIUS_TILES = 2.0

    carries_key = True          # its skull key opens the way down

    def on_death(self, engine) -> None:
        skull_key.drop_from(self, engine)

    def __init__(self, x: float, y: float, floor: int = 5) -> None:
        super().__init__(
            x, y,
            name="Goo, a Nyálkatömeg",
            sprite="goo",
            max_hp=100,
            ac=4,
            thac0=15,
            dice=Dice(2, 6, 2),
            reach=1.9,
            windup=0.5,
            cooldown=1.6,
            speed=1.9,
            # A wide hitbox: the blob is 1.8x the hero's size on screen, so
            # clicks, swings and body collisions have to agree with what the
            # player sees instead of slipping past a slim centre circle.
            radius=30,
            # Black, faintly translucent ooze instead of the old green slime.
            color=(26, 25, 30),
            scale=1.8,
            xp=8,
            status_key="corrosion",
            damage_type="acid",
            traits=("ooze",),
        )
        self.body_alpha = 208
        # The blob stands ON the surface instead of sinking halfway into the
        # floor/water.  Its vertical anchor is the surface height plus this
        # clearance, so every animation and the pump-up pulse stay fully
        # above the water blocks (the hitbox is untouched).
        self.body_sink = 0.0
        self.base_clearance = 0.04
        self.surface_y = 0.0
        self.slam_timer = 4.5
        self.regen_timer = 0.0
        self.alerted = False
        # Pump-up state: the charge swells the model, the danger circle is
        # fixed where the hero stood, and both are dropped on a cancel.
        self.pumping = False
        self.pump_charge = 0.0
        self.pump_point = (0.0, 0.0)
        self.pump_circle = None
        self.pump_interval = 5.5
        # The Goo only acts after it has actually noticed the hero: valid line
        # of sight and a sane detection range.  Entering floor 5 is not enough.
        self.sight_range = 11.0

    # ------------------------------------------------------------------
    def ground_anchor_z(self, level=None) -> float:
        """Vertical anchor: surface height + base clearance (never sunk)."""
        from game.core.world import WATER
        surface = self.surface_y
        if level is not None:
            tile = level.tile_at_px(self.x, self.y)
            surface = getattr(level, "water_surface_y", surface) \
                if tile == WATER else getattr(level, "floor_surface_y", surface)
        return float(surface) + float(self.base_clearance)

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

    def _start_pump(self, engine) -> None:
        target = engine.player
        self.pumping = True
        self.pump_charge = 0.0
        self.pump_point = (target.x, target.y)
        self.pump_circle = engine.spawn_circle(
            target.x, target.y, radius_tiles=self.PUMP_RADIUS_TILES,
            delay=self.PUMP_CHARGE_SEC, dice=Dice(3, 8, 3), source=self,
            label="Goo robbanó csapása", color=(46, 42, 52),
            damage_type="acid", status_key="corrosion",
            save_dc=15, save_stat="DEX",
        )
        engine.log.add("Goo felfújja magát! 2 csempe - lépj ki a körből!", "boss")
        burst = getattr(engine, "add_burst", None)
        if callable(burst):
            burst(target.x, target.y, (58, 52, 64), life=self.PUMP_CHARGE_SEC,
                  radius=self.PUMP_RADIUS_TILES)

    def _cancel_pump(self, engine) -> None:
        circle = self.pump_circle
        if circle is not None and circle in engine.circles:
            engine.circles.remove(circle)
        self.pump_circle = None
        self.pumping = False
        self.pump_charge = 0.0
        self.slam_timer = self.pump_interval * 0.7
        engine.log.add("Goo kifújja magát.", "boss")

    def update_boss(self, dt: float, engine) -> None:
        super().update_boss(dt, engine)
        if not self.alive:
            return

        sees = self.sees_player(engine)
        if sees and not self.alerted:
            self.alerted = True
            engine.log.add("Goo észrevett!", "boss")
        if not sees:
            # Out of sight: hold the countdown and stop any charge in progress.
            self.slam_timer = max(self.slam_timer, 0.5)
            self.regen_timer = 0.0
            if self.pumping:
                self._cancel_pump(engine)
            return

        if self.phase == 1 and self.hp <= self.max_hp * 0.5:
            self.phase = 2
            self.slam_timer = min(self.slam_timer, 2.0)
            self.speed = 2.2
            engine.log.add("Goo feldühödött!", "boss")

        # 100 HP boss: the slam must stay telegraphed and non-spammy, and the
        # water regeneration is a slow trickle instead of out-healing the hero.
        self.pump_interval = 5.5 if self.phase == 1 else 4.2
        if not self.pumping:
            self.slam_timer -= dt
            if self.slam_timer <= 0:
                self._start_pump(engine)
        if self.pumping:
            target = engine.player
            self.pump_charge = min(1.0, self.pump_charge + dt / self.PUMP_CHARGE_SEC)
            escaped = math.hypot(target.x - self.pump_point[0],
                                 target.y - self.pump_point[1]) > \
                self.PUMP_RADIUS_TILES * 32 + target.radius
            los = getattr(engine.level, "has_los", None)
            blocked = callable(los) and not los((self.x, self.y),
                                                (target.x, target.y))
            if escaped or blocked:
                self._cancel_pump(engine)
            elif self.pump_charge >= 1.0:
                # The circle itself resolves the hit; the blob just deflates.
                self.pumping = False
                self.pump_charge = 0.0
                self.pump_circle = None
                self.slam_timer = self.pump_interval

        # Regenerates and is empowered while standing in water: exactly one
        # step per 1.25 s, never per frame and never while dry.
        if engine.level.is_water(self.x, self.y) and self.hp < self.max_hp:
            self.regen_timer += dt
            if self.regen_timer >= self.GOO_REGEN_INTERVAL_SEC:
                self.regen_timer -= self.GOO_REGEN_INTERVAL_SEC
                healed = min(2, self.max_hp - self.hp)
                self.hp += healed
                if healed:
                    engine.log.add(f"Goo regenerálódik (+{healed} HP).", "boss")
        else:
            self.regen_timer = 0.0
