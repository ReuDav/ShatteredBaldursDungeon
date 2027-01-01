"""Real-time-with-pause combat engine.

The engine advances only when :meth:`CombatEngine.update` is called with a
``dt`` in seconds, so pausing is literally "do not call update".  All damage
goes through the deterministic rules module and is written to the combat log.

Responsibilities
----------------
* entity cooldowns, status ticks, windups and interruption
* melee / ranged attacks, projectiles
* telegraphed circles and lasers (blocked by cover)
* hazards, traps, ghoul corpses
* boss hooks (``update_boss``)
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field, replace

from game.config import TILE
from game.core.dice_and_rules import (
    Dice,
    DiceRoller,
    attack_roll,
    roll_damage,
    saving_throw,
)
from game.core.entities import AttackStyle, Entity, MirrorImage, PendingAttack
from game.core.pathfinding import find_path
from game.core import (amulet, bolts, class_talents, demon_spawner, jewels, mob_brain, plants, surprise, talents,
                       traps, wands, wealth)
from game.core import crown_powers, gore
from game.core.map_profiles import ENEMY_MULTIPLIER
from game.data.plants import BUBBLE_KEY
from game.data.strength import grip_share
from game.data.wands import is_wand
from game.core.status import (CHILL_SECONDS, HERO_FREEZE_LIMIT, HERO_FREEZE_SECONDS,
                              THAW_SECONDS, make_effect)
from game.core.world import (
    CHASM, CHASM_TILES, DOOR, FLOOR, SLUDGE, SLUDGE_AGGRO_FACTOR, SOLID, Corpse,
    GroundItem, HazardField, LAVA, WATER, WATER_TILES,
)
from game.data import spd_parity as parity
from game.data.bestiary import TEMPLATES, make_monster
from game.data.items import (
    ARMORS, CONSUMABLES, POTION_KEYS, SCROLL_KEYS, SHIELDS, WEAPONS, ZONE_LOOT,
    enchantment_of, find_item, gear_drop, is_cursed, is_throwable_potion,
    is_thrown_weapon, item_category, item_display_color, item_display_name,
    item_name, ranged_ammo_model, split_upgrade,
)
from game.data.traps import TRAP_TYPES, trap_color
from game.data.zones import zone_for


# Healing draughts restore a share of the hero's maximum HP.  The share falls
# slowly with depth, so an early potion is a rescue and a late one is a
# reinforcement - never a full reset.
# Stone-break sounds are reserved for DM-300 clearing a blocking wall.
STONE_BREAK_SFX_NAMES = frozenset(("wall_break", "stone_break"))

HEAL_FRACTIONS = {"small_heal": 0.25, "heal_potion": 0.45, "greater_heal": 0.80}
HEAL_DEPTH_FALLOFF = 0.018
HEAL_MIN_SCALE = 0.55

# Succubus: a demoness who blinks next to a hero she sees 3-6 tiles away, and
# who has one chance in three to charm him while doing it.
#: Tiles from which a chaser plans its long route rarely, one per frame.
FAR_CHASE = 14.0
SUCCUBUS_BLINK_COOLDOWN = 10.0
SUCCUBUS_CHARM_CHANCE = 0.33
SUCCUBUS_CHARM_DURATION = 10.0
ELITE_CHARM_DURATION = 15.0

# Scroll of Mirror Image: two copies per floor, 1 HP, 0.75 opacity.
MIRROR_IMAGE_LIMIT = 2
MIRROR_IMAGE_OPACITY = 0.75
MIRROR_IMAGE_CHANCE_MULT = 1.25
MIRROR_SIGHT_TILES = 8.0
MIRROR_LEASH_TILES = 12.0
# Scroll of Rage: shout length, wander boost and the floor's spawn multiplier.
RAGE_DURATION = 12.0
RAGE_SPAWN_MULTIPLIER = 1.2

# A necromancer mends its skeleton only this close and in plain sight.
NECRO_HEAL_TILES = 6.0
# Gnoll brutes refuse their first death: half the HP back, 5% lost a second,
# 1.25x damage, and gold for the hero who finishes the job.
BRUTE_KEYS = frozenset(("gnoll_brute", "armored_brute"))
BRUTE_RAGE_HP = 0.50
BRUTE_RAGE_DRAIN = 0.05
BRUTE_RAGE_GOLD = (100, 400)
# Living parts of one swarm; keeps a long fight from flooding the room.
SWARM_MAX_PARTS = 6

# Player-facing names for saving throws.  The log says what the hero resisted
# (poison, fire, corrosive slime, death...) instead of exposing the rules term.
SAVE_DANGER_NAMES = {
    "poison": "méreg", "burn": "égés", "corrosion": "maró nyálka",
    "bleed": "vérzés", "stun": "kábítás", "root": "gyökér",
    "blind": "vakság", "slow": "lassulás", "chill": "dermedés", "weaken": "gyengülés",
    "marked": "megjelölés",
}


def save_danger(key: str | None) -> str:
    return SAVE_DANGER_NAMES.get(str(key or ""), "hatás")


# ---------------------------------------------------------------------------
# Effects in flight
# ---------------------------------------------------------------------------

@dataclass
class Projectile:
    x: float
    y: float
    vx: float
    vy: float
    team: str
    source: Entity | None
    dice: Dice
    color: tuple[int, int, int]
    damage_type: str = "physical"
    status_key: str | None = None
    flat_bonus: int = 0
    radius: int = 6
    ttl: float = 3.0
    label: str = "lövedék"
    # A hurled weapon keeps its logical item key in ``model_key`` for
    # durability and landing, but the renderer draws a cached sphere in
    # flight (never the weapon's inventory model).  ``limit`` is the ground
    # distance where it falls, ``thrown_hit`` marks a landed hit (which is
    # what wears the weapon down).
    model_key: str | None = None
    # The visible ammunition of a bow, crossbow or sling.  It flies as a real
    # mesh but is never dropped, picked up or worn down.
    ammo_key: str | None = None
    travel: float = 0.0
    limit: float = 0.0
    thrown_hit: bool = False
    power: float = 1.0              # damage factor (talents)
    ability: str = ""               # class ability that sent it
    spell: bool = False             # a damaging spell of the hero
    pierce: int = 0                 # bodies it may still pass through
    struck: tuple = ()              # those it has already hit
    victim: object = None           # the last of them: a thrown weapon may stick in it
    payload: dict | None = None     # an everyday thing instead of damage


@dataclass
class CircleTelegraph:
    x: float
    y: float
    radius: float
    delay: float
    dice: Dice
    source: Entity | None
    color: tuple[int, int, int]
    label: str
    damage_type: str = "physical"
    status_key: str | None = None
    # Boss ground slams use a guaranteed, explicitly timed stun (DM-300's
    # 2-5 second shockwave) instead of the usual CON save.
    status_duration: float = 0.0
    status_guaranteed: bool = False
    save_dc: int | None = None
    save_stat: str = "DEX"
    timer: float = 0.0
    fired: bool = False
    linger: float = 0.35
    power: float = 1.0              # damage factor (talents)
    spell: bool = False

    @property
    def progress(self) -> float:
        return min(1.0, self.timer / self.delay) if self.delay > 0 else 1.0


@dataclass
class BeamTelegraph:
    x: float
    y: float
    angle: float
    length: float
    width: float
    delay: float
    dice: Dice
    source: Entity | None
    color: tuple[int, int, int]
    label: str
    damage_type: str = "fire"
    status_key: str | None = None
    save_dc: int | None = None
    save_stat: str = "DEX"
    timer: float = 0.0
    phase: str = "telegraph"    # telegraph -> fire -> done
    fire_time: float = 0.30
    end: tuple[float, float] = (0.0, 0.0)

    @property
    def progress(self) -> float:
        if self.phase == "fire":
            return 1.0
        return min(1.0, self.timer / self.delay) if self.delay > 0 else 1.0


@dataclass
class HealBurst:
    """Red '+' motes rising around a healed creature.

    Purely visual: the amount only scales how many motes are drawn, never the
    hit points restored.
    """
    x: float
    y: float
    age: float = 0.0
    life: float = 1.15
    strength: float = 1.0

    @property
    def progress(self) -> float:
        return max(0.0, min(1.0, self.age / self.life if self.life > 0 else 1.0))


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.9
    age: float = 0.0


@dataclass
class AbilityBurst:
    """A fading 3D rune ring for a cast super ability.

    Purely visual: it scales up, dims and disappears, never touching damage.
    """
    x: float
    y: float
    color: tuple[int, int, int]
    life: float = 1.1
    radius: float = 3.0
    age: float = 0.0

    @property
    def progress(self) -> float:
        return max(0.0, min(1.0, self.age / self.life if self.life > 0 else 1.0))


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class CombatEngine:
    def __init__(self, level, player, log, seed: int | None = None) -> None:
        self.level = level
        self.player = player
        self.log = log
        self.audio = None
        self.roller = DiceRoller(seed)
        self.rng = random.Random(seed)
        self.time = 0.0
        self.projectiles: list[Projectile] = []
        self.circles: list[CircleTelegraph] = []
        self.beams: list[BeamTelegraph] = []
        self.floating: list[FloatingText] = []
        self.visuals: list[AbilityBurst] = []
        self.toxic_stage_updates = 0
        # Pictures of blows and abilities (see render3d.ability_fx).
        self.fx: list[dict] = []
        # Enemies on their way to the floor, and effects promised for later.
        self.fallen: list[mob_brain.Fallen] = []
        self.remains: list[gore.Remains] = []       # what a blow tore to pieces
        self.jolt = (0.0, 0.0)          # seconds left and strength of a jumping picture
        self.mob_tasks: list[list] = []
        self.post_timer = 0.0
        self.heal_bursts: list[HealBurst] = []
        # The necromancer's purple healing ray and the bone circle of a
        # pending summon.  Both are visuals only; the log carries the numbers.
        self.heal_beams: list[dict] = []
        self.bone_rituals: list[dict] = []
        # Curse smoke: black puffs drawn into the hero, white puffs rising
        # after the curse is broken.  Purely visual, ticked with the engine.
        self.curse_fx: list[dict] = []
        # Level-up stars: a big yellow five-pointed star that rises from the
        # hero's centre, spins slowly and fades out over two seconds.
        self.level_up_fx: list[dict] = []
        # Expanding dust rings for earthquake attacks (pure visual).
        self.quakes: list[dict] = []
        # Thrown harmful draughts leave a lingering patch on the floor: a
        # pool of fire, a stunning gas or a toxic cloud, each of them hurting
        # every creature (the hero included) standing inside it.
        self.ground_effects: list[dict] = []
        # Boss encounter diagnostics (sight-gated aggro, death explosion,
        # gate cutscene).
        self.boss_encounter_started = False
        # Stone-break SFX gate: only DM-300 wall clearing may play it.
        self.stone_break_sfx_allowed = 0
        self.stone_break_sfx_blocked = 0
        self.stone_break_context = ""
        self.boss_death_explosion: dict | None = None
        self.boss_cutscene: dict | None = None
        # Ordered boss ending: gate cutscene -> DM-300 explosion -> Boss Slain.
        self.boss_death_sequence: dict | None = None
        self.boss_death_order: list[str] = []
        # Strict one-shot Boss Slain diagnostics: play count per boss key.
        self.boss_slain_counts: dict[str, int] = {}
        self.boss_slain_calls: list[tuple[str, float]] = []
        # Last God Mode blow stopped on a boss phase breakpoint.
        self.last_godmode_breakpoint: dict | None = None
        # Screen shake: short camera jitter driven by game._sync_camera.
        self.shake_timer = 0.0
        self.bubble_presses: list[tuple[int, int]] = []
        self.hero_fall = False      # a push sent the hero over a rim
        # A flash over the whole screen: (colour, seconds left, fade seconds).
        self.flash: list | None = None
        self.hero_moved = False     # the floor changed and carried him elsewhere
        self.shake_strength = 0.0
        self.shake_time = 0.0
        # Golden rain around an Ankh revival (pure visual).
        self.ankh_rain_timer = 0.0
        self.ankh_rain_pos = (0.0, 0.0)
        # Short-lived Dewdrop pickup visuals.
        self.dewdrop_fx: list[dict] = []
        # Rising Blessed Ankh visual over the hero's head (exactly 2 seconds).
        self.blessed_ankh_fx: dict | None = None
        # SPD respawn clock: 50 turns, stops at region boss level + 3.
        self.respawn_timer = 0.0
        self._far_plan_at = -1.0    # the last frame with a long route search
        # Cached once per tick: the up-stairs room is a safe pocket where
        # ordinary monsters neither enter nor attack (boss floors excepted).
        self._refuge = False
        # Pooled mirror images: a copy returns here when it dissolves, so the
        # next scroll reuses the same object instead of leaving garbage.
        self._mirror_pool: list[MirrorImage] = []
        self.rules = {
            "attack_mode": "thac0",
            "crit_multiplier": 2,
            "nat20_auto_hit": True,
            "nat1_auto_miss": True,
        }
        self.player_dead = False
        self.victory = False
        self.damage_dealt = 0
        self.damage_taken = 0
        self.seed = seed
        # Put the player on the floor list so generic queries see it.
        if player not in level.entities:
            level.entities.append(player)

    @property
    def kills(self) -> int:
        """Enemies defeated in the run; stored on the hero so it persists."""
        return int(getattr(self.player, "total_kills", 0))

    @kills.setter
    def kills(self, value: int) -> None:
        self.player.total_kills = int(value)

    # --- queries -------------------------------------------------------------
    def all_entities(self) -> list[Entity]:
        # A concealed boss (Tengu between two phases) is not there at all.
        return [e for e in self.level.entities
                if e.alive and not getattr(e, "concealed", False)]

    def enemies_of(self, team: str) -> list[Entity]:
        return [e for e in self.all_entities() if e.team != team]

    def nearest_enemy(self, px: float, py: float, max_dist: float = 48.0) -> Entity | None:
        best = None
        best_dist = max_dist
        for entity in self.all_entities():
            if entity.team == self.player.team:
                continue
            dist = math.hypot(entity.x - px, entity.y - py)
            if dist <= best_dist:
                best, best_dist = entity, dist
        return best

    def nearest_corpse(self, px: float, py: float, max_dist: float = 46.0) -> Corpse | None:
        return self.level.find_corpse_near(px, py, max_dist)

    @staticmethod
    def in_reach(attacker: Entity, target: Entity, style: AttackStyle) -> bool:
        """Melee reach measured to the target's body, not its centre.

        The hero gets a small target-selection allowance, with a minimum
        body radius, so tiny enemies (rats, bats, flies) are comfortable to
        hit without pixel-precise hovering.  Monster reach is unchanged.
        """
        if getattr(attacker, "is_player", False):
            reach_px = style.reach * TILE + max(target.radius, 16) + 8
        else:
            reach_px = style.reach * TILE + target.radius
        return attacker.distance_to(target) <= reach_px

    # --- sound effects -------------------------------------------------------
    def _sfx(self, name: str, volume: float = 1.0) -> None:
        if str(name) in STONE_BREAK_SFX_NAMES:
            self.stone_break_sfx_blocked += 1
            return
        audio = self.audio
        if audio is not None:
            audio.play_sfx(name, volume)

    def dm300_wall_break_sfx(self, volume: float = 0.95) -> None:
        """The only stone-break SFX path: DM-300 clearing a blocking wall."""
        self.stone_break_sfx_allowed += 1
        self.stone_break_context = "dm300_wall_clear"
        if self.log is not None:
            self.log.add("[sfx] Kőtörés SFX: DM-300 falbontás.", "system")
        if self.audio is not None:
            self.audio.play_sfx("wall_break", volume)

    @staticmethod
    def _enemy_sound_key(entity: Entity) -> str:
        key = getattr(entity, "template_key", "") or ""
        if key:
            return str(key)
        sprite = getattr(entity, "sprite", "")
        if sprite == "yog" or sprite.startswith("fist_"):
            return "yog_dzewa"
        if sprite.startswith("tengu"):
            return "tengu"
        return sprite or "humanoid"

    def _enemy_sfx(self, entity: Entity, suffix: str, volume: float = 1.0) -> None:
        self._sfx(f"enemy_{self._enemy_sound_key(entity)}_{suffix}", volume)

    def _enemy_detect(self, monster: Entity) -> None:
        # No sound when a monster spots the hero: the alert sound is kept for
        # the alarm trap (see _apply_trap_effect).
        if getattr(monster, "_detect_played", False):
            return
        monster._detect_played = True

    def _player_weapon_sfx(self, suffix: str, weapon_key: str | None = None,
                           volume: float = 1.0) -> None:
        from game.render3d.weapon_pose import weapon_family
        if weapon_key is None:
            weapon_key = getattr(self.player, "weapon_key", None)
        family = weapon_family(weapon_key) if weapon_key else "unarmed"
        self._sfx(f"weapon_{family}_{suffix}", volume)

    # --- main loop -----------------------------------------------------------
    def update(self, dt: float) -> None:
        dt = min(0.05, max(0.0, float(dt)))   # clamp long frames / alt-tab
        now = self.time
        self.time += dt
        if self.flash is not None:
            self.flash[1] -= dt
            if self.flash[1] <= 0.0:
                self.flash = None
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            self.shake_time += dt
            if self.shake_timer <= 0.0:
                self.shake_strength = 0.0
        if plants.bubble_tick(self, dt):
            # Swiftthistle: only the hero (moved by the game) is in motion.
            self.time = now
            self._update_floating(dt)
            self._update_visuals(dt)
            self.level.update_fov(self.player.x, self.player.y,
                                  radius=2 if self.player.statuses.has("blind") else None)
            return
        self.level.update_environment(dt, self)
        self._update_boss_death_sequence(dt)
        if getattr(self.level, "deferred_boss_key", None) == "dm300":
            from game.bosses.dm300 import maybe_spawn_dm300
            maybe_spawn_dm300(self)
        self._update_circles(dt)
        self._update_beams(dt)
        self._update_entity_timers(dt)
        talents.update(self, dt)
        self._maintain_floor_contact()
        self._update_projectiles(dt)
        self._refuge = self._player_in_refuge()
        self._expel_refuge_intruders()
        self._update_rage(dt)
        self._update_monster_ai(dt)
        mob_brain.frame(self, dt)
        self._update_mirror_images(dt)
        wands.update(self, dt)
        plants.update(self, dt)
        self._update_specials(dt)
        self._update_succubi(dt)
        self._update_necromancers(dt)
        self._update_raging_brutes(dt)
        self._update_necro_visuals(dt)
        demon_spawner.tick(self, dt)
        amulet.tick(self, dt)
        self._update_respawns(dt)
        self._update_floating(dt)
        self._update_visuals(dt)
        self._update_ground_effects(dt)
        self._update_heal_bursts(dt)
        self._update_curse_fx(dt)
        self._update_level_up_fx(dt)
        self.ankh_rain_timer = max(0.0, self.ankh_rain_timer - dt)
        self._update_dewdrop_fx(dt)
        self._update_blessed_ankh_fx(dt)
        self.level.update_chasm_falls(dt)
        self._cleanup()
        # A blinding flash narrows the hero's view to a fifth of its reach and
        # hides items, monsters and torch light outside that small circle.
        blind = self.player.statuses.has("blind")
        fov_radius = 2 if blind else None       # None: the hero's own sight
        if blind != getattr(self, "_blind_fov", False):
            self._blind_fov = blind
            self.level.update_fov(self.player.x, self.player.y, radius=fov_radius,
                                  force=True)
        else:
            self.level.update_fov(self.player.x, self.player.y, radius=fov_radius)

    def _maintain_floor_contact(self) -> None:
        """Never let a creature fight from inside a wall or below the floor.

        Teleports, summons, reviving ghouls and boss phases can all move an
        entity; this is the single safety net that snaps it back onto the
        walkable surface and cancels a windup that started out of bounds.
        """
        for entity in self.level.entities:
            if getattr(entity, "is_player", False):
                if entity.z < 0:
                    entity.z = 0.0
                continue
            if getattr(entity, "leap", None) is not None:
                continue            # in the air, maybe over a chasm
            allowed = WATER_TILES if "aquatic" in getattr(entity, "traits", ()) else None
            if entity.z >= 0.0 and self.level.can_stand(entity.x, entity.y,
                                                        entity.radius, allowed=allowed):
                continue
            was_pending = entity.pending is not None
            self.level.ensure_on_floor(entity)
            if was_pending:
                entity.pending = None

    def _crit_multiplier(self, attacker: Entity) -> int:
        base = int(self.rules.get("crit_multiplier", 2))
        scaler = getattr(attacker, "crit_multiplier", None)
        if callable(scaler):
            return int(scaler(base))
        return max(1, base + max(0, attacker.stat_mod("STR")) // 4)

    def _update_floating(self, dt: float) -> None:
        for item in list(self.floating):
            item.age += dt
            item.y -= 18 * dt
            if item.age >= item.life:
                self.floating.remove(item)

    def add_fx(self, kind: str, x: float, y: float, life: float,
               color=(255, 236, 190), wait: float = 0.0, **data) -> dict:
        """Announce a purely visual effect; it never influences the rules.

        ``wait`` holds it back until the blow that causes it has come down.
        """
        effect = dict(kind=kind, x=float(x), y=float(y), life=max(0.05, life), age=-wait,
                      color=tuple(color[:3]), seed=(len(self.fx) * 31 + int(self.time * 977)) & 0xFFFF,
                      **data)
        self.fx.append(effect)
        if len(self.fx) > 48:
            del self.fx[0]
        return effect

    def play_attack_anim(self, attacker: Entity, windup: float, recovery: float = 0.30,
                         kind: str = "melee") -> None:
        """Start the visible attack of a creature (also for boss specials)."""
        attacker.attack_anim_elapsed = 0.0
        attacker.attack_anim_windup = max(0.05, float(windup))
        attacker.attack_anim_total = attacker.attack_anim_windup + recovery
        attacker.attack_anim_kind = kind
        attacker.attack_facing = attacker.facing
        attacker.attack_anim_count = int(getattr(attacker, "attack_anim_count", 0)) + 1

    def _update_visuals(self, dt: float) -> None:
        for index in range(len(self.fx) - 1, -1, -1):
            effect = self.fx[index]
            effect["age"] += dt
            if effect["age"] >= effect["life"]:
                self.fx.pop(index)
        for index in range(len(self.visuals) - 1, -1, -1):
            burst = self.visuals[index]
            burst.age += dt
            if burst.age >= burst.life:
                self.visuals.pop(index)
        for index in range(len(self.quakes) - 1, -1, -1):
            quake = self.quakes[index]
            quake["age"] = float(quake.get("age", 0.0)) + dt
            if quake["age"] >= (float(quake.get("life", 0.7))
                                 + float(quake.get("delay", 0.0))):
                self.quakes.pop(index)

    def spawn_quake(self, x: float, y: float, radius: float = 2.4,
                    life: float = 0.7, color: tuple[int, int, int] = (206, 170, 96)) -> None:
        """A short dust ring for a ground slam (no gameplay effect)."""
        self.quakes.append({"x": float(x), "y": float(y),
                           "radius": float(radius), "life": float(life),
                           "age": 0.0, "color": color})
        if len(self.quakes) > 24:
            self.quakes.pop(0)

    def start_ankh_rain(self, x: float, y: float, duration: float = 3.0) -> None:
        self.ankh_rain_timer = float(duration)
        self.ankh_rain_pos = (float(x), float(y))

    # --- Dew Vial / Dewdrop / Blessed Ankh visuals ----------------------
    def spawn_dewdrop_fx(self, x: float, y: float, variant: int = 0,
                         life: float = 0.55) -> dict:
        """Show one collected Dewdrop rising from a trampled grass tile."""
        effect = {
            "x": float(x), "y": float(y), "age": 0.0,
            "life": max(0.05, float(life)),
            "variant": max(0, min(2, int(variant))),
        }
        self.dewdrop_fx.append(effect)
        if len(self.dewdrop_fx) > 12:
            self.dewdrop_fx.pop(0)
        return effect

    def _update_dewdrop_fx(self, dt: float) -> None:
        for effect in list(self.dewdrop_fx):
            effect["age"] = float(effect.get("age", 0.0)) + dt
            if effect["age"] >= float(effect.get("life", 0.55)):
                self.dewdrop_fx.remove(effect)

    def start_blessed_ankh_fx(self, x: float, y: float) -> dict:
        """Blessed Ankh rising above the hero's head for exactly 2 seconds."""
        from game.core.dew import BLESSED_ANKH_FX_LIFE
        if self.blessed_ankh_fx is None:
            self.blessed_ankh_fx = {}
        effect = self.blessed_ankh_fx
        effect.clear()
        effect.update({"x": float(x), "y": float(y), "age": 0.0,
                       "life": float(BLESSED_ANKH_FX_LIFE),
                       "rise_tiles": 1.9})
        return effect

    def _update_blessed_ankh_fx(self, dt: float) -> None:
        effect = self.blessed_ankh_fx
        if effect is None:
            return
        effect["age"] = float(effect.get("age", 0.0)) + dt
        if effect["age"] >= float(effect.get("life", 2.0)):
            self.blessed_ankh_fx = None

    def _drink_dew_vial(self, player) -> bool:
        """Drink the Dew Vial: heal strictly proportional to its fill."""
        from game.core.dew import DEW_VIAL_MAX, clamp_dew, dew_vial_heal_amount
        charge = clamp_dew(getattr(player, "dew_charge", 0))
        name = item_display_name("dew_vial", player)
        if charge <= 0:
            self.log.add("Harmatfiola üres - taposs magas füvet.", "system")
            self.add_floating(player.x, player.y - 30, "ÜRES", (172, 200, 212))
            self._sfx("click", 0.45)
            return False
        amount = dew_vial_heal_amount(player.max_hp, charge)
        healed = player.heal(amount)
        player.dew_charge = 0
        self._sfx("drink", 0.85)
        if healed > 0:
            self.spawn_heal_effect(player, healed)
        self.add_floating(player.x, player.y - 28, f"+{healed}", (120, 226, 236))
        self.log.add(f"{name}: {charge}/{DEW_VIAL_MAX} töltet, +{healed} HP ({player.hp}/{player.max_hp}).", "heal")
        return True

    def _update_heal_bursts(self, dt: float) -> None:
        for burst in list(self.heal_bursts):
            burst.age += dt
            if burst.age >= burst.life:
                self.heal_bursts.remove(burst)

    def spawn_heal_effect(self, entity, amount: float = 1.0) -> HealBurst:
        """Show the red '+' healing motes around ``entity``."""
        burst = HealBurst(entity.x, entity.y, strength=max(0.6, min(3.0, amount / 8.0)))
        self.heal_bursts.append(burst)
        # Keep the effect list bounded even after a long fight.
        if len(self.heal_bursts) > 24:
            del self.heal_bursts[:-24]
        return burst

    def _update_curse_fx(self, dt: float) -> None:
        for effect in list(self.curse_fx):
            effect["age"] = float(effect.get("age", 0.0)) + dt
            if effect["age"] >= float(effect.get("life", 1.8)):
                self.curse_fx.remove(effect)

    def _update_level_up_fx(self, dt: float) -> None:
        for effect in list(self.level_up_fx):
            effect["age"] = float(effect.get("age", 0.0)) + dt
            if effect["age"] >= float(effect.get("life", 2.0)):
                self.level_up_fx.remove(effect)

    def spawn_level_up_star(self, entity=None) -> dict:
        """Start the level-up star at the hero's centre (visual only)."""
        target = entity if entity is not None else self.player
        effect = {"x": float(target.x), "y": float(target.y),
                  "age": 0.0, "life": 2.0}
        self.level_up_fx.append(effect)
        if len(self.level_up_fx) > 6:
            del self.level_up_fx[:-6]
        return effect

    def grant_xp(self, amount: int) -> bool:
        """Give the hero XP and play the star when a new level is reached."""
        leveled = self.player.gain_xp(amount, self.roller, self.log)
        if leveled:
            self.spawn_level_up_star(self.player)
            points = self.player.usable_talent_points()
            if points:
                self.log.add(f"Képességfa: {points} elkölthető pont.", "system")
                self.add_floating(self.player.x, self.player.y - 52,
                                  "+1 KÉPESSÉGPONT", (248, 214, 92))
        return leveled

    def spawn_curse_smoke(self, entity, mode: str = "in",
                          life: float = 1.8) -> dict:
        """Black smoke sinking into the hero, or white smoke leaving it."""
        effect = {"x": float(entity.x), "y": float(entity.y),
                  "mode": "out" if mode == "out" else "in",
                  "age": 0.0, "life": float(life)}
        self.curse_fx.append(effect)
        if len(self.curse_fx) > 4:
            del self.curse_fx[:-4]
        return effect

    def add_burst(self, x: float, y: float, color: tuple[int, int, int],
                  life: float = 1.1, radius: float = 3.0) -> AbilityBurst:
        burst = AbilityBurst(x=x, y=y, color=color, life=life, radius=radius)
        self.visuals.append(burst)
        # Cap burst spam during boss explosions and multi-hit abilities.
        if len(self.visuals) > 64:
            self.visuals.pop(0)
        return burst

    def screen_flash(self, color, hold: float, fade: float) -> None:
        """The whole picture turns ``color`` and clears again in ``fade`` s."""
        self.flash = [tuple(color), hold + fade, max(0.05, fade)]

    @property
    def flash_alpha(self) -> int:
        if self.flash is None:
            return 0
        return int(255 * min(1.0, self.flash[1] / self.flash[2]) ** 1.4)

    def trigger_shake(self, duration: float = 1.0, strength: float = 0.35) -> None:
        """Request a short screen shake (visual only, no gameplay effect)."""
        self.shake_timer = max(self.shake_timer, max(0.0, float(duration)))
        self.shake_strength = max(self.shake_strength, max(0.0, float(strength)))

    # --- thrown weapons ----------------------------------------------------
    def throw_weapon(self, key: str, aim: tuple[float, float] | None = None) -> bool:
        """Hurl a carried throwing weapon toward ``aim``.

        One copy leaves the pack at the moment of the throw.  A round cached
        sphere flies to the chosen point (or the weapon's range limit), and
        if the weapon is still intact it stays on the floor there, ready to
        be picked up.  A hit wears one point off its durability; at zero it
        shatters and is gone for good.
        """
        player = self.player
        if not is_thrown_weapon(key):
            return False
        if player.pending is not None or player.statuses.stunned:
            self.log.add("Most nem tudsz dobni.", "combat")
            return False
        base, _upgrade = split_upgrade(key)
        weapon = WEAPONS.get(base)
        if player.hero_class == "mesterlovesz":
            self.log.add("A Mesterlövész nem használ dobófegyvert.", "system")
            return False
        if weapon is None or player.item_count(key) <= 0:
            self.log.add(f"Nincs nálad: {item_display_name(key, player)}.", "system")
            return False
        ax, ay = aim if aim is not None else (
            player.x + player.facing[0] * TILE, player.y + player.facing[1] * TILE)
        dx, dy = ax - player.x, ay - player.y
        distance = math.hypot(dx, dy)
        if distance >= 1.0 and not self.aim_in_front(player, (ax, ay)):
            self._reject_backward_shot(player)
            return False
        if distance < 1.0:
            # A quick-slot throw with the cursor over the HUD still hurls the
            # weapon forward instead of dropping it on the hero's toes.
            dx, dy = player.facing if any(player.facing) else (1.0, 0.0)
            distance = min(max(2.0, weapon.reach * 0.6), weapon.reach) * TILE
        ux, uy = dx / distance, dy / distance
        distance = min(distance, max(1.5, weapon.reach) * TILE)
        target = (player.x + ux * distance, player.y + uy * distance)
        # God Mode: every throwing weapon is endless and unbreakable, so the
        # copy never leaves the pack.
        godmode = bool(getattr(player, "godmode", False))
        if not godmode and not player.consume_thrown_weapon(key):
            return False
        # A fresh weapon starts with its full hit budget; the same exact item
        # key keeps its remaining hits while it lies on the floor.
        player.thrown_uses.setdefault(key, player.thrown_max(key))
        style = AttackStyle(
            name=item_display_name(key, player),
            dice=player.upgraded_dice(key),
            windup=0.0,
            cooldown=0.45,
            reach=max(1.5, weapon.reach),
            ranged=True,
            projectile_speed=weapon.projectile_speed or 620.0,
            hit_bonus=weapon.hit_bonus,
            damage_type=weapon.damage_type,
            status_key=weapon.status_key,
            color=weapon.color,
        )
        self.fire_projectile(player, style, target, model_key=key, limit=distance)
        player.attack_cooldown = (0.0 if self._cooldown_free(player)
                                  else max(player.attack_cooldown, 0.35))
        self.add_burst(player.x, player.y, weapon.color, life=0.45, radius=1.1)
        self.add_floating(player.x, player.y - 30, "ELDOBVA", weapon.color)
        player.combo_move = ("throw", self.time)
        self.log.add(f"Eldobva: {item_display_name(key, player)}.", "combat")
        return True

    def _land_thrown_weapon(self, projectile: Projectile, x: float, y: float) -> None:
        """Wear the weapon down after a hit, or leave it lying where it fell."""
        key = projectile.model_key
        if not key:
            return
        if getattr(self.player, "godmode", False):
            # God Mode: the thrown weapon neither wears down nor drops.
            return
        name = item_display_name(key, self.player)
        if projectile.thrown_hit:
            player = self.player
            remaining = player.thrown_uses.get(key)
            if remaining is None:
                remaining = player.thrown_max(key)
            remaining = int(remaining) - 1
            if remaining <= 0:
                player.thrown_uses.pop(key, None)
                # Defensive cleanup: a broken single weapon never stays in
                # the pack, the held-weapon list or a dropped stack.  Other
                # untouched copies of the same stack stay valid items.
                if player.item_count(key) <= 0:
                    player.inventory.pop(key, None)
                    if key in player.weapons:
                        player.weapons.remove(key)
                        player.weapon_upgrades.pop(key, None)
                    if player.weapon_key == key:
                        player.weapon_key = player.weapons[0] if player.weapons else ""
                self.add_burst(x, y, (210, 190, 160), life=0.55, radius=0.9)
                self.add_floating(x, y - 26, "ELTÖRT", (240, 78, 70))
                self.log.add(f"A(z) {name} ELTÖRT!", "break")
                self._sfx("shatter", 0.9)
                return
            player.thrown_uses[key] = remaining
            if remaining == 1:
                # One hit left: the next landed hit breaks it, warn in orange
                # with a subtle metallic sound and a floating cue.
                self.add_floating(x, y - 22, "HAMAROSAN ELTÖRIK", (236, 150, 62))
                self.log.add(f"FIGYELEM: a(z) {name} hamarosan el fog törni!",
                             "warning")
                self._sfx("hit_parry", 0.45)
            self.log.add(f"{name}: {remaining} találat.", "system")
            target = projectile.victim
            if target is not None and target.alive and hasattr(target, "lodged"):
                target.lodged.append(key)       # it stays in the slime until the end
                self.add_floating(x, y - 22, "BELERAGADT", (150, 196, 118))
                self.log.add(f"{name} beleragadt: {target.name}.", "combat")
                return
        spot = self.level.snap_to_floor(x, y, 8) or (x, y)
        plants.press(self, (int(spot[0] // TILE), int(spot[1] // TILE)))
        self.level.drop_item(key, "weapon", spot[0], spot[1], dropped=True)
        self.add_floating(spot[0], spot[1] - 22, "FÖLDÖN", (204, 194, 166))
        self.log.add(f"{name} a földre hullott (F: felvétel).", "loot")

    # --- thrown harmful draughts -----------------------------------------
    def throw_potion(self, key: str, x: float, y: float) -> bool:
        """Hurl a harmful draught at ``(x, y)`` as a lingering area attack."""
        player = self.player
        if player.pending is not None:
            self.log.add("Támadás közben nincs dobás.", "system")
            return False
        if not is_throwable_potion(key):
            self.log.add(f"{item_display_name(key, player)} nem dobható el.", "system")
            return False
        if key not in player.identified_potions:
            # Throwing does not teach the hero what the bottle holds.  It must
            # be drunk first; only the identified draught can be hurled safely.
            self.log.add(f"{item_display_name(key, player)}: ismeretlen ital - előbb idd meg.", "system")
            self.add_floating(player.x, player.y - 30, "ELŐBB IGYÁL MEG",
                              (236, 196, 112))
            return False
        if math.hypot(x - player.x, y - player.y) >= 1.0 and \
                not self.aim_in_front(player, (x, y)):
            self._reject_backward_shot(player)
            return False
        if not player.consume(key):
            self.log.add(f"Nincs nálad: {item_display_name(key, player)}.", "system")
            return False
        if key == "liquid_flame":
            # The fire pool itself dies out in under three seconds, but
            # everything it touches keeps burning for ten.
            effect = {"kind": "fire", "life": 2.8,
                      "radius": 2.5 * TILE, "color": (240, 132, 52),
                      "interval": 0.4}
        elif key == "paralytic_gas":
            effect = {"kind": "paralytic", "life": 7.0,
                      "radius": 2.8 * TILE, "color": (242, 208, 72),
                      "interval": 0.35}
        elif key == "corrosive_gas":
            effect = {"kind": "corrosive", "life": 8.0,
                      "radius": 2.8 * TILE, "color": (163, 230, 53),
                      "interval": 0.5}
        else:
            effect = {"kind": "toxic", "life": 10.0,
                      "radius": 2.8 * TILE, "color": (132, 180, 84),
                      "interval": 0.5}
        effect.update({"x": float(x), "y": float(y), "age": 0.0,
                       "ticks": 0.0, "inside": set(), "source": player})
        self.ground_effects.append(effect)
        if len(self.ground_effects) > 12:
            del self.ground_effects[:-12]
        if effect["kind"] == "fire":
            # The shattered bottle splashes the nearby grass alight too.
            reach = int(math.ceil(effect["radius"] / TILE))
            ctx_, cty = int(x // TILE), int(y // TILE)
            for ty in range(cty - reach, cty + reach + 1):
                for tx in range(ctx_ - reach, ctx_ + reach + 1):
                    if math.hypot((tx + 0.5) * TILE - x,
                                   (ty + 0.5) * TILE - y) <= effect["radius"]:
                        self.level.ignite_vegetation(tx, ty, 4.0)
        self.add_burst(x, y, effect["color"], life=0.9, radius=2.6)
        self.add_floating(x, y - 22, "ELDOBVA", effect["color"])
        self.log.add(f"{item_display_name(key, player)}: becsapódik ({effect['life']:.0f} mp).", "magic")
        return True

    def _toxic_cloud_tiles(self, effect: dict) -> list[tuple[int, int]]:
        """Open tiles under a gas lane; the renderer draws its puffs there."""
        x0, y0 = float(effect["x0"]), float(effect["y0"])
        x1, y1 = float(effect["x"]), float(effect["y"])
        reach = float(effect["radius"]) + 0.15 * TILE
        tiles = []
        for ty in range(int((min(y0, y1) - reach) // TILE),
                        int((max(y0, y1) + reach) // TILE) + 1):
            for tx in range(int((min(x0, x1) - reach) // TILE),
                            int((max(x0, x1) + reach) // TILE) + 1):
                if self.level.is_solid_tile(tx, ty):
                    continue
                if self._point_segment_distance((tx + 0.5) * TILE, (ty + 0.5) * TILE,
                                                x0, y0, x1, y1) <= reach:
                    tiles.append((tx, ty))
        return tiles

    def _update_toxic_cloud(self, effect: dict, dt: float) -> None:
        """DM-300's gas lane: it widens in stages and ticks 4 HP / 1.5 s.

        The width is recomputed only when the age crosses a stage boundary,
        never on every tick.
        """
        stages = effect["stages"]
        stage = min(len(stages) - 1, int(
            (float(effect["age"]) + 1e-9) / max(0.1, float(effect["stage_seconds"]))))
        if stage != effect["stage"] or "tiles" not in effect:
            if stage != effect["stage"]:
                self.toxic_stage_updates += 1
            effect["stage"] = stage
            effect["width_tiles"] = int(stages[stage])
            effect["radius"] = float(stages[stage]) * 0.5 * TILE
            effect["tiles"] = self._toxic_cloud_tiles(effect)
        player = self.player
        if player is None or not getattr(player, "alive", True):
            return
        inside = self._point_segment_distance(
            player.x, player.y, float(effect["x0"]), float(effect["y0"]),
            float(effect["x"]), float(effect["y"])
        ) <= float(effect["radius"]) + player.radius * 0.5
        if not inside:
            effect["hero_timer"] = 0.0
            return
        # One 4 HP tick per full 1.5 seconds in the gas; a brief graze never
        # deals partial damage.
        tick = float(effect["tick_seconds"])
        timer = float(effect.get("hero_timer", 0.0)) + dt
        while timer + 1e-9 >= tick:
            timer -= tick
            damage = int(effect["tick_damage"])
            self.apply_damage(player, damage, "toxic", None, show=False)
            self.add_floating(player.x, player.y - 26, f"-{damage}",
                              (164, 208, 104))
        effect["hero_timer"] = max(0.0, timer)

    def _update_ground_effects(self, dt: float) -> None:
        """Tick every lingering thrown potion and hurt whoever stands in it."""
        for index in range(len(self.ground_effects) - 1, -1, -1):
            if index >= len(self.ground_effects):
                continue                        # a death cleared the air meanwhile
            effect = self.ground_effects[index]
            effect["age"] += dt
            kind = effect["kind"]
            if kind == "wand_gas":
                if not wands.update_gas(self, effect, dt) and index < len(self.ground_effects):
                    self.ground_effects.pop(index)
                continue
            if kind == traps.FIELD:
                if not traps.update_field(self, effect, dt) and effect in self.ground_effects:
                    self.ground_effects.remove(effect)
                continue
            if kind == "toxic_cloud":
                self._update_toxic_cloud(effect, dt)
                if float(effect["age"]) >= float(effect.get("life", 10.0)):
                    self.ground_effects.pop(index)
                continue
            radius = float(effect["radius"])
            ex, ey = float(effect["x"]), float(effect["y"])
            expired = effect["age"] >= float(effect["life"])
            source = effect.get("source")
            effect["ticks"] = float(effect.get("ticks", 0.0)) + dt
            interval = max(0.05, float(effect.get("interval", 0.5)))
            striking = effect["ticks"] >= interval
            if striking:
                effect["ticks"] -= interval
            for entity in list(self.all_entities()):
                inside = math.hypot(entity.x - ex, entity.y - ey) <= \
                    radius + entity.radius * 0.5
                was_inside = entity in effect["inside"]
                if not inside and was_inside:
                    effect["inside"].discard(entity)
                    if kind == "toxic" and entity.alive:
                        self._leave_cloud_status(entity, "poison", 3.0)
                        if entity.is_player:
                            self.log.add("Mérgező felhő: 3 mp méreg.", "damage")
                    elif kind == "corrosive" and entity.alive:
                        self._leave_cloud_status(entity, "corrosion", 3.0)
                        if entity.is_player:
                            self.log.add("Maró felhő: 3 mp nyálka.", "damage")
                if not inside:
                    continue
                if entity.is_player and entity.hero_class == "vador" \
                        and class_talents.in_grass(self.level, entity):
                    continue            # Erdő gyermeke: the grass shelters him
                effect["inside"].add(entity)
                if not was_inside and not expired:
                    # A harmful draught from the hero alerts every enemy that
                    # steps into the cloud, even before the first damage tick.
                    if entity.team == "enemy" and source is not None:
                        self._provoke(entity, source)
                    # Entering a gas cloud applies its full status at once,
                    # before the first damage tick, so the hero and monsters
                    # both carry the poison/corrosion out of the area.
                    if kind == "toxic" and "undead" not in getattr(entity, "traits", set()):
                        entity.statuses.add(make_effect("poison", duration=10.0))
                    elif kind == "corrosive":
                        entity.statuses.add(make_effect("corrosion", duration=10.0))
                if expired or not striking:
                    continue
                if kind == "fire":
                    if not getattr(entity, "fire_immune", False):
                        self.apply_damage(entity, 3 + self.level.floor // 2, "fire",
                                          source, show=False)
                        entity.statuses.add(make_effect("burn", duration=10.0))
                elif kind == "paralytic":
                    entity.statuses.add(make_effect("stun", duration=0.8))
                    if entity.is_player:
                        self.log.add("Bénító gáz: amíg benne állsz, mozdulni sem tudsz.", "damage")
                elif kind == "toxic":
                    if "undead" in getattr(entity, "traits", set()):
                        continue
                    self.apply_damage(entity, 1 + self.level.floor // 5, "poison",
                                      source, show=False)
                elif kind == "corrosive":
                    self.apply_damage(entity, 1 + self.level.floor // 5, "acid",
                                      source, show=False)
            if expired:
                if index < len(self.ground_effects) and self.ground_effects[index] is effect:
                    self.ground_effects.pop(index)
                elif effect in self.ground_effects:
                    self.ground_effects.remove(effect)
                for entity in list(effect["inside"]):
                    if not entity.alive:
                        continue
                    if kind == "toxic":
                        self._leave_cloud_status(entity, "poison", 3.0)
                    elif kind == "corrosive":
                        self._leave_cloud_status(entity, "corrosion", 3.0)
                effect["inside"].clear()

    @staticmethod
    def _leave_cloud_status(entity: Entity, key: str, duration: float) -> None:
        """Cap a cloud's lingering status instead of extending it."""
        effect = entity.statuses.get(key)
        if effect is None:
            entity.statuses.add(make_effect(key, duration=duration))
        else:
            effect.remaining = min(effect.remaining, duration)

    # --- timers / statuses ---------------------------------------------------
    def _update_entity_timers(self, dt: float) -> None:
        for entity in self.all_entities():
            if entity.is_player:
                entity.tick_cooldowns(dt)
                entity.invulnerable_timer = max(
                    0.0, float(getattr(entity, "invulnerable_timer", 0.0)) - dt)
            else:
                entity.attack_cooldown = max(0.0, entity.attack_cooldown - dt)
                for key in list(entity.cooldowns):
                    entity.cooldowns[key] = max(0.0, entity.cooldowns[key] - dt)
            if entity.attack_anim_elapsed >= 0.0:
                entity.attack_anim_elapsed += dt
                if entity.attack_anim_elapsed < entity.attack_anim_windup:
                    entity.attack_facing = entity.facing
                if entity.attack_anim_elapsed >= entity.attack_anim_total:
                    entity.attack_anim_elapsed = -1.0

            if entity.is_player:
                for healed in entity.tick_heal_queue(dt):
                    self.spawn_heal_effect(entity, healed)
                    self.add_floating(entity.x, entity.y - 22, f"+{healed}",
                                      (238, 118, 118))

            had_levitation = entity.is_player and entity.statuses.has("levitate")
            chill = entity.statuses.get("chill")
            for effect, damage in entity.statuses.tick(dt):
                self.apply_damage(entity, damage, effect.damage_type, None, show=False)
                if entity is self.player:
                    self.log.add(f"{effect.name}: {damage} sebzés ({self.player.hp}/{self.player.max_hp} HP).",
                                 "damage")
            if chill is not None and chill.potency and entity.alive \
                    and not entity.statuses.has("chill"):
                self.freeze_hero(entity)
            if had_levitation and not entity.statuses.has("levitate"):
                self._resolve_levitation_expiry(entity)

            if entity.pending is not None:
                if entity.statuses.stunned:
                    self._interrupt(entity, "kábultság")
                    continue
                entity.pending.timer -= dt
                if entity.pending.timer <= 0:
                    pending = entity.pending
                    entity.pending = None
                    self._resolve_pending(entity, pending)

            # Water washes Goo's acid off the player.
            if entity.is_player and self.level.is_water(entity.x, entity.y):
                removed = entity.statuses.clear_washable()
                if removed:
                    if "burn" in removed and "corrosion" in removed:
                        self.log.add("Víz: lángok és nyálka lemosva.", "system")
                    elif "burn" in removed:
                        self.log.add("Víz: égés eloltva.",
                                     "system")
                    else:
                        self.log.add("Víz: nyálka lemosva.", "system")

    def _resolve_levitation_expiry(self, player: Entity) -> None:
        """The levitation ran out while the hero stood above the void."""
        if player is None or not player.alive:
            return
        if self.level.tile_at_px(player.x, player.y) != CHASM:
            return
        loss = max(1, int(round(player.max_hp * 0.5)))
        # Route the fall through the ordinary damage gate so God Mode and the
        # Ankh's invulnerability window protect the hero here too.  A normal
        # hero still loses exactly half of their maximum HP.
        dealt = self.apply_damage(player, loss, "physical", None, show=False)
        if dealt == 0:
            guard = "a God Mode" if getattr(player, "godmode", False) else \
                "az Ankh védelme"
            self.log.add(f"Levitáció vége szakadék fölött - {guard} felfogja.", "system")
            self.add_floating(player.x, player.y - 38, "HALHATATLAN",
                              (244, 214, 120))
        else:
            self.log.add(f"Zuhanás: -{dealt} HP (max HP fele).", "damage")
            self.add_floating(player.x, player.y - 38, f"ZUHANÁS -{dealt}",
                              (196, 174, 232))
        self.add_burst(player.x, player.y, (196, 174, 232), life=1.2, radius=2.6)
        if not player.alive:
            return
        spot = self.level.nearest_walkable(player.x, player.y, rng=self.rng)
        player.x, player.y = spot
        player.z = 0.0
        self.level.update_fov(player.x, player.y, force=True)

    def _interrupt(self, entity: Entity, reason: str) -> None:
        if entity.pending is None:
            return
        entity.pending = None
        who = "A támadásod" if entity.is_player else f"{entity.name} támadása"
        self.log.add(f"{who} megszakadt ({reason}).", "combat")
        self.add_floating(entity.x, entity.y - 18, "MEGSZAKÍTVA", (230, 200, 120))

    # --- player actions ------------------------------------------------------
    def _cooldown_free(self, player=None) -> bool:
        """True while the Dojo no-cooldown mode is active for this hero."""
        who = player if player is not None else getattr(self, "player", None)
        return bool(getattr(who, "no_ability_cooldown", False)
                    or getattr(self, "no_ability_cooldown", False))

    def player_attack(self, target: Entity | None, aim: tuple[float, float] | None = None) -> bool:
        player = self.player
        if not player.alive or player.statuses.stunned:
            return False
        if not self._cooldown_free(player) and (
                player.pending is not None or player.attack_cooldown > 0):
            return False
        style = player.attack_style()
        if target is None and aim is None:
            return False
        if target is not None:
            aim = (target.x, target.y)
        if style.ranged and not self.aim_in_front(player, aim):
            self._reject_backward_shot(player)
            return False
        if target is None and not style.ranged:
            return False
        # A succubus' charm blocks a melee blow on that one demoness.  Any
        # other enemy, and every ranged weapon, stays usable.
        if (target is not None and target is not player and not style.ranged
                and float(getattr(target, "charm_timer", 0.0)) > 0.0):
            self.log.add(f"Elcsábítva: {target.name} nem üthető közelharcban.", "combat")
            self.add_floating(player.x, player.y - 36, "ELCSÁBÍTVA",
                              (236, 120, 186))
            return False
        if target is not None and target.alive and not style.ranged:
            dist = player.distance_tiles(target)
            if not self.in_reach(player, target, style) \
                    and not talents.blink_to(self, player, target, style):
                # Walk-up is intentionally manual: show the range instead.
                self.log.add(f"Célpont túl messze ({dist:.1f} csempe, max {style.reach:.1f}).", "combat")
                return False
        surprise.aim(self, player, target)
        pending = PendingAttack(
            style=style,
            timer=style.windup,
            duration=style.windup,
            target=target,
            aim=aim,
            kind="weapon",
        )
        if self._cooldown_free(player):
            # Instant reuse: resolve at once, leave no cooldown or pending lock.
            player.pending = None
            player.attack_cooldown = 0.0
            self._resolve_pending(player, pending)
        else:
            player.pending = pending
            player.attack_cooldown = style.cooldown
        self._player_weapon_sfx("attack", volume=0.9)
        return True

    def begin_ability(self, key: str, aim: tuple[float, float] | None = None,
                      target: Entity | None = None) -> bool:
        """Start the hero's class ability identified by ``key``.

        The ability data (dice, cooldown, scaling, status) comes from
        :mod:`game.data.abilities`; this method only validates the command and
        starts the windup.  The actual effect resolves in ``_resolve_ability``.
        """
        player = self.player
        if not player.alive or player.statuses.stunned:
            return False
        if key == "aimed_shot" and class_talents.special_shot(self, player):
            return True                 # the sniper's mark is spent
        free = self._cooldown_free(player)
        if not free and player.pending is not None:
            return False
        ability = player.abilities.get(key)
        if ability is None or (not free and not player.ability_ready(key)):
            return False
        if target is not None and getattr(target, "alive", False):
            aim = (target.x, target.y)
            if ability.kind == "strike" and \
                    player.distance_tiles(target) > ability.reach + target.radius / TILE:
                talents.blink_to(self, player, target, player.attack_style())
            if ability.kind in ("strike", "projectile", "mark"):
                if not self.level.has_los((player.x, player.y), (target.x, target.y)):
                    self.log.add(f"{ability.name}: nincs rálátás a célpontra.", "combat")
                    return False
                dist = player.distance_tiles(target)
                if dist > ability.reach + target.radius / TILE:
                    self.log.add(f"{ability.name}: túl messze ({dist:.1f}/{ability.reach:.1f}).", "combat")
                    return False
        if aim is None:
            aim = (player.x + player.facing[0] * 80, player.y + player.facing[1] * 80)
        # Only targeted/directed abilities need the hero to face the target;
        # area effects (nova, smoke, chain lightning) work in any direction.
        if ability.kind in ("projectile", "trap", "mark", "strike") \
                and not self.aim_in_front(player, aim):
            self._reject_backward_shot(player)
            return False
        if ability.kind in talents.ABILITY_KINDS \
                and not talents.can_begin(self, player, ability, aim, target):
            return False
        style = AttackStyle(
            ability.name, Dice(*ability.dice), ability.windup, ability.cooldown,
            reach=ability.reach,
            ranged=ability.kind in ("projectile", "trap"),
            projectile_speed=ability.projectile_speed,
            hit_bonus=ability.hit_bonus,
            damage_type=ability.damage_type,
            color=ability.color,
        )
        pending = PendingAttack(
            style=style, timer=ability.windup, duration=ability.windup,
            target=target if target is not None and target.alive else None,
            aim=aim, kind=ability.kind, ability=key,
        )
        if free:
            # No cooldown: cast instantly and stay ready for the next command.
            player.pending = None
            player.cooldowns[key] = 0.0
            player.combo_move = (key, self.time)    # the visible gesture
            self._resolve_ability(player, pending, ability)
        else:
            player.pending = pending
            player.cooldowns[key] = ability.cooldown
            if ability.scale == "INT":
                self.add_fx("gather", player.x, player.y, ability.windup,
                            ability.color, target=player)
        # Every active ability gets its own visible effect: a rune ring that
        # expands, fades and disappears.  The third (super) ability casts a
        # larger, longer-lived ring; the others get a tighter one on key 2/3,
        # so each button always answers with a distinct visual.
        index = list(player.abilities).index(key)
        super_cast = index == 2
        self.add_burst(player.x, player.y, ability.color,
                       life=1.25 if super_cast else 0.85,
                       radius=max(2.6, ability.radius) if super_cast
                       else max(1.5, ability.radius * 0.7))
        self.add_floating(player.x, player.y - 34, ability.name.upper(),
                          ability.color)
        return True

    def _drink_unknown_harmful(self, key: str, player: Entity) -> None:
        """The first, unknowing sip of a harmful draught: identify + hit.

        A known harmful potion is only ever thrown, but before its colour has
        been learned the hero cannot know what the bottle holds and drinks it.
        The full effect lands immediately, exactly as the label promises.
        """
        name = CONSUMABLES[key].name
        self.log.add(f"Ismeretlen ital: {name} - a hatás azonnal sújt.", "damage")
        if key == "liquid_flame":
            player.statuses.add(make_effect("burn", duration=10.0))
            self.log.add("Láng ital: 10 mp égés.", "damage")
            self.add_floating(player.x, player.y - 34, "LÁNGRA LOBBANSZ",
                              (255, 156, 58))
            self.add_burst(player.x, player.y, (242, 132, 52), life=1.1,
                           radius=2.2)
            tx, ty = int(player.x // TILE), int(player.y // TILE)
            self.level.ignite_vegetation(tx, ty, 2.0)
        elif key == "toxic_gas":
            player.statuses.add(make_effect("poison", duration=10.0))
            self.log.add("Méreg ital: 10 mp méreg.", "damage")
            self.add_floating(player.x, player.y - 34, "MÉRGEZETT", (132, 200, 92))
            self.add_burst(player.x, player.y, (132, 180, 84), life=1.0,
                           radius=2.0)
        elif key == "corrosive_gas":
            player.statuses.add(make_effect("corrosion", duration=10.0))
            self.apply_damage(player, 3 + self.level.floor // 3, "acid", None)
            self.log.add("Maró ital: 10 mp nyálka.",
                         "damage")
            self.add_floating(player.x, player.y - 34, "MARÓ", (198, 238, 92))
            self.add_burst(player.x, player.y, (163, 230, 53), life=1.0,
                           radius=2.0)
        else:
            player.statuses.add(make_effect("stun", duration=3.0))
            self.log.add("Bénító ital: 3 mp kábultság.", "damage")
            self.add_floating(player.x, player.y - 34, "MEGBÉNULVA", (226, 214, 116))
            self.add_burst(player.x, player.y, (150, 196, 118), life=1.0,
                           radius=2.0)

    def _scroll_status(self, enemy: Entity, key: str, duration: float) -> bool:
        """A scroll or a draught never fizzles on ordinary creatures.

        Only bosses may still resist with a saving throw.
        """
        if getattr(enemy, "is_boss", False):
            if key == "terror":
                return False
            return self.try_status(enemy, key, dc=13, stat="WIS",
                                   duration=duration)
        effect = make_effect(key, duration=duration)
        enemy.statuses.add(effect)
        self.add_floating(enemy.x, enemy.y - 32, effect.name, effect.color)
        return True

    def _log_area(self, item, effect: str, hits: int) -> None:
        reached = f"{hits} ellenfél" if hits else "nincs ellenfél a közelben"
        self.log.add(f"{item.name}: {effect} ({reached}).", "magic")

    def use_item(self, key: str, target: Entity | None = None) -> bool:
        player = self.player
        if player.pending is not None:
            self.log.add("Támadás közben nincs tárgyhasználat.", "system")
            return False
        item = CONSUMABLES.get(split_upgrade(key)[0] if is_wand(key) else key)
        if item is None:
            self.log.add(f"Nincs nálad: {item_display_name(key, player)}.", "system")
            return False
        if key == "dew_vial":
            if player.item_count("dew_vial") <= 0:
                self.log.add("Nincs nálad Harmatfiola.", "system")
                return False
            return self._drink_dew_vial(player)
        if item.kind == "wand":
            return wands.zap(self, key, None)
        if item.kind == "seed":
            return plants.throw_seed(self, key, (player.x, player.y))
        if item.kind in ("ring", "necklace"):
            return False                        # worn, never used up
        if key in SCROLL_KEYS:
            player.statuses.remove(BUBBLE_KEY)      # reading breaks the bubble
        harmful = is_throwable_potion(key)
        was_unknown_harmful = harmful and key not in player.identified_potions
        if harmful and not was_unknown_harmful:
            # Once the hero knows what the bottle is, it is a throwing weapon:
            # never drunk again.  Unknown draughts fall through to the sip.
            self.log.add(f"{item.name}: csak dobható.", "system")
            self.add_floating(player.x, player.y - 30, "CSAK DOBHATÓ",
                              (240, 176, 96))
            return False
        uses_cooldown = key in POTION_KEYS or key in SCROLL_KEYS \
            or item.kind == "food"
        if uses_cooldown:
            reason = player.consume_guard(key)
            if reason:
                self.log.add(reason, "system")
                self.add_floating(player.x, player.y - 30, "VÁRJ", (236, 196, 112))
                return False
        if key == "mirror_image" and self.mirror_image_count() >= MIRROR_IMAGE_LIMIT:
            # A floor holds at most two living copies: never waste a scroll.
            self.log.add("Két tükörkép él - a tekercs megmarad.", "system")
            self.add_floating(player.x, player.y - 30, "MAX 2 TÜKÖRKÉP",
                              (196, 212, 236))
            return False
        if not player.consume(key):
            self.log.add(f"Nincs nálad: {item_display_name(key, player)}.", "system")
            return False
        if uses_cooldown:
            player.note_consumed(key)
            if key in SCROLL_KEYS:
                talents.scroll_read(self, player, key)
            elif item.kind == "food":
                talents.meal_eaten(self, player)
            else:
                class_talents.potion_drunk(self, player, key)
        # The first use reveals the type for the rest of the run.  Until then
        # the inventory only shows the potion's colour or the scroll's rune.
        revealed = False
        if key in POTION_KEYS:
            revealed = player.identify_potion(key)
        elif key in SCROLL_KEYS:
            revealed = player.identify_scroll(key)
        if revealed:
            self.log.add(f"Felismerted: {item.name}.", "magic")
            self.add_floating(player.x, player.y - 34, "FELISMERVE",
                              (236, 224, 150))
        if key in SCROLL_KEYS or item.kind in ("identify", "remove_curse"):
            self._sfx("scroll", 0.85)
        elif key in POTION_KEYS or item.kind in ("heal", "antidote", "holy",
                                                  "ward", "strength", "might",
                                                  "experience", "frost", "haste",
                                                  "invisibility", "levitation",
                                                  "mind_vision", "purity",
                                                  "terror", "recharging",
                                                  "challenge"):
            self._sfx("potion", 0.85)
        elif item.kind == "food":
            self._sfx("eat", 0.7)
        if was_unknown_harmful:
            self._drink_unknown_harmful(key, player)
            return True
        if item.kind == "heal" and key in HEAL_FRACTIONS:
            # Share-of-max-HP healing: strong early, still useful in the deep.
            scale = max(HEAL_MIN_SCALE,
                        1.0 - max(0, self.level.floor - 1) * HEAL_DEPTH_FALLOFF)
            total = max(1, int(round(player.max_hp * HEAL_FRACTIONS[key] * scale)))
            removed_bleed = player.statuses.remove("bleed") is not None
            if key == "small_heal":
                instant = max(1, int(round(player.max_hp * 0.15 * scale)))
                healed = player.heal(instant)
                rest = max(0, total - instant)
                if rest:
                    # +5% / +3% / +2% of max HP over ten seconds.
                    parts = ((3.5, int(round(rest * 0.50))),
                             (6.5, int(round(rest * 0.30))),
                             (10.0, rest - int(round(rest * 0.50))
                              - int(round(rest * 0.30))))
                    for delay, amount in parts:
                        player.queue_heal(delay, amount)
                self.log.add(
                    f"{item.name}: +{healed} HP, +{max(0, rest)} HP/10 mp ({player.hp}/{player.max_hp}).", "heal")
                self.add_floating(player.x, player.y - 26, f"+{healed}",
                                  (236, 116, 116))
            else:
                healed = player.heal(total)
                self.log.add(
                    f"{item.name}: +{healed} HP ({player.hp}/{player.max_hp})." + (" Vérzés eláll." if removed_bleed else ""), "heal")
                self.add_floating(player.x, player.y - 26, f"+{healed}",
                                  (236, 116, 116))
            # A healing draught also eases the sharpest pains: the bleeding
            # stops and a fall's limp / a slowing hex fades with it.
            eased = []
            for pain_key in ("cripple", "slow"):
                if player.statuses.remove(pain_key) is not None:
                    eased.append(pain_key)
            if eased:
                self.log.add(f"{item.name}: enyhül ({', '.join(eased)}).",
                             "magic")
            self.spawn_heal_effect(player, total)
        elif item.kind == "heal":
            # Scrolls and other dice-based cures keep their own roll.
            rolled = self.roller.roll_dice(item.dice)
            healed = player.heal(rolled.total)
            player.statuses.remove("bleed")
            self.log.add(f"{item.name}: +{healed} HP ({player.hp}/{player.max_hp}).", "heal")
            self.add_floating(player.x, player.y - 26, f"+{healed}", (110, 220, 120))
            self.spawn_heal_effect(player, rolled.total)
        if item.kind == "food":
            rolled = self.roller.roll_dice(item.dice)
            healed = player.heal(rolled.total)
            self.log.add(f"{item.name}: +{healed} HP ({player.hp}/{player.max_hp}).", "heal")
            self.add_floating(player.x, player.y - 26, f"+{healed}", (110, 220, 120))
            self.spawn_heal_effect(player, rolled.total)
            satiety = {"meat": 120.0, "fruit": 60.0,
                       "bread": 30.0, "ration": 300.0}.get(key, 30.0)
            player.feed(satiety)
            minutes = int(satiety // 60)
            seconds = int(satiety % 60)
            span = f"{minutes} perc" if not seconds else f"{minutes}:{seconds:02d}"
            self.log.add(f"{item.name}: +{span} jóllakottság ({player.hunger_label}).",
                         "system")
            self.add_floating(player.x, player.y - 44, "JÓLLAKOTT", (196, 206, 128))
        elif item.kind == "antidote":
            active = [effect.name for effect in player.statuses.effects.values()
                      if effect.key in ("poison", "corrosion")]
            player.cure()
            player.statuses.add(make_effect("poison_ward", duration=30.0))
            text = ", ".join(active) if active else "nem volt aktív méreg"
            self.log.add(f"{item.name}: {text} semlegesítve; 30 mp védelem.", "magic")
            self.add_floating(player.x, player.y - 26, "MÉREGTELEN", (120, 210, 120))
        elif item.kind == "holy":
            rolled = self.roller.roll_dice(item.dice)
            self.log.add(f"{item.name}: szent fény ({rolled.detail()}).", "magic")
            self.add_burst(player.x, player.y, (240, 232, 170), life=0.9,
                           radius=3.2)
            for entity in self.all_entities():
                if entity.team == "enemy" and entity.distance_tiles(player) <= 3.2:
                    duration = 0
                    if "undead" in getattr(entity, "traits", set()):
                        self.apply_damage(entity, rolled.total, "radiant", player)
                        self.add_floating(entity.x, entity.y - 20, "SZENTELT", (230, 230, 160))
            for corpse in list(self.level.corpses):
                if math.hypot(corpse.x - player.x, corpse.y - player.y) <= 3.2 * TILE:
                    corpse.destroy()
                    self.log.add(f"A szentelt víz elpusztítja {corpse.name} tetemét.", "magic")
        elif item.kind == "ward":
            if key == "ring_ward":
                duration, bonus = 12.0, 3
            else:
                duration, bonus = 8.0, 2
            player.statuses.add(make_effect("shield", duration=duration,
                                            ac_bonus=bonus))
            self.log.add(f"{item.name}: -{bonus} AC {duration:.0f} mp-re.", "magic")
        elif item.kind == "strength":
            before = int(player.stats.get("STR", 10))
            player.stats["STR"] = min(25, before + 1)
            gained = player.stats["STR"] - before
            self.log.add(f"{item.name}: STR {before} -> {player.stats['STR']}.", "magic")
            self.add_floating(player.x, player.y - 26, f"+{gained} STR",
                              (236, 178, 96))
        elif item.kind == "might":
            before = int(player.stats.get("STR", 10))
            player.stats["STR"] = min(25, before + 2)
            gained = player.stats["STR"] - before
            self.log.add(f"{item.name}: STR {before} -> {player.stats['STR']}.", "magic")
            self.add_floating(player.x, player.y - 26, f"+{gained} STR",
                              (236, 178, 96))
        elif item.kind == "experience":
            gained_xp = 40 + self.level.floor * 12
            self.grant_xp(gained_xp)
            self.log.add(f"{item.name}: +{gained_xp} tapasztalat.", "magic")
            self.add_floating(player.x, player.y - 26, f"+{gained_xp} XP",
                              (240, 214, 120))
        elif item.kind == "frost":
            radius = 4.0 * TILE
            hits = 0
            for enemy in self.all_entities():
                if enemy.team == "enemy" and enemy.alive and \
                        math.hypot(enemy.x - player.x, enemy.y - player.y) <= radius:
                    self.apply_damage(enemy, 6 + self.level.floor,
                                      "cold", player)
                    if enemy.alive:
                        self._scroll_status(enemy, "stun", 2.5)
                        self._scroll_status(enemy, "slow", 8.0)
                    hits += 1
            self._log_area(item, "fagyos pára", hits)
            self.add_burst(player.x, player.y, (176, 224, 246), life=0.9,
                           radius=4.0)
        elif item.kind == "haste":
            player.statuses.add(make_effect("haste", duration=20.0))
            self.log.add(f"{item.name}: 20 mp sietés.", "magic")
        elif item.kind == "invisibility":
            player.statuses.add(make_effect("invisible", duration=15.0))
            self.log.add(f"{item.name}: 15 mp láthatatlanság.", "magic")
        elif item.kind == "levitation":
            player.statuses.add(make_effect("levitate", duration=20.0))
            self.log.add(f"{item.name}: 20 mp levitáció.", "magic")
        elif item.kind == "mind_vision":
            player.statuses.add(make_effect("mind_vision", duration=20.0))
            self.log.add(f"{item.name}: 20 mp élőlény-látás.", "magic")
            self.add_burst(player.x, player.y, (118, 216, 214), life=1.1,
                           radius=3.0)
        elif item.kind == "purity":
            removed = player.purge_debuffs()
            player.statuses.add(make_effect("poison_ward", duration=10.0))
            self.log.add(f"{item.name}: megtisztulva ({', '.join(removed) or 'nincs rossz hatás'}), 10 mp méregvédelem.", "magic")
            self.add_floating(player.x, player.y - 26, "TISZTA", (238, 238, 224))
        elif item.kind == "identify":
            # Never reveal the whole shelf: one unknown type is uncovered,
            # and that type's every copy becomes known with it.  In normal
            # play the game asks the hero which item to identify instead.
            revealed = None
            for scroll_key in SCROLL_KEYS:
                if scroll_key not in player.identified_scrolls:
                    revealed = scroll_key if player.identify_scroll(scroll_key) else None
                    break
            if revealed is None:
                for potion_key in POTION_KEYS:
                    if potion_key not in player.identified_potions:
                        revealed = potion_key if player.identify_potion(potion_key) else None
                        break
            if revealed is not None:
                self.log.add(f"{item.name}: {CONSUMABLES[revealed].name} felismerve.", "magic")
        elif item.kind == "terror":
            radius = 5.0 * TILE
            hits = 0
            for enemy in self.all_entities():
                if enemy.team == "enemy" and enemy.alive and \
                        math.hypot(enemy.x - player.x, enemy.y - player.y) <= radius:
                    enemy.pending = None
                    enemy.ai_timer = 0.0
                    self._scroll_status(enemy, "terror", 8.0)
                    self._scroll_status(enemy, "weaken", 8.0)
                    hits += 1
            self._log_area(item, "rettegés", hits)
            self.add_burst(player.x, player.y, (196, 120, 210), life=1.0,
                           radius=5.0)
        elif item.kind == "magic_mapping":
            for ty in range(len(self.level.tiles)):
                for tx in range(len(self.level.tiles[ty])):
                    self.level.explored.add((tx, ty))
            # The renderer and the minimap only redraw on a version change.
            self.level.explored_version += 1
            if self.level.open_secrets(list(self.level.secret_doors), self):
                self.log.add("A térkép titkos ajtót is mutat.", "magic")
            self.log.add(f"{item.name}: szinttérkép feltárva.", "magic")
        elif item.kind == "remove_curse":
            removed = player.purge_debuffs()
            player.cure()
            cursed_keys: list[str] = []
            for candidate in [player.weapon_key, player.armor_key,
                              player.helm_key, player.shield_key,
                              *player.inventory]:
                if candidate and candidate not in cursed_keys and is_cursed(candidate):
                    cursed_keys.append(candidate)
            lifted = []
            for cursed_key in cursed_keys:
                result = player.break_curse(cursed_key)
                if result is not None:
                    lifted.append(item_name(result[0]))
            self.spawn_curse_smoke(player, "out")
            self.log.add(f"{item.name}: átkok lefoszlottak ({', '.join(lifted) or ', '.join(removed) or 'nincs'}).",
                         "magic")
        elif item.kind == "recharging":
            player.cooldowns.clear()
            player.wand_charge.clear()
            player.attack_cooldown = 0.0
            self.log.add(f"{item.name}: képességek és varázspálcák készen.", "magic")
        elif item.kind == "challenge":
            player.statuses.add(make_effect("battle_cry", duration=15.0))
            for enemy in self.all_entities():
                if enemy.team == "enemy" and enemy.alive:
                    enemy.aggro = True
                    enemy.aggro_range = max(getattr(enemy, "aggro_range", 8.0), 14.0)
            self.log.add(f"{item.name}: csatakiáltás.", "magic")
        elif item.kind == "teleportation":
            spot = None
            for _ in range(240):
                tx = self.rng.randint(2, len(self.level.tiles[0]) - 3)
                ty = self.rng.randint(2, len(self.level.tiles) - 3)
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if self.level.can_stand(px, py, player.radius):
                    spot = (px, py)
                    break
            if spot:
                player.x, player.y = spot
                self.level.update_fov(player.x, player.y, force=True)
                self.log.add(f"{item.name}: teleport.",
                             "magic")
                self.add_burst(player.x, player.y, (166, 132, 224), life=0.9,
                               radius=2.0)
        elif item.kind == "psionic_blast":
            radius = 4.5 * TILE
            hits = 0
            for enemy in self.all_entities():
                if enemy.team == "enemy" and enemy.alive and \
                        math.hypot(enemy.x - player.x, enemy.y - player.y) <= radius:
                    self.apply_damage(enemy, 14 + self.level.floor * 2,
                                      "psychic", player)
                    if enemy.alive:
                        self._scroll_status(enemy, "stun", 2.0)
                    hits += 1
            self._log_area(item, "pszionikus hullám", hits)
            self.add_burst(player.x, player.y, (206, 120, 224), life=1.0,
                           radius=4.5)
        elif item.kind == "wipe_out":
            hits = 0
            for enemy in list(self.all_entities()):
                if enemy.team == "enemy" and enemy.alive \
                        and not getattr(enemy, "is_boss", False):
                    self.apply_damage(enemy, 9999, "fire", player)
                    hits += 1
            self.log.add(f"{item.name}: ellenfelek porrá.",
                         "boss")
        elif item.kind == "lullaby":
            radius = 4.5 * TILE
            hits = 0
            for enemy in self.all_entities():
                if enemy.team == "enemy" and enemy.alive and \
                        math.hypot(enemy.x - player.x, enemy.y - player.y) <= radius:
                    enemy.pending = None
                    self._scroll_status(enemy, "stun", 8.0)
                    hits += 1
            self._log_area(item, "álomba ringatás", hits)
            self.add_burst(player.x, player.y, (150, 160, 226), life=1.0,
                           radius=4.5)
        elif item.kind == "mirror_image":
            created = self.summon_mirror_images(MIRROR_IMAGE_LIMIT)
            self._sfx("mirror_image", 0.9)
            self.log.add(f"{item.name}: {created} tükörkép (1 HP, 1,25x sebzés és kitérés).", "magic")
            self.add_floating(player.x, player.y - 34, "TÜKÖRKÉPEK",
                              (196, 212, 236))
        elif item.kind == "rage":
            self._cast_rage(player, item)
        elif item.kind == "enchantment":
            player.statuses.add(make_effect("enchant", duration=20.0, potency=3))
            self.log.add(f"{item.name}: fegyver +3 sebzés, 20 mp.",
                         "magic")
        if key in POTION_KEYS:
            # Every draught answers with its current shuffled colour: a rising
            # ring and a short shower of particles, on top of its status halo.
            colour = item_display_color(key, player)
            self.add_burst(player.x, player.y, colour, life=0.8, radius=1.7)
            self.add_floating(player.x, player.y - 36, item.name.upper(),
                              colour)
        return True

    def destroy_corpse(self) -> bool:
        corpse = self.level.find_corpse_near(self.player.x, self.player.y)
        if corpse is None:
            return False
        corpse.destroy()
        self.level.corpses.remove(corpse)
        self.log.add(f"{corpse.name} teteme megsemmisítve.", "combat")
        return True

    # --- resolving ------------------------------------------------------------
    def _resolve_pending(self, attacker: Entity, pending: PendingAttack) -> None:
        ability = None
        if pending.ability:
            ability = getattr(attacker, "abilities", {}).get(pending.ability)
        if ability is not None:
            self._resolve_ability(attacker, pending, ability)
            return
        if pending.kind == "wand":
            wands.resolve(self, attacker, pending)
            talents.break_stealth(self, attacker)
            return
        if pending.kind == "snipe":
            class_talents.resolve_snipe(self, attacker, pending)
            return
        if pending.kind == "weapon":
            if pending.style.ranged:
                target = pending.target if pending.target and pending.target.alive else None
                aim = (target.x, target.y) if target else pending.aim
                ammo = None
                if getattr(attacker, "is_player", False):
                    ammo = ranged_ammo_model(getattr(attacker, "weapon_key", None))
                self.fire_projectile(attacker, pending.style, aim,
                                     label=pending.style.name, ammo_key=ammo)
                self._play_windup_effect(attacker, pending.style)
                if getattr(attacker, "is_player", False):
                    pass
                elif not getattr(attacker, "is_mirror_image", False):
                    self._enemy_sfx(attacker, "attack", 0.85)
            else:
                target = pending.target
                if target is not None and target.alive and \
                        self.in_reach(attacker, target, pending.style):
                    self._melee_attack(attacker, target, pending.style)
                elif target is not None and target.alive:
                    if getattr(attacker, "is_mirror_image", False):
                        attacker.pending = None
                        attacker.attack_cooldown = max(attacker.attack_cooldown, 0.4)
                        return
                    self.log.add(f"{attacker.name} kitért a csapás elől.", "combat")
                    self.add_floating(target.x, target.y - 24, "KITÉRÉS", (190, 220, 240))
                elif target is not None:
                    self.log.add(f"{attacker.name}: a célpont elesett.", "combat")
    # --- class abilities -----------------------------------------------------
    def _resolve_ability(self, attacker: Entity, pending: PendingAttack, ability) -> None:
        """Resolve one class ability after its windup finished."""
        state = getattr(attacker, "t", None)        # only the hero has talents
        if state is None:
            self._ability_effect(attacker, pending, ability)
            return
        echoed = state.echo is not None
        class_talents.spell_begins(attacker, ability)
        self._ability_effect(attacker, pending, ability)
        class_talents.spell_ends(self, attacker, pending, ability, echoed)

    def _ability_effect(self, attacker: Entity, pending: PendingAttack, ability) -> None:
        mod = max(0, attacker.stat_mod(ability.scale)) * max(1, ability.scale_mult)
        dice = Dice(*ability.dice)
        kind = ability.kind
        self._ability_picture(attacker, pending, ability)
        if kind == "strike":
            self._ability_strike(attacker, pending, ability, dice, mod)
        elif kind == "projectile":
            self.fire_projectile(attacker, pending.style, pending.aim, dice=dice,
                                 damage_type=ability.damage_type,
                                 status_key=ability.status_key, color=ability.color,
                                 label=ability.name, flat_bonus=mod,
                                 ammo_key="item_dart" if ability.damage_type == "physical"
                                 else None)
            self.log.add(f"{ability.name} suhan a cél felé (+{mod} {ability.scale}).",
                         "magic")
        elif kind == "nova":
            self._ability_nova(attacker, ability, dice, mod)
        elif kind == "chain":
            self._ability_chain(attacker, pending, ability, dice, mod)
        elif kind == "trap":
            self._ability_trap(attacker, pending, ability, dice)
        elif kind == "mark":
            self._ability_mark(attacker, pending, ability)
        elif kind == "buff":
            strength = {"potency": ability.potency} if ability.potency else {}
            effect = make_effect(ability.status_key or "battle_cry",
                                 duration=ability.status_duration, **strength)
            attacker.statuses.add(effect)
            if getattr(ability, "status_key", None) == "kai":
                # Kensai Kai: red "KAI!!!" shout, burning weapon, max damage.
                self.log.add(f"KAI!!! Fegyver +3 sebzés, {ability.status_duration:.0f} mp.", "combat")
                self.add_floating(attacker.x, attacker.y - 34, "KAI!!!",
                                  (226, 38, 38))
                self.add_burst(attacker.x, attacker.y, (226, 46, 40),
                               life=0.9, radius=2.2)
            else:
                self.log.add(f"{ability.name}: +{effect.potency} támadás/sebzés, -1 AC "
                             f"{ability.status_duration:.0f} mp-re.", "magic")
                self.add_floating(attacker.x, attacker.y - 30, effect.name.upper(),
                                  effect.color)
        elif kind == "smoke":
            self._ability_smoke(attacker, ability)
        elif kind == "dash":
            self._ability_dash(attacker, pending, ability)
        elif kind in talents.ABILITY_KINDS:
            talents.resolve(self, attacker, pending, ability)

    def _ability_picture(self, attacker, pending, ability) -> None:
        """The visible side of an ability at the moment it takes effect."""
        fx, fy = attacker.facing
        length = math.hypot(fx, fy) or 1.0
        fx, fy = fx / length, fy / length
        target = pending.target
        spot = ((target.x, target.y) if target is not None
                else (attacker.x + fx * TILE, attacker.y + fy * TILE))
        key, color = ability.key, ability.color
        if key == "power_strike":
            self.add_fx("crack", *spot, 0.75, color)
        elif key == "shield_bash":
            self.add_fx("bash", attacker.x, attacker.y, 0.34, color, dx=fx, dy=fy)
        elif key == "backstab":
            self.add_fx("slashx", *spot, 0.40, (232, 52, 56))
        elif key == "battle_cry":
            self.add_fx("shout", attacker.x, attacker.y, 0.80, color)
        elif key == "kai":
            self.add_fx("flames", attacker.x, attacker.y, 1.10, color)
        elif ability.kind == "nova":
            self.add_fx("nova", attacker.x, attacker.y, 1.05, color, radius=ability.radius)
        elif ability.kind == "smoke":
            self.add_fx("smoke", attacker.x, attacker.y, 1.60, color, radius=ability.radius)

    def _ability_strike(self, attacker, pending, ability, dice, mod) -> None:
        target = pending.target
        aim = pending.aim or (attacker.x, attacker.y)
        if target is None or not target.alive:
            target = self.nearest_enemy(aim[0], aim[1], ability.reach * TILE + 20)
        if target is not None:
            if getattr(attacker, "is_player", False):
                # Living tall grass halves the hero's sight toward the target.
                if not self.level.target_visible_px(attacker.x, attacker.y,
                                                    target.x, target.y):
                    target = None
            elif not self.level.is_visible_px(target.x, target.y):
                target = None
        if target is None:
            self.log.add(f"{ability.name}: nincs célpont a hatótávon belül.", "combat")
            return
        if not self.in_reach(attacker, target, pending.style):
            self.log.add(f"{ability.name}: a célpont kikerült a hatótávból.", "combat")
            return
        self._melee_attack(attacker, target, pending.style, label=ability.name,
                           bonus_damage=mod, force_crit=ability.crit,
                           status_key=ability.status_key,
                           status_duration=ability.status_duration, status_dc=14)
        if ability.ac_bonus and ability.duration > 0:
            attacker.statuses.add(make_effect("shield", duration=ability.duration,
                                              ac_bonus=ability.ac_bonus))
            self.log.add(f"{ability.name}: -{ability.ac_bonus} AC "
                         f"{ability.duration:.0f} mp-re.", "magic")
            self.add_floating(attacker.x, attacker.y - 30, "PAJZS", (120, 200, 230))

    def _ability_nova(self, attacker, ability, dice, mod) -> None:
        radius = ability.radius * TILE
        hits = 0
        for enemy in list(self.all_entities()):
            if enemy.team == attacker.team or not enemy.alive:
                continue
            if math.hypot(enemy.x - attacker.x, enemy.y - attacker.y) > radius + enemy.radius:
                continue
            hits += 1
            self._ability_damage(attacker, enemy, dice, mod, ability)
            if ability.status_key and enemy.alive:
                self.try_status(enemy, ability.status_key, dc=14, stat="CON",
                                duration=ability.status_duration)
            if ability.secondary_status and enemy.alive:
                self.try_status(enemy, ability.secondary_status, dc=14, stat="CON",
                                duration=ability.secondary_duration)
        if hits:
            self.log.add(f"{ability.name}: {hits} célpont a körben.", "magic")
        else:
            self.log.add(f"{ability.name}: nem ért el senkit.", "magic")
        self.add_floating(attacker.x, attacker.y - 34, ability.name.upper(), ability.color)

    def _ability_chain(self, attacker, pending, ability, dice, mod) -> None:
        aim = pending.aim or (attacker.x, attacker.y)
        candidates = [e for e in self.all_entities()
                      if e.team != attacker.team and e.alive]
        candidates.sort(key=lambda e: math.hypot(e.x - aim[0], e.y - aim[1]))
        hits = 0
        struck: list[tuple[float, float]] = []
        for target in candidates:
            if hits >= ability.max_targets:
                break
            if target.distance_to((aim[0], aim[1])) > ability.reach * TILE:
                continue
            if not self.level.has_los((attacker.x, attacker.y), (target.x, target.y)):
                continue
            struck.append((target.x, target.y))
            self._ability_damage(attacker, target, dice, mod, ability, save_dc=14)
            hits += 1
        # Without a target the bolt still leaves the hand and hits the floor.
        self.add_fx("bolt", attacker.x, attacker.y, 0.55, ability.color,
                    points=struck or [(attacker.x + attacker.facing[0] * 2 * TILE,
                                       attacker.y + attacker.facing[1] * 2 * TILE)])
        if hits:
            self.log.add(f"{ability.name}: {hits} célpontot ért el.", "magic")
        else:
            self.log.add(f"{ability.name}: nincs célpont a hatótávon.", "magic")

    def _ability_trap(self, attacker, pending, ability, dice) -> None:
        spot = self.level.snap_to_floor(pending.aim[0], pending.aim[1], 8)
        if spot is None:
            spot = (attacker.x, attacker.y)
        self.add_fx("trap", spot[0], spot[1], (ability.duration or 1.0) + 0.6,
                    ability.color, delay=ability.duration or 1.0)
        self.spawn_circle(spot[0], spot[1], radius_tiles=ability.radius,
                          delay=ability.duration or 1.0, dice=dice, source=attacker,
                          label=ability.name, color=ability.color,
                          damage_type=ability.damage_type,
                          status_key=ability.status_key, save_dc=14, save_stat="DEX")
        self.log.add(f"{ability.name}: felállítva, 1 mp.", "combat")
        self.add_floating(spot[0], spot[1] - 18, "CSAPDA", ability.color)

    def _ability_mark(self, attacker, pending, ability) -> None:
        target = pending.target
        aim = pending.aim or (attacker.x, attacker.y)
        if target is None or not target.alive:
            target = self.nearest_enemy(aim[0], aim[1], ability.reach * TILE + 16)
        if target is None or not target.alive:
            self.log.add(f"{ability.name}: nincs megjelölhető célpont.", "combat")
            return
        if not self.level.has_los((attacker.x, attacker.y), (target.x, target.y)):
            self.log.add(f"{ability.name}: a célpont fedezékben van.", "combat")
            return
        effect = make_effect("marked", duration=ability.status_duration,
                             potency=ability.potency or 4)
        target.statuses.add(effect)
        self.add_fx("mark", target.x, target.y, 0.85, ability.color, target=target)
        self.log.add(f"{ability.name}: {target.name} megjelölve "
                     f"{ability.status_duration:.0f} mp.", "combat")
        self.add_floating(target.x, target.y - 34, effect.name.upper(), effect.color)

    def _ability_smoke(self, attacker, ability) -> None:
        radius = ability.radius * TILE
        blinded = 0
        for enemy in list(self.all_entities()):
            if enemy.team == attacker.team or not enemy.alive:
                continue
            if math.hypot(enemy.x - attacker.x, enemy.y - attacker.y) > radius + enemy.radius:
                continue
            if enemy.pending is not None:
                self._interrupt(enemy, "füstbomba")
            enemy.statuses.add(make_effect("blind", duration=ability.status_duration))
            self.add_floating(enemy.x, enemy.y - 30, "VAK", (120, 120, 140))
            blinded += 1
        attacker.statuses.add(make_effect("shield", duration=ability.duration,
                                          ac_bonus=ability.ac_bonus))
        self.log.add(f"{ability.name}: {blinded} vak, "
                     f"{ability.duration:.0f} mp.", "magic")
        self.add_floating(attacker.x, attacker.y - 34, "FÜST", ability.color)

    def _ability_dash(self, attacker, pending, ability) -> None:
        aim = pending.aim or (attacker.x + 32, attacker.y)
        dx, dy = aim[0] - attacker.x, aim[1] - attacker.y
        length = math.hypot(dx, dy)
        if length < 1e-3:
            return
        ux, uy = dx / length, dy / length
        reach = ability.reach * TILE
        end_x, end_y, hit_dist = self.level.raycast(attacker.x, attacker.y,
                                                    math.atan2(uy, ux), reach)
        limit = min(reach, max(0.0, hit_dist - attacker.radius - 2))
        best = None
        travel = limit
        while travel > 12:
            nx, ny = attacker.x + ux * travel, attacker.y + uy * travel
            if self.level.can_stand(nx, ny, attacker.radius):
                best = (nx, ny)
                break
            travel -= 12
        if best is None:
            self.log.add(f"{ability.name}: nincs szabad hely abban az irányban.", "combat")
            return
        self.add_fx("step", attacker.x, attacker.y, 0.60, ability.color,
                    tx=best[0], ty=best[1])
        attacker.x, attacker.y = best
        attacker.z = 0.0
        attacker.facing = (ux, uy)
        self.level.update_fov(attacker.x, attacker.y, force=True)
        self.log.add(f"{ability.name}: {travel / TILE:.1f} csempe.", "combat")
        self.add_floating(attacker.x, attacker.y - 30, "ÁRNYÉK", ability.color)

    def _ability_damage(self, attacker, target, dice, mod, ability, *,
                        save_dc: int | None = None, save_stat: str = "DEX") -> int:
        bonus = mod + class_talents.mark_bonus(target)
        damage = roll_damage(self.roller, dice, buff_mod=bonus,
                             flat_dr=target.flat_dr, resist_pct=target.resist_pct)
        amount = damage.final
        hero = getattr(attacker, "is_player", False)
        if hero:
            amount = int(round(class_talents.spell_damage(attacker, amount)
                               * class_talents.prey_factor(attacker, target)))
        if save_dc is not None:
            save = saving_throw(self.roller, dc=save_dc,
                                stat_mod=target.stat_mod(save_stat))
            self.log.add(save.describe(
                f"{target.name} mentése {ability.name} ellen"), "magic")
            if save.success:
                amount = max(0, amount // 2)
        self.log.add(f"{ability.name}: {damage.describe()} ({target.name}).", "damage")
        self.apply_damage(target, amount, ability.damage_type, attacker)
        self.add_floating(target.x, target.y - 26, f"-{amount}", ability.color)
        if hero and attacker.t.cast is not None:
            class_talents.spell_hit(self, attacker, target)
        return amount

    def _play_windup_effect(self, attacker: Entity, style: AttackStyle) -> None:
        if style.ranged:
            self.add_floating(attacker.x, attacker.y - 26, style.name, style.color)

    def _resolve_cleave(self, attacker: Entity, pending: PendingAttack) -> None:
        radius = pending.style.reach * TILE
        aim = pending.aim or (attacker.x, attacker.y)
        hits = 0
        for enemy in list(self.level.entities):
            if not enemy.alive or enemy.team == attacker.team:
                continue
            if math.hypot(enemy.x - aim[0], enemy.y - aim[1]) <= radius + enemy.radius:
                hits += 1
                self._melee_attack(attacker, enemy, pending.style, label="Hasítás")
        if hits:
            self.log.add(f"Hasítás: {hits} célpont a körben.", "combat")
        else:
            self.log.add("Hasítás: nem ért el senkit.", "combat")

    @staticmethod
    def _scaled_damage(source: Entity | None, amount: int) -> int:
        """Apply the attacker's own strength factor (rage, crystals, copies)."""
        scale = float(getattr(source, "damage_scale", 1.0))
        return int(amount) if scale == 1.0 else max(0, int(round(amount * scale)))

    def _melee_attack(self, attacker: Entity, target: Entity, style: AttackStyle,
                      label: str = "", bonus_damage: int = 0,
                      force_crit: bool = False, status_key: str | None = None,
                      status_duration: float = 0.0, status_dc: int = 13,
                      power: float = 1.0) -> None:
        if target.is_player and talents.dodges(self, target):
            return
        ambush = attacker is self.player and surprise.strikes(self, attacker, target)
        if getattr(attacker, "is_player", False) and not getattr(attacker, "godmode", False) \
                and not ambush and mob_brain.parries(self, target):
            talents.break_stealth(self, attacker)
            return
        strike = None
        if getattr(attacker, "is_player", False):
            strike = talents.before_melee(self, attacker, target)
            bonus_damage += strike.flat
            if ambush:
                strike.rolls = max(strike.rolls, surprise.rolls(attacker.weapon_key))
        str_mod, prof, misc = attacker.hit_mods()
        effective_thac0 = getattr(attacker, "effective_thac0", None)
        thac0 = effective_thac0() if callable(effective_thac0) else attacker.thac0
        result = attack_roll(
            self.roller,
            thac0=thac0,
            ac=target.ac_eff,
            str_hit_mod=str_mod,
            prof_bonus=prof,
            misc_bonus=misc + (0 if style.hit_counted else style.hit_bonus),
            mode=self.rules["attack_mode"],
            nat20_auto_hit=self.rules["nat20_auto_hit"],
            nat1_auto_miss=self.rules["nat1_auto_miss"],
            hit_multiplier=float(getattr(attacker, "attack_chance_multiplier", 1.0))
            * (jewels.hit_share(target) if target.is_player and not attacker.is_player else 1.0)
            * (grip_share(attacker.weapon_missing()) if attacker is self.player else 1.0),
            evade_multiplier=(0.0 if getattr(target, "can_evade", True) is False
                              else float(getattr(target, "evade_multiplier", 1.0))),
        )
        prefix = f"{label}: " if label else ""
        self.log.add(prefix + result.describe(attacker.name, target.name), "combat")
        # God Mode: a hero blow always lands, so no enemy can dodge it.
        # Nor can it see a prepared Bérgyilkos coming.
        forced_hit = bool(getattr(attacker, "is_player", False)
                          and (getattr(attacker, "godmode", False) or strike.prep or ambush))
        if ambush:
            surprise.land(self, target)
        if result.hit or forced_hit:
            if attacker.is_player:
                weapon_key = getattr(self.player, "weapon_key", None)
                self._player_weapon_sfx("hit", weapon_key, 0.95)
            elif not getattr(attacker, "is_mirror_image", False):
                self._enemy_sfx(attacker, "attack", 0.6)
        if not result.hit and not forced_hit:
            if strike is not None:
                talents.break_stealth(self, attacker)
            if target.is_player and getattr(target, "active_shield_key", None):
                # A raised shield turns the blow: name the save the player sees.
                self.add_floating(target.x, target.y - 20, "KIVÉDVE",
                                  (206, 220, 238))
                self.log.add("A pajzsod kivédte a csapást.", "combat")
                class_talents.shield_blocked(self, target)
            else:
                self.add_floating(target.x, target.y - 20, "MELLÉ", (200, 190, 170))
            return

        # Kensai proficiency: the extra critical chance turns a hit critical.
        if getattr(attacker, "is_player", False):
            crit_chance = 0.0
            chance_fn = getattr(attacker, "proficiency_crit_chance", None)
            if callable(chance_fn):
                crit_chance = float(chance_fn())
            if not result.crit and crit_chance > 0.0 and \
                    self.roller.chance(min(0.5, crit_chance)):
                result.crit = True
                self.add_floating(target.x, target.y - 44, "KRITIKUS", (240, 196, 110))

        marked_bonus = class_talents.mark_bonus(target)
        crit = result.crit or force_crit or (strike is not None and strike.crit)
        if attacker is self.player and attacker.weapon_missing():
            crit = False                        # too heavy for the arm: never a perfect blow
        attacker.last_strike_time = self.time
        if crit:
            attacker.last_crit_time = self.time     # the portrait grins
        if getattr(attacker, "is_player", False):
            power *= self._weapon_share(target, attacker.weapon_key)
        kai_active = bool(getattr(attacker, "is_player", False)
                          and not style.ranged and attacker.statuses.has("kai"))
        if kai_active:
            # Kai: every landed blow deals the upper limit of the upgraded
            # weapon's damage band (e.g. dagger +3 -> its highest roll).
            high = (style.dice.count * style.dice.sides + style.dice.bonus
                    + attacker.damage_bonus() + bonus_damage + marked_bonus)
            raw = max(1, int(high))
            after_dr = max(0, raw - max(0, int(target.flat_dr)))
            resist = min(0.95, max(0.0, float(target.resist_pct)))
            final = max(0, int(math.floor(after_dr * (1.0 - resist) * power
                                          * strike.mult)))
            self.log.add(f"KAI: {final} sebzés (max).", "damage")
            self.apply_damage(target, final, style.damage_type, attacker,
                              crit=False, show=True, perfect=True)
            self.add_floating(target.x, target.y - 26, f"-{final}", (244, 70, 60))
            final_damage = final
        else:
            damage = roll_damage(
                self.roller,
                style.dice,
                str_mod=attacker.damage_bonus(),
                buff_mod=bonus_damage + marked_bonus,
                crit=crit,
                crit_multiplier=self._crit_multiplier(attacker),
                flat_dr=target.flat_dr,
                resist_pct=target.resist_pct,
            )
            if strike is not None:
                for _ in range(strike.rolls - 1):       # keep the best roll
                    again = roll_damage(
                        self.roller, style.dice, str_mod=attacker.damage_bonus(),
                        buff_mod=bonus_damage + marked_bonus, crit=crit,
                        crit_multiplier=self._crit_multiplier(attacker),
                        flat_dr=target.flat_dr, resist_pct=target.resist_pct)
                    if again.final > damage.final:
                        damage = again
                power *= strike.mult
            damage.final = self._scaled_damage(attacker, damage.final)
            if power != 1.0:
                damage.final = max(1, int(round(damage.final * power)))
            self.log.add(damage.describe() + ".", "damage")
            self.apply_damage(target, damage.final, style.damage_type, attacker,
                              crit=crit, show=True)
            self.add_floating(target.x, target.y - 26, f"-{damage.final}", (230, 90, 80))
            final_damage = damage.final
        self.add_fx("hit", target.x, target.y, 0.26 if crit else 0.20,
                    (255, 196, 96) if crit else (255, 236, 190), crit=crit)
        if getattr(attacker, "is_player", False) and attacker.alive:
            # Every landed Gladiator hit grows the combo counter and refreshes
            # its 7.5 second window.
            register = getattr(attacker, "register_combo_hit", None)
            if callable(register):
                register()
        effect_key = status_key or style.status_key
        if effect_key and target.alive:
            self._apply_weapon_status(target, effect_key, status_dc, status_duration)
        if not getattr(attacker, "is_player", False) and target.alive:
            mob_brain.struck(self, attacker, target, final_damage)
        if getattr(attacker, "is_player", False):
            self._proc_enchantment(attacker, target, final_damage)
            talents.after_melee(self, attacker, target, final_damage, strike)
            talents.break_stealth(self, attacker)

    def _proc_enchantment(self, attacker, target, dealt: int,
                          weapon_key: str | None = None) -> None:
        """Trigger the hero's weapon enchantment after a landed hit."""
        enchant = enchantment_of(weapon_key or getattr(attacker, "weapon_key", None))
        if enchant is None or target is None:
            return
        effect = enchant.effect
        if effect == "tempered":
            return
        roll = self.rng.random()
        if effect == "lucky":
            if roll < enchant.proc * jewels.enchant_luck(self.player):
                gold = self.rng.randint(1, 4)
                self.player.gold += gold
                self.add_floating(target.x, target.y - 42, f"+{gold} arany",
                                  enchant.color)
            return
        if roll >= enchant.proc * jewels.enchant_luck(self.player):
            return
        if effect == "grim" and target.alive:
            extra = max(1, int(dealt * 0.6))
            self.apply_damage(target, extra, "necrotic", attacker)
            self.add_floating(target.x, target.y - 40, "KASZÁS", enchant.color)
        elif effect == "vampiric":
            healed = self.player.heal(max(1, dealt // 4))
            if healed:
                self.add_floating(self.player.x, self.player.y - 36,
                                  f"+{healed}", (210, 96, 120))
        elif effect == "eldritch" and target.alive:
            extra = max(2, int(dealt * 0.5))
            self.apply_damage(target, extra, "necrotic", attacker)
            self.add_floating(target.x, target.y - 40, "ŐSI", enchant.color)
        elif effect == "shock" and target.alive:
            extra = self.rng.randint(2, 5)
            self.apply_damage(target, extra, "lightning", attacker)
            self._apply_weapon_status(target, "slow", 12, 2.0)
            self.add_floating(target.x, target.y - 40, "VILLÁM", enchant.color)
        elif effect == "stun" and target.alive:
            self._apply_weapon_status(target, "stun", 15, 1.5)
        elif effect == "burn" and target.alive:
            self._apply_weapon_status(target, "burn", 13, 4.0)
        elif effect == "poison" and target.alive:
            self._apply_weapon_status(target, "poison", 13, 8.0)
        elif effect == "chill" and target.alive:
            self._apply_weapon_status(target, "slow", 12, 3.5)
        elif effect == "unstable" and target.alive:
            pick = self.rng.choice(("burn", "poison", "stun", "slow"))
            self._apply_weapon_status(target, pick, 13, 3.0)
        self.add_floating(target.x, target.y - 40, enchant.name.upper(),
                          enchant.color)

    def _apply_weapon_status(self, target: Entity, key: str, dc: int,
                             duration: float = 0.0) -> bool:
        """Apply a weapon/ability status with a save; poison ward helps."""
        if key == "burn" and getattr(target, "fire_immune", False):
            self.log.add(f"{target.name} tűzből született - nem ég.", "magic")
            return False
        if "undead" in getattr(target, "traits", set()) and key in ("poison", "bleed"):
            self.log.add(f"{target.name} élőholt - a {key} nem hat rá.", "magic")
            return False
        if key in target.statuses.immune:
            self.log.add(f"{target.name}: a(z) {save_danger(key)} nem hat rá.", "magic")
            return False
        bonus = 5 if key == "poison" and target.statuses.has_tag("poison_ward") else 0
        save = saving_throw(self.roller, dc=dc, save_bonus=bonus,
                            stat_mod=target.stat_mod("CON"))
        self.log.add(save.describe(f"{target.name} mentése {save_danger(key)} ellen"),
                     "magic")
        if save.success:
            return False
        effect = make_effect(key, duration=duration) if duration > 0 else make_effect(key)
        target.statuses.add(effect)
        self.add_floating(target.x, target.y - 32, effect.name, effect.color)
        return True

    def fire_projectile(self, attacker: Entity, style: AttackStyle, aim: tuple[float, float],
                        dice: Dice | None = None, damage_type: str | None = None,
                        status_key: str | None = None, color=None, label: str = "",
                        flat_bonus: int = 0, model_key: str | None = None,
                        limit: float = 0.0, ammo_key: str | None = None) -> bool:
        vec = self._front_vector(attacker, aim)
        if vec is None:
            fx, fy = getattr(attacker, "facing", (1.0, 0.0))
            fl = math.hypot(fx, fy)
            if fl < 1e-6:
                fx, fy, fl = 1.0, 0.0, 1.0
            angle = math.atan2(fy / fl, fx / fl)
        else:
            ux, uy, _length = vec
            if not self.aim_in_front(attacker, aim):
                if getattr(attacker, "is_player", False):
                    self._reject_backward_shot(attacker)
                return False
            angle = math.atan2(uy, ux)
        speed = style.projectile_speed or 420.0
        projectile = Projectile(
            x=attacker.x, y=attacker.y,
            vx=math.cos(angle) * speed,
            vy=math.sin(angle) * speed,
            team=attacker.team,
            source=attacker,
            dice=dice or style.dice,
            color=color or style.color,
            damage_type=damage_type or style.damage_type,
            status_key=status_key if status_key is not None else style.status_key,
            flat_bonus=int(flat_bonus),
            label=label or style.name,
            model_key=model_key,
            limit=float(limit),
            ammo_key=ammo_key,
        )
        self.projectiles.append(projectile)
        if getattr(attacker, "is_player", False):
            talents.tune_projectile(attacker, projectile)
            talents.break_stealth(self, attacker)
        if model_key is None:
            self.add_fx("flash", attacker.x, attacker.y, 0.16, projectile.color,
                        dx=math.cos(angle), dy=math.sin(angle))
        if getattr(attacker, "is_player", False):
            self._player_weapon_sfx("attack", volume=0.85)
        return True

    # --- projectiles ---------------------------------------------------------
    def _update_projectiles(self, dt: float) -> None:
        for projectile in list(self.projectiles):
            speed = math.hypot(projectile.vx, projectile.vy)
            step = speed * dt
            projectile.x += projectile.vx * dt
            projectile.y += projectile.vy * dt
            projectile.travel += step
            projectile.ttl -= dt
            hit_entity = None
            for entity in self.all_entities():
                if entity.team == projectile.team or not entity.alive \
                        or id(entity) in projectile.struck:
                    continue
                if math.hypot(entity.x - projectile.x, entity.y - projectile.y) <= entity.radius + projectile.radius:
                    hit_entity = entity
                    break
            if hit_entity is not None:
                self._hit_with_projectile(projectile, hit_entity)
                if projectile.pierce > 0:
                    projectile.pierce -= 1
                    projectile.struck += (id(hit_entity),)
                    continue
                if projectile.model_key:
                    projectile.thrown_hit = True
                    self._land_thrown_weapon(projectile, hit_entity.x, hit_entity.y)
                self._retire_projectile(projectile)
                continue
            if self.level.is_solid_px(projectile.x, projectile.y):
                self._impact(projectile.x, projectile.y, projectile.color)
                if projectile.model_key:
                    self._land_thrown_weapon(projectile, projectile.x, projectile.y)
                self._retire_projectile(projectile)
                continue
            landed = False
            if projectile.limit > 0.0 and projectile.travel >= projectile.limit:
                overshoot = projectile.travel - projectile.limit
                if speed > 0.0:
                    projectile.x -= projectile.vx / speed * overshoot
                    projectile.y -= projectile.vy / speed * overshoot
                landed = True
            elif projectile.ttl <= 0:
                landed = True
            if landed:
                if projectile.model_key:
                    self._land_thrown_weapon(projectile, projectile.x, projectile.y)
                self._retire_projectile(projectile)

    def _retire_projectile(self, projectile: Projectile) -> None:
        # The hit may have swept the air clean: Tengu's death rebuilds his prison.
        if projectile in self.projectiles:
            self.projectiles.remove(projectile)
        if projectile.payload is not None:
            class_talents.missile_gone(self, projectile)

    def make_missile(self, attacker: Entity, style: AttackStyle, label: str,
                     ammo_key: str | None = None) -> Projectile:
        """A shot that needs no flight: it is resolved where it lands."""
        return Projectile(attacker.x, attacker.y, 0.0, 0.0, attacker.team, attacker,
                          style.dice, style.color, damage_type=style.damage_type,
                          label=label, ammo_key=ammo_key)

    def _ring_dodge(self, hero) -> bool:
        """A ring of evasion: some shots simply miss."""
        found = jewels.hit_share(hero)
        if found >= 1.0 or self.rng.random() < found:
            return False
        self.add_floating(hero.x, hero.y - 20, "KITÉRÉS", (190, 220, 240))
        return True

    def _weapon_share(self, target, key: str | None) -> float:
        """What of a weapon's blow the body of ``target`` lets through."""
        share = getattr(target, "weapon_share", None)
        return float(share(key)) if callable(share) else 1.0

    def _hit_with_projectile(self, projectile: Projectile, target: Entity) -> None:
        evade = float(getattr(target, "evade_multiplier", 1.0))
        if getattr(target, "is_mirror_image", False) \
                and self.rng.random() < 1.0 - 1.0 / max(1.0, evade):
            # A mirror copy also slips past every fifth shot.
            self.add_floating(target.x, target.y - 20, "KITÉRÉS", (190, 220, 240))
            return
        if target.is_player and (talents.dodges(self, target) or self._ring_dodge(target)):
            return
        if class_talents.special_hit(self, projectile, target):
            return
        ambush = projectile.source is self.player and surprise.strikes(
            self, self.player, target, projectile.model_key)
        if getattr(projectile.source, "is_player", False) and not ambush \
                and mob_brain.parries(self, target):
            return
        if ambush:
            surprise.land(self, target)
        hero = projectile.source if getattr(projectile.source, "is_player", False) else None
        if hero is not None and (projectile.model_key or projectile.ammo_key):
            missing = hero.weapon_missing(projectile.model_key)
            if missing and self.rng.random() >= grip_share(missing):
                self.add_floating(target.x, target.y - 20, "MELLÉ", (200, 190, 170))
                self.log.add(f"{projectile.label}: mellé, gyenge hozzá a karod.", "combat")
                return
        power = projectile.power
        if hero is not None:
            power *= class_talents.prey_factor(hero, target)
            if projectile.model_key or projectile.ammo_key:
                power *= self._weapon_share(target, projectile.model_key or hero.weapon_key)
            projectile.victim = target
        damage = roll_damage(
            self.roller, projectile.dice,
            buff_mod=projectile.flat_bonus + class_talents.mark_bonus(target),
            flat_dr=(0 if hero is not None and class_talents.ignores_armour(hero, projectile)
                     else target.flat_dr),
            resist_pct=target.resist_pct,
        )
        damage.final = self._scaled_damage(projectile.source, damage.final)
        if power != 1.0:
            damage.final = max(1, int(round(damage.final * power)))
        self.log.add(f"{projectile.label}: {damage.describe()} ({target.name}).", "damage")
        if getattr(projectile.source, "is_player", False):
            self._player_weapon_sfx("hit", volume=0.9)
        self.apply_damage(target, damage.final, projectile.damage_type, projectile.source, show=True)
        self.add_floating(target.x, target.y - 26, f"-{damage.final}", (240, 140, 70))
        self.add_fx("hit", target.x, target.y, 0.20, projectile.color, crit=False)
        if projectile.status_key:
            self._apply_weapon_status(target, projectile.status_key, 13)
        self._elemental_hit(projectile, target)
        mob_brain.shot(self, projectile, target)
        hook = getattr(projectile.source, "on_projectile_hit", None)
        if callable(hook) and target.alive:
            hook(self, target)
        if hero is not None:
            self._proc_enchantment(hero, target, damage.final)
            class_talents.projectile_hit(self, hero, projectile, target)

    def chill_hero(self, hero) -> bool:
        """Cold creeps over the hero; two seconds later he stands in ice.

        A second hit neither restarts nor prolongs it, and after a thaw the
        cold leaves him alone for a while: he can always act in between.
        """
        if hero.statuses.has("freeze") or hero.statuses.has("chill") \
                or getattr(hero, "godmode", False) or self.just_thawed(hero):
            return False
        hero.statuses.add(make_effect("chill", duration=CHILL_SECONDS, potency=1))
        if hero.statuses.has("chill"):          # some heroes cannot be slowed
            self.add_floating(hero.x, hero.y - 32, "DERMEDÉS", (196, 230, 250))
            self.log.add("Dermesztő hideg kúszik rád, mindjárt megfagysz!", "damage")
        return True

    def just_thawed(self, hero) -> bool:
        # The clock starts anew on every floor: an old mark means nothing there.
        return 0.0 < getattr(hero, "thawed_until", 0.0) - self.time <= HERO_FREEZE_LIMIT + THAW_SECONDS

    def freeze_hero(self, hero, seconds: float = HERO_FREEZE_SECONDS) -> None:
        seconds = min(HERO_FREEZE_LIMIT, seconds)
        hero.statuses.remove("chill")
        hero.statuses.add(make_effect("freeze", duration=seconds))
        hero.thawed_until = self.time + seconds + THAW_SECONDS
        self.add_floating(hero.x, hero.y - 32, "FAGYÁS", (160, 214, 244))

    def _elemental_hit(self, projectile: Projectile, target: Entity) -> None:
        """The four elementals carry their own on-hit magic."""
        if not target.alive:
            return
        key = getattr(projectile.source, "template_key", "")
        if key == "elemental_fire":
            if self.rng.random() < 0.67:
                target.statuses.add(make_effect("burn", duration=5.0))
                self.add_floating(target.x, target.y - 32, "ÉGÉS", (240, 140, 60))
        elif key == "elemental_frost":
            if target.is_player:
                self.chill_hero(target)
        elif key == "elemental_shock":
            # Blindness never stacks: a second hit does not restart the timer.
            if not target.statuses.has("blind"):
                target.statuses.add(make_effect("blind", duration=6.0))
                self.add_floating(target.x, target.y - 32, "VAKSÁG",
                                  (226, 214, 130))
        elif key == "elemental_chaos":
            pick = self.rng.choice(("slow", "weaken"))
            target.statuses.add(make_effect(pick, duration=30.0))
            self.add_floating(target.x, target.y - 32,
                              "KÁOSZ" if pick == "slow" else "GYENGÜLÉS",
                              (180, 110, 210))

    def _impact(self, x: float, y: float, color: tuple[int, int, int]) -> None:
        self.floating.append(FloatingText(x, y, "✶", color, life=0.4))

    # --- telegraphs ----------------------------------------------------------
    def spawn_circle(self, x: float, y: float, radius_tiles: float, delay: float, dice: Dice,
                     source: Entity | None, *, label: str, color=(210, 90, 60),
                     damage_type: str = "physical", status_key: str | None = None,
                     status_duration: float = 0.0,
                     status_guaranteed: bool = False,
                     save_dc: int | None = None, save_stat: str = "DEX") -> CircleTelegraph:
        circle = CircleTelegraph(
            x=x, y=y, radius=radius_tiles * TILE, delay=delay, dice=dice,
            source=source, color=color, label=label, damage_type=damage_type,
            status_key=status_key, status_duration=status_duration,
            status_guaranteed=status_guaranteed,
            save_dc=save_dc, save_stat=save_stat,
        )
        self.circles.append(circle)
        self._show_special(source, delay)
        return circle

    def _show_special(self, source: Entity | None, delay: float) -> None:
        """A creature moves with the ground attack or beam it announces."""
        if source is None or getattr(source, "is_player", False) or delay < 0.3 \
                or source.pending is not None or source.attack_anim_elapsed >= 0.0:
            return
        self.play_attack_anim(source, min(1.4, delay), 0.40, "special")

    def spawn_beam(self, source: Entity, angle: float, length: float, delay: float, dice: Dice,
                   *, label: str, color=(210, 70, 200), width: int = 26,
                   damage_type: str = "fire", status_key: str | None = None,
                   save_dc: int | None = 15, save_stat: str = "DEX") -> BeamTelegraph:
        end_x, end_y, hit_dist = self.level.raycast(source.x, source.y, angle, length)
        beam = BeamTelegraph(
            x=source.x, y=source.y, angle=angle, length=length, width=width,
            delay=delay, dice=dice, source=source, color=color, label=label,
            damage_type=damage_type, status_key=status_key, save_dc=save_dc,
            save_stat=save_stat, end=(end_x, end_y),
        )
        self.beams.append(beam)
        self._show_special(source, delay)
        return beam

    def _update_circles(self, dt: float) -> None:
        for circle in list(self.circles):
            circle.timer += dt
            if not circle.fired and circle.timer >= circle.delay:
                circle.fired = True
                self._resolve_circle(circle)
            if circle.fired and circle.timer >= circle.delay + circle.linger \
                    and circle in self.circles:
                self.circles.remove(circle)

    def _resolve_circle(self, circle: CircleTelegraph) -> None:
        self.log.add(f"{circle.label} becsapódik!", "combat")
        for entity in self.all_entities():
            if circle.source is not None and entity.team == circle.source.team:
                continue
            if math.hypot(entity.x - circle.x, entity.y - circle.y) <= circle.radius + entity.radius:
                damage = roll_damage(self.roller, circle.dice, flat_dr=entity.flat_dr,
                                     resist_pct=entity.resist_pct)
                amount = self._scaled_damage(circle.source, damage.final)
                if circle.spell:
                    amount = int(round(amount * circle.power * class_talents.prey_factor(
                        circle.source, entity)))
                if circle.save_dc is not None:
                    stat = "DEX" if circle.save_stat == "DEX" else circle.save_stat
                    save = saving_throw(self.roller, dc=circle.save_dc,
                                        stat_mod=entity.stat_mod(stat))
                    self.log.add(save.describe(
                        f"{entity.name} mentése {circle.label} ellen"), "magic")
                    if save.success:
                        amount = max(0, amount // 2)
                self.apply_damage(entity, amount, circle.damage_type, circle.source)
                if circle.spell:
                    class_talents.spell_hit(self, circle.source, entity)
                self.add_floating(entity.x, entity.y - 26, f"-{amount}", circle.color)
                if circle.status_key and entity.alive:
                    if circle.status_guaranteed:
                        effect = make_effect(circle.status_key,
                                             duration=max(0.1, circle.status_duration))
                        entity.statuses.add(effect)
                        self.add_floating(entity.x, entity.y - 34, effect.name,
                                          effect.color)
                        if entity.is_player:
                            self.log.add(f"{effect.name}: {effect.remaining:.1f} mp.",
                                         "damage")
                    else:
                        self.try_status(entity, circle.status_key,
                                        dc=circle.save_dc or 13, stat="CON",
                                        duration=circle.status_duration)

    def _update_beams(self, dt: float) -> None:
        for beam in list(self.beams):
            beam.timer += dt
            if beam not in self.beams:
                continue                        # swept away by another one of this frame
            if beam.phase == "telegraph" and mob_brain.lost_charge(beam.source):
                self.beams.remove(beam)
                continue
            if beam.phase == "telegraph" and beam.timer >= beam.delay:
                beam.phase = "fire"
                beam.timer = 0.0
                self._resolve_beam(beam)
            elif beam.phase == "fire":
                if beam.timer >= beam.fire_time:
                    beam.phase = "done"
                    self.beams.remove(beam)

    def _resolve_beam(self, beam: BeamTelegraph) -> None:
        # Recompute the endpoint so cover blocks the laser.
        end_x, end_y, _ = self.level.raycast(beam.x, beam.y, beam.angle, beam.length)
        beam.end = (end_x, end_y)
        self.log.add(f"{beam.label} kilövés!", "boss")
        for entity in self.all_entities():
            if beam.source is not None and entity.team == beam.source.team:
                continue
            if self._point_segment_distance(entity.x, entity.y, beam.x, beam.y, end_x, end_y) <= beam.width + entity.radius:
                if not self.level.has_los((beam.x, beam.y), (entity.x, entity.y), grass=False):
                    continue  # hiding behind a pillar works
                damage = roll_damage(self.roller, beam.dice, flat_dr=entity.flat_dr,
                                     resist_pct=entity.resist_pct)
                amount = self._scaled_damage(beam.source, damage.final)
                if beam.save_dc is not None:
                    save = saving_throw(self.roller, dc=beam.save_dc,
                                        stat_mod=entity.stat_mod(beam.save_stat))
                    self.log.add(save.describe(
                        f"{entity.name} mentése lézer és égés ellen"), "magic")
                    if save.success:
                        amount = max(0, amount // 2)
                self.apply_damage(entity, amount, beam.damage_type, beam.source)
                self.add_floating(entity.x, entity.y - 30, f"-{amount}", beam.color)
                if beam.status_key and entity.alive:
                    self.try_status(entity, beam.status_key, dc=beam.save_dc or 13, stat="CON")

    @staticmethod
    def _point_segment_distance(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
        dx, dy = x2 - x1, y2 - y1
        length_sq = dx * dx + dy * dy
        if length_sq == 0:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))
        cx, cy = x1 + t * dx, y1 + t * dy
        return math.hypot(px - cx, py - cy)

    # --- hazards -------------------------------------------------------------
    def add_hazard(self, x: float, y: float, radius_tiles: float, duration: float, dps: float,
                   damage_type: str, team: str, color, status_key: str | None = None) -> HazardField:
        hazard = HazardField(x=x, y=y, radius=radius_tiles * TILE, duration=duration, dps=dps,
                             damage_type=damage_type, team=team, color=color,
                             status_key=status_key)
        self.level.hazards.append(hazard)
        return hazard

    # --- damage / death ------------------------------------------------------
    def apply_damage(self, target: Entity, amount: float, damage_type: str,
                     source: Entity | None, *, crit: bool = False, show: bool = True,
                     category: str = "damage", perfect: bool = False) -> int:
        if target is None or not target.alive:
            return 0
        if target.is_player and source is not None and getattr(source, "boss_key", "") == "dm300":
            # A DM-300 hit resets the unreachable / no-attack toxic timer.
            source.unreachable_timer = 0.0
        if not target.is_player and target.team == "enemy" and source is not None:
            self._provoke(target, source)
        if target.is_player and getattr(target, "godmode", False):
            # God Mode: the hero simply cannot be hurt (poison, hunger,
            # hazards and every monster blow are swallowed here).
            return 0
        if target.is_player and getattr(target, "invulnerable_timer", 0.0) > 0:
            # Ankh revival grace: nothing can touch the hero for 3-5 seconds.
            if show:
                self.add_floating(target.x, target.y - 38, "HALHATATLAN",
                                  (244, 214, 120))
            return 0
        if target.is_player and getattr(target, "dodge_timer", 0.0) > 0.0:
            if show:
                self.add_floating(target.x, target.y - 30, "KITÉRÉS", (190, 220, 240))
            return 0
        godmode_blow = False
        if (source is not None and getattr(source, "godmode", False)
                and not target.is_player
                and not getattr(target, "training_dummy", False)):
            # God Mode: ordinary monsters die to one 999 blow. Bosses that are
            # phase-gated (every boss except Goo and Tengu) still go through
            # their own shield multiplier, damage clamp and phase breakpoints,
            # so a God Mode hit can never skip or one-shot a phase.
            gated_boss = bool(getattr(target, "is_boss", False)) and bool(
                getattr(target, "godmode_phase_gated", True))
            if not gated_boss and not getattr(target, "training_dummy", False):
                gore.judge(self, target, source, 999, crit or perfect)
                target.take_damage(999)
                self.damage_dealt += 999
                if show:
                    self.add_floating(target.x, target.y - 40, "999",
                                      (255, 236, 150))
                self._enemy_sfx(target, "hurt", 0.9)
                if not target.alive and not self._enrage_brute(target):
                    self._on_death(target, source)
                return 999
            amount = max(float(amount), 999.0)
            godmode_blow = True
        if getattr(target, "fire_immune", False) and damage_type in ("fire", "burn"):
            # Demons are born of the halls' fire: it cannot even scorch them.
            if show:
                self.add_floating(target.x, target.y - 34, "TŰZ-IMMUN", (250, 180, 90))
            return 0
        if target.statuses.has("freeze"):
            # Any new blow shatters the ice and the hero's own colours return.
            target.statuses.remove("freeze")
            self.add_floating(target.x, target.y - 34, "JÉG TÖRIK",
                              (176, 224, 246))
        if not target.is_player:
            mark = target.statuses.get("death_mark")
            if mark is not None:
                amount *= 1.0 + mark.potency / 100.0
        curse = source.statuses.get("hex") if source is not None else None
        if curse is not None:
            amount *= 1.0 - curse.potency / 100.0
        talented = target.is_player and hasattr(target, "t")
        if talented:
            share = class_talents.damage_taken(target, source)
            amount *= share
            if share <= 0.0:
                if show:
                    self.add_floating(target.x, target.y - 38, "VASGYOMOR", (214, 226, 240))
                return 0
        if talented:
            amount = crown_powers.soften(target, amount * jewels.damage_share(target, damage_type))
        if damage_type == "poison" and target.statuses.has_tag("poison_ward"):
            amount = amount * 0.5     # antidote protection halves poison damage
        if getattr(target, "is_mirror_image", False):
            # A mirror image dies from any hit at all (1 HP, no saves).
            final = max(1, int(round(amount)))
            dealt = target.take_damage(final)
            if show:
                self.add_floating(target.x, target.y - 26, f"-{dealt}",
                                  (196, 212, 236))
            if not target.alive:
                self._on_death(target, source)
            return dealt
        # Inanimate structures (DM-300's blue crystals) never evade and can
        # never be knocked back or displaced by a hit.
        inanimate = bool(getattr(target, "inanimate", False))
        if inanimate:
            target.evade_multiplier = 0.0
        # Every entity may shield itself (DM-300's crystals, the boss core).
        multiplier = target.damage_multiplier()
        if not godmode_blow:
            amount = mob_brain.soak(target, amount)
        final = max(0, int(round(amount * multiplier)))
        # Per-entity damage cap hook: pylons cap every hit at 15, DM-300
        # stops exactly on its next supercharge threshold.
        clamp = getattr(target, "clamp_damage", None)
        clamp_ok = godmode_blow or not getattr(target, "clamp_only_in_godmode", False)
        if callable(clamp) and clamp_ok:
            try:
                final = max(0, min(final, int(clamp(final))))
            except Exception:
                pass
        if damage_type == "physical" and target.statuses.has("herb_armor"):
            final = plants.absorb(self, target, final)
            if final <= 0:
                return 0
        if talented and damage_type == "physical" and final > 0:
            final = class_talents.absorb_with_bark(self, target, final)
            if final <= 0:
                return 0
        if target.is_player and final > 0 and getattr(target, "barrier", 0.0) >= 1.0:
            left = target.absorb(final)
            self.add_floating(target.x, target.y - 42, f"PAJZS -{final - left}",
                              (150, 206, 240))
            if talented and target.barrier < 1.0:
                class_talents.barrier_broken(self, target)
            if left <= 0:
                return 0
            final = left
        if talented:
            final = class_talents.last_stand(self, target, final)
        if not target.is_player and crown_powers.hold_back(self, target, final):
            return final                        # the sentence is not carried out yet
        gore.judge(self, target, source, final, crit or perfect)
        dealt = target.take_damage(final)
        if target.is_player:
            if dealt > 0 and hasattr(target, "talents"):
                talents.hero_hurt(self, target)
            self.damage_taken += dealt
        else:
            self.damage_dealt += dealt
            if source is not None and source.team == self.player.team:
                class_talents.dealt_damage(self, self.player, target, dealt,
                                           damage_type, source)
        # Dojo training dummies: track every hero hit for DPS/combo/crit stats.
        if (getattr(target, "training_dummy", False) and source is not None
                and getattr(source, "is_player", False)):
            recorder = getattr(target, "record_damage", None)
            if callable(recorder):
                recorder(dealt, crit=bool(crit), damage_type=damage_type,
                         now=float(self.time), source=source)
        # Hero strikes on a crystal during a shielded phase: DM-300 locks
        # onto the hero's current coordinates and pursues directly.
        if getattr(target, "is_crystal", False) and source is not None \
                and getattr(source, "is_player", False):
            boss = getattr(self.level, "boss", None)
            hook = getattr(boss, "on_crystal_struck", None)
            if callable(hook):
                hook(self, target, source)
        if show and dealt < amount and multiplier <= 0.0 and target.alive:
            self.add_floating(target.x, target.y - 40, "SEBEZHETETLEN",
                              (168, 166, 176))
        elif show and dealt < amount and multiplier < 1.0 and target.alive:
            self.add_floating(target.x, target.y - 40, "PAJZS", (150, 220, 240))
        if godmode_blow:
            if show:
                self.add_floating(target.x, target.y - 44,
                                  f"{dealt}" if dealt > 0 else "PAJZS",
                                  (255, 236, 150) if dealt > 0 else (150, 220, 240))
            self.last_godmode_breakpoint = {
                "boss": str(getattr(target, "boss_key", "")),
                "hp": int(getattr(target, "hp", 0)),
                "dealt": int(dealt),
                "phase": int(getattr(target, "phase", 1)),
                "shielded": bool(getattr(target, "invulnerable", False)),
            }
            self.log.add(f"[godmode] {target.name}: {dealt} sebzés, HP "
                         f"{target.hp}/{target.max_hp} (fázis "
                         f"{getattr(target, 'phase', 1)}).", "boss")
        if dealt == 0 and show:
            self.log.add(f"{target.name} ellenállt a sebzésnek.", "damage")
        if dealt > 0:
            target.hurt_time = self.time    # the renderer lets it flinch
        if dealt > 0 and not target.is_player:
            self._enemy_sfx(target, "hurt", 0.85)
            mob_brain.wounded(self, target, dealt, source)
        if dealt > 0 and not target.is_player:
            linked = getattr(self.level.boss, "on_minion_damaged", None)
            if callable(linked) and target is not self.level.boss:
                linked(self, target, dealt, source)
            if target.alive:
                self._split_swarm(target, damage_type, source)
            else:
                self._enrage_brute(target)
        if not target.alive:
            self._on_death(target, source)
        return dealt

    # --- swarms and brutes ---------------------------------------------------
    def _split_swarm(self, swarm: Entity, damage_type: str,
                     source: Entity | None) -> None:
        """A blow scatters a swarm of flies: half of what is left breaks off."""
        if getattr(swarm, "template_key", "") != "swarm_of_flies" \
                or damage_type != "physical" or swarm.hp < 2 \
                or getattr(source, "team", "enemy") == swarm.team:
            return
        cluster = getattr(swarm, "swarm_cluster", None)
        if cluster is None:
            cluster = swarm.swarm_cluster = [swarm]
        cluster[:] = [part for part in cluster if part.alive]
        if len(cluster) >= SWARM_MAX_PARTS:
            return
        for index in self.rng.sample(range(8), 8):
            angle = math.tau * index / 8
            px = swarm.x + math.cos(angle) * TILE
            py = swarm.y + math.sin(angle) * TILE
            if self.level.can_stand(px, py, swarm.radius) \
                    and not self._spawn_overlaps(px, py, 20.0):
                break
        else:
            return
        part = make_monster("swarm_of_flies", px, py, self.level.floor)
        part.max_hp = swarm.max_hp
        part.hp = swarm.hp // 2
        swarm.hp -= part.hp
        part.xp = 0
        part.summoned = True
        part.aggro = part.provoked = True
        part.attack_cooldown = 0.6
        part.swarm_cluster = cluster
        for effect in swarm.statuses.effects.values():
            if effect.key in ("burn", "poison"):
                part.statuses.add(replace(effect))
        cluster.append(part)
        self.level.entities.append(part)
        self.add_floating(swarm.x, swarm.y - 34, "OSZTÓDIK", (206, 200, 120))

    def _enrage_brute(self, brute: Entity) -> bool:
        """A gnoll brute refuses its first death and bleeds out in a rage."""
        if getattr(brute, "template_key", "") not in BRUTE_KEYS \
                or getattr(brute, "raging", False):
            return False
        brute.alive = True
        brute.hp = max(1, int(brute.max_hp * BRUTE_RAGE_HP))
        brute.start_rage()
        brute.pending = None
        brute.statuses.clear_all()
        self.add_floating(brute.x, brute.y - 40, "ŐRJÖNGÉS", (236, 70, 52))
        self.add_burst(brute.x, brute.y, (214, 48, 40), life=0.9, radius=1.8)
        self.log.add(f"{brute.name} nem hajlandó meghalni!", "combat")
        return True

    def _update_raging_brutes(self, dt: float) -> None:
        """The second life drains away by 5% of the maximum HP per second."""
        for brute in list(self.level.entities):
            if not brute.alive or not getattr(brute, "raging", False):
                continue
            brute.rage_drain += brute.max_hp * BRUTE_RAGE_DRAIN * dt
            loss = int(brute.rage_drain + 1e-6)
            if loss <= 0:
                continue
            brute.rage_drain -= loss
            brute.take_damage(loss)
            if not brute.alive:
                self._on_death(brute, None)

    # --- ordered boss ending and one-shot Boss Slain SFX ---------------------
    def play_boss_slain(self, boss) -> bool:
        """Play the Boss Slain sting strictly once per boss kill.

        The per-boss ``bossSlainPlayed`` guard is reset only when a fresh
        boss instance is built (new encounter or load).
        """
        if boss is None:
            return False
        if getattr(boss, "bossSlainPlayed", False):
            return False
        boss.bossSlainPlayed = True
        key = str(getattr(boss, "boss_key", "boss") or "boss")
        self.boss_slain_counts[key] = self.boss_slain_counts.get(key, 0) + 1
        self.boss_slain_calls.append((key, float(self.time)))
        self._sfx("boss_slain", 1.0)
        self.log.add(f"[boss] Boss Slain SFX ({key}) - játékok száma: "
                     f"{self.boss_slain_counts[key]}.", "boss")
        return True

    def _update_boss_death_sequence(self, dt: float) -> None:
        """DM-300: explosion -> Boss Slain -> hero near the gate -> gate sinks."""
        seq = self.boss_death_sequence
        if not seq or seq.get("done"):
            return
        level = self.level
        stage = seq.get("stage")
        if stage == "explosion":
            seq["timer"] = float(seq.get("timer", 0.0)) + dt
            if seq["timer"] < float(seq.get("explosion_duration", 1.4)):
                return
            seq["explosion_done"] = True
            if self.boss_death_explosion is not None:
                self.boss_death_explosion["completed"] = True
                self.boss_death_explosion["completion_time"] = float(self.time)
            self.boss_death_order.append("boss_slain")
            seq["boss_slain"] = True
            self.play_boss_slain(seq.get("boss"))
            from game.core import boss_diag
            boss_diag.verify_dm300_explosion_before_boss_slain(self)
            boss_diag.verify_boss_slain_once(self, "dm300")
            if getattr(level, "boss_gate_tiles", None):
                seq["stage"] = "await_gate"
                self.log.add("A robaj megrepesztette a zárókaput - menj oda!",
                             "boss")
            else:
                level.unlock_exit()
                seq["gate_sink_done"] = True
                seq["stage"], seq["done"] = "done", True
            return
        if stage == "await_gate":
            gates = level.boss_gate_tiles
            gx = (sum(t[0] for t in gates) / len(gates) + 0.5) * TILE
            gy = (sum(t[1] for t in gates) / len(gates) + 0.5) * TILE
            if math.hypot(self.player.x - gx, self.player.y - gy) \
                    > float(seq.get("gate_range", 10.0)) * TILE:
                return
            cutscene = level.begin_gate_cutscene()
            self.boss_cutscene = {
                "kind": "gate_sink", "active": True, "timer": 0.0,
                "duration": float(cutscene["duration"]),
                "gate_count": len(gates), "all_gates_sunk": False, "done": False,
            }
            seq["stage"] = "gate_cutscene"
            self.log.add("Zárókapu süllyed - út a Dwarf City felé.", "boss")
            return
        if stage == "gate_cutscene":
            cs = getattr(level, "gate_cutscene", None)
            if cs is not None and not cs.get("done"):
                return
            seq["gate_sink_done"] = True
            if self.boss_cutscene is not None:
                self.boss_cutscene["all_gates_sunk"] = True
                self.boss_cutscene["active"] = False
                self.boss_cutscene["done"] = True
            level.unlock_exit()
            seq["stage"], seq["done"] = "done", True

    def _on_death(self, target: Entity, source: Entity | None) -> None:
        if getattr(target, "death_handled", False):
            return
        target.death_handled = True
        if target.is_player:
            self.player_dead = True
            self.log.add("Meghaltál - a mélység elnyelt.", "system")
            return
        if getattr(target, "is_mirror_image", False):
            # A copy is not a kill: no XP, no corpse, no loot.  It dissolves
            # and its slot in the two-image limit frees at once.
            self.add_burst(target.x, target.y, (196, 212, 236), life=0.55,
                           radius=1.5)
            self.add_floating(target.x, target.y - 28, "SZERTEFOSZLIK",
                              (196, 212, 236))
            self.log.add("Tükörkép szertefoszlott.", "magic")
            self._release_mirror(target)
            return
        if target.team == self.player.team:
            mob_brain.fall(self, target)
            wands.ally_fell(self, target)
            return

        # Every enemy defeat adds exactly one, whatever caused the death.
        self.kills += 1
        talents.enemy_died(self, self.player, target, source)
        if getattr(target, "uid", None) is not None:
            # Cleanup removes the entity; the level keeps the uid so a
            # revisited floor (or a loaded save) never respawns it.
            self.level.dead_uids.add(int(target.uid))
        self.log.add(f"{target.name} elesett (+{target.xp} XP).", "combat")
        if target.is_player is False and target is not self.player:
            self.grant_xp(target.xp)

        rises = "revive" in getattr(target, "traits", ()) and target.revive_delay > 0 \
            and int(getattr(target, "revive_count", 0)) < 1
        if getattr(target, "burst", False) and not rises:
            gore.burst(self, target)
        else:
            mob_brain.fall(self, target, rises)
        mob_brain.died(self, target)
        if not rises:
            amulet.enemy_fell(self, target)
        if target.is_boss:
            handler = getattr(target, "on_death", None)
            if getattr(target, "defer_exit_unlock", False):
                # DM-300: ordered ending (explosion -> Boss Slain -> gate
                # cutscene once the hero is near) runs in
                # _update_boss_death_sequence, which also unlocks the exit.
                self.log.add(f"{target.name} legyőzve!", "boss")
                begin = getattr(target, "begin_death_sequence", None)
                if callable(begin):
                    begin(self)
                elif callable(handler):
                    handler(self)
                    self.play_boss_slain(target)
            else:
                self.level.unlock_exit()
                shut = getattr(target, "carries_key", False)
                self.log.add(f"{target.name} legyőzve!" + ("" if shut else " A lépcső megnyílt."), "boss")
                # Both staircases appear at once: a light burst and a floating
                # label at each marker make the change obvious.
                for sx, sy in (self.level.stairs_up, self.level.stairs):
                    self.add_burst(sx, sy, (255, 226, 150), life=1.4, radius=2.6)
                if callable(handler):
                    handler(self)
                # Strictly one Boss Slain sting after the boss's own death
                # handling (including any explosion effect).
                self.play_boss_slain(target)
            if getattr(target, "final_boss", False):
                self.victory = True
                self.log.add("Yog-Dzewa elesett!", "boss")
                self.log.add("Mögötte a falban lejárat nyílt.", "boss")
                gate = self.level.stairs
                self.add_burst(gate[0], gate[1] - TILE * 0.5, (150, 116, 104), life=1.8, radius=2.2)
                self.trigger_shake(0.9, 0.35)
                self._sfx("gate_sink", 0.9)
            return

        # Ghouls rise exactly once.  A ghoul that already revived and dies
        # again is permanently dead: no corpse, no second resurrection.
        if "revive" in getattr(target, "traits", set()) and getattr(target, "revive_delay", 0) > 0:
            revives = int(getattr(target, "revive_count", 0))
            if revives < 1:
                corpse = self.level.add_corpse(
                    target.x, target.y, getattr(target, "template_key", "ghoul_warden"),
                    target.revive_delay, target.name, uid=getattr(target, "uid", None))
                corpse.revive_count = revives
                corpse.body = target        # it lies exactly as it fell
                self.log.add(f"{target.name}: teteme remeg - még egyszer felkel.", "combat")
            else:
                target.is_permanently_dead = True
                self.log.add(f"{target.name} végleg elpusztult.",
                             "combat")
                self.add_floating(target.x, target.y - 30, "VÉGLEGES", (210, 190, 140))

        self._special_death(target, source)

        # Loot
        if target.gold:
            gold = self.player.gain_gold(target.gold)
            self._sfx("gold", 0.85)
            self.log.add(f"+{gold} arany.", "loot")
        drop = self.level.snap_to_floor(target.x, target.y, 8) or (target.x, target.y)
        # Elementals leave a draught of their own element half the time.
        elemental = getattr(target, "template_key", "")
        elemental_drop = None
        if elemental == "elemental_fire" and self.rng.random() < 0.5:
            elemental_drop = "liquid_flame"
        elif elemental == "elemental_frost" and self.rng.random() < 0.5:
            elemental_drop = "frost"
        if elemental_drop is not None:
            self.level.drop_item(elemental_drop, item_category(elemental_drop),
                                 drop[0], drop[1])
            self.log.add(f"{target.name} elejtette: "
                         f"{item_display_name(elemental_drop, self.player)}.", "loot")
            self.add_floating(target.x, target.y - 34, "ITAL",
                              CONSUMABLES[elemental_drop].color)
        # A Mimic pays better than the chest it pretended to be.  The Scroll
        # of Upgrade and the Potion of Strength are ground-only: a Mimic never
        # carries them.
        mimic_loot = getattr(target, "mimic_loot", None)
        if mimic_loot is not None:
            for key in mimic_loot:
                if key in ("upgrade_scroll", "strength_potion"):
                    continue
                self.level.drop_item(key, item_category(key), drop[0], drop[1])
                self.log.add(f"A Mimic gyomrából: {item_display_name(key, self.player)}.", "loot")
            return
        for key in target.loot:
            self.level.drop_item(key, item_category(key), drop[0], drop[1])
            self.log.add(f"{target.name} elejtette: {item_display_name(key, self.player)}.", "loot")
        # Every piranha yields cooked meat, regardless of variant/elite status.
        if getattr(target, "template_key", "") == "piranha" and \
                "meat" not in target.loot:
            self.level.drop_item("meat", item_category("meat"), drop[0], drop[1])
            self.log.add(f"{target.name} elejtette: "
                         f"{item_display_name('meat', self.player)}.", "loot")
        if any(part.alive for part in getattr(target, "swarm_cluster", ())):
            return          # splitting a swarm must not multiply its loot
        bonus = wealth.bonus_find(self, drop[0], drop[1], wealth.KILL)
        if bonus:
            self.level.drop_item(bonus, item_category(bonus), drop[0], drop[1])
        if self.roller.chance((0.16 + float(getattr(target, "loot_bonus", 0.0))) * min(1.0, jewels.wealth(self.player))):
            key = self.rng.choice(ZONE_LOOT[zone_for(self.level.floor).key])
            self.level.drop_item(key, item_category(key), drop[0], drop[1])
            self.log.add(f"Zsákmány: {item_display_name(key, self.player)}.", "loot")

    def _special_death(self, target: Entity, source: Entity | None) -> None:
        """Species rules at the final death of an ordinary monster."""
        key = getattr(target, "template_key", "")
        skeleton = getattr(target, "summoned_skeleton", None)
        if skeleton is not None and skeleton.alive:
            # The servant falls apart with the will that held it together.
            skeleton.hp = 0
            skeleton.alive = False
            skeleton.death_handled = True
            self.add_burst(skeleton.x, skeleton.y, (196, 178, 236), life=0.7,
                           radius=1.4)
            self.log.add(f"{skeleton.name} a nekromantával együtt szétesik.",
                         "combat")
        target.summoned_skeleton = None
        drops = []
        if key == "armored_brute":
            drops.append(gear_drop(self.rng.choice(("scale", "splint")),
                                   self.rng, self.level.floor))
        elif key == "swarm_of_flies":
            cluster = getattr(target, "swarm_cluster", ())
            if not any(part.alive for part in cluster) and self.rng.random() < 0.5:
                drops.append("small_heal")
        spot = self.level.snap_to_floor(target.x, target.y, 8) or (target.x, target.y)
        for drop in drops:
            self.level.drop_item(drop, item_category(drop), spot[0], spot[1])
            self.log.add(f"{target.name} elejtette: "
                         f"{item_display_name(drop, self.player)}.", "loot")
        if key in BRUTE_KEYS and getattr(source, "team", "") == self.player.team:
            gold = self.player.gain_gold(self.rng.randint(*BRUTE_RAGE_GOLD))
            self._sfx("gold", 0.85)
            self.log.add(f"+{gold} arany.", "loot")
            self.add_floating(target.x, target.y - 30, f"+{gold} ARANY",
                              (236, 204, 104))

    def _cleanup(self) -> None:
        dead = [e for e in self.level.entities if not e.alive and e is not self.player]
        for entity in dead:
            if entity in self.level.entities:
                self.level.entities.remove(entity)

    # --- statuses ------------------------------------------------------------
    def try_status(self, target: Entity, key: str, *, dc: int = 13, stat: str = "CON",
                   quiet: bool = False, duration: float = 0.0) -> bool:
        if not target.alive:
            return False
        if key == "burn" and getattr(target, "fire_immune", False):
            if not quiet:
                self.log.add(f"{target.name} tűzből született - nem ég.", "magic")
            return False
        if "undead" in getattr(target, "traits", set()) and key in ("poison", "bleed"):
            if not quiet:
                self.log.add(f"{target.name} élőholt - a {key} nem hat rá.", "magic")
            return False
        if key in target.statuses.immune:
            if not quiet:
                self.log.add(f"{target.name}: a(z) {save_danger(key)} nem hat rá.",
                             "magic")
                self.add_floating(target.x, target.y - 32, "SZABAD LÉLEK",
                                  (126, 206, 170))
            return False
        bonus = 5 if key == "poison" and target.statuses.has_tag("poison_ward") else 0
        save = saving_throw(self.roller, dc=dc, save_bonus=bonus,
                            stat_mod=target.stat_mod(stat))
        if not quiet:
            self.log.add(save.describe(
                f"{target.name} mentése {save_danger(key)} ellen"), "magic")
        if save.success:
            return False
        effect = make_effect(key, duration=duration) if duration > 0 else make_effect(key)
        target.statuses.add(effect)
        self.add_floating(target.x, target.y - 32, effect.name, effect.color)
        return True

    # --- monsters ------------------------------------------------------------
    def begin_attack(self, attacker: Entity, target: Entity, style: AttackStyle) -> None:
        if style.ranged:
            if not self.aim_in_front(attacker, (target.x, target.y)):
                # Turn toward the target first; the next AI decision can fire.
                self._face_aim(attacker, (target.x, target.y))
                return
            self._face_aim(attacker, (target.x, target.y))
        attacker.pending = PendingAttack(
            style=style, timer=style.windup, duration=style.windup,
            target=target, aim=(target.x, target.y), kind="weapon",
        )
        attacker.attack_cooldown = style.cooldown
        self.play_attack_anim(attacker, style.windup, 0.24 if style.ranged else 0.32,
                              "ranged" if style.ranged else "melee")
        is_player = getattr(attacker, "is_player", False)
        if style.ranged and style.windup >= 0.4 and not is_player:
            self.add_fx("gather", attacker.x, attacker.y, style.windup, style.color,
                        target=attacker)
        if not is_player and not getattr(attacker, "is_mirror_image", False):
            self._enemy_sfx(attacker, "attack", 0.85)

    # --- facing / provocation helpers ---------------------------------------
    @staticmethod
    def _front_vector(source: Entity, aim: tuple[float, float]):
        dx = aim[0] - source.x
        dy = aim[1] - source.y
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return None
        return dx / length, dy / length, length

    def aim_in_front(self, source: Entity, aim: tuple[float, float]) -> bool:
        """True when ``aim`` lies in the source's forward half-plane."""
        vec = self._front_vector(source, aim)
        if vec is None:
            return True
        ux, uy, _length = vec
        fx, fy = getattr(source, "facing", (1.0, 0.0))
        fl = math.hypot(fx, fy)
        if fl < 1e-6:
            return True
        return (fx / fl) * ux + (fy / fl) * uy >= -1e-6

    def _face_aim(self, source: Entity, aim: tuple[float, float]) -> bool:
        vec = self._front_vector(source, aim)
        if vec is None:
            return False
        ux, uy, _length = vec
        source.facing = (ux, uy)
        return True

    def _reject_backward_shot(self, attacker: Entity) -> None:
        self.log.add("Hátrafelé nem tudsz lőni.", "combat")

    def _provoke(self, target: Entity, source: Entity | None) -> None:
        """Alert an enemy hit by the hero and keep it hunting the hero."""
        if target is None or not target.alive or target.is_player \
                or target.team != "enemy":
            return
        if getattr(target, "dormant", False):
            # Sight-gated bosses stay dormant until the hero sees a crystal.
            return
        if source is None or getattr(source, "team", None) != self.player.team:
            return
        was_provoked = bool(getattr(target, "provoked", False))
        target.aggro = True
        target.provoked = True
        if hasattr(target, "alerted"):
            target.alerted = True
        if not was_provoked:
            self._enemy_detect(target)
        if hasattr(target, "no_ai") and \
                getattr(target, "ai_kind", "melee") != "stationary":
            # A passive ranged boss wakes up when wounded.
            target.no_ai = False
        elif getattr(target, "no_ai", False) and callable(getattr(target, "wake", None)):
            target.wake()           # Tengu stands still, but he does wake

    # --- refuge / steering helpers -----------------------------------------
    def _player_in_refuge(self) -> bool:
        """True while the hero rests in the up-stairs room of a normal floor.

        That chamber is a deliberate safe pocket: ordinary monsters neither
        walk into it nor attack into it, so a short break next to the stairs
        never turns into an unfair death.  Boss floors have no refuge.
        """
        level = self.level
        if getattr(level, "boss_floor", False):
            return False
        room = getattr(level, "stairs_room", None)
        player = self.player
        if room is None or player is None:
            return False
        return room.contains(int(player.x // TILE), int(player.y // TILE))

    def _expel_refuge_intruders(self) -> None:
        """Put any ordinary monster that ended up in the refuge back outside.

        Spawns and knock-backs can drop a creature on the stairs' chamber.  A
        non-boss monster may never rest there, so it is moved to the nearest
        walkable tile outside the room.
        """
        if getattr(self.level, "boss_floor", False):
            return
        room = getattr(self.level, "stairs_room", None)
        if room is None:
            return
        for monster in self.level.entities:
            if monster is self.player or getattr(monster, "is_boss", False):
                continue
            if not room.contains(int(monster.x // TILE),
                                 int(monster.y // TILE)):
                continue
            spot = self._outside_refuge_spot(monster, room)
            if spot is not None:
                monster.x, monster.y = spot
                monster.home = spot
                monster.pending = None

    def _outside_refuge_spot(self, monster, room) -> tuple[float, float] | None:
        """The walkable tile outside ``room`` nearest to ``monster``."""
        level = self.level
        best: tuple[float, float, float] | None = None
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                if room.contains(tx, ty):
                    continue
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not monster.can_move_to(level, px, py):
                    continue
                dist = (px - monster.x) ** 2 + (py - monster.y) ** 2
                if best is None or dist < best[0]:
                    best = (dist, px, py)
        if best is None:
            return None
        return best[1], best[2]

    def _in_refuge_tile(self, x: float, y: float) -> bool:
        level = self.level
        if getattr(level, "boss_floor", False):
            return False
        room = getattr(level, "stairs_room", None)
        if room is None:
            return False
        return room.contains(int(x // TILE), int(y // TILE))

    def _direction_clear(self, monster: Entity, dx: float, dy: float,
                         distance: float) -> bool:
        """Probe a short move for walls, chasms and diagonal chasm wedges."""
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return False
        ux, uy = dx / length, dy / length
        probe = max(8.0, float(distance))
        checks = max(2, int(math.ceil(probe / 5.0)))
        prev_tx = int(monster.x // TILE)
        prev_ty = int(monster.y // TILE)
        for index in range(1, checks + 1):
            step = probe * index / checks
            nx = monster.x + ux * step
            ny = monster.y + uy * step
            if not monster.can_move_to(self.level, nx, ny):
                return False
            tx = int(nx // TILE)
            ty = int(ny // TILE)
            if tx != prev_tx and ty != prev_ty:
                # Do not cut the corner between two diagonal chasm blocks.
                if self.level.tile(tx, prev_ty) == CHASM or \
                        self.level.tile(prev_tx, ty) == CHASM:
                    return False
                if monster.is_aquatic and (
                        self.level.tile(tx, prev_ty) != WATER or
                        self.level.tile(prev_tx, ty) != WATER):
                    return False
            prev_tx, prev_ty = tx, ty
        return True

    def _safe_direction(self, monster: Entity, dx: float, dy: float) -> tuple[float, float] | None:
        """Pick a steering vector whose first step is actually walkable.

        Ranged creatures used to back straight into a corner and grind there;
        rotating the desired direction (90, then 45, then the opposite way)
        lets a mage slide along a wall instead of sticking to it.  The probe
        steps through chasms too, so a diagonal pair of holes cannot trap a
        creature mid-slide.
        """
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return None
        ux, uy = dx / length, dy / length
        step = max(10.0, monster.speed * TILE * 0.12)
        # Sixteen headings, ordered from "straight at the target" around to
        # "retreat": a ranged caster in a corner always finds a free lane
        # instead of grinding against the masonry (the old six-way fan could
        # leave a mage wedged in a doorway).
        base = math.atan2(uy, ux)
        candidates = []
        for degrees in (0, 22.5, -22.5, 45, -45, 67.5, -67.5, 90, -90,
                        112.5, -112.5, 135, -135, 157.5, -157.5, 180):
            angle = base + math.radians(degrees)
            candidates.append((math.cos(angle), math.sin(angle)))
        for cx, cy in candidates:
            if self._in_refuge_tile(monster.x + cx * step,
                                    monster.y + cy * step):
                continue
            if not self._direction_clear(monster, cx, cy, step):
                continue
            return cx, cy
        return None

    def _room_beside(self, monster: Entity, tx: float, ty: float) -> tuple[float, float]:
        """Where a body two tiles wide fits, as near to the target as it gets.

        It can never stand in the hero's corner itself, and a route to a place
        it does not fit into is no route: it would only tremble on the spot.
        """
        level, tile = self.level, (int(tx // TILE), int(ty // TILE))
        known = getattr(monster, "room_beside", None)
        if known is not None and known[0] == (level.topology_version, tile):
            return known[1]
        best, place = 1e9, (tx, ty)
        for oy in range(-3, 4):
            for ox in range(-3, 4):
                spot = (tile[0] + ox + 0.5) * TILE, (tile[1] + oy + 0.5) * TILE
                gap = math.hypot(ox, oy)
                if gap < best and level.can_stand(*spot, monster.radius) and level.has_los(spot, (tx, ty)):
                    best, place = gap, spot
        monster.room_beside = (level.topology_version, tile), place
        return place

    def _chase_direction(self, monster: Entity, tx: float, ty: float) -> tuple[float, float] | None:
        """Steer along a chasm-free A* route toward ``(tx, ty)``.

        Paths are cached per monster and only recomputed when the target moves
        or the route is exhausted.  Monsters never use the chasm-jump fallback,
        so they walk around holes instead of choosing a lethal shortcut.
        """
        if getattr(monster, "wide_body", False):
            tx, ty = self._room_beside(monster, tx, ty)
        now = self.time
        path = getattr(monster, "ai_path", None)
        goal = getattr(monster, "ai_path_goal", None)
        planned = float(getattr(monster, "ai_path_time", -99.0))
        stale = (path is None or goal is None or now - planned > 0.45
                 or math.hypot(tx - goal[0], ty - goal[1]) > 0.75 * TILE)
        if stale and math.hypot(tx - monster.x, ty - monster.y) > FAR_CHASE * TILE:
            # Called from afar by the amulet: the start of an old route is still
            # good, and only one long search fits into a frame.
            if path and (now - planned < 2.5 or self._far_plan_at == now):
                stale = False
            elif self._far_plan_at == now:
                return None
            else:
                self._far_plan_at = now
        if stale:
            locked = self.level.locked_doors
            if self.level.bolts:                # a bolt is no wall for a hunter
                self.level.locked_doors = locked - set(self.level.bolts)
            path = find_path(self.level, monster.x, monster.y, tx, ty,
                             monster.radius, allow_chasm=False,
                             allow_chasm_fallback=False,
                             allowed=WATER_TILES if monster.is_aquatic else None)
            self.level.locked_doors = locked
            monster.ai_path = path
            monster.ai_path_goal = (tx, ty)
            monster.ai_path_time = now
        while path and math.hypot(path[0][0] - monster.x,
                                  path[0][1] - monster.y) < max(10.0, monster.radius * 0.65):
            path.pop(0)
        if path:
            wx, wy = path[0]
            door = (int(wx // TILE), int(wy // TILE))
            if door in self.level.bolts and math.hypot(wx - monster.x, wy - monster.y) \
                    < 1.1 * TILE + monster.radius:
                bolts.hammer(self, monster, door)
                return None
            direction = self._safe_direction(monster, wx - monster.x, wy - monster.y)
            if direction is not None:
                return direction
        # No dry route or blocked waypoint: slide safely toward the target.
        return self._safe_direction(monster, tx - monster.x, ty - monster.y)

    def _player_hidden_in_mushrooms(self) -> bool:
        """True while the hero stands on a dense (8+) cave mushroom tile."""
        player = self.player
        tile = (int(player.x // TILE), int(player.y // TILE))
        for bx, by, count in getattr(self.level, "mushroom_blocks", ()):
            if count > 8 and (bx, by) == tile:
                return True
        return False

    def _player_in_tall_grass(self) -> bool:
        """True while the hero stands in living, untrampled tall grass."""
        tile = (int(self.player.x // TILE), int(self.player.y // TILE))
        return self.level.tall_grass_cover(tile[0], tile[1])

    def _vegetation_hides_player(self, monster: Entity) -> bool:
        """SPD high grass: 55% concealment unless the creature shares the tile.

        Walking into the hero's own grass block is a direct contact, so it
        always notices him; that is the counter-play to camping in the reeds.
        """
        if not self._player_in_tall_grass():
            return False
        monster_tile = (int(monster.x // TILE), int(monster.y // TILE))
        player_tile = (int(self.player.x // TILE), int(self.player.y // TILE))
        if monster_tile == player_tile:
            return False
        return self.rng.random() < parity.HIGH_GRASS_CONCEALMENT

    def _search_for_hidden_player(self, monster: Entity) -> None:
        """Lost the hero (grass/LOS): walk to the last spot, then search around.

        After reaching the last known point the searcher picks a new heading
        (perpendicular first, then the opposite way) so it can change direction
        instead of freezing on the spot.
        """
        player = self.player
        last = getattr(monster, "last_seen", None) or (player.x, player.y)
        now = self.time
        switch_at = float(getattr(monster, "search_switch_at", 0.0))
        direction = getattr(monster, "search_dir", None)
        if direction is None and math.hypot(last[0] - monster.x,
                                           last[1] - monster.y) > 1.4 * TILE:
            direction = self._safe_direction(monster, last[0] - monster.x,
                                             last[1] - monster.y)
        if direction is None or now >= switch_at:
            base = math.atan2(last[1] - monster.y, last[0] - monster.x)
            count = int(getattr(monster, "search_lost_count", 0))
            if count % 2 == 0:
                angle = base + self.rng.choice((math.pi / 2, -math.pi / 2))
            else:
                angle = base + math.pi + self.rng.uniform(-0.45, 0.45)
            direction = (math.cos(angle), math.sin(angle))
            monster.search_lost_count = count + 1
        monster.search_dir = direction
        monster.search_switch_at = now + self.rng.uniform(1.6, 3.2)
        monster.ai_dir = self._safe_direction(monster, direction[0], direction[1])

    def _monster_doors(self, monster: Entity) -> None:
        """Let ordinary monsters open (and occasionally close) nearby doors."""
        if getattr(monster, "is_boss", False) or monster.is_aquatic:
            return
        level = self.level
        tx, ty = int(monster.x // TILE), int(monster.y // TILE)
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = tx + ox, ty + oy
            if level.tile(nx, ny) != DOOR:
                continue
            opened = (nx, ny) in level.opened_doors
            if opened:
                # Do not slam a door on the hero's face: keep it open while he
                # is within two tiles of it.
                if math.hypot(self.player.x - nx * TILE,
                              self.player.y - ny * TILE) < 2.0 * TILE:
                    continue
                if self.rng.random() < 0.03:
                    level.opened_doors.discard((nx, ny))
                    self._sfx("door_close", 0.35)
                    level.update_fov(self.player.x, self.player.y, force=True)
            elif self.rng.random() < 0.35:
                level.open_door(nx, ny)
                self._sfx("door_open", 0.4)
                level.update_fov(self.player.x, self.player.y, force=True)

    def _wander_step(self, monster: Entity, dt: float) -> None:
        """Idle drift: living dungeon inhabitants roam their own area.

        Cheap by design: a target tile is chosen every few seconds and the
        creature walks there at a relaxed pace; no pathfinding is involved.
        """
        if monster.ai_kind == "stationary" or self._in_refuge_tile(monster.x, monster.y):
            return
        # Piranhas hold their pool while the hero stands on dry land.
        if monster.is_aquatic and not self.level.is_water(self.player.x,
                                                        self.player.y):
            return
        rage_active = float(getattr(self.level, "rage_timer", 0.0)) > 0.0
        monster.wander_timer = float(getattr(monster, "wander_timer", 0.0)) - dt
        target = getattr(monster, "wander_target", None)
        if target is not None and monster.is_aquatic and \
                not self.level.can_swim(target[0], target[1], monster.radius):
            target = monster.wander_target = None
        if target is not None:
            dx = target[0] - monster.x
            dy = target[1] - monster.y
            if math.hypot(dx, dy) < 10:
                monster.wander_target = None
            else:
                old_x, old_y = monster.x, monster.y
                if not monster.move(self.level, dx, dy, dt * 0.55):
                    monster.wander_target = None
                elif math.hypot(monster.x - old_x,
                                monster.y - old_y) < 0.05:
                    # A target blocked by a chasm rim or wall can make
                    # Entity.move() report success while the monster stays
                    # put or only creeps a tiny fraction of a pixel sideways
                    # (the other axis trivially passes can_move_to).  Drop
                    # the target so the idle drift picks another one instead
                    # of pushing into the obstacle forever.  A real step is
                    # at least ~0.3 px even at 60 FPS, so 0.05 px only
                    # catches no-progress ticks.
                    monster.wander_target = None
            return
        if monster.wander_timer > 0:
            return
        # Scroll of Rage: enemies roam more often, wait less and walk further.
        monster.wander_timer = (self.rng.uniform(0.45, 1.5) if rage_active
                                else self.rng.uniform(2.4, 5.6))
        # Roaming dungeon dwellers work the doors as they go: they push a
        # closed leaf open, and now and then pull one shut behind them.  Bosses
        # never touch a door.  This runs on the wander clock, not every frame.
        self._monster_doors(monster)
        if self.rng.random() < (0.05 if rage_active else 0.32):
            return  # stand and listen
        home = getattr(monster, "home", None) or (monster.x, monster.y)
        # Patrol: pick a reachable target up to ~12 tiles from home.  Some
        # picks prefer corridor/open tiles outside every room, so idle
        # monsters walk passages and plazas instead of clustering in rooms.
        if not getattr(monster, "is_boss", False):
            target = self._patrol_target(monster, home, rage=rage_active)
            if target is not None:
                monster.wander_target = target
                return
        radius = 2.5 if getattr(monster, "is_boss", False) else (
            9.0 if rage_active else 5.5)
        for _ in range(10):
            angle = self.rng.uniform(0, math.tau)
            distance = self.rng.uniform(1.5, radius) * TILE
            nx = home[0] + math.cos(angle) * distance
            ny = home[1] + math.sin(angle) * distance
            if self._in_refuge_tile(nx, ny):
                continue
            if not monster.can_move_to(self.level, nx, ny):
                continue
            monster.wander_target = (nx, ny)
            return

    def _patrol_target(self, monster: Entity, home: tuple[float, float],
                       rage: bool = False):
        """A reachable patrol tile, favoring corridors/open space."""
        level = self.level
        hx, hy = int(home[0] // TILE), int(home[1] // TILE)
        start = (int(monster.x // TILE), int(monster.y // TILE))
        if not level.in_bounds(*start):
            return None
        rooms_tiles = {(tx, ty) for room in level.rooms
                       for ty in range(room.y, room.y + room.h)
                       for tx in range(room.x, room.x + room.w)}
        corridor: list[tuple[int, int]] = []
        anywhere: list[tuple[int, int]] = []
        seen = {start}
        frontier = [start]
        max_nodes = 820 if rage else 420
        max_depth = 22 if rage else 14
        max_gap = 22 if rage else 13
        for _depth in range(max_depth):
            next_frontier = []
            for tx, ty in frontier:
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = tx + ox, ty + oy
                    if (nx, ny) in seen or len(seen) >= max_nodes:
                        continue
                    if not level.in_bounds(nx, ny):
                        continue
                    tile = level.tile(nx, ny)
                    if tile in (0, 9, 5, 6, 8):  # WALL/PILLAR/STATUE/RUBBLE/CHASM
                        continue
                    if (nx, ny) in level.solid_props:
                        continue
                    if tile == 2 and (nx, ny) not in level.opened_doors:
                        continue
                    seen.add((nx, ny))
                    next_frontier.append((nx, ny))
                    if self._in_refuge_tile((nx + 0.5) * TILE,
                                            (ny + 0.5) * TILE):
                        continue
                    home_gap = abs(nx - hx) + abs(ny - hy)
                    if 2 <= home_gap <= max_gap:
                        anywhere.append((nx, ny))
                        if (nx, ny) not in rooms_tiles:
                            corridor.append((nx, ny))
            frontier = next_frontier
            if not frontier or len(seen) >= max_nodes:
                break
        pool = corridor if corridor and self.rng.random() < 0.60 else anywhere
        if not pool:
            return None
        tx, ty = self.rng.choice(pool)
        px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        if not monster.can_move_to(level, px, py):
            return None
        return px, py

    def _update_monster_ai(self, dt: float) -> None:
        """Throttled monster AI with roaming and a safe up-stairs chamber.

        Expensive decisions (line of sight, kiting distance, attack timing)
        run on a per-monster timer instead of every frame; cheap steering is
        applied every frame from the cached direction so movement stays smooth.
        This keeps 40+ FPS with dozens of monsters on screen.
        """
        player = self.player
        if not player.alive:
            return
        refuge = self._refuge
        for monster in list(self.level.entities):
            if not monster.alive or monster is player or monster.is_player \
                    or monster.team == player.team:
                continue
            monster.moving = False
            style = monster.attack
            if style is None or getattr(monster, "no_ai", False):
                monster.ai_dir = None
                continue
            # Dormant bosses never run the combat AI loop (no chase, no attack).
            if getattr(monster, "dormant", False):
                monster.ai_dir = None
                monster.pending = None
                continue
            if monster.statuses.stunned:
                monster.ai_dir = None
                continue
            if refuge and not getattr(monster, "is_boss", False):
                # The hero is resting: nothing follows, nothing shoots.
                monster.ai_dir = None
                monster.pending = None
                monster.wander_target = None
                continue
            monster.ai_timer = float(getattr(monster, "ai_timer", 0.0)) - dt
            if monster.ai_timer <= 0:
                dist = monster.distance_tiles(player)
                interval = 0.12 if dist <= 9.0 else 0.26
                monster.ai_timer = interval * self.rng.uniform(0.85, 1.18)
                if not getattr(monster, "is_boss", False):
                    surprise.watch(self, monster, player)
                    surprise.tread(self, monster)
                self._monster_decide(monster, style, dist)
            if monster.statuses.has("confusion") and monster.pending is None:
                # Vertigo: it staggers about instead of following its plan.
                if self.rng.random() < dt * 3.0 or not getattr(monster, "stagger", None):
                    angle = self.rng.uniform(0.0, math.tau)
                    monster.stagger = (math.cos(angle), math.sin(angle))
                monster.ai_dir = self._safe_direction(monster, *monster.stagger)
            # Steering is applied every frame so nobody moves in bursts.
            direction = getattr(monster, "ai_dir", None)
            if direction is not None and monster.pending is None:
                if self._in_refuge_tile(
                        monster.x + direction[0] * 0.6 * TILE,
                        monster.y + direction[1] * 0.6 * TILE):
                    # Ordinary monsters never step into the up-stairs refuge.
                    monster.ai_dir = None
                    continue
                if not monster.move(self.level, direction[0], direction[1], dt):
                    # Blocked mid-step (a corner, a door, a chasm rim): slide
                    # along another safe heading and force a fresh path.
                    slide = self._safe_direction(monster, direction[0], direction[1])
                    moved = False
                    if slide is not None and slide != direction:
                        moved = monster.move(self.level, slide[0], slide[1], dt)
                        if moved:
                            monster.ai_dir = slide
                    if not moved:
                        monster.ai_dir = None
                        monster.ai_path = []
                        monster.ai_path_time = -99.0
                        monster.ai_timer = min(monster.ai_timer,
                                               self.rng.uniform(0.05, 0.18))
            elif direction is None and monster.pending is None \
                    and getattr(monster, "hunts", None) is None:
                self._wander_step(monster, dt)
            prey = getattr(monster, "hunts", None)
            if prey is not None and prey.alive and (
                    direction is None or monster.distance_to(prey) < 4.0 * TILE):
                self._face_aim(monster, (prey.x, prey.y))   # never its back

            # Generic summoners (ghoul kings etc.)
            if getattr(monster, "summon_key", None) and getattr(monster, "summon_interval", 0) > 0:
                monster.summon_timer += dt
                if monster.summon_timer >= monster.summon_interval:
                    monster.summon_timer = 0.0
                    self.spawn_near(monster.summon_key, monster.x, monster.y, 2.5)

    def _monster_target(self, monster: Entity) -> Entity:
        """What a monster attacks: a nearer mirror image, else the hero."""
        hero = self.player
        if getattr(monster, "is_boss", False):
            return hero
        target = hero
        best = monster.distance_to(hero)
        for copy in (*getattr(self.level, "mirror_images", ()),
                     *getattr(self.level, "allies", ())):
            if not copy.alive or copy not in self.level.entities:
                continue
            gap = monster.distance_to(copy)
            if gap < best - 1e-6:
                best, target = gap, copy
        return target

    def _monster_decide(self, monster: Entity, style: AttackStyle, dist: float) -> None:
        """One throttled AI decision (movement intent + attack)."""
        player = self.player
        target = self._monster_target(monster)
        if target is not player:
            dist = monster.distance_tiles(target)
        monster.ai_dir = None
        if monster.pending is not None or getattr(monster, "leap", None) is not None:
            return
        monster.hunts = None
        if getattr(monster, "immobile", False):
            # Throne-bound king / charging DM-300: rooted in place.
            return
        if monster.statuses.has("terror"):
            self._monster_doors(monster)
            monster.ai_dir = self._safe_direction(
                monster, monster.x - player.x, monster.y - player.y)
            return
        # Scroll of Rage: every enemy first runs to the reading point.
        rage_point = getattr(self.level, "rage_point", None)
        if (rage_point is not None
                and float(getattr(self.level, "rage_timer", 0.0)) > 0.0
                and monster.ai_kind != "stationary" and not monster.is_aquatic):
            if math.hypot(rage_point[0] - monster.x,
                          rage_point[1] - monster.y) > 1.15 * TILE:
                self._monster_doors(monster)
                monster.ai_dir = self._chase_direction(monster, rage_point[0],
                                                       rage_point[1])
                return
            monster.rage_target = None
        provoked = bool(getattr(monster, "provoked", False))
        if monster.statuses.has("blind") and not provoked and dist > 1.6 \
                and not getattr(monster, "is_boss", False):
            return                          # blinded and not hit: it gropes about
        # Invisibility: nothing can track the hero beyond arm's reach.
        if target is player and player.statuses.has("invisible") and dist > 1.6 \
                and not getattr(monster, "is_boss", False):
            monster.ai_dir = None
            return
        if monster.is_aquatic:
            self._aquatic_decide(monster, style, dist, provoked)
            return
        if monster.ai_kind == "stationary":
            if monster.attack_cooldown <= 0 and dist <= style.reach and \
                    self.level.has_los((monster.x, monster.y), (target.x, target.y)):
                if style.ranged and not self.aim_in_front(monster, (target.x, target.y)):
                    self._face_aim(monster, (target.x, target.y))
                    monster.attack_cooldown = max(monster.attack_cooldown, 0.10)
                else:
                    self.begin_attack(monster, target, style)
            return
        is_boss = getattr(monster, "is_boss", False)
        monster_tile = (int(monster.x // TILE), int(monster.y // TILE))
        target_tile = (int(target.x // TILE), int(target.y // TILE))
        hero_target = target is player
        in_grass = hero_target and (not is_boss) and self._player_in_tall_grass() and \
            monster_tile != target_tile
        # Grass makes the hero harder to notice: outside a reduced detection
        # range an unaware enemy simply does not spot him.
        if in_grass and not provoked and \
                dist > monster.aggro_range * parity.HIGH_GRASS_AGGRO_FACTOR:
            return
        # Sewer sludge muffles scent and sound: the muck hides the hero.
        in_sludge = hero_target and (not is_boss) and self.level.tile_at_px(
            target.x, target.y) == SLUDGE and monster_tile != target_tile
        if in_sludge and not provoked and \
                dist > monster.aggro_range * SLUDGE_AGGRO_FACTOR:
            return
        if not provoked and dist > monster.aggro_range * (
                1.0 if is_boss or not hero_target
                or getattr(monster, "_detect_played", False)
                else talents.detection_factor(player)):
            return
        # SPD high grass: 55% concealment, beaten by sharing the exact tile.
        hidden_in_grass = hero_target and (not is_boss) and \
            self._vegetation_hides_player(monster)
        if hidden_in_grass:
            if not provoked:
                monster.ai_dir = None
                return
            # The hero slipped into the grass: lose the trail, walk to the last
            # known spot and search onward (sometimes turning the other way).
            self._search_for_hidden_player(monster)
            return
        # Dense cave mushroom clusters hide the hero: standing in one has a
        # 20% chance that a monster simply fails to notice him.
        if hero_target and not provoked and not is_boss and \
                self._player_hidden_in_mushrooms() and self.rng.random() < 0.20:
            monster.ai_dir = None
            return
        has_los = self.level.has_los((monster.x, monster.y), (target.x, target.y))
        if provoked and in_grass and not has_los:
            self._search_for_hidden_player(monster)
            return
        # A creature cannot target what it cannot see, but a provoked enemy
        # follows around walls and chasms until it can attack again.
        if not has_los and not provoked:
            monster.ai_dir = None
            return
        if has_los and dist <= monster.aggro_range:
            self._enemy_detect(monster)
        if has_los:
            monster.last_seen = (target.x, target.y)
            monster.search_dir = None
            monster.search_switch_at = 0.0
            monster.search_lost_count = 0
            monster.hunts = target
        if mob_brain.decide(self, monster, target, dist, style, has_los):
            return
        if getattr(monster, "template_key", "") == "necromancer":
            if monster.attack_cooldown > 0:
                return
            if dist > 6.0 or not has_los:
                monster.ai_dir = self._chase_direction(monster, target.x, target.y)
            return
        if getattr(monster, "template_key", "") == "evil_eye":
            # A slow eye: a 1.5 second charging lane warns the hero before the
            # ray fires, so the shot is always dodgeable behind cover.
            monster.ai_dir = None
            if monster.attack_cooldown <= 0 and dist <= style.reach and has_los:
                if not self.aim_in_front(monster, (target.x, target.y)):
                    self._face_aim(monster, (target.x, target.y))
                    monster.attack_cooldown = max(monster.attack_cooldown, 0.10)
                    return
                self._face_aim(monster, (target.x, target.y))
                angle = math.atan2(target.y - monster.y, target.x - monster.x)
                mob_brain.start_charge(self, monster, 1.5)
                self.spawn_beam(monster, angle, 12.0 * TILE, 1.5, style.dice,
                                label="Gonosz szem sugara",
                                color=(178, 128, 232), width=20,
                                damage_type="necrotic", save_dc=None)
                monster.attack_cooldown = 2.6
            elif provoked and (not has_los or dist > style.reach * 0.8):
                monster.ai_dir = self._chase_direction(monster, target.x, target.y)
            return
        if style.ranged:
            ideal = max(2.0, min(monster.preferred_range, style.reach * 0.8))
            if not has_los:
                monster.ai_dir = self._chase_direction(monster, target.x, target.y)
                return
            if dist > ideal * 1.15:
                monster.ai_dir = self._chase_direction(monster, target.x, target.y)
            elif dist < ideal * 0.55:
                monster.ai_dir = self._safe_direction(monster, monster.x - target.x,
                                                      monster.y - target.y)
            if dist <= style.reach and monster.attack_cooldown <= 0 and has_los:
                if not self.aim_in_front(monster, (target.x, target.y)):
                    self._face_aim(monster, (target.x, target.y))
                    monster.attack_cooldown = max(monster.attack_cooldown, 0.10)
                else:
                    self.begin_attack(monster, target, style)
        else:
            if getattr(monster, "no_attack", False):
                # A shielded or supercharged boss may still advance (and
                # smash walls) but never lands a melee blow.
                if dist > style.reach * 0.82 or not has_los:
                    monster.ai_dir = self._chase_direction(monster, target.x,
                                                           target.y)
                return
            if is_boss:
                if has_los and dist <= style.reach * 0.82:
                    if monster.attack_cooldown <= 0:
                        self.begin_attack(monster, target, style)
                else:
                    monster.ai_dir = self._chase_direction(monster, target.x, target.y)
                return
            mob_brain.melee_step(self, monster, target, style, has_los)

    def _aquatic_decide(self, monster: Entity, style: AttackStyle, dist: float,
                        provoked: bool) -> None:
        """Piranha AI: water-only pursuit, 1-tile bite, never chase onto land.

        The fish may bite a hero standing on the shore next to its water tile
        (one tile reach), but its movement is restricted to water by Entity
        and pathfinding.  If the hero leaves the water - even after hitting
        the piranha with a ranged attack, ability or potion - it returns to
        its home water tile instead of following.
        """
        player = self.player
        monster.ai_dir = None
        has_los = self.level.has_los((monster.x, monster.y),
                                     (player.x, player.y))
        # One-block attack reach, inclusive: bite an adjacent target only.
        if has_los and dist <= style.reach + 0.6:
            monster.hunts = player
        if monster.attack_cooldown <= 0 and dist <= style.reach + 1e-6 and has_los:
            self.begin_attack(monster, player, style)
            return
        player_wet = self.level.is_water(player.x, player.y)
        if player_wet and has_los and (provoked or dist <= monster.aggro_range):
            if not provoked and self._vegetation_hides_player(monster):
                return
            if not provoked and self._player_hidden_in_mushrooms() and \
                    self.rng.random() < 0.20:
                return
            direction = self._chase_direction(monster, player.x, player.y)
            if direction is not None:
                monster.ai_dir = direction
            return
        # Hero is on dry land (or out of sight/range): never leave water.
        home = getattr(monster, "home", None)
        if home is not None and self.level.is_water(home[0], home[1]) and \
                math.hypot(home[0] - monster.x, home[1] - monster.y) > 0.65 * TILE:
            direction = self._chase_direction(monster, home[0], home[1])
            if direction is not None:
                monster.ai_dir = direction
                return
        monster.ai_dir = None

    def _update_succubi(self, dt: float) -> None:
        """Blink to a hero 3-6 tiles away, then try to charm him.

        The blink runs on a ten second clock per succubus, and the hero only
        gets away when the demoness has no line of sight.  The charm is the
        point of the blink: one roll in three, ten seconds of a melee block
        that is tied to that one succubus only.
        """
        player = self.player
        for monster in list(self.level.entities):
            if not monster.alive or getattr(monster, "template_key", "") not in mob_brain.SUCCUBI:
                continue
            monster.charm_timer = max(
                0.0, float(getattr(monster, "charm_timer", 0.0)) - dt)
            monster.blink_timer = max(
                0.0, float(getattr(monster, "blink_timer", 0.0)) - dt)
            if not player.alive or monster.blink_timer > 0.0:
                continue
            if self._refuge and not getattr(monster, "is_boss", False):
                continue
            dist = monster.distance_tiles(player)
            if not (3.0 <= dist <= 6.0):
                continue
            if not self.level.has_los((monster.x, monster.y),
                                      (player.x, player.y)):
                continue
            spot = self._succubus_blink_spot(monster)
            if spot is None:
                continue
            monster.blink_timer = SUCCUBUS_BLINK_COOLDOWN
            old = (monster.x, monster.y)
            monster.x, monster.y = spot
            monster.ai_dir = None
            monster.ai_timer = 0.0
            self.add_burst(old[0], old[1], (232, 120, 180), life=0.7, radius=1.5)
            self.add_burst(monster.x, monster.y, (232, 120, 180), life=0.9,
                           radius=2.0)
            self.log.add(f"{monster.name} sisteregve a hős mellé teleportál.",
                         "combat")
            self.add_floating(monster.x, monster.y - 44, "TELEPORT",
                              (236, 150, 200))
            if self.rng.random() < SUCCUBUS_CHARM_CHANCE:
                self._charm_hero(monster, player)

    def _succubus_blink_spot(self, monster: Entity) -> tuple[float, float] | None:
        """A free walkable tile just beside the hero, or ``None``."""
        player = self.player
        for _ in range(24):
            angle = self.rng.uniform(0.0, math.tau)
            distance = self.rng.uniform(0.9, 1.8) * TILE
            nx = player.x + math.cos(angle) * distance
            ny = player.y + math.sin(angle) * distance
            if self.level.can_stand(nx, ny, monster.radius):
                return nx, ny
        return None

    def _charm_hero(self, succubus: Entity, player: Entity) -> None:
        """Charm the hero: no melee blow on that succubus for ten seconds, fifteen with an elite."""
        elite = getattr(succubus, "template_key", "") == "elite_succubus"
        seconds = ELITE_CHARM_DURATION if elite else SUCCUBUS_CHARM_DURATION
        player.statuses.add(make_effect("charm", duration=seconds))
        succubus.charm_timer = seconds
        self.log.add(f"{succubus.name} elcsábít: {seconds:.0f} mp.", "combat")
        self.add_floating(player.x, player.y - 40, "ELCSÁBÍTVA",
                          (236, 120, 186))

    # --- Scroll of Mirror Image / Scroll of Rage -----------------------------
    def mirror_image_count(self) -> int:
        """Living mirror copies on this floor (max 2)."""
        return sum(1 for copy in getattr(self.level, "mirror_images", ())
                   if copy.alive and copy in self.level.entities)

    def _mirror_spot(self, bearing: float, ring: float = 1.2):
        """A free walkable spot around the hero for one mirror copy."""
        player = self.player
        for step in range(12):
            angle = bearing + step * (math.tau / 12.0)
            for extra in (0.0, 0.8, 1.6):
                px = player.x + math.cos(angle) * (ring + extra) * TILE
                py = player.y + math.sin(angle) * (ring + extra) * TILE
                if not self.level.can_stand(px, py, 11):
                    continue
                blocked = any(
                    other.alive and other is not player
                    and math.hypot(other.x - px, other.y - py) < 20.0
                    for other in self.level.entities)
                if not blocked:
                    return px, py
        return None

    def _acquire_mirror(self) -> MirrorImage:
        pool = self._mirror_pool
        while pool:
            copy = pool.pop()
            if copy not in self.level.entities:
                return copy
        return MirrorImage()

    def _release_mirror(self, copy: MirrorImage) -> None:
        if copy in self.level.entities:
            self.level.entities.remove(copy)
        images = getattr(self.level, "mirror_images", None)
        if images is not None and copy in images:
            images.remove(copy)
        copy.alive = False
        copy.hp = 0
        copy.pending = None
        copy.statuses.clear_all()
        pool = getattr(self, "_mirror_pool", None)
        if pool is None:
            pool = self._mirror_pool = []
        if copy not in pool:
            pool.append(copy)
        if len(pool) > 4:
            del pool[:-4]

    def summon_mirror_images(self, limit: int = MIRROR_IMAGE_LIMIT) -> int:
        """Raise copies up to ``limit`` living images on this floor."""
        room = max(0, int(limit) - self.mirror_image_count())
        images = getattr(self.level, "mirror_images", None)
        if images is None:
            images = self.level.mirror_images = []
        created = 0
        bearing = self.rng.uniform(0.0, math.tau)
        for index in range(room):
            spot = self._mirror_spot(bearing + index * (math.tau / max(1, room + 1)))
            if spot is None:
                spot = self.level.snap_to_floor(self.player.x, self.player.y,
                                                11, max_ring=8)
            if spot is None:
                break
            copy = self._acquire_mirror()
            copy.reset_copy(self.player, spot[0], spot[1])
            if copy not in images:
                images.append(copy)
            self.level.entities.append(copy)
            self.add_burst(copy.x, copy.y, (196, 212, 236), life=0.65,
                           radius=1.3)
            created += 1
        return created

    def _update_mirror_images(self, dt: float) -> None:
        """Mirror copies fight beside the hero; dead ones free their slot."""
        images = getattr(self.level, "mirror_images", None)
        if not images:
            return
        for copy in list(images):
            if not copy.alive or copy not in self.level.entities:
                self._release_mirror(copy)
                continue
            style = copy.mirror_style
            copy.moving = False
            if style is None or copy.pending is not None or copy.statuses.stunned:
                continue
            self._move_mirror(copy, style, dt)
            if copy.attack_cooldown > 0:
                continue
            reach = max(1.4, float(style.reach)) * TILE + 24.0
            best = None
            best_dist = reach
            for enemy in self.level.entities:
                if not enemy.alive or getattr(enemy, "team", "") != "enemy":
                    continue
                gap = copy.distance_to(enemy)
                if gap > best_dist:
                    continue
                if style.ranged and not self.level.has_los(
                        (copy.x, copy.y), (enemy.x, enemy.y)):
                    continue
                best, best_dist = enemy, gap
            if best is not None:
                copy.facing = ((best.x - copy.x) / max(1.0, best_dist),
                               (best.y - copy.y) / max(1.0, best_dist))
                self.begin_attack(copy, best, style)

    def _move_mirror(self, copy: MirrorImage, style: AttackStyle, dt: float) -> None:
        """Run at the nearest enemy in sight, otherwise keep near the hero."""
        foe, best = None, MIRROR_SIGHT_TILES * TILE
        for enemy in self.level.entities:
            if not enemy.alive or getattr(enemy, "team", "") != "enemy" \
                    or getattr(enemy, "dormant", False):
                continue
            gap = copy.distance_to(enemy)
            if gap < best and self.level.has_los((copy.x, copy.y),
                                                 (enemy.x, enemy.y)):
                foe, best = enemy, gap
        if foe is not None:
            goal, stop = foe, max(1.0, float(style.reach) * 0.8) * TILE
        else:
            goal, stop = self.player, 1.8 * TILE
            best = copy.distance_to(goal)
            if best > MIRROR_LEASH_TILES * TILE:
                # The hero teleported away or jumped a chasm: catch up at once.
                spot = self._mirror_spot(self.rng.uniform(0.0, math.tau))
                if spot is not None:
                    copy.x, copy.y = spot
                return
        if best <= stop:
            return
        direction = self._chase_direction(copy, goal.x, goal.y)
        if direction is not None:
            copy.moving = bool(copy.move(self.level, direction[0], direction[1], dt))

    def _cast_rage(self, player: Entity, item=None) -> None:
        """Scroll of Rage: shout, red wave, enemies run to the reading point."""
        level = self.level
        px, py = float(player.x), float(player.y)
        level.rage_point = (px, py)
        level.rage_timer = RAGE_DURATION
        # Boss/miniboss floors are exempt from the 1.2x spawn multiplier.
        level.spawn_multiplier = (1.0 if getattr(level, "boss_floor", False)
                                  else max(1.0, RAGE_SPAWN_MULTIPLIER))
        self._sfx("rage", 1.0)
        self._spawn_rage_wave(px, py)
        affected = 0
        for enemy in level.entities:
            if not enemy.alive or getattr(enemy, "team", "") != "enemy":
                continue
            enemy.aggro = True
            enemy.aggro_range = max(float(getattr(enemy, "aggro_range", 8.0)),
                                    30.0)
            if hasattr(enemy, "alerted"):
                enemy.alerted = True
            enemy.rage_target = (px, py)
            enemy.rage_timer = RAGE_DURATION
            affected += 1
        name = getattr(item, "name", "Düh tekercse")
        self.log.add(f"{name}: dühödt üvöltés - {affected} ellenfél, utánpótlás 1,2x ({RAGE_DURATION:.0f} mp).", "magic")
        self.add_floating(px, py - 36, "DÜH!", (226, 60, 48))

    def _spawn_rage_wave(self, x: float, y: float) -> None:
        """Expanding red shout rings (three layers)."""
        waves = (
            (0.00, 8.0, 0.95, (236, 64, 48), 4),
            (0.16, 6.2, 0.80, (212, 44, 40), 3),
            (0.32, 4.6, 0.65, (176, 30, 34), 2),
        )
        for delay, radius, life, color, width in waves:
            self.quakes.append({
                "x": float(x), "y": float(y),
                "radius": float(radius) * TILE, "life": float(life),
                "age": 0.0, "delay": float(delay),
                "color": color, "width": int(width),
            })
        while len(self.quakes) > 24:
            self.quakes.pop(0)

    def _update_rage(self, dt: float) -> None:
        level = self.level
        timer = float(getattr(level, "rage_timer", 0.0))
        if timer <= 0.0:
            return
        timer = max(0.0, timer - dt)
        level.rage_timer = timer
        if timer > 0.0:
            return
        level.rage_point = None
        level.spawn_multiplier = 1.0
        for enemy in level.entities:
            if getattr(enemy, "team", "") == "enemy":
                enemy.rage_target = None
                enemy.rage_timer = 0.0

    def _update_specials(self, dt: float) -> None:
        for entity in list(self.level.entities):
            if not entity.alive:
                continue
            updater = getattr(entity, "update_boss", None)
            if callable(updater):
                updater(dt, self)

    # --- necromancer ---------------------------------------------------------
    def _update_necromancers(self, dt: float) -> None:
        """Raise one grey skeleton, then heal it with a purple ray.

        The necromancer never strikes the hero.  It spends 3.5 seconds
        preparing a summon on a nearby tile (bone sparks mark the spot), and
        only starts a new one after its previous skeleton has died.  While the
        skeleton lives, a purple ray restores 5-10 HP every 1.5 seconds, but
        only nearby and in plain sight: a wounded skeleton that strayed off is
        teleported back to its master instead.
        """
        for monster in list(self.level.entities):
            if not monster.alive or getattr(monster, "template_key", "") != "necromancer":
                continue
            skeleton = getattr(monster, "summoned_skeleton", None)
            if skeleton is not None and (not skeleton.alive or skeleton not in self.level.entities):
                skeleton = None
                monster.summoned_skeleton = None
            if skeleton is None:
                cast = getattr(monster, "summon_cast", None)
                if cast is None:
                    spot = self._summon_spot(monster)
                    if spot is None:
                        continue
                    cast = {"x": spot[0], "y": spot[1], "timer": 0.0}
                    monster.summon_cast = cast
                    self.log.add(f"{monster.name}: csontkör.", "magic")
                cast["timer"] = float(cast.get("timer", 0.0)) + dt
                if cast["timer"] >= 3.5:
                    monster.summon_cast = None
                    if monster.alive:
                        # In the marked circle, before the hero's eyes.
                        skeleton = self.spawn_monster("bone_skeleton", cast["x"], cast["y"],
                                                      force_in_fov=True)
                        skeleton.provoked = True
                        # 1.25x stronger than an ordinary skeleton.
                        skeleton.max_hp = max(1, int(skeleton.max_hp * 1.25))
                        skeleton.hp = skeleton.max_hp
                        skeleton.attack = replace(
                            skeleton.attack, dice=Dice(2, 6, 1))
                        skeleton.xp = 0
                        monster.summoned_skeleton = skeleton
                        self.add_burst(cast["x"], cast["y"], (196, 178, 236),
                                       life=0.9, radius=1.8)
                        self.log.add("A csontváz kilép a körből.", "magic")
                continue
            monster.summon_cast = None
            monster.heal_timer = float(getattr(monster, "heal_timer", 0.0)) + dt
            if monster.heal_timer < 1.5:
                continue
            monster.heal_timer = 0.0
            if not skeleton.alive:
                continue
            if skeleton.hp >= skeleton.max_hp:
                continue
            if monster.distance_tiles(skeleton) > NECRO_HEAL_TILES \
                    or not self.level.has_los((monster.x, monster.y),
                                              (skeleton.x, skeleton.y)):
                self._recall_skeleton(monster, skeleton)
                continue
            amount = self.rng.randint(5, 10)
            healed = min(skeleton.max_hp, skeleton.hp + amount) - skeleton.hp
            skeleton.hp += max(0, healed)
            self.heal_beams.append({
                "x": monster.x, "y": monster.y,
                "tx": skeleton.x, "ty": skeleton.y,
                "age": 0.0, "life": 0.35,
            })
            if len(self.heal_beams) > 8:
                del self.heal_beams[:-8]
            if healed > 0:
                self.spawn_heal_effect(skeleton, healed)
                self.add_floating(skeleton.x, skeleton.y - 30, f"+{healed}",
                                  (206, 168, 246))

    def _recall_skeleton(self, monster: Entity, skeleton: Entity) -> None:
        """Teleport a strayed skeleton beside its necromancer."""
        spot = self._summon_spot(monster)
        if spot is None:
            return
        violet = (196, 178, 236)
        self.add_burst(skeleton.x, skeleton.y, violet, life=0.6, radius=1.4)
        skeleton.x, skeleton.y = spot
        skeleton.pending = None
        skeleton.ai_dir = None
        skeleton.ai_path = None
        self.add_burst(spot[0], spot[1], violet, life=0.9, radius=1.8)
        self.log.add(f"{monster.name} magához rántja a csontvázát.", "magic")

    def _summon_spot(self, monster: Entity) -> tuple[float, float] | None:
        """A walkable tile 1-4 tiles from the necromancer, nearest first."""
        cx = int(monster.x // TILE)
        cy = int(monster.y // TILE)
        candidates: list[tuple[float, float, float]] = []
        for oy in range(-4, 5):
            for ox in range(-4, 5):
                if ox == 0 and oy == 0:
                    continue
                px = (cx + ox + 0.5) * TILE
                py = (cy + oy + 0.5) * TILE
                dist = math.hypot(px - monster.x, py - monster.y)
                if dist > 4.0 * TILE or dist < 0.5 * TILE:
                    continue
                if self.level.can_stand(px, py, 11):
                    candidates.append((dist, px, py))
        if not candidates:
            return None
        candidates.sort()
        _dist, px, py = candidates[0]
        return px, py

    def _update_necro_visuals(self, dt: float) -> None:
        for beam in list(self.heal_beams):
            beam["age"] = float(beam.get("age", 0.0)) + dt
            if beam["age"] >= float(beam.get("life", 0.35)):
                self.heal_beams.remove(beam)
        for ritual in list(self.bone_rituals):
            ritual["age"] = float(ritual.get("age", 0.0)) + dt
            if ritual["age"] >= float(ritual.get("life", 0.5)):
                self.bone_rituals.remove(ritual)
        # A few bone sparks rise from every pending summoning circle.
        for monster in self.level.entities:
            cast = getattr(monster, "summon_cast", None)
            if not monster.alive or cast is None:
                continue
            if self.rng.random() < 0.25:
                self.bone_rituals.append({
                    "x": cast["x"], "y": cast["y"],
                    "age": 0.0, "life": 0.6,
                })
                if len(self.bone_rituals) > 16:
                    del self.bone_rituals[:-16]

    # --- SPD slow respawn ----------------------------------------------------
    def _room_graph(self) -> dict[int, set[int]]:
        """Real room adjacency through doors and corridors.

        Two rooms are neighbours only when a walkable route leaves one room,
        travels through non-room tiles (doors/corridors) and enters the other
        without crossing a third room.  The old gap heuristic broke on the
        wall-ringed layouts and hid valid respawn rooms from the graph.
        """
        level = self.level
        rooms = list(getattr(level, "rooms", ()))
        if not rooms:
            return {}
        owner: dict[tuple[int, int], int] = {}
        for index, room in enumerate(rooms):
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    if level.in_bounds(tx, ty):
                        owner.setdefault((tx, ty), index)
        # A tile can be crossed on foot or through a door.  Solid obstacles and
        # chasms stop the route; water/lava are allowed so garden rooms link.
        blocked = SOLID | CHASM_TILES
        adjacency: dict[int, set[int]] = {i: set() for i in range(len(rooms))}
        for index, room in enumerate(rooms):
            seeds = []
            for ty in range(room.y, room.y + room.h):
                for tx in range(room.x, room.x + room.w):
                    if (level.in_bounds(tx, ty) and level.tile(tx, ty) not in blocked
                            and (tx, ty) not in getattr(level, "solid_props", ())):
                        seeds.append((tx, ty))
            visited = set(seeds)
            queue = deque(seeds)
            while queue:
                tx, ty = queue.popleft()
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = tx + ox, ty + oy
                    if not level.in_bounds(nx, ny) or (nx, ny) in visited:
                        continue
                    other = owner.get((nx, ny))
                    if other is not None:
                        if other != index:
                            adjacency[index].add(other)
                            adjacency[other].add(index)
                        continue
                    if (level.tile(nx, ny) in blocked
                            or (nx, ny) in getattr(level, "solid_props", ())):
                        continue
                    visited.add((nx, ny))
                    queue.append((nx, ny))
        return adjacency

    def _room_graph_distances(self) -> dict[int, int]:
        """Room-graph distance from the room the hero currently occupies."""
        rooms = list(getattr(self.level, "rooms", ()))
        if not rooms:
            return {}
        player = self.player
        ptx, pty = int(player.x // TILE), int(player.y // TILE)
        start = 0
        best = math.inf
        for index, room in enumerate(rooms):
            if room.contains(ptx, pty):
                start = index
                best = 0
                break
            dx = max(room.x - ptx, 0, ptx - (room.x + room.w - 1))
            dy = max(room.y - pty, 0, pty - (room.y + room.h - 1))
            if dx + dy < best:
                start, best = index, dx + dy
        adjacency = self._room_graph()
        distance = {start: 0}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbor in adjacency.get(current, ()):
                if neighbor not in distance:
                    distance[neighbor] = distance[current] + 1
                    queue.append(neighbor)
        return distance

    def _respawn_spot(self) -> tuple[float, float] | None:
        """At least 2 rooms away, 12+ tiles away, outside the hero's sight.

        Never relax the two-room rule: if no room is far enough, the spawn
        simply waits for a later cooldown tick instead of appearing too close.
        """
        level = self.level
        player = self.player
        rooms = list(getattr(level, "rooms", ()))
        if not rooms:
            return None
        distances = self._room_graph_distances()
        shop = getattr(level, "shop_room", None)
        candidates = [index for index, dist in distances.items()
                      if dist >= parity.SPD_RESPAWN_MIN_ROOM_HOPS
                      and rooms[index] is not shop]
        if not candidates:
            return None
        for _ in range(80):
            room = rooms[self.rng.choice(candidates)]
            tx = self.rng.randint(room.x + 1, room.x + max(1, room.w - 2))
            ty = self.rng.randint(room.y + 1, room.y + max(1, room.h - 2))
            if level.tile(tx, ty) != FLOOR:
                continue
            px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if not level.can_stand(px, py, 11):
                continue
            if math.hypot(px - player.x, py - player.y) < \
                    parity.SPD_RESPAWN_MIN_DISTANCE * TILE:
                continue
            if (tx, ty) in level.visible:
                continue
            if self._in_refuge_tile(px, py):
                continue
            if any(o.alive and math.hypot(o.x - px, o.y - py) < 26.0
                   for o in level.entities):
                continue
            return px, py
        return None

    def _update_respawns(self, dt: float) -> None:
        """SPD MobSpawner: slow replenishment until boss level + 3.

        * cooldown = SPD ``TIME_TO_RESPAWN`` (50 turns) at 1.5 times the rate;
        * only while the hero is below the region boss level + 3 (sewers 8,
          prison 13, caves 18, dwarven 23, hell 28);
        * at most ``mobLimit() = 3 + depth%5 + Random.Int(3)`` living enemies,
          times the 1.35 that also scales the floor's first population;
        * the new monster spawns at least 2 rooms / 12 tiles away, outside the
          hero's sight, so it only appears on the minimap once seen.
        """
        level = self.level
        if getattr(level, "boss_floor", False):
            return
        climbing = amulet.ascent_of(self.player) is not None \
            and not amulet.calm_floor(level.floor)
        if not climbing and \
                self.player.level >= parity.respawn_max_hero_level(level.floor):
            return
        self.respawn_timer += dt
        if self.respawn_timer < parity.RESPAWN_COOLDOWN:
            return
        self.respawn_timer = 0.0
        living = sum(1 for entity in level.entities
                     if entity.alive and entity is not self.player
                     and getattr(entity, "team", None) == "enemy"
                     and not getattr(entity, "is_boss", False))
        limit = level.scaled_spawn_budget(ENEMY_MULTIPLIER * parity.spd_mob_limit(
            level.floor, self.rng.randint(0, 2)))
        if living >= limit:
            return
        spot = self._respawn_spot()
        if spot is None:
            diag = getattr(level, "spawn_diag", None)
            if diag is not None:
                diag["respawn_no_spot"] = int(diag.get("respawn_no_spot", 0)) + 1
            return
        key = parity.weighted_monster_key(self.rng, level.floor)
        monster = make_monster(key, spot[0], spot[1], level.floor)
        monster.x, monster.y = spot
        monster.z = 0.0
        monster.home = spot
        monster.uid = level.next_uid
        level.next_uid += 1
        monster.respawned = True
        level.entities.append(monster)

    # --- spawning helpers ----------------------------------------------------
    def _summons_hard_blocked(self, key: str) -> bool:
        """Post-death summon lock: no royal minion after the Dwarf King dies."""
        if key not in ("royal_ghoul", "dwarf_monk", "dwarf_warlock"):
            return False
        boss = getattr(self.level, "boss", None)
        if boss is None or getattr(boss, "boss_key", "") != "dwarf_king":
            return False
        if getattr(boss, "alive", False):
            return False
        try:
            boss.minion_spawns_blocked = int(
                getattr(boss, "minion_spawns_blocked", 0)) + 1
        except Exception:
            pass
        return True

    def _spawn_overlaps(self, px: float, py: float, gap: float = 22.0) -> bool:
        """True when another living entity already stands at the spot."""
        for entity in self.level.entities:
            if not getattr(entity, "alive", True):
                continue
            if math.hypot(entity.x - px, entity.y - py) < gap:
                return True
        return False

    def _spawn_tile_valid(self, px: float, py: float, aquatic: bool,
                          force_in_fov: bool = False) -> bool:
        """Walkable/passable, non-overlapping and (by default) outside FOV."""
        level = self.level
        ok = (level.can_swim(px, py, 11) if aquatic
              else level.can_stand(px, py, 11))
        if not ok or self._spawn_overlaps(px, py):
            return False
        tx, ty = int(px // TILE), int(py // TILE)
        if not force_in_fov and level.tile_in_active_fov(tx, ty):
            diag = getattr(level, "spawn_diag", None)
            if diag is not None:
                diag["rejected_in_fov"] = int(diag.get("rejected_in_fov", 0)) + 1
            return False
        return True

    def _find_spawn_spot(self, x: float, y: float, radius_tiles: float,
                         aquatic: bool, force_in_fov: bool = False
                         ) -> tuple[float, float] | None:
        for _ in range(40):
            angle = self.rng.uniform(0, math.tau)
            distance = self.rng.uniform(1.0, radius_tiles) * TILE
            nx, ny = x + math.cos(angle) * distance, y + math.sin(angle) * distance
            if self._spawn_tile_valid(nx, ny, aquatic, force_in_fov=force_in_fov):
                return nx, ny
        return None

    def _find_outside_fov_spot(self, x: float, y: float, radius_tiles: float,
                               aquatic: bool, widen: tuple = (6.0, 10.0, 14.0)
                               ) -> tuple[float, float] | None:
        """Widen the ring until a tile outside active FOV/LOS is found."""
        radii = [max(0.5, float(radius_tiles))]
        for extra in widen:
            if extra > radii[-1]:
                radii.append(extra)
        for radius in radii:
            spot = self._find_spawn_spot(x, y, radius, aquatic,
                                         force_in_fov=False)
            if spot is not None:
                return spot
        return None

    def _log_spawn_fallback(self, source: str, x: float, y: float) -> None:
        level = self.level
        diag = getattr(level, "spawn_diag", None)
        if diag is not None:
            diag["fallback"] = int(diag.get("fallback", 0)) + 1
        self.log.add(
            f"[spawn] nincs látóterén kívüli hely a(z) {source} számára "
            f"({int(x // TILE)}, {int(y // TILE)}) - tartalék.", "system")

    def spawn_monster(self, key: str, x: float, y: float, *, elite: bool = False,
                      force_in_fov: bool = False, validate_fov: bool = True):
        if self._summons_hard_blocked(key):
            return None
        template = TEMPLATES.get(key)
        aquatic = bool(template and "aquatic" in template.traits)
        if validate_fov and not force_in_fov:
            tx, ty = int(x // TILE), int(y // TILE)
            if self.level.tile_in_active_fov(tx, ty) or self._spawn_overlaps(x, y):
                spot = self._find_outside_fov_spot(x, y, 3.0, aquatic)
                if spot is None:
                    self._log_spawn_fallback(key, x, y)
                else:
                    x, y = spot
        monster = make_monster(key, x, y, self.level.floor, elite=elite)
        if key == demon_spawner.KEY:
            monster.immobile = monster.no_ai = monster.gas_immune = True
        if monster.is_aquatic and not self.level.can_swim(
                monster.x, monster.y, monster.radius):
            spot = self.level.snap_to_floor(monster.x, monster.y,
                                           monster.radius, max_ring=20,
                                           allowed=WATER_TILES)
            if spot is None:
                return None
            monster.x, monster.y = spot
        if monster.is_aquatic and getattr(monster, "home", None) is None:
            monster.home = (monster.x, monster.y)
        monster.summoned = True
        self.level.ensure_on_floor(monster)
        self.level.entities.append(monster)
        return monster

    def spawn_near(self, key: str, x: float, y: float, radius_tiles: float = 2.0, *,
                   elite: bool = False, force_in_fov: bool = False,
                   outside_fov: bool = True):
        if self._summons_hard_blocked(key):
            return None
        template = TEMPLATES.get(key)
        aquatic = bool(template and "aquatic" in template.traits)
        if force_in_fov or not outside_fov:
            spot = self._find_spawn_spot(x, y, radius_tiles, aquatic, force_in_fov=True)
            if spot is not None:
                return self.spawn_monster(key, spot[0], spot[1], elite=elite,
                                          force_in_fov=True, validate_fov=False)
            return self.spawn_monster(key, x, y, elite=elite,
                                      force_in_fov=True, validate_fov=False)
        spot = self._find_outside_fov_spot(x, y, radius_tiles, aquatic)
        if spot is None:
            # No out-of-FOV tile on the floor: allow the fallback and log it.
            self._log_spawn_fallback(key, x, y)
            spot = self._find_spawn_spot(x, y, max(radius_tiles, 2.5), aquatic,
                                         force_in_fov=True)
        if spot is not None:
            return self.spawn_monster(key, spot[0], spot[1], elite=elite,
                                      validate_fov=False)
        return self.spawn_monster(key, x, y, elite=elite, validate_fov=False)

    def spawn_entity(self, entity: Entity) -> Entity:
        self.level.entities.append(entity)
        return entity

    def teleport_random(self, entity: Entity, min_dist_tiles: float = 3.0,
                        max_dist_tiles: float = 8.0) -> tuple[float, float]:
        for _ in range(80):
            angle = self.rng.uniform(0, math.tau)
            distance = self.rng.uniform(min_dist_tiles, max_dist_tiles) * TILE
            nx = self.player.x + math.cos(angle) * distance
            ny = self.player.y + math.sin(angle) * distance
            if self.level.can_stand(nx, ny, entity.radius):
                entity.x, entity.y = nx, ny
                return nx, ny
        return entity.x, entity.y

    def trigger_trap(self, trap, victim=None) -> None:
        from game.data.zones import boss_floor_has_no_traps
        if boss_floor_has_no_traps(getattr(self.level, "floor", 0)):
            # Strict zero-trap rule: disarm triggers on these boss floors.
            trap.armed = False
            return
        if not trap.armed:
            return
        if trap.key in TRAP_TYPES:
            traps.spring(self, trap, victim or self.player)
            return
        # The plain spikes a boss throws down: dice, a save for half.
        trap.armed = False
        trap.revealed = True
        trap.trigger_anim = 0.75
        self._sfx("trap", 0.95)
        self.log.add(f"Csapda! {trap.name} aktiválódott.", "combat")
        player = self.player
        self.add_burst(trap.x, trap.y, trap_color(trap.key), life=0.9, radius=2.2)
        save = saving_throw(self.roller, dc=trap.save_dc, stat_mod=player.stat_mod("DEX"))
        self.log.add(save.describe(f"Mentés a(z) {trap.name} ellen"), "magic")
        damage = roll_damage(self.roller, trap.dice or Dice(1, 6), flat_dr=player.flat_dr,
                             resist_pct=player.resist_pct)
        amount = damage.final if not save.success else max(1, damage.final // 2)
        self.log.add(f"Csapda: {amount} sebzés ({'fél' if save.success else 'teljes'}).", "damage")
        player.take_damage(amount)
        self.damage_taken += amount
        self.add_floating(player.x, player.y - 26, f"-{amount}", (230, 100, 80))
        if not player.alive:
            self._on_death(player, None)

    def add_floating(self, x: float, y: float, text: str, color) -> None:
        self.floating.append(FloatingText(x, y, text, color))
