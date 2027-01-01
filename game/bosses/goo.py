"""Floor 5 - Goo, a Nyálkatömeg.

* melee + corrosive acid
* charged "pump up" slam: the blob swells, a 2-tile danger circle appears,
  and the hero can step out of it or break line of sight to cancel it
* black, faintly translucent body; it heals 1 HP a second in water (which also
  washes corrosion off the player)
* when the hero leaves its hall through a door, where the blob cannot follow, it
  crawls to the nearest pool and heals 2 HP a second until he comes back
* below 50 HP it is tougher (better AC, a fifth less damage) and a third faster
* whatever does not cut loses a fifth of its force in the slime, and thrown
  weapons stay stuck in it: they fall out with the key when it dies
"""

from __future__ import annotations

import math

from game.bosses.base import Boss
from game.config import TILE
from game.core import skull_key
from game.core.dice_and_rules import Dice
from game.data.items import weapon_cuts


class Goo(Boss):
    boss_key = "goo"
    # Explicit exception: Goo keeps its existing one-shot God Mode behavior.
    godmode_phase_gated = False

    # Hard timing rules.  The regeneration never runs faster than one step
    # per interval, and the pump-up charge is a fixed, telegraphed duration.
    GOO_REGEN_INTERVAL_SEC = 1.0
    HEAL, HEAL_ALONE = 1, 2
    #: Below this it is enraged; then it loses only this share of a wound.
    RAGE_HP, RAGE_SHARE, RAGE_AC = 50, 0.80, 2
    BLUNTED = 0.80              # what does not cut
    PUMP_CHARGE_SEC = 1.6
    PUMP_RADIUS_TILES = 2.0

    wide_body = True            # needs room for two: see the engine's _room_beside
    carries_key = True          # its skull key opens the way down

    def on_death(self, engine) -> None:
        skull_key.drop_from(self, engine)
        self._give_back(engine)

    def _give_back(self, engine) -> None:
        """Everything that was thrown into it lies around the puddle."""
        level, lodged, self.lodged = engine.level, self.lodged, []
        for index, key in enumerate(lodged):
            angle = math.tau * index / max(1, len(lodged)) + 0.6
            x, y = self.x + math.cos(angle) * 0.8 * TILE, self.y + math.sin(angle) * 0.8 * TILE
            if not level.can_stand(x, y, 4):
                x, y = level.snap_to_floor(x, y, 8) or (self.x, self.y)
            level.drop_item(key, "weapon", x, y, dropped=True, allow_boss=True)
        if lodged:
            engine.log.add(f"Goo testéből kihullanak a fegyvereid ({len(lodged)}).", "loot")

    # --- what the slime does to weapons --------------------------------------
    def weapon_share(self, key) -> float:
        return 1.0 if weapon_cuts(key) else self.BLUNTED

    def damage_multiplier(self) -> float:
        return self.RAGE_SHARE if self.hp < self.RAGE_HP else 1.0

    def rage_pace(self) -> float:
        return 1.33 if self.hp < self.RAGE_HP else 1.0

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
        self.calm_ac = self.ac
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
        self.lodged: list[str] = []         # thrown weapons stuck in the slime
        self.alone = False                  # the hero is where it cannot go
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

        self.keep_pace()
        self.ac = self.RAGE_AC if self.hp < self.RAGE_HP else self.calm_ac
        sees = self.sees_player(engine)
        if sees and not self.alerted:
            self.alerted = True
            engine.log.add("Goo észrevett!", "boss")
        self._lick_its_wounds(dt, engine)
        if not sees or self.alone:
            # Out of sight: hold the countdown and stop any charge in progress.
            self.slam_timer = max(self.slam_timer, 0.5)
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

    # --- water ------------------------------------------------------------
    def _out_of_reach(self, engine) -> bool:
        """Did the hero slip through a door that is too narrow for the blob?"""
        hall, player = getattr(engine.level, "arena_room", None), engine.player
        if hall is None or player is None or not self.alerted:
            return False
        if hall.contains(int(player.x // TILE), int(player.y // TILE)):
            return False
        return self.attack is None or self.distance_tiles(player) > self.attack.reach + player.radius / TILE

    def _pool(self, level):
        """The nearest water it has room in."""
        hall = level.arena_room
        spots = [((tx + 0.5) * TILE, (ty + 0.5) * TILE) for ty in range(hall.y, hall.y + hall.h)
                 for tx in range(hall.x, hall.x + hall.w) if level.is_water((tx + 0.5) * TILE, (ty + 0.5) * TILE)]
        return min((spot for spot in spots if level.can_stand(*spot, self.radius)),
                   key=lambda spot: math.hypot(spot[0] - self.x, spot[1] - self.y), default=None)

    def _lick_its_wounds(self, dt: float, engine) -> None:
        level, was = engine.level, self.alone
        self.alone = self._out_of_reach(engine)
        self.no_ai = self.alone                 # it gives up the chase for now
        if self.alone and not was:
            self.pending = self.ai_dir = self.ai_path = None
            if self.hp < self.max_hp:
                engine.log.add("Goo nem fér át az ajtón, és a vízhez kúszik.", "boss")
        wet = level.is_water(self.x, self.y)
        if self.alone and not wet and not self.statuses.stunned:
            pool = self._pool(level)
            way = engine._chase_direction(self, *pool) if pool is not None else None
            if way is not None:
                self.moving = bool(self.move(level, way[0], way[1], dt))
        if not wet or self.hp >= self.max_hp:
            self.regen_timer = 0.0
            return
        # One step a second, never per frame and never while dry.
        self.regen_timer += dt
        if self.regen_timer >= self.GOO_REGEN_INTERVAL_SEC:
            self.regen_timer -= self.GOO_REGEN_INTERVAL_SEC
            healed = min(self.HEAL_ALONE if self.alone else self.HEAL, self.max_hp - self.hp)
            self.hp += healed
            engine.log.add(f"Goo regenerálódik (+{healed} HP).", "boss")
