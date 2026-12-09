"""Floor 15 - DM-300, a Bányaóriás (SPD DM-300 inspired).

The fight is built around four energy crystals:

* all four are visible from the first second, but only the *active* one (the
  next in line) can be damaged; the others and DM-300 itself take exactly 0
  damage until it shatters (the minimap marks the active crystal),
* every broken crystal raises the phase: the machine slams faster and covers
  more of the arena,
* the ground attacks are many small, clearly telegraphed circles instead of a
  couple of huge ones, each followed by a dust ring, and a hit stuns the hero
  for 2-5 seconds (Space still pauses the game while stunned).
"""

from __future__ import annotations

import math

from game.bosses.base import Boss
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle, Monster


class Crystal(Monster):
    """One of DM-300's four energy crystals.

    Only the active crystal is vulnerable.  A shielded crystal reports a 0.0
    damage multiplier, so every hit is swallowed with an "IMMUN" float instead
    of chipping it down out of order.
    """

    def __init__(self, x: float, y: float, index: int = 0, floor: int = 15) -> None:
        super().__init__(
            x, y,
            name=f"DM-300 kristály ({index + 1}/4)",
            team="enemy",
            max_hp=70,
            ac=5,
            thac0=20,
            speed=0.0,
            radius=12,
            color=(126, 224, 244),
            sprite="crystal",
            xp=90,
            level=15,
            aggro_range=0.0,
            preferred_range=0.0,
            ai_kind="stationary",
            traits=("construct", "crystal"),
        )
        self.attack = None
        self.no_ai = True
        self.index = index
        self.shielded = True
        self.base_color = (126, 224, 244)

    def damage_multiplier(self) -> float:
        return 0.0 if self.shielded else 1.0


class DM300(Boss):
    boss_key = "dm300"

    def __init__(self, x: float, y: float, floor: int = 15) -> None:
        super().__init__(
            x, y,
            name="DM-300, a Bányaóriás",
            sprite="dm300",
            max_hp=450,
            ac=0,
            thac0=13,
            dice=Dice(2, 8, 3),
            reach=2.1,
            windup=0.55,
            cooldown=1.5,
            speed=1.7,
            radius=20,
            color=(150, 160, 170),
            # Proportional: a heavy machine, but not a screen-filling giant.
            scale=1.35,
            xp=1200,
            traits=("construct",),
        )
        self.crystals: list[Crystal] = []
        self.crystal_index = 0
        self.crystals_broken = False
        self.slam_timer = 2.4
        self.shield_logged_down = False
        self.broken_count = 0
        self.last_phase = 1
        # A stun may not chain forever: after a successful stun the next few
        # seconds only damage, they never re-stun the hero.
        self.stun_lockout = 0.0

    # ------------------------------------------------------------------
    @property
    def shielded(self) -> bool:
        return bool(self.crystals)

    def damage_multiplier(self) -> float:
        # The core is untouchable until the last crystal is gone.
        return 0.0 if self.shielded else 1.0

    def phase_label(self) -> str:
        if self.shielded:
            return f"{self.broken_count}/4 kristály összetörve"
        return "Kristályok nélkül - sebezhető!"

    def _spawn_crystals(self, engine) -> None:
        center_x, center_y = self.x, self.y
        radius = 4.2 * 32
        for index in range(4):
            angle = math.tau * index / 4 + math.pi / 4
            px = center_x + math.cos(angle) * radius
            py = center_y + math.sin(angle) * radius
            px, py = engine.level.nearest_walkable(px, py, rng=engine.rng)
            crystal = Crystal(px, py, index, engine.level.floor)
            crystal.uid = engine.level.next_uid
            engine.level.next_uid += 1
            engine.spawn_entity(crystal)
            self.crystals.append(crystal)
        self._sync_crystals(engine, announce=False)
        engine.log.add("DM-300 négy energiakristályt emel ki a padlóból. "
                       "Csak az aktív, világító kristály sebezhető!", "boss")

    def _sync_crystals(self, engine, announce: bool = True) -> None:
        """Only the first living crystal may be damaged; the rest are immune."""
        for index, crystal in enumerate(self.crystals):
            crystal.shielded = index != 0
            crystal.color = (150, 244, 255) if index == 0 else (86, 138, 156)
            crystal.name = f"DM-300 kristály ({self.broken_count + index + 1}/4)"
        if self.crystals and announce:
            engine.log.add(f"A következő kristály világít: {self.crystals[0].name}. "
                           "A többi és DM-300 maga sebezhetetlen.", "boss")
            engine.add_floating(self.crystals[0].x, self.crystals[0].y - 32,
                                "AKTÍV KRISTÁLY", (150, 244, 255))

    def setup(self, engine) -> None:
        super().setup(engine)
        self._spawn_crystals(engine)

    def _slam(self, engine) -> None:
        """Many small, readable ground slams instead of two huge circles."""
        player = engine.player
        stun_allowed = self.stun_lockout <= 0.0
        count = 4 + min(3, self.broken_count)          # 4 -> 7 small circles
        spread = 3.1 * 32
        points: list[tuple[float, float]] = []
        for index in range(count):
            angle = math.tau * index / count + engine.rng.uniform(-0.25, 0.25)
            distance = engine.rng.uniform(0.35, 1.0) * spread
            px = player.x + math.cos(angle) * distance
            py = player.y + math.sin(angle) * distance
            spot = engine.level.snap_to_floor(px, py, 8)
            points.append(spot if spot is not None else (player.x, player.y))
        # One extra circle right under the hero: standing still is never safe.
        points.append((player.x, player.y))
        for px, py in points:
            engine.spawn_circle(
                px, py, 1.15, engine.rng.uniform(1.05, 1.35),
                Dice(2, 6, 2), self,
                label="DM-300 omlása", color=(212, 176, 96),
                damage_type="physical",
                status_key="stun" if stun_allowed else None,
                status_duration=engine.rng.uniform(2.0, 5.0),
                status_guaranteed=True, save_dc=13, save_stat="DEX",
            )
            engine.spawn_quake(px, py, radius=1.3, life=0.55)
        if stun_allowed:
            self.stun_lockout = 6.0
            engine.log.add(f"DM-300 a földbe csap - {len(points)} kis omlásgóc! "
                           "Lépj ki a körökből; találatnál 2-5 mp kábultság.", "boss")
        else:
            engine.log.add(f"DM-300 újabb omlást zúdít - {len(points)} góc, "
                           "de a kábultság elleni védelem még tart.", "boss")

    def update_boss(self, dt: float, engine) -> None:
        super().update_boss(dt, engine)
        if not self.alive:
            return
        self.stun_lockout = max(0.0, self.stun_lockout - dt)
        player = engine.player

        alive = [crystal for crystal in self.crystals if crystal.alive]
        if len(alive) != len(self.crystals):
            destroyed = len(self.crystals) - len(alive)
            self.crystals = alive
            self.broken_count = min(4, self.broken_count + destroyed)
            engine.log.add(f"Kristály összetört ({self.broken_count}/4).", "boss")
            if self.crystals:
                self._sync_crystals(engine)
                self.phase = 1 + self.broken_count
                engine.add_burst(self.crystals[0].x, self.crystals[0].y,
                                 (150, 244, 255), life=0.8, radius=2.0)
            elif not self.crystals_broken:
                self.crystals_broken = True
                self.phase = 4
                engine.log.add("Minden kristály elhallgatott - DM-300 páncélja "
                               "leszakad, most sebezhető!", "boss")
                engine.add_burst(self.x, self.y, (255, 226, 140), life=1.4,
                                 radius=4.0)
                self.shield_logged_down = True

        # The machine only slams what it can see: no attacks through walls or
        # from across the arena.  Crystal bookkeeping above still runs even
        # when the hero is out of sight.
        if player is not None and not self.sees_player(engine):
            return

        self.slam_timer -= dt
        if self.slam_timer <= 0:
            interval = max(1.9, 3.5 - 0.32 * self.broken_count)
            self.slam_timer = interval * engine.rng.uniform(0.90, 1.15)
            self._slam(engine)

    def on_death(self, engine) -> None:
        for crystal in self.crystals:
            crystal.alive = False
            crystal.hp = 0
        self.crystals = []
        engine.log.add("DM-300 leáll, a kristályok fénye kialszik.", "boss")
