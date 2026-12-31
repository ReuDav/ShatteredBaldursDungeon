"""Entities: the shared base for the player, monsters and bosses."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from game.config import TILE
from game.core.dice_and_rules import DEFAULT_STATS, Dice, ability_mod, effective_ac
from game.core.status import StatusSet


@dataclass(frozen=True)
class AttackStyle:
    name: str
    dice: Dice
    windup: float
    cooldown: float
    reach: float
    ranged: bool = False
    projectile_speed: float = 0.0
    hit_bonus: int = 0
    damage_type: str = "physical"
    status_key: str | None = None
    color: tuple[int, int, int] = (230, 210, 160)
    #: ``hit_mods`` of the attacker already holds this hit bonus.
    hit_counted: bool = False


@dataclass
class PendingAttack:
    style: AttackStyle
    timer: float
    duration: float
    target: "Entity | None" = None
    aim: tuple[float, float] | None = None
    kind: str = "weapon"          # weapon | cleave | bolt | buff
    ability: str = ""
    radius: float = 0.0

    @property
    def progress(self) -> float:
        if self.duration <= 0:
            return 1.0
        return max(0.0, min(1.0, 1.0 - self.timer / self.duration))


class Entity:
    """Anything that occupies the dungeon floor.

    Coordinates are world pixels (``x``, ``y``); ``reach`` and ``speed`` are in
    tiles / tiles per second so combat tuning stays resolution independent.
    """

    is_player = False
    is_boss = False

    def __init__(
        self,
        x: float,
        y: float,
        *,
        name: str,
        team: str,
        max_hp: int,
        ac: int = 10,
        thac0: int = 20,
        stats: dict[str, int] | None = None,
        speed: float = 2.6,
        radius: int = 11,
        color: tuple[int, int, int] = (170, 70, 70),
        sprite: str = "humanoid",
        xp: int = 0,
        level: int = 1,
        attack: AttackStyle | None = None,
        scale: float = 1.0,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        # Ground height.  The dungeon is a flat floor at z=0, but every entity
        # carries its vertical position so a bad spawn (or a teleport) can be
        # snapped back onto the walkable surface instead of ending up below it.
        self.z = 0.0
        # Deterministic identity assigned by the dungeon generator; the save
        # format uses it to remember which monsters on a revisited floor died.
        self.uid: int | None = None
        self.name = name
        self.team = team
        self.max_hp = int(max_hp)
        self.hp = int(max_hp)
        self.ac = int(ac)
        self.thac0 = int(thac0)
        self.stats = dict(stats or DEFAULT_STATS)
        self.speed = float(speed)
        self.radius = int(radius)
        self.color = color
        self.sprite = sprite
        self.xp = int(xp)
        self.level = int(level)
        self.attack = attack
        self.scale = float(scale)

        self.statuses = StatusSet()
        self.cooldowns: dict[str, float] = {}
        self.attack_cooldown = 0.0
        self.pending: PendingAttack | None = None
        self.facing = (1.0, 0.0)
        self.moving = False
        # Attack animation timeline: windup (pending) -> strike/snap -> recovery.
        # ``attack_anim_elapsed`` runs from 0 to ``attack_anim_total`` and lets
        # the renderer show a real lunge/lean/recovery instead of a static pose.
        self.attack_anim_elapsed = -1.0
        self.attack_anim_windup = 0.0
        self.attack_anim_total = 0.0
        self.attack_anim_kind = "melee"
        self.attack_facing = (1.0, 0.0)  # where the running blow is aimed
        self.attack_anim_count = 0      # alternates left and right blows
        self.hurt_time = -99.0          # engine time of the last wound
        self.alive = True
        self.last_hit_time = -99.0
        self.flat_dr = 0
        self.resist_pct = 0.0
        # Everything this creature deals is multiplied by this factor.
        self.damage_scale = 1.0
        self.curse_speed = 1.0      # the amulet's curse, see game.core.amulet
        # Demons (and anything else the bestiary flags) take no fire damage and
        # can never catch fire.
        self.fire_immune = False
        self.boss = None
        self.summoned = False
        # Wandering: monsters without a target drift around their home area.
        self.home = None
        self.wander_target: tuple[float, float] | None = None
        self.wander_timer = 0.0

    # --- geometry ------------------------------------------------------------
    def distance_to(self, other: "Entity | tuple[float, float]") -> float:
        if isinstance(other, Entity):
            ox, oy = other.x, other.y
        else:
            ox, oy = other
        return math.hypot(ox - self.x, oy - self.y)

    def distance_tiles(self, other) -> float:
        return self.distance_to(other) / TILE

    def on_floor(self, level) -> bool:
        """True when the entity stands on walkable ground at floor height."""
        return self.z >= -0.05 and level.can_stand(self.x, self.y, self.radius)

    def angle_to(self, target) -> float:
        ox = target.x if isinstance(target, Entity) else target[0]
        oy = target.y if isinstance(target, Entity) else target[1]
        return math.atan2(oy - self.y, ox - self.x)

    def on_screen(self) -> bool:
        return self.alive

    # --- stats ---------------------------------------------------------------
    @property
    def ac_eff(self) -> int:
        return effective_ac(self.ac, dex_bonus=0, misc=self.statuses.ac_mod)

    @property
    def speed_multiplier(self) -> float:
        return self.statuses.speed_multiplier

    @property
    def is_stunned(self) -> bool:
        return self.statuses.stunned

    def stat_mod(self, key: str) -> int:
        return ability_mod(self.stats.get(key, 10))

    def hit_mods(self) -> tuple[int, int, int]:
        """(STR/attack, proficiency, misc) for the THAC0 roll."""
        return 0, 0, self.statuses.hit_bonus

    def damage_bonus(self) -> int:
        return self.statuses.damage_bonus

    def damage_multiplier(self) -> float:
        """Boss shields override this; 1.0 means no reduction."""
        return 1.0

    # --- movement ------------------------------------------------------------
    @property
    def is_aquatic(self) -> bool:
        """True for water-bound creatures (piranhas): they stay on water."""
        return "aquatic" in getattr(self, "traits", ())

    def can_move_to(self, level, px: float, py: float) -> bool:
        """True when this entity's footprint may occupy ``(px, py)``."""
        if self.is_aquatic:
            return level.can_swim(px, py, self.radius)
        return level.can_stand(px, py, self.radius,
                               allow_chasm=self.statuses.has("levitate"))

    def move(self, level, dx: float, dy: float, dt: float) -> bool:
        if dx == 0 and dy == 0:
            self.moving = False
            return False
        length = math.hypot(dx, dy) or 1.0
        dx, dy = dx / length, dy / length
        self.facing = (dx, dy)
        speed = self.speed * self.speed_multiplier * self.curse_speed
        if getattr(self, "slow_immune", False):
            pass                   # the Szabadfutó wades and slogs at full pace
        elif level.is_water(self.x, self.y):
            speed *= 0.78          # wading through the sewers costs time
        elif level.tile_at_px(self.x, self.y) == 10:  # SLUDGE
            from game.core.world import SLUDGE_SPEED_FACTOR
            speed *= SLUDGE_SPEED_FACTOR  # sticky muck slows every step
        step = speed * TILE * dt
        moved = False
        # A levitating hero may glide over a chasm instead of falling in;
        # aquatic creatures are confined to water tiles.
        nx = self.x + dx * step
        if self.can_move_to(level, nx, self.y):
            self.x = nx
            moved = True
        ny = self.y + dy * step
        if self.can_move_to(level, self.x, ny):
            self.y = ny
            moved = True
        self.moving = moved
        return moved

    def can_act(self) -> bool:
        return self.alive and not self.statuses.stunned and self.pending is None

    # --- damage --------------------------------------------------------------
    def take_damage(self, amount: int) -> int:
        if not self.alive:
            return 0
        dealt = max(0, int(amount))
        self.hp = max(0, self.hp - dealt)
        if self.hp <= 0:
            self.alive = False
        return dealt

    @property
    def hp_ratio(self) -> float:
        return 0.0 if self.max_hp <= 0 else max(0.0, min(1.0, self.hp / self.max_hp))

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<{self.__class__.__name__} {self.name} hp={self.hp}/{self.max_hp}>"


class Monster(Entity):
    """A monster with simple, data-driven AI parameters."""

    RAGE_DAMAGE = 1.25

    def __init__(self, *args, **kwargs) -> None:
        self.aggro_range = kwargs.pop("aggro_range", 7.0)
        self.preferred_range = kwargs.pop("preferred_range", 1.2)
        self.ai_kind = kwargs.pop("ai_kind", "melee")   # melee | ranged | stationary
        self.traits = set(kwargs.pop("traits", ()))
        self.revive_delay = kwargs.pop("revive_delay", 0.0)
        # Ghouls rise at most once; after the second death this flag is final.
        self.revive_count = int(kwargs.pop("revive_count", 0))
        self.is_permanently_dead = False
        self.loot = list(kwargs.pop("loot", ()))
        self.gold = kwargs.pop("gold", 0)
        self.elite = bool(kwargs.pop("elite", False))
        self.summon_key = kwargs.pop("summon_key", None)
        self.summon_interval = kwargs.pop("summon_interval", 0.0)
        self.summon_timer = kwargs.pop("summon_timer", 0.0)
        self.home = None
        # Gnoll brutes: the short, bleeding second life after their first death.
        self.raging = False
        self.rage_drain = 0.0
        super().__init__(*args, **kwargs)

    def start_rage(self) -> None:
        if not self.raging:
            self.raging = True
            self.damage_scale *= self.RAGE_DAMAGE

    @property
    def is_undead(self) -> bool:
        return "undead" in self.traits


class MirrorImage(Entity):
    """A fleeting copy of the hero (Scroll of Mirror Image).

    The copy fights on the hero's side, has exactly 1 HP and dies at once
    from any damage.  It shows up at 0.75 opacity (``body_alpha`` 191), hits
    1.25x harder and carries a 1.25x chance to hit and to dodge.  Instances are
    pooled by the combat engine so summoning never keeps garbage alive.
    """

    is_player = False
    is_mirror_image = True

    def __init__(self, x: float = 0.0, y: float = 0.0) -> None:
        super().__init__(
            x, y,
            name="Tükörkép",
            team="player",
            max_hp=1,
            ac=10,
            thac0=20,
            speed=3.25,
            radius=11,
            color=(196, 212, 236),
            sprite="player_harcos",
            xp=0,
        )
        self.opacity = 0.75
        self.body_alpha = 191          # round(0.75 * 255)
        self.attack_chance_multiplier = 1.25
        self.evade_multiplier = 1.25
        self.damage_scale = 1.25
        self.mirror_style = None
        self.accent_color = None
        self.armor_key = None
        self.helm_key = None
        self.shield_key = None
        self.weapon_key = None

    @property
    def active_shield_key(self):
        return self.shield_key

    def reset_copy(self, player, x: float, y: float) -> None:
        """Re-arm a pooled copy from the hero's current look and stats."""
        self.x, self.y, self.z = float(x), float(y), 0.0
        self.hp = 1
        self.max_hp = 1
        self.alive = True
        self.death_handled = False
        self.pending = None
        self.attack_cooldown = 0.35
        self.expires = None            # engine time a decoy fades (or never)
        self.statuses.clear_all()
        self.ai_path = None
        self.ai_path_goal = None
        self.ai_path_time = -99.0
        self.ai_timer = 0.0
        self.facing = tuple(getattr(player, "facing", (1.0, 0.0)))
        self.moving = False
        self.attack_anim_elapsed = -1.0
        self.color = tuple(getattr(player, "color", self.color))
        self.accent_color = getattr(player, "accent_color", None)
        self.sprite = getattr(player, "sprite", "player_harcos")
        self.armor_key = getattr(player, "armor_key", None)
        self.helm_key = getattr(player, "helm_key", None)
        self.shield_key = getattr(player, "active_shield_key", None)
        self.weapon_key = getattr(player, "weapon_key", None)
        self.stats = dict(getattr(player, "stats", self.stats))
        self.thac0 = int(getattr(player, "thac0", 20))
        # The hero's full defence, armour included; the dodge bonus is on top.
        self.ac = int(getattr(player, "ac_eff", 10))
        self.speed = float(getattr(player, "speed", 3.25))
        self.radius = int(getattr(player, "radius", 11))
        style = player.attack_style()
        self.mirror_style = AttackStyle(
            name="Tükörkép támadás",
            dice=style.dice,
            windup=max(0.10, float(style.windup)),
            cooldown=max(0.65, float(style.cooldown)),
            reach=style.reach,
            ranged=style.ranged,
            projectile_speed=style.projectile_speed,
            hit_bonus=style.hit_bonus,
            damage_type=style.damage_type,
            status_key=style.status_key,
            color=(196, 212, 236),
        )

    def take_damage(self, amount: int) -> int:
        """Any damage at all dissolves the copy at once."""
        if not self.alive:
            return 0
        dealt = max(1, int(round(amount)))
        if amount <= 0:
            return 0
        self.hp = 0
        self.alive = False
        return dealt
