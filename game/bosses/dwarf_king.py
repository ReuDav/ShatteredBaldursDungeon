"""Floor 20 - A Törp Király (SPD Dwarf King inspired).

* exactly 400 HP
* four phases, each one faster and more aggressive than the last
* royal ghouls rise from their corpses (the engine handles the revival)
* from the third phase on the king moves around his arena and the floor
  carries a creeping necrotic aura
"""

from __future__ import annotations

import dataclasses

from game.bosses.base import Boss
from game.core.dice_and_rules import Dice


class DwarfKing(Boss):
    boss_key = "dwarf_king"
    MAX_HP = 400
    # (health fraction, phase number) - crossed once, in order.
    PHASES = ((0.75, 2), (0.50, 3), (0.25, 4))

    def __init__(self, x: float, y: float, floor: int = 20) -> None:
        super().__init__(
            x, y,
            name="A Törp Király",
            sprite="dwarf_king",
            max_hp=self.MAX_HP,
            ac=-2,
            thac0=12,
            dice=Dice(2, 8, 4),
            reach=1.9,
            windup=0.4,
            cooldown=1.2,
            speed=2.5,
            radius=17,
            color=(190, 150, 70),
            scale=1.6,
            xp=1500,
            traits=("humanoid", "royal"),
        )
        self.summon_timer = 5.0
        self.aura_timer = 3.0
        self.move_timer = 6.0
        self.phase_two_done = False
        self.phase_three_done = False
        self.phase_four_done = False

    # ------------------------------------------------------------------
    def _ghouls(self, engine) -> list:
        return [e for e in engine.level.entities
                if e.alive and getattr(e, "template_key", "") in ("royal_ghoul",
                                                                  "ghoul_dwarf")]

    def _enter_phase(self, engine, phase: int) -> None:
        self.phase = phase
        if phase == 2:
            engine.log.add("A Törp Király 2. fázisba lép: a királyi őrség "
                           "kardjai megmozdulnak.", "boss")
            for _ in range(2):
                engine.spawn_near("royal_ghoul", self.x, self.y, 3.5)
            self.speed = 2.7
        elif phase == 3:
            engine.log.add("A Törp Király 3. fázisba lép: szentségtelen aura "
                           "terjeng a trón körül, és a király elindul.",
                           "boss")
            for _ in range(3):
                engine.spawn_near("royal_ghoul", self.x, self.y, 4.0)
            self.speed = 3.0
            if self.attack is not None:
                self.attack = dataclasses.replace(self.attack, cooldown=1.05)
        elif phase == 4:
            engine.log.add("A Törp Király 4. fázisba lép: a korona megreped, "
                           "a király minden erejét beveti!", "boss")
            for _ in range(4):
                engine.spawn_near("royal_ghoul", self.x, self.y, 4.5)
            self.speed = 3.35
            if self.attack is not None:
                self.attack = dataclasses.replace(self.attack, dice=Dice(2, 10, 5),
                                                  cooldown=0.9, windup=0.32)

    def update_boss(self, dt: float, engine) -> None:
        super().update_boss(dt, engine)
        if not self.alive:
            return

        for threshold, phase in self.PHASES:
            if self.phase < phase and self.hp <= self.max_hp * threshold:
                self._enter_phase(engine, phase)
                break

        # Continually raises the dead, but the living ghouls stay capped.
        limit = 4 + self.phase
        self.summon_timer -= dt
        if self.summon_timer <= 0:
            self.summon_timer = max(4.0, 8.0 - self.phase)
            if len(self._ghouls(engine)) < limit:
                engine.spawn_near("royal_ghoul", self.x, self.y, 4.0)
                engine.log.add("A Törp Király egy újabb ghoul törpöt idéz!", "boss")

        # Phase 3+: arena movement.  The king closes distance with a short
        # royal charge and leaves a shockwave where he lands.
        if self.phase >= 3:
            self.move_timer -= dt
            if self.move_timer <= 0:
                self.move_timer = max(4.0, 6.5 - self.phase * 0.7)
                self._royal_charge(engine)

        # Phase 3+: creeping necrotic aura around the king.
        if self.phase >= 3:
            self.aura_timer -= dt
            if self.aura_timer <= 0:
                self.aura_timer = max(2.0, 3.4 - self.phase * 0.25)
                engine.add_hazard(self.x, self.y, 2.6, 3.2, 5.0, "necrotic",
                                  "boss_environment", (120, 70, 140),
                                  status_key="weaken")

        # Phase 4: the crown itself lashes out with a telegraphed shockwave.
        if self.phase >= 4:
            self.aura_timer = min(self.aura_timer, 2.5)

    def _royal_charge(self, engine) -> None:
        player = engine.player
        if player is None or not self.sees_player(engine):
            return
        dx, dy = player.x - self.x, player.y - self.y
        length = (dx * dx + dy * dy) ** 0.5 or 1.0
        distance = min(length, 3.4 * 32)
        target_x = self.x + dx / length * distance
        target_y = self.y + dy / length * distance
        spot = engine.level.snap_to_floor(target_x, target_y, self.radius)
        if spot is not None:
            engine.spawn_circle(self.x, self.y, 1.4, 0.25, Dice(1, 4), self,
                                label="A Törp Király kirobbanása",
                                color=(210, 170, 90), save_dc=None)
            self.x, self.y = spot
            engine.add_floating(self.x, self.y - 30, "KIRÁLYI ROHAM",
                                (236, 196, 110))
        engine.spawn_circle(
            self.x, self.y, 2.2, 1.0, Dice(2, 8, 3), self,
            label="A Törp Király földrengése", color=(200, 156, 82),
            damage_type="physical", status_key="stun", save_dc=15, save_stat="DEX",
        )
        engine.log.add("A Törp Király ráront a teremre - a föld megremeg!",
                       "boss")
