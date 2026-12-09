"""Floor 5 - Goo, a Nyálkatömeg.

* melee + corrosive acid
* charged slam with a telegraphed circle the player can step out of
* heals while standing in water; water also washes corrosion off the player
"""

from __future__ import annotations

from game.bosses.base import Boss
from game.core.dice_and_rules import Dice


class Goo(Boss):
    boss_key = "goo"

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
            color=(120, 170, 70),
            scale=1.8,
            xp=600,
            status_key="corrosion",
            damage_type="acid",
            traits=("ooze",),
        )
        self.slam_timer = 4.5
        self.regen_accum = 0.0
        self.alerted = False
        # The Goo only acts after it has actually noticed the hero: valid line
        # of sight and a sane detection range.  Entering floor 5 is not enough.
        self.sight_range = 11.0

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
            engine.log.add("Goo észrevett: a nyálkatömeg feléd fordul!", "boss")
        if not sees:
            # Out of sight: hold the slam countdown instead of charging it up
            # while the hero is still in another room.
            self.slam_timer = max(self.slam_timer, 0.5)
            self.regen_accum = 0.0
            return

        if self.phase == 1 and self.hp <= self.max_hp * 0.5:
            self.phase = 2
            self.slam_timer = min(self.slam_timer, 2.0)
            self.speed = 2.2
            engine.log.add("Goo feldühödik: a nyálka sistereg, a csapások gyorsulnak!", "boss")

        # 100 HP boss: the slam must stay telegraphed and non-spammy, and the
        # water regeneration is a slow trickle instead of out-healing the hero.
        interval = 5.5 if self.phase == 1 else 4.2
        self.slam_timer -= dt
        if self.slam_timer <= 0:
            self.slam_timer = interval
            target = engine.player
            engine.spawn_circle(
                target.x, target.y, radius_tiles=2.4, delay=1.4,
                dice=Dice(2, 8, 2), source=self,
                label="Goo robbanó csapása", color=(150, 210, 80),
                damage_type="acid", status_key="corrosion",
                save_dc=15, save_stat="DEX",
            )
            engine.log.add("Goo összehúzódik egy robbanó csapásra - lépj ki a körből!", "boss")

        # Regenerates and is empowered while standing in water.
        if engine.level.is_water(self.x, self.y):
            self.regen_accum += dt
            if self.regen_accum >= 1.0:
                self.regen_accum -= 1.0
                healed = min(2, self.max_hp - self.hp)
                self.hp += healed
                if healed:
                    engine.log.add(f"Goo a szennyvízben regenerálódik (+{healed} HP).", "boss")
        else:
            self.regen_accum = 0.0
