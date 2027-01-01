"""Floor 20 - A Törp Király (SPD Dwarf King inspired).

* exactly 400 HP
* starts on his throne behind a shield: direct blows do nothing (grey HP bar)
  and he cannot attack.  The shield breaks when his first four royal ghouls
  have fallen or when Life Link damage drives him into the second phase.
* never more than four minions at once; a corpse that will rise again and a
  summon that is still being cast both count.
* Life Link: at most two living minions are tied to the king by a pink beam,
  and every blow of the hero against a linked minion wounds the king as well.
* every summon is telegraphed on its own tile for two seconds: bones hopping
  out of the ground (ghoul), poison-green lights (monk) or a black curse
  (warlock).  That includes the opening wave, which rises one by one.
* roster: 4 ghouls at once, 2.5 seconds after he has seen the hero -> 3 ghouls +
  monk, one every 7.5 s -> 2 ghouls + monk + warlock, one every 5 s -> in the
  last phase one every 4 s: half ghouls, 30% monks, 20% warlocks.
* Viscosity: what wounds him piles up, and he loses at most 3 HP a second.
* his blows come a third faster from the second phase on, below 50 HP 60%.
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
    MAX_MINIONS = 4
    MAX_LIFE_LINKS = 2
    OMEN_SECONDS = 2.0
    #: Seconds between two minions, by phase.
    SUMMON_INTERVALS = {2: 7.5, 3: 5.0, 4: 4.0}
    #: The bones of the four guards stir this long after he has seen the hero.
    OPENING_SECONDS = 0.5
    FINAL_ODDS = {"royal_ghoul": 50, "dwarf_monk": 30, "dwarf_warlock": 20}
    #: Viscosity: HP he loses a second at most; the rest waits its turn.
    BLEED_PER_SECOND = 3
    MINION_KEYS = ("dwarf_monk", "dwarf_warlock", "royal_ghoul")
    ROSTERS = {
        1: {"royal_ghoul": 4},
        2: {"dwarf_monk": 1, "royal_ghoul": 3},
        3: {"dwarf_monk": 1, "dwarf_warlock": 1, "royal_ghoul": 2},
    }
    SUMMON_NAMES = {"royal_ghoul": "csontok mozdulnak a földben",
                    "dwarf_monk": "méregzöld fények gyúlnak",
                    "dwarf_warlock": "fekete átok gomolyog"}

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
        self.summon_timer = self.OPENING_SECONDS
        self.owed = 0                       # damage taken, but not yet lost
        self._bleed_clock = 0.0
        # Telegraphed summons: {key, x, y, age, delay}, drawn by the renderer.
        self.summon_omens: list[dict] = []
        self.guards_summoned = 0
        self.court_called = False
        self._link_damage = False
        self.aura_timer = 3.0
        self.move_timer = 6.0
        self.phase_two_done = False
        self.phase_three_done = False
        self.phase_four_done = False
        # Throne shield; the first four royal ghouls are its guards.
        self.guards: list = []
        self.life_links: list = []
        self.throne_shielded = True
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
        return 0.0 if self.throne_shielded and not self._link_damage else 1.0

    def clamp_damage(self, amount: float) -> int:
        """While the throne shield stands, every direct hit is swallowed.

        No blow can skip a phase: it only adds to what he owes, and that is
        paid in small change (``take_damage``, ``_bleed``).
        """
        if self.summons_locked or not self.alive:
            return 0
        if self.throne_shielded and not self._link_damage:
            return 0
        return max(0, int(amount))

    def take_damage(self, amount: int) -> int:
        """Viscosity: the wound is his, but he bleeds slowly."""
        if not self.alive:
            return 0
        dealt = max(0, int(amount))
        self.owed = min(self.hp, self.owed + dealt)
        return dealt

    def _bleed(self, dt: float, engine) -> None:
        if self.owed <= 0:
            self._bleed_clock = 0.0
            return
        self._bleed_clock += dt
        if self._bleed_clock < 1.0:
            return
        self._bleed_clock -= 1.0
        loss = min(self.BLEED_PER_SECOND, self.owed, self.hp)
        self.owed -= loss
        super().take_damage(loss)
        engine.add_floating(self.x, self.y - 46, f"-{loss}", (206, 70, 96))
        if not self.alive:
            self.owed = 0
            engine._on_death(self, engine.player)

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

    # --- minions ---------------------------------------------------------
    def _minions(self, engine) -> list:
        return [e for e in engine.level.entities
                if e.alive and getattr(e, "template_key", "") in self.MINION_KEYS]

    def _minion_counts(self, engine) -> dict[str, int]:
        """Living, rising and still-forming minions by kind."""
        counts = dict.fromkeys(self.MINION_KEYS, 0)
        for minion in self._minions(engine):
            counts[minion.template_key] += 1
        for corpse in getattr(engine.level, "corpses", ()):
            if getattr(corpse, "monster_key", "") in counts:
                counts[corpse.monster_key] += 1
        for omen in self.summon_omens:
            counts[omen["key"]] += 1
        return counts

    def _next_minion(self, engine) -> str | None:
        """Which kind to call now, or ``None`` while the court is complete."""
        counts = self._minion_counts(engine)
        if sum(counts.values()) >= self.MAX_MINIONS:
            return None
        if self.throne_shielded and self.guards_summoned >= self.GUARD_COUNT:
            return None
        if self.phase >= 4:
            kinds = tuple(self.FINAL_ODDS)
            return engine.rng.choices(kinds, [self.FINAL_ODDS[kind] for kind in kinds])[0]
        for key in self.MINION_KEYS:
            if counts[key] < self.ROSTERS[self.phase].get(key, 0):
                return key
        return None

    def _begin_summon(self, engine, key: str) -> dict | None:
        """Mark a tile; the minion climbs out when the omen has run its time."""
        if not self.alive or self.summons_locked:
            self.minion_spawns_blocked += 1
            return None
        spot = None
        for _ in range(30):
            angle = engine.rng.uniform(0.0, math.tau)
            reach = engine.rng.uniform(1.8, 4.2) * TILE
            px = (int((self.x + math.cos(angle) * reach) // TILE) + 0.5) * TILE
            py = (int((self.y + math.sin(angle) * reach) // TILE) + 0.5) * TILE
            if not engine.level.can_stand(px, py, 11):
                continue
            if any(math.hypot(o["x"] - px, o["y"] - py) < TILE
                   for o in self.summon_omens):
                continue
            if any(e.alive and math.hypot(e.x - px, e.y - py) < 24.0
                   for e in engine.level.entities):
                continue
            spot = (px, py)
            break
        if spot is None:
            return None
        omen = {"key": key, "x": spot[0], "y": spot[1], "age": 0.0,
                "delay": self.OMEN_SECONDS}
        self.summon_omens.append(omen)
        engine.log.add(f"Törp Király: {self.SUMMON_NAMES[key]}.", "boss")
        return omen

    def _update_summons(self, dt: float, engine) -> None:
        for omen in list(self.summon_omens):
            omen["age"] += dt
            if omen["age"] < omen["delay"]:
                continue
            self.summon_omens.remove(omen)
            minion = engine.spawn_monster(omen["key"], omen["x"], omen["y"],
                                          force_in_fov=True, validate_fov=False)
            if minion is None:
                continue
            # The court always knows where the intruder is.
            minion.aggro = True
            minion.provoked = True
            if self.throne_shielded:
                self.guards.append(minion)
                self.guards_summoned += 1
        self.summon_timer -= dt
        if self.summon_timer > 0.0:
            return
        if self.throne_shielded:
            # The guards climb out together; a full hall is tried again soon.
            while self.guards_summoned + len(self.summon_omens) < self.GUARD_COUNT \
                    and self._begin_summon(engine, "royal_ghoul") is not None:
                pass
            self.summon_timer = 0.5
            return
        key = self._next_minion(engine)
        if key is None or self._begin_summon(engine, key) is None:
            self.summon_timer = 0.5
            return
        self.summon_timer = self.SUMMON_INTERVALS.get(self.phase, 7.5)

    # --- Life Link -------------------------------------------------------
    def _update_life_links(self, engine) -> None:
        """Keep the beams on up to two living minions."""
        minions = self._minions(engine)
        links = [m for m in self.life_links if m in minions]
        for minion in minions:
            if len(links) >= self.MAX_LIFE_LINKS:
                break
            if minion not in links:
                links.append(minion)
        self.life_links = links

    def on_minion_damaged(self, engine, minion, dealt: int, source) -> None:
        """The hero wounded a linked minion: the king bleeds with it."""
        if dealt <= 0 or not self.alive or minion not in self.life_links \
                or getattr(source, "team", "enemy") == self.team:
            return
        self._link_damage = True
        try:
            shared = engine.apply_damage(self, dealt, "necrotic", source, show=False)
        finally:
            self._link_damage = False
        if shared > 0:
            engine.add_floating(self.x, self.y - 34, f"-{shared}", (236, 110, 210))
            engine.log.add(f"Life Link: a Törp Király is sérül ({shared}).", "boss")

    def phase_label(self) -> str:
        label = (f"Trón-pajzs · {self.guards_left()}/4 őr" if self.throne_shielded
                 else f"{self.phase}. fázis")
        return label + (f" · felgyűlt sebzés: {self.owed}" if self.owed > 0 else "")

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

    def guards_left(self) -> int:
        """Guards still to beat before the throne shield breaks."""
        return self.GUARD_COUNT - self.guards_summoned + len(self.guards)

    def _break_throne_shield(self, engine) -> None:
        self.throne_shielded = False
        self.no_attack = False
        self.immobile = False
        self.guards = []
        engine.log.add("A trón pajzsa összetört - a király sebezhető!", "boss")
        engine.add_floating(self.x, self.y - 40, "A KIRÁLY SEBEZHETŐ!",
                            (236, 196, 110))
        if hasattr(engine, "add_burst"):
            engine.add_burst(self.x, self.y, (236, 110, 210), life=1.0,
                             radius=3.0)

    def _enter_phase(self, engine, phase: int) -> None:
        self.phase = phase
        if not self.alive or self.summons_locked:
            return
        if self.throne_shielded:
            self._break_throne_shield(engine)
        self.summon_timer = min(self.summon_timer, 1.0)
        if phase == 2:
            engine.log.add("Törp Király 2. fázis: szerzetest hív.", "boss")
            self.speed = 2.7
        elif phase == 3:
            engine.log.add("Törp Király 3. fázis: aura, szerzetes és varázsló.",
                           "boss")
            self.speed = 3.0
        elif phase == 4:
            engine.log.add("Törp Király 4. fázis!", "boss")
            self.speed = 3.35
            if self.attack is not None:
                self.attack = dataclasses.replace(self._plain or self.attack, dice=Dice(2, 10, 5))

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

        self._bleed(dt, engine)
        if not self.alive or self.summons_locked:
            return
        for threshold, phase in self.PHASES:
            if self.phase < phase and self.hp <= self.max_hp * threshold:
                self._enter_phase(engine, phase)
                break
        self.keep_pace()

        # The court gathers only once the king has seen the hero.
        if not self.court_called:
            if self.throne_shielded and not self.sees_player(engine):
                return
            self.court_called = True
        self._update_summons(dt, engine)
        self._update_life_links(engine)

        if self.throne_shielded:
            self.guards = [g for g in self.guards if getattr(g, "alive", False)
                           and g in engine.level.entities]
            if self.guards_left() > 0:
                return
            self._break_throne_shield(engine)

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
        from game.core import crown_powers
        if getattr(engine, "level", None) is not None and hasattr(engine.level, "drop_item"):
            spot = crown_powers.drop(engine.level, self.x, self.y)
            engine.log.add("A Törp Király koronája csörögve gördül a kőre.", "boss")
            engine.add_floating(spot[0], spot[1] - 26, "A KIRÁLY KORONÁJA", (250, 212, 104))
        self.life_links = []
        self.summon_omens = []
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
