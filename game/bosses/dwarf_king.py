"""Floor 20 - A Törp Király (SPD Dwarf King inspired).

* exactly 400 HP
* starts on his throne behind a Life Link shield: invulnerable (grey HP bar),
  cannot attack, and pink necromancer-like Life Link beams tie him to his
  four royal guards.  The beams vanish the moment a guard dies or the king
  changes phase; when all four guards fall the shield breaks and he becomes
  vulnerable (red HP bar) again.
* four phases, each one faster and more aggressive than the last
* royal ghouls rise from their corpses (the engine handles the revival)
* from the third phase on the king moves around his arena and the floor
  carries a creeping necrotic aura
"""

from __future__ import annotations

import dataclasses
import math

from game.bosses.base import Boss
from game.config import TILE
from game.core.dice_and_rules import Dice


class DwarfKing(Boss):
    boss_key = "dwarf_king"
    MAX_HP = 400
    GUARD_COUNT = 4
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
            xp=20,
            traits=("humanoid", "royal"),
        )
        self.summon_timer = 5.0
        self.aura_timer = 3.0
        self.move_timer = 6.0
        self.phase_two_done = False
        self.phase_three_done = False
        self.phase_four_done = False
        # Throne shield + Life Link to the four royal guards.
        self.guards: list = []
        self.life_links: list = []
        self.throne_shielded = True
        self._guards_raised = False
        self.no_attack = True
        self.immobile = True
        # Throne lock: while the shield is active the king is pinned to the
        # exact throne position recorded on setup (no move/chase/step off).
        self.throne_pos: tuple[float, float] | None = None
        self.throne_tile: tuple[int, int] | None = None
        self.throne_lock_violations = 0
        # Post-death summon lock: once dead every minion timer, corpse and
        # spawn request is hard-blocked (zero post-death royal ghouls).
        self.summons_locked = False
        self.corpses_cancelled = 0
        self.minion_spawns_blocked = 0

    # ------------------------------------------------------------------
    @property
    def shielded(self) -> bool:
        return self.throne_shielded

    def damage_multiplier(self) -> float:
        return 0.0 if self.throne_shielded else 1.0

    def clamp_damage(self, amount: float) -> int:
        """Stop every hit exactly on the next phase threshold.

        This is what makes God Mode (and any huge blow) walk through the
        75 / 50 / 25 % phase breakpoints instead of killing the king in one
        hit. While the throne shield stands, every hit is swallowed.
        """
        if self.throne_shielded or self.summons_locked or not self.alive:
            return 0
        if amount <= 0:
            return 0
        for ratio, phase in self.PHASES:
            if self.phase < phase:
                threshold = int(self.max_hp * ratio)
                if self.hp > threshold:
                    return max(0, min(int(amount), self.hp - threshold))
                return 0
        return int(amount)

    def _pin_to_throne(self) -> None:
        """Hard-lock the shielded king onto his throne tile."""
        if self.throne_pos is not None:
            if (abs(self.x - self.throne_pos[0]) > 1e-6
                    or abs(self.y - self.throne_pos[1]) > 1e-6):
                self.throne_lock_violations += 1
                self.x, self.y = self.throne_pos
        self.immobile = True
        self.no_attack = True
        self.pending = None
        self.ai_dir = None
        self.moving = False

    def move(self, level, dx: float, dy: float, dt: float) -> bool:
        """A shielded king never moves, chases or steps off the throne."""
        if self.throne_shielded:
            self._pin_to_throne()
            return False
        if self.summons_locked and not self.alive:
            return False
        return super().move(level, dx, dy, dt)

    def _spawn_minion(self, engine, radius: float):
        """Summon one royal ghoul unless the king is dead/locked."""
        if not self.alive or self.summons_locked:
            self.minion_spawns_blocked += 1
            return None
        return engine.spawn_near("royal_ghoul", self.x, self.y, radius,
                                 force_in_fov=True)

    def phase_label(self) -> str:
        if self.throne_shielded:
            return f"Trón-pajzs · {len(self.life_links)}/4 őr"
        return f"{self.phase}. fázis"

    def setup(self, engine) -> None:
        super().setup(engine)
        # Record the exact throne element the king spawned on. The floor 20
        # generator puts the boss and the throne on the same tile.
        self.throne_pos = (float(self.x), float(self.y))
        tile = (int(self.x // TILE), int(self.y // TILE))
        self.throne_tile = tile
        level = getattr(engine, "level", None)
        level_throne = getattr(level, "throne", None) if level is not None else None
        if level_throne is not None and tuple(level_throne) != tile:
            # Always trust the level's throne element: pin the king onto it.
            self.throne_tile = tuple(level_throne)
            self.throne_pos = ((level_throne[0] + 0.5) * TILE,
                               (level_throne[1] + 0.5) * TILE)
            self.x, self.y = self.throne_pos
        log = getattr(engine, "log", None)
        if log is not None:
            log.add(f"[boss] Törp Király trónzár: ({self.throne_tile[0]}, "
                    f"{self.throne_tile[1]}) - pajzs alatt mozdulatlan.", "boss")
        self._raise_guards(engine)

    def _raise_guards(self, engine) -> None:
        if self._guards_raised or not self.alive or self.summons_locked:
            return
        self._guards_raised = True
        guards = []
        # Spread the four royal ghouls on a ring around the throne so the
        # pink Life Link beams read as real rays instead of one bright knot.
        spawn_monster = getattr(engine, "spawn_monster", None)
        level = getattr(engine, "level", None)
        can_stand = getattr(level, "can_stand", None)
        targets = []
        if callable(spawn_monster) and callable(can_stand):
            king_tx = int(self.x // TILE)
            king_ty = int(self.y // TILE)
            for ox, oy in ((2, 0), (-2, 0), (0, 2), (0, -2),
                           (2, 2), (-2, 2), (2, -2), (-2, -2),
                           (3, 0), (-3, 0), (0, 3), (0, -3)):
                px, py = (king_tx + ox + 0.5) * TILE, (king_ty + oy + 0.5) * TILE
                if can_stand(px, py, 11):
                    targets.append((px, py))
                    if len(targets) >= self.GUARD_COUNT:
                        break
        for index in range(self.GUARD_COUNT):
            if index < len(targets):
                guard = spawn_monster("royal_ghoul", *targets[index])
            else:
                guard = engine.spawn_near("royal_ghoul", self.x, self.y, 3.5,
                                          force_in_fov=True)
            if guard is None:
                continue
            guard.life_linked = True
            guards.append(guard)
        self.guards = guards
        self.life_links = list(guards)
        if guards:
            engine.log.add("Törp Király a trónon - 4 őr, Life Link, sebezhetetlen.",
                           "boss")

    def _break_throne_shield(self, engine) -> None:
        self.throne_shielded = False
        self.no_attack = False
        self.immobile = False
        self.life_links = []
        engine.log.add("Négy őr elesett - a király sebezhető!", "boss")
        engine.add_floating(self.x, self.y - 40, "A KIRÁLY SEBEZHETŐ!",
                            (236, 196, 110))
        if hasattr(engine, "add_burst"):
            engine.add_burst(self.x, self.y, (236, 110, 210), life=1.0,
                             radius=3.0)

    def _ghouls(self, engine) -> list:
        return [e for e in engine.level.entities
                if e.alive and getattr(e, "template_key", "") in ("royal_ghoul",
                                                                  "ghoul_dwarf")]

    def _enter_phase(self, engine, phase: int) -> None:
        self.phase = phase
        # Phase change immediately clears every Life Link beam.
        self.life_links = []
        if not self.alive or self.summons_locked:
            return
        if phase == 2:
            engine.log.add("Törp Király 2. fázis.", "boss")
            for _ in range(2):
                self._spawn_minion(engine, 3.5)
            self.speed = 2.7
        elif phase == 3:
            engine.log.add("Törp Király 3. fázis: aura.",
                           "boss")
            for _ in range(3):
                self._spawn_minion(engine, 4.0)
            self.speed = 3.0
            if self.attack is not None:
                self.attack = dataclasses.replace(self.attack, cooldown=1.05)
        elif phase == 4:
            engine.log.add("Törp Király 4. fázis!", "boss")
            for _ in range(4):
                self._spawn_minion(engine, 4.5)
            self.speed = 3.35
            if self.attack is not None:
                self.attack = dataclasses.replace(self.attack, dice=Dice(2, 10, 5),
                                                  cooldown=0.9, windup=0.32)

    def update_boss(self, dt: float, engine) -> None:
        super().update_boss(dt, engine)
        if not self.alive:
            self._pin_to_throne() if self.throne_shielded else None
            return
        if self.summons_locked:
            return

        # Throne lock: while the shield stands the king stays rooted on the
        # exact throne coordinates (no movement, chasing or stepping off).
        if self.throne_shielded:
            self._pin_to_throne()

        phase_before = self.phase
        for threshold, phase in self.PHASES:
            if self.phase < phase and self.hp <= self.max_hp * threshold:
                self._enter_phase(engine, phase)
                break

        # Throne shield: prune dead guards at once and rebuild the Life Link
        # list from the living ones.  A phase change above cleared the beams
        # for this tick; while the shield stands the beams stay on the dead
        # guard's removal the moment it falls.
        if self.throne_shielded:
            self.guards = [g for g in self.guards
                           if getattr(g, "alive", False)
                           and g in engine.level.entities]
            if self.phase == phase_before:
                self.life_links = list(self.guards)
            else:
                self.life_links = []
            if not self.guards:
                self._break_throne_shield(engine)
            else:
                return

        # Continually raises the dead, but the living ghouls stay capped.
        limit = 4 + self.phase
        self.summon_timer -= dt
        if self.summon_timer <= 0:
            self.summon_timer = max(4.0, 8.0 - self.phase)
            if len(self._ghouls(engine)) < limit:
                self._spawn_minion(engine, 4.0)
                engine.log.add("Törp Király: új ghoul.", "boss")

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
        # A shielded king never charges, chases or leaves the throne.
        if not self.alive or self.summons_locked or self.throne_shielded:
            self._pin_to_throne()
            return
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
        engine.log.add("Törp Király rád tör!",
                       "boss")

    def on_death(self, engine) -> None:
        self.life_links = []
        # Post-death summon lock: cancel every timer, corpse revival and
        # spawn request. No royal ghoul may appear after the king falls.
        self.summons_locked = True
        self.summon_timer = math.inf
        self.aura_timer = math.inf
        self.move_timer = math.inf
        removed = 0
        level = getattr(engine, "level", None)
        if level is not None and hasattr(level, "corpses"):
            kept = []
            for corpse in list(level.corpses):
                if getattr(corpse, "monster_key", "") in ("royal_ghoul", "ghoul_dwarf"):
                    removed += 1
                else:
                    kept.append(corpse)
            level.corpses[:] = kept
        self.corpses_cancelled = removed
        log = getattr(engine, "log", None)
        if log is not None:
            log.add(f"[boss] Törp Király halott: idézés zárva (0 új ghoul, "
                    f"{removed} ghoul-tetem törölve).", "boss")
        # Angled half-side gate-sinking cutscene: the northern dwarven gate
        # (the doorway toward the stairs) sinks into the floor.
        gate_tile = getattr(level, "dwarf_gate_tile", None) if level is not None else None
        begin = getattr(level, "begin_gate_cutscene", None) if level is not None else None
        if gate_tile is not None and callable(begin):
            level.boss_gate_tiles = [tuple(gate_tile)]
            level.exit_locked = True
            level.boss_defeated = False
            level.throne_shielded = False
            cutscene = begin()
            if cutscene is not None:
                engine.boss_cutscene = {
                    "kind": "gate_sink", "active": True,
                    "timer": 0.0, "duration": float(cutscene["duration"]),
                    "gate_count": 1, "all_gates_sunk": False, "done": False,
                }
                if log is not None:
                    log.add("Törp Király kapuja süllyed - féloldalas, szögletes "
                            "kamerával.", "boss")
