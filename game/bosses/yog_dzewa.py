"""Floor 26 - Yog-Dzewa, a Mélység Szeme.

The eye sits in the middle of the arena and fires telegraphed laser beams that
cover can block.  At 75 / 50 / 25 / 15 % HP it grows a Fist with its own attack
pattern.  While *any* fist lives the eye takes only 15% damage; killing the
fists opens the vulnerability window.
"""

from __future__ import annotations

import math

from game.bosses.base import Boss
from game.config import YOG_HITBOX_RADIUS, YOG_MODEL_SCALE
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle, Monster


class YogFist(Monster):
    fist_key = "fist"
    display_name = "Ököl"
    max_hp = 220
    ac = 3
    speed = 2.2
    radius = 15
    color = (170, 120, 190)
    dice = Dice(2, 8, 3)
    damage_type = "physical"
    status_key = None
    attack_range = 1.7
    ranged = False
    ai_kind = "melee"
    preferred_range = 1.5

    def __init__(self, x: float, y: float, floor: int = 26, owner=None) -> None:
        style = AttackStyle(
            name=f"{self.display_name} csapása",
            dice=self.dice,
            windup=0.35,
            cooldown=1.2,
            reach=self.attack_range,
            ranged=self.ranged,
            projectile_speed=420.0 if self.ranged else 0.0,
            damage_type=self.damage_type,
            status_key=self.status_key,
            color=self.color,
        )
        super().__init__(
            x, y,
            name=self.display_name,
            team="enemy",
            max_hp=self.max_hp,
            ac=self.ac,
            thac0=13,
            speed=self.speed,
            radius=self.radius,
            color=self.color,
            sprite=self.fist_key,
            xp=12,
            level=26,
            attack=style,
            scale=1.5,
            aggro_range=16.0,
            preferred_range=self.preferred_range,
            ai_kind=self.ai_kind,
            traits=("fist", "demon"),
        )
        self.owner = owner
        self.pattern_timer = 3.0

    def update_boss(self, dt: float, engine) -> None:
        if not self.alive:
            return
        self.pattern_timer -= dt
        if self.pattern_timer <= 0:
            self.pattern_timer = self.pattern_interval()
            self.pattern(engine)

    def pattern_interval(self) -> float:
        return 5.0

    def pattern(self, engine) -> None:
        pass


class FistOfEarth(YogFist):
    fist_key = "fist_earth"
    display_name = "Föld Ökle"
    max_hp = 240
    ac = 3
    speed = 1.8
    color = (150, 120, 80)
    dice = Dice(2, 8, 4)
    attack_range = 1.9

    def pattern_interval(self) -> float:
        return 4.5

    def pattern(self, engine) -> None:
        player = engine.player
        engine.spawn_circle(
            player.x, player.y, 2.0, 1.2, Dice(2, 8, 3), self,
            label="Föld Ökle: földrengés", color=(170, 130, 80),
            damage_type="physical", status_key="root",
            save_dc=15, save_stat="DEX",
        )
        engine.log.add("A Föld Ökle a talajba csap - gyökerezés jön!", "boss")


class FistOfFire(YogFist):
    fist_key = "fist_fire"
    display_name = "Tűz Ökle"
    max_hp = 190
    ac = 5
    speed = 2.6
    color = (220, 110, 50)
    dice = Dice(2, 6, 3)
    damage_type = "fire"
    status_key = "burn"
    attack_range = 8.0
    ranged = True
    ai_kind = "ranged"
    preferred_range = 4.5

    def pattern_interval(self) -> float:
        return 3.5

    def pattern(self, engine) -> None:
        engine.add_hazard(self.x, self.y, 1.8, 6.0, 8.0, "fire", "boss_environment",
                          (220, 100, 40), status_key="burn")
        engine.log.add("A Tűz Ökle lávanyomot hagy maga után!", "boss")


class FistOfDarkness(YogFist):
    fist_key = "fist_dark"
    display_name = "Sötétség Ökle"
    max_hp = 200
    ac = 4
    speed = 2.8
    color = (130, 90, 190)
    dice = Dice(2, 6, 2)
    damage_type = "necrotic"
    status_key = "blind"
    attack_range = 9.0
    ranged = True
    ai_kind = "ranged"
    preferred_range = 5.0

    def pattern_interval(self) -> float:
        return 5.0

    def pattern(self, engine) -> None:
        player = engine.player
        engine.spawn_circle(
            player.x, player.y, 2.6, 1.1, Dice(2, 6, 2), self,
            label="Sötétség Ökle: árnyékrobbanás", color=(140, 90, 200),
            damage_type="necrotic", status_key="blind", save_dc=15, save_stat="WIS",
        )
        engine.log.add("A Sötétség Ökle árnyékot lövel - vakság fenyeget!", "boss")


class FistOfHunger(YogFist):
    fist_key = "fist_hunger"
    display_name = "Éhség Ökle"
    max_hp = 260
    ac = 4
    speed = 2.4
    color = (180, 70, 90)
    dice = Dice(2, 6, 4)
    status_key = "weaken"

    def pattern_interval(self) -> float:
        return 6.0

    def pattern(self, engine) -> None:
        engine.spawn_near("yog_spawn", self.x, self.y, 2.5)
        if self.hp < self.max_hp:
            healed = min(10, self.max_hp - self.hp)
            self.hp += healed
            engine.log.add(f"Az Éhség Ökle felszívja a mélység erejét (+{healed} HP).", "boss")
        engine.log.add("Az Éhség Ökle apró szemet szül!", "boss")


FIST_CLASSES = {
    "earth": FistOfEarth,
    "fire": FistOfFire,
    "dark": FistOfDarkness,
    "hunger": FistOfHunger,
}


class YogDzewa(Boss):
    boss_key = "yog_dzewa"
    final_boss = True
    THRESHOLDS = ((0.75, "earth"), (0.50, "fire"), (0.25, "dark"), (0.15, "hunger"))

    def __init__(self, x: float, y: float, floor: int = 26) -> None:
        super().__init__(
            x, y,
            name="Yog-Dzewa, a Mélység Szeme",
            sprite="yog",
            max_hp=1100,
            ac=2,
            thac0=12,
            dice=None,
            speed=0.0,
            radius=YOG_HITBOX_RADIUS,
            # Dark flesh with a red cast: the shrine's body, not a purple ball.
            color=(150, 64, 68),
            scale=YOG_MODEL_SCALE,
            xp=0,
            ai_kind="stationary",
            traits=("aberration", "final"),
        )
        # Floor 26 is the sole Yog-Dzewa encounter: it always ends the run.
        # (Floor 25 is a normal Demon Halls floor and never spawns this boss.)
        self.final_boss = True
        self.fists: list[YogFist] = []
        self.spawned: set[str] = set()
        self.laser_timer = 4.0
        self.shield_down_notified = False
        self.phase = 1
        self._setup_done = True

    # ------------------------------------------------------------------
    @property
    def shielded(self) -> bool:
        return any(fist.alive for fist in self.fists)

    def damage_multiplier(self) -> float:
        return 0.15 if self.shielded else 1.0

    # The threshold clamp exists for the God Mode phase gate; normal strong
    # blows keep their original behavior unless God Mode is active.
    clamp_only_in_godmode = True

    def clamp_damage(self, amount: float) -> int:
        """Stop every hit on the next fist threshold (no skipped phases)."""
        if amount <= 0:
            return 0
        for ratio, kind in self.THRESHOLDS:
            if kind in self.spawned:
                continue
            threshold = int(round(self.max_hp * ratio))
            if self.hp > threshold:
                return max(0, min(int(amount), self.hp - threshold))
            # Already on/below an unspawned threshold: hold until the boss
            # update grows that fist, so no hit can skip a breakpoint.
            return 0
        return int(amount)

    def spawn_fist(self, engine, kind: str) -> YogFist:
        cls = FIST_CLASSES[kind]
        angle = (len(self.fists) + 1) * (math.tau / 5) + 0.4
        fx = self.x + math.cos(angle) * 6.0 * 32
        fy = self.y + math.sin(angle) * 6.0 * 32
        fx, fy = engine.level.nearest_walkable(fx, fy, rng=engine.rng)
        fist = cls(fx, fy, engine.level.floor, owner=self)
        engine.spawn_entity(fist)
        self.fists.append(fist)
        engine.log.add(f"Yog-Dzewa kinyújtja a {fist.display_name}-t! Amíg él, a szem csak 15% sebzést kap.", "boss")
        return fist

    def check_thresholds(self, engine) -> None:
        ratio = self.hp / self.max_hp
        for threshold, kind in self.THRESHOLDS:
            if ratio <= threshold and kind not in self.spawned:
                self.spawned.add(kind)
                self.spawn_fist(engine, kind)

    def update_boss(self, dt: float, engine) -> None:
        if not self.alive:
            return
        self.check_thresholds(engine)
        self.phase = 1 + min(4, len(self.spawned))

        alive = [fist for fist in self.fists if fist.alive]
        if len(alive) != len(self.fists):
            self.fists = alive
            if not alive and not self.shield_down_notified and self.spawned:
                self.shield_down_notified = True
                engine.log.add("Minden ököl elnémult - Yog-Dzewa védtelen! Sebezd a szemet!", "boss")
        elif alive:
            self.shield_down_notified = False

        if not self.sees_player(engine):
            # The eye charges only what it can see; it tries again shortly.
            self.laser_timer = max(0.4, min(self.laser_timer, 0.8))
            return

        self.laser_timer -= dt
        if self.laser_timer <= 0:
            phase_index = min(4, len(self.spawned))
            self.laser_timer = max(3.2, 6.6 - phase_index * 0.55)
            player = engine.player
            base_angle = math.atan2(player.y - self.y, player.x - self.x)
            # The eye turns to its target before charging, so every laser
            # leaves through its front arc and never backwards.
            self.facing = (math.cos(base_angle), math.sin(base_angle))
            beams = 1 + min(3, phase_index // 2)
            for index in range(beams):
                offset = (index - (beams - 1) / 2) * 0.42
                engine.spawn_beam(
                    self, base_angle + offset, 60 * 32, 2.1, Dice(4, 10, 2),
                    label="Yog-Dzewa lézersugara", color=(230, 80, 220), width=24,
                    damage_type="necrotic", save_dc=16, save_stat="DEX",
                )
            # The charge is announced twice: a warning burst at the eye and a
            # spoken warning, so a 2.1 s telegraph is never a surprise shot.
            add_burst = getattr(engine, "add_burst", None)
            if callable(add_burst):
                add_burst(self.x, self.y, (236, 96, 226), life=0.85, radius=2.4)
            engine.add_floating(self.x, self.y - 46, "TÖLTÉS", (240, 120, 230))
            engine.log.add("Yog-Dzewa szeme felizzik és tölt - a lézer vonala "
                           "látható, mozdulj ki a sávból vagy bújj fedezékbe!",
                           "boss")

    def on_death(self, engine) -> None:
        for fist in self.fists:
            if fist.alive:
                fist.alive = False
        self.fists.clear()
        engine.log.add("Yog-Dzewa szeme szertefoszlik. A mélység csendbe borul.", "boss")
