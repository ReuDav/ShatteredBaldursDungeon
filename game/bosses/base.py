"""Base class shared by all bosses."""

from __future__ import annotations

from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle, Monster


class Boss(Monster):
    is_boss = True
    final_boss = False
    boss_key = "boss"
    # God Mode still has to walk a boss through its phases, shields and
    # breakpoints. Goo and Tengu are the explicit exceptions.
    godmode_phase_gated = True

    def __init__(
        self,
        x: float,
        y: float,
        *,
        name: str,
        sprite: str,
        max_hp: int,
        ac: int,
        thac0: int,
        dice: Dice | None,
        reach: float = 1.8,
        windup: float = 0.45,
        cooldown: float = 1.3,
        speed: float = 2.0,
        radius: int = 18,
        color: tuple[int, int, int] = (180, 60, 60),
        scale: float = 1.5,
        xp: int = 300,
        status_key: str | None = None,
        damage_type: str = "physical",
        ai_kind: str = "melee",
        traits: tuple[str, ...] = (),
    ) -> None:
        style = None
        if dice is not None:
            style = AttackStyle(
                name=f"{name} csapása",
                dice=dice,
                windup=windup,
                cooldown=cooldown,
                reach=reach,
                damage_type=damage_type,
                status_key=status_key,
                color=color,
            )
        super().__init__(
            x, y,
            name=name,
            team="enemy",
            max_hp=max_hp,
            ac=ac,
            thac0=thac0,
            speed=speed,
            radius=radius,
            color=color,
            sprite=sprite,
            xp=xp,
            level=10,
            attack=style,
            scale=scale,
            aggro_range=16.0,
            preferred_range=reach,
            ai_kind=ai_kind,
            traits=traits,
        )
        self.phase = 1
        self._setup_done = False
        # One-shot "Boss Slain" SFX guard. A fresh boss (new encounter or a
        # loaded floor that builds a new boss) starts with False.
        self.bossSlainPlayed = False

    def reset_boss_slain_guard(self) -> None:
        """Allow the Boss Slain sting once for a fresh encounter/load."""
        self.bossSlainPlayed = False

    # ------------------------------------------------------------------
    def setup(self, engine) -> None:
        """Called once on the first update; spawn adds / pylons / fists."""
        self._setup_done = True

    def update_boss(self, dt: float, engine) -> None:
        if not self.alive:
            return
        if not self._setup_done:
            self.setup(engine)

    def sees_player(self, engine) -> bool:
        """True only when the hero is within aggro range and in line of sight.

        Bosses never attack through a closed door or solid masonry, and their
        name/HP bar only appears once this returns true (or they are wounded).
        """
        player = getattr(engine, "player", None)
        if player is None:
            return False
        level = getattr(engine, "level", None)
        los = getattr(level, "has_los", None)
        if callable(los) and not los((self.x, self.y), (player.x, player.y)):
            return False
        distance = ((player.x - self.x) ** 2 + (player.y - self.y) ** 2) ** 0.5
        return distance <= self.aggro_range * 32

    def damage_multiplier(self) -> float:
        return 1.0

    @property
    def invulnerable(self) -> bool:
        """True while every hit is swallowed (grey boss HP bar)."""
        return self.damage_multiplier() <= 0.0

    def on_death(self, engine) -> None:
        pass

    def phase_label(self) -> str:
        return f"{self.phase}. fázis"
