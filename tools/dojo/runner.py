"""SBD Dojo: a standalone, isolated, sunlit training hall (SBD_Dojo.exe).

Features
--------
* Strict one-floor isolation (``dojo_sandbox_only``): the Dojo NEVER starts a
  campaign floor, NEVER generates a dungeon and NEVER changes floor.  Stairs,
  portals, chasm jumps, floor transitions and campaign saves are hard-blocked
  (``Dojo mód: nincs további szint.``).
* No chasm blocks at all: the whole floor is solid ground, including overflow.
* Four base classes hot-swap with F1-F4; the 7-slot paperdoll, quick bar,
  abilities and stats rebuild immediately from the real Player class.
* Full ``0`` command console parity (``experienced``, ``nocooldown``,
  ``cooldown_off``, ``cooldown_on``).  ``goto`` is blocked in Dojo mode.
* Infinite-HP training dummies recording damage, DPS, combo, crits, status
  procs and best hit.
* The mass physical weapon racks and their per-slot hover/hitbox instances are
  removed: the Dojo loads fast and stays at 50-60 FPS without picking up a
  weapon.  A interactive shopkeeper NPC (same unified hover/click/outline
  layer as the containers) opens a BG1-style free weapon shop.
* The shop catalog lists every melee, ranged and thrown weapon (all 63 keys in
  ``WEAPONS``) for 0 gold.  Every ware is identified, +0 (never upgraded) and
  never cursed.  A purchase goes into the normal inventory (or onto the
  ground with the 1-item-per-tile + neighbour overflow rule when the backpack
  is full); no chasm exists anywhere on the floor.
* Supply chests, barrels, crates and urns remain light pooled props and use
  the same deterministic one-of-one ``ContainerLoot`` controller and transfer
  rule.
* ``Nincs cooldown (Képességek)`` setting + HUD toggle + F5 + console commands:
  when enabled every ability, spell, skill and combat action cooldown is 0.
* F7 puts +1 on the weapon in hand (after +10 it starts again), F8 changes the
  dummies' armour class and restarts the measurement.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
from collections import deque
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import LOGICAL_H, LOGICAL_W, TILE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.entities import Monster  # noqa: E402
from game.core.loot_interaction import (  # noqa: E402
    ILootable, LootInteractable, LootInteractionController,
)
from game.core.player import Player  # noqa: E402
from game.core.status import StatusSet, make_effect  # noqa: E402
from game.core.world import CHASM, FLOOR, WALL, Level, Room, Chest  # noqa: E402
from game.data.classes import CLASS_ORDER, HERO_CLASSES, hero_class  # noqa: E402
from game.data.items import (  # noqa: E402
    WEAPONS, gear_fully_identified, is_cursed, is_thrown_weapon,
    item_category, item_display_name, item_tier, split_upgrade, upgraded_key,
)
from game.data.zones import zone_for  # noqa: E402
from game.game import FramePacer, Game  # noqa: E402
from game.ui import theme as T  # noqa: E402

DOJO_SEED = 2026
DOJO_CLASS_KEYS = tuple(CLASS_ORDER)
DOJO_FKEYS = {
    pygame.K_F1: DOJO_CLASS_KEYS[0],
    pygame.K_F2: DOJO_CLASS_KEYS[1],
    pygame.K_F3: DOJO_CLASS_KEYS[2],
    pygame.K_F4: DOJO_CLASS_KEYS[3],
}
DOJO_GROUP_LABELS = {
    "melee": "Közelharci",
    "ranged": "Távolsági/lőfegyver",
    "thrown": "Dobófegyver",
}
DOJO_GROUP_ORDER = ("melee", "ranged", "thrown")
DOJO_GROUP_COLORS = {
    "melee": (178, 142, 84),
    "ranged": (112, 166, 158),
    "thrown": (156, 148, 190),
}
DOJO_SHOP_PRICE = 0
DOJO_INVENTORY_CAPACITY = 150  # 5 backpack pages x 30 grid cells
DOJO_SHOP_COLUMNS = 9
DOJO_SHOP_ROWS = 7
DOJO_SHOP_PANEL = pygame.Rect(100, 36, 1080, 648)
DOJO_SHOP_CLOSE = pygame.Rect(DOJO_SHOP_PANEL.right - 172,
                              DOJO_SHOP_PANEL.y + 18, 148, 32)


def weapon_group(key: str) -> str:
    """Stable Dojo shop grouping for any weapon key."""
    if is_thrown_weapon(key):
        return "thrown"
    weapon = WEAPONS.get(key)
    if weapon is not None and bool(getattr(weapon, "ranged", False)):
        return "ranged"
    return "melee"


def build_dojo_shop_catalog() -> tuple[dict, ...]:
    """Every melee/ranged/thrown weapon, clean (+0, no curse), price 0."""
    entries: list[dict] = []
    for group in DOJO_GROUP_ORDER:
        for raw_key in WEAPONS:
            if weapon_group(raw_key) != group:
                continue
            base = split_upgrade(raw_key)[0]
            if not base or base not in WEAPONS:
                continue
            if is_cursed(base) or split_upgrade(base)[1] != 0:
                continue
            entries.append({
                "key": base,
                "name": WEAPONS[base].name,
                "group": group,
                "price": DOJO_SHOP_PRICE,
                "identified": True,
                "upgrade": 0,
                "cursed": False,
            })
    return tuple(entries)


DOJO_SHOP_CATALOG = build_dojo_shop_catalog()
DOJO_SHOP_KEYS = tuple(entry["key"] for entry in DOJO_SHOP_CATALOG)


@dataclass
class DojoShopkeeper:
    """The interactive free-weapon shopkeeper NPC of the training hall."""

    x: float
    y: float
    name: str = "Dojo-boltos"


def dojo_transfer_item(key: str, player, game, x: float, y: float) -> str:
    """Put one copy into the inventory, or onto the ground (1 item / tile).

    The backpack holds at most ``DOJO_INVENTORY_CAPACITY`` distinct stacks.
    When it is full the item drops at the given point; ``Level.drop_item``
    applies the deterministic 1-item-per-tile and neighbour-overflow rule on
    solid Dojo ground (there is no chasm on the floor).
    """
    if player is None:
        return "none"
    try:
        can_store = (key in player.inventory
                     or len(player.inventory) < DOJO_INVENTORY_CAPACITY)
    except Exception:
        can_store = True
    if can_store:
        try:
            before = int(player.item_count(key))
            player.add_item(key, 1)
            if int(player.item_count(key)) > before:
                return "inventory"
        except Exception:
            pass
    level = getattr(game, "level", None) if game is not None else None
    if level is not None:
        spot = level.snap_to_floor(x, y + TILE * 0.65, 8)
        if spot is None:
            spot = level.nearest_walkable(x, y)
        level.drop_item(key, item_category(key), spot[0], spot[1])
        return "ground"
    return "none"


class TrackingStatusSet(StatusSet):
    """Counts every status application on a training dummy as a proc."""

    def __init__(self, owner) -> None:
        super().__init__()
        self.owner = owner

    def add(self, effect):
        self.owner.status_procs += 1
        self.owner.last_status = effect.key
        return super().add(effect)


class TrainingDummy(Monster):
    """An unkillable straw dummy that records every hit for the trainer."""

    def __init__(self, x: float, y: float, name: str = "Edzőbábu",
                 sprite: str = "dummy_straw") -> None:
        super().__init__(
            x, y, name=name, team="enemy", max_hp=1_000_000_000, ac=10,
            thac0=99, speed=0.0, radius=12, color=(178, 146, 96),
            sprite=sprite, xp=0, ai_kind="stationary",
        )
        self.hp = self.max_hp
        self.training_dummy = True
        self.facing = (-1.0, 0.0)       # towards the place the hero enters
        self.is_boss = False
        self.no_ai = True
        self.immobile = True
        self.home_x, self.home_y = float(x), float(y)
        self.home = (self.home_x, self.home_y)
        self.statuses = TrackingStatusSet(self)
        self.damage_total = 0
        self.hits = 0
        self.crits = 0
        self.max_hit = 0
        self.combo = 0
        self.best_combo = 0
        self.status_procs = 0
        self.last_status = ""
        self.first_hit_at: float | None = None
        self.last_hit_at = -999.0
        self.recent: deque[tuple[float, int]] = deque(maxlen=96)
        self.flash = 0.0
        self.knock_t = 0.0
        self.knock_vx = 0.0
        self.knock_vy = 0.0

    def take_damage(self, amount: int) -> int:
        """Never lose HP, never die; the engine records the dealt amount."""
        return max(0, int(amount))

    def record_damage(self, dealt: int, *, crit: bool = False,
                      damage_type: str = "physical", now: float = 0.0,
                      source=None) -> None:
        if dealt <= 0:
            return
        if self.first_hit_at is None:
            self.first_hit_at = float(now)
        if float(now) - self.last_hit_at <= 2.5:
            self.combo += 1
        else:
            self.combo = 1
        self.best_combo = max(self.best_combo, self.combo)
        self.hits += 1
        self.damage_total += int(dealt)
        if crit:
            self.crits += 1
        if dealt > self.max_hit:
            self.max_hit = int(dealt)
        self.last_hit_at = float(now)
        self.recent.append((float(now), int(dealt)))
        while self.recent and float(now) - self.recent[0][0] > 5.0:
            self.recent.popleft()
        self.flash = 0.16
        self.knock_t = 0.16
        if source is not None:
            dx = self.home_x - float(getattr(source, "x", self.home_x))
            dy = self.home_y - float(getattr(source, "y", self.home_y))
            length = math.hypot(dx, dy)
            if length > 1e-6:
                self.knock_vx, self.knock_vy = dx / length, dy / length

    def dps(self, now: float) -> float:
        if self.first_hit_at is None:
            return 0.0
        if float(now) - self.last_hit_at > 5.0:
            return 0.0
        span = min(5.0, max(1.0, float(now) - self.first_hit_at))
        total = sum(dmg for stamp, dmg in self.recent
                    if float(now) - stamp <= 5.0)
        return total / span

    def update_training(self, dt: float) -> None:
        if self.flash > 0.0:
            self.flash = max(0.0, self.flash - dt)
        if self.knock_t > 0.0:
            self.knock_t = max(0.0, self.knock_t - dt)
            push = 6.0 * (self.knock_t / 0.16)
            self.x = self.home_x + self.knock_vx * push
            self.y = self.home_y + self.knock_vy * push
        else:
            self.x, self.y = self.home_x, self.home_y

    def reset_stats(self) -> None:
        self.damage_total = 0
        self.hits = 0
        self.crits = 0
        self.max_hit = 0
        self.combo = 0
        self.best_combo = 0
        self.status_procs = 0
        self.last_status = ""
        self.first_hit_at = None
        self.last_hit_at = -999.0
        self.recent.clear()
        self.flash = 0.0
        self.knock_t = 0.0

    def snapshot(self, now: float) -> dict:
        return {
            "name": self.name, "hits": self.hits, "damage": self.damage_total,
            "dps": round(self.dps(now), 1), "crits": self.crits,
            "max_hit": self.max_hit, "combo": self.combo,
            "best_combo": self.best_combo, "status_procs": self.status_procs,
            "alive": bool(self.alive), "hp": self.hp,
        }


# ---------------------------------------------------------------------------
# One-of-one container state machines
# ---------------------------------------------------------------------------
@dataclass
class ContainerLoot:
    """One-of-one loot state machine for chests, barrels and urns.

    A container starts with its preset loot, can be opened/looted exactly once,
    then becomes empty (``has_item = False``).  Only an explicit reset puts the
    preset copy back; a second loot call can never duplicate an item.
    """

    preset: tuple[str, ...] = ()
    loot_list: list[str] = field(default_factory=list)
    opened: bool = False
    has_item: bool = False

    def __post_init__(self) -> None:
        if not self.loot_list and self.preset:
            self.loot_list = list(self.preset)
        self.has_item = bool(self.loot_list) and not self.opened

    def reset(self) -> None:
        self.loot_list = list(self.preset)
        self.opened = False
        self.has_item = bool(self.loot_list)

    @classmethod
    def from_container(cls, container) -> "ContainerLoot":
        preset = tuple(getattr(container, "preset", ()) or
                       getattr(container, "loot", ()) or ())
        return cls(preset=preset, loot_list=list(getattr(container, "loot", ()) or ()),
                   opened=bool(getattr(container, "opened", False)),
                   has_item=bool(getattr(container, "loot", ()) or ())
                   and not bool(getattr(container, "opened", False)))

    def sync_to(self, container) -> None:
        container.loot = [] if self.opened else list(self.loot_list)
        container.opened = self.opened
        try:
            container.has_item = self.has_item
        except Exception:
            pass

    def loot_one(self, container, player, game=None) -> str | None:
        if self.opened or not self.loot_list:
            self.opened = True
            self.has_item = False
            self.sync_to(container)
            return None
        key = self.loot_list.pop(0)
        self.opened = True
        self.has_item = False
        self.sync_to(container)
        level = getattr(game, "level", None) if game is not None else None
        if level is not None:
            dojo_transfer_item(key, player, game, container.x, container.y)
        else:
            try:
                player.add_item(key, 1)
            except Exception:
                pass
        return key


@dataclass
class DojoContainer:
    """A dojo chest, barrel or urn with exactly one preset loot copy."""

    x: float
    y: float
    name: str
    kind: str
    loot: list[str] = field(default_factory=list)
    preset: tuple[str, ...] = ()
    opened: bool = False
    has_item: bool = False

    def __post_init__(self) -> None:
        if not self.preset:
            self.preset = tuple(self.loot)
        self.has_item = bool(self.loot) and not self.opened

    def reset(self) -> None:
        self.loot = list(self.preset)
        self.opened = False
        self.has_item = bool(self.loot)


def dojo_zone():
    base = zone_for(1)
    return replace(
        base, key="dojo", name="Az Edzőudvar", start_floor=0, end_floor=0,
        wall=(150, 122, 86), floor=(140, 112, 74),
        floor_alt=(126, 100, 66), accent=(214, 176, 98),
        ambient=(255, 230, 172), fog=(42, 32, 20), room_count=1,
        monsters=(), traps=(), has_water=False, has_lava=False,
        pillars=False,
    )


def build_dojo_level(seed: int = DOJO_SEED) -> Level:
    w, h = 28, 19
    tiles = [[WALL for _ in range(w)] for _ in range(h)]
    for ty in range(1, h - 1):
        for tx in range(1, w - 1):
            tiles[ty][tx] = FLOOR
    # Strict chasm ban: there is no CHASM block anywhere on the Dojo floor.
    start = (4.5 * TILE, 9.0 * TILE)
    room = Room(1, 1, w - 2, h - 2)
    room.room_id = 1
    level = Level(1, dojo_zone(), tiles, [room], start,
                  start, seed)
    level.floor = 1
    level.boss_floor = False
    level.spd_reference = False
    level.exit_locked = False
    level.dojo_sandbox_only = True
    level.dojo_no_stairs = True
    level.baseline_room_count = 1
    level.target_min_room_count = 1
    level.room_increase_pct = 0.0
    level.room_ids = [1]
    level.room_rule_exempt = True
    level.baseline_loot_count = 0
    level.scaled_loot_count = 0
    level.baseline_enemy_count = 0
    level.scaled_enemy_count = 0
    level.target_enemy_count = 0
    level.start = start
    level.stairs_up = start
    # Non-boss floor: stairs singular must stay a valid tuple for shared code.
    level.stairs = start
    level.dojo_no_stairs = True

    # Step 6.1: no physical weapon racks exist.  The free catalog lives in the
    # shopkeeper NPC's UI panel, so the floor has zero rack models/hitboxes.
    level.dojo_shopkeeper = DojoShopkeeper(7.5 * TILE, 11.0 * TILE,
                                           "Dojo-boltos")

    containers = [
        DojoContainer(6.0 * TILE, 15.4 * TILE, "Láda", "chest",
                      ["heal_potion"], ("heal_potion",)),
        DojoContainer(8.0 * TILE, 15.4 * TILE, "Hordó", "barrel",
                      ["bread"], ("bread",)),
        DojoContainer(10.0 * TILE, 15.4 * TILE, "Ládika", "crate",
                      ["antidote"], ("antidote",)),
        DojoContainer(12.0 * TILE, 15.4 * TILE, "Urna", "urn",
                      ["dart"], ("dart",)),
    ]
    level.dojo_containers = containers
    level.chests = []

    dummies = [
        TrainingDummy(12.5 * TILE, 9.0 * TILE, "Szalmabábu (bal)"),
        TrainingDummy(16.5 * TILE, 11.25 * TILE, "Páncélos bábu (jobb)",
                      "dummy_armor"),
        TrainingDummy(21.0 * TILE, 8.25 * TILE, "Céltábla (távoli)",
                      "dummy_target"),
    ]
    level.dojo_dummies = dummies
    level.entities.extend(dummies)
    # Carpet strip down the middle of the hall (renderer-supported tiles).
    for ty in range(5, h - 4):
        level.carpets[(13, ty)] = "red"
        level.carpets[(14, ty)] = "red"
    return level


class DojoGame(Game):
    """Game subclass that owns the isolated standalone dojo scene."""

    is_dojo_mode = True
    dojo_sandbox_only = True

    def __init__(self, seed: int | None = None, fullscreen: bool = False) -> None:
        super().__init__(seed=seed, fullscreen=fullscreen)
        self.is_dojo_mode = True
        self.dojo_sandbox_only = True
        self.dojo_dummies: list[TrainingDummy] = []
        self.dojo_shopkeeper: DojoShopkeeper | None = None
        self.dojo_shop_catalog: list[dict] = [dict(e) for e in DOJO_SHOP_CATALOG]
        self.dojo_shop_open = False
        self.dojo_shop_hits: list[tuple[pygame.Rect, str, str]] = []
        self.dojo_shop_cells: dict[str, pygame.Rect] = {}
        self.dojo_shop_hover_key: str | None = None
        self.dojo_last_purchase: dict | None = None
        self._dojo_shop_base: pygame.Surface | None = None
        self._dojo_shop_overlay: pygame.Surface | None = None
        self._dojo_shop_layout_cache: list[tuple[pygame.Rect, dict]] | None = None
        self._dojo_shop_prepared = False
        self._dojo_shop_base_gold: int | None = None
        self._dojo_shop_cache_key: tuple | None = None
        self._dojo_shop_overlay_valid = False
        self._dojo_shop_dynamic_rects: list[pygame.Rect] = []
        self._dojo_shop_hover_pos: tuple | None = None
        self._dojo_shop_hover_entry: dict | None = None
        self._dojo_shop_prev_paused = False
        self.dojo_containers: list[DojoContainer] = []
        self._dojo_font = None
        self._dojo_small = None
        self._dojo_overlay = None
        self._dojo_settings_panel = None
        self._dojo_overlay_size = (0, 0)
        self.dojo_hud_hits: list[tuple[pygame.Rect, str]] = []
        self.dojo_started = False
        self.no_ability_cooldown = False
        self.dojo_settings_open = False
        self._dojo_block_events: list[str] = []
        self.loot_controller = LootInteractionController()
        self.hovered_loot: LootInteractable | None = None
        self.dojo_loot_targets: list[LootInteractable] = []

    # ------------------------------------------------------------------
    # Strict isolation: no campaign start, no generator, no floor change
    # ------------------------------------------------------------------
    def _dojo_block_transition(self, *args, **kwargs) -> bool:
        message = "Dojo mód: nincs további szint."
        self._dojo_block_events.append(message)
        log = getattr(self, "log", None)
        if log is not None:
            log.add(message, "system")
        self.notify(message)
        return False

    def load_floor(self, floor, intro: bool = True) -> None:
        """Hard guard: Dojo never loads or generates a campaign floor."""
        self._dojo_block_transition()
        return None

    def _use_stairs(self, direction: str) -> None:
        self._dojo_block_transition()
        return None

    def _check_transition(self) -> None:
        if getattr(self, "is_dojo_mode", True):
            return
        super()._check_transition()

    def _jump_into_chasm(self) -> bool:
        self._dojo_block_transition()
        return False

    def _begin_descent_cutscene(self, target_floor: int) -> None:
        self._dojo_block_transition()
        return None

    def descend_floor(self, *args, **kwargs) -> bool:
        return self._dojo_block_transition()

    DescendFloor = descend_floor

    def LevelTransition(self, *args, **kwargs) -> bool:
        return self._dojo_block_transition()

    def level_transition(self, *args, **kwargs) -> bool:
        return self._dojo_block_transition()

    def save_current_game(self, slot: int = 1) -> bool:
        self._dojo_block_events.append("Dojo mentés tiltva")
        log = getattr(self, "log", None)
        if log is not None:
            log.add("Dojo mód: a kampány mentése tiltott.", "system")
        self.notify("Dojo mód: a kampány mentése tiltott.")
        return False

    # ------------------------------------------------------------------
    def start_dojo(self, hero_class_key: str | None = None) -> None:
        """Build the only Dojo floor without touching the campaign generator."""
        self.is_dojo_mode = True
        self.seed = int(self.seed or DOJO_SEED)
        key = hero_class_key if hero_class_key in HERO_CLASSES else "harcos"
        self.mode = "playing"
        self.state = "playing"
        self.levels = {}
        self.floor_states = {}
        self.floor_effects = {}
        self.generator = None  # campaign dungeon generator is forbidden here
        self.log.clear()
        self.examiner.close()
        self.sign_popup.reset_run()
        self._cursed_announced.clear()
        player = Player(0, 0, key)
        player.init_run_appearances(self.seed)
        chosen = hero_class(player.hero_class)
        player.name = "A Mélység Vándora"
        player.class_title = chosen.title
        self.elapsed = 0.0
        self.final_boss_defeated = False
        self.paused = False
        self.show_inventory = False
        self.show_help = False
        self.show_menu = False
        self.show_keys = False
        self.shop_open = False
        self.shop_dismissed = False
        self.dojo_shop_open = False
        self.dojo_shop_hover_key = None
        self.dojo_shop_hits = []
        self.dojo_shop_cells = {}
        self.dojo_last_purchase = None
        self._dojo_shop_base = None
        self._dojo_shop_overlay = None
        self._dojo_shop_layout_cache = None
        self._dojo_shop_prepared = False
        self._dojo_shop_base_gold = None
        self._dojo_shop_cache_key = None
        self._dojo_shop_overlay_valid = False
        self._dojo_shop_dynamic_rects = []
        self._dojo_shop_hover_pos = None
        self._dojo_shop_hover_entry = None
        self._dojo_shop_prev_paused = False
        self.paused = False
        self.identify_menu = False
        self.proficiency_menu = False
        self.throw_menu = False
        self.throw_aim = None
        self.popup = None
        self.save_slot_menu = None
        self.quit_confirm = False
        self.cutscene = None
        self.viewer = None
        self.floor_viewer = False
        self._god_buffer = ""
        self.debug = False
        self.queued_orders = []
        self.hover_target = None
        self.toast_timer = 0.0
        self._clear_path()
        self.godmode = True
        self.player = player
        level = build_dojo_level(self.seed)
        self.level = level
        self.floor = 1
        self.levels = {1: level}
        self.floor_states = {}
        self.floor_effects = {}
        player.x, player.y = level.start
        player.z = 0.0
        player.godmode = True
        player.hp = player.max_hp
        player.stamina = player.max_stamina
        player.dew_charge = 20
        player.no_ability_cooldown = bool(self.no_ability_cooldown)
        player.known_gear.update(WEAPONS)
        if player not in level.entities:
            level.entities.append(player)
        self.engine = CombatEngine(level, player, self.log,
                                   seed=self.seed * 100 + 1)
        self.engine.audio = self.audio
        self.engine.rules["attack_mode"] = self.attack_mode
        self.engine.respawn_timer = -1_000_000_000.0
        self.engine.no_ability_cooldown = bool(self.no_ability_cooldown)
        self.dojo_dummies = list(getattr(level, "dojo_dummies", ()))
        self.dojo_shopkeeper = getattr(level, "dojo_shopkeeper", None)
        self.dojo_shop_catalog = [dict(entry) for entry in DOJO_SHOP_CATALOG]
        self.dojo_containers = list(getattr(level, "dojo_containers", ()))
        self.log.clear()
        self.log.add("--- Edzőudvar ---", "system")
        self.log.add("F1-F4: kasztváltás. E: bolt / loot. R: konténerek "
                     "újratöltése. F5: cooldown ki/be. 0: konzol.", "system")
        self.log.add(f"Kaszt: {hero_class(player.hero_class).name}.",
                     "system")
        self.toast_text = ""
        self.toast_timer = 0.0
        self.hover_target = None
        self.hovered_loot = None
        self.loot_controller = LootInteractionController()
        self.dojo_loot_targets = []
        self.pending_interaction = None
        self._clear_path()
        level.explored = set()
        level._last_fov_pos = None
        level.update_fov(player.x, player.y, force=True)
        self.renderer.reset_level()
        self.renderer.static_light_anchor = None
        self.renderer.camera.invalidate_context()
        self.renderer.focus(player)
        self.renderer.camera.update_context(level, player.x / TILE,
                                            player.y / TILE)
        self.renderer.camera.snap_profile()
        try:
            self.renderer.prewarm_level(level, player)
        except Exception:
            pass
        self._dojo_font = T.get_font(17)
        self._dojo_small = T.get_font(13)
        self.dojo_started = True
        self.audio.stop_menu()

    # ------------------------------------------------------------------
    # Class hot-swap (F1-F4)
    # ------------------------------------------------------------------
    def switch_class(self, hero_class_key: str) -> bool:
        if self.level is None or self.engine is None:
            return False
        key = hero_class_key if hero_class_key in HERO_CLASSES else "harcos"
        old = self.player
        if old is not None and getattr(old, "hero_class", None) == key:
            self.notify(f"Már ezt a kasztot használod: {hero_class(key).name}.")
            return False
        x = old.x if old is not None else self.level.start[0]
        y = old.y if old is not None else self.level.start[1]
        new = Player(x, y, key)
        new.init_run_appearances(self.seed)
        new.godmode = True
        new.hp = new.max_hp
        new.stamina = new.max_stamina
        new.dew_charge = 20
        new.no_ability_cooldown = bool(self.no_ability_cooldown)
        new.name = "A Mélység Vándora"
        if old is not None:
            new.identified_potions.update(old.identified_potions)
            new.identified_scrolls.update(old.identified_scrolls)
            new.known_gear.update(old.known_gear)
            new.known_enchantments.update(old.known_enchantments)
            new.identified_gear.update(old.identified_gear)
            new.examined_items.update(old.examined_items)
            if old in self.level.entities:
                self.level.entities.remove(old)
        new.known_gear.update(WEAPONS)
        self.level.entities.append(new)
        self.player = new
        self.engine.player = new
        self.engine.no_ability_cooldown = bool(self.no_ability_cooldown)
        self.engine.player_dead = False
        self.show_inventory = False
        self._clear_path()
        self.level.update_fov(new.x, new.y, force=True)
        self.renderer.focus(new)
        name = hero_class(key).name
        self.log.add(f"Kaszt: {name}.", "system")
        self.notify(f"Kaszt: {name}")
        if self.no_ability_cooldown:
            self._apply_no_cooldown()
        return True

    # ------------------------------------------------------------------
    # No-cooldown setting (HUD, settings panel, F5, 0-console)
    # ------------------------------------------------------------------
    def _apply_no_cooldown(self) -> None:
        player = getattr(self, "player", None)
        engine = getattr(self, "engine", None)
        if player is not None:
            player.no_ability_cooldown = bool(self.no_ability_cooldown)
            if self.no_ability_cooldown:
                player.cooldowns.clear()
                player.attack_cooldown = 0.0
                player.use_cooldown = 0.0
        if engine is not None:
            engine.no_ability_cooldown = bool(self.no_ability_cooldown)
            engine.player = player

    def set_no_ability_cooldown(self, enabled: bool) -> bool:
        """Turn the Dojo no-cooldown switch on/off with immediate effect."""
        self.no_ability_cooldown = bool(enabled)
        self._apply_no_cooldown()
        state = "BE" if self.no_ability_cooldown else "KI"
        message = f"Nincs cooldown (Képességek): {state}"
        self.log.add(message, "system")
        self.notify(message)
        return self.no_ability_cooldown

    def toggle_no_ability_cooldown(self) -> bool:
        return self.set_no_ability_cooldown(not self.no_ability_cooldown)

    # ------------------------------------------------------------------
    # Shopkeeper NPC + free weapon shop (0 gold, identified, +0, no curse)
    # ------------------------------------------------------------------
    def _nearest_shopkeeper(self, reach: float = 2.8 * TILE) -> DojoShopkeeper | None:
        keeper = (getattr(self.level, "dojo_shopkeeper", None)
                  if self.level is not None else None)
        if keeper is None or self.player is None:
            return None
        if math.hypot(keeper.x - self.player.x,
                      keeper.y - self.player.y) <= reach:
            return keeper
        return None

    def _nearest_container(self, reach: float = 1.9 * TILE) -> DojoContainer | None:
        if self.player is None or self.level is None:
            return None
        best = None
        best_dist = reach
        for container in getattr(self.level, "dojo_containers", ()):
            dist = math.hypot(container.x - self.player.x,
                              container.y - self.player.y)
            if dist <= best_dist:
                best, best_dist = container, dist
        return best

    def dojo_shop_entries(self) -> list[dict]:
        return [dict(entry) for entry in self.dojo_shop_catalog]

    def dojo_shop_offer(self, key: str) -> dict | None:
        """Only clean base catalog keys are buyable (+0, no curse)."""
        raw = str(key or "")
        if is_cursed(raw) or split_upgrade(raw)[1] != 0 or "~" in raw:
            return None
        base = split_upgrade(raw)[0]
        for entry in self.dojo_shop_catalog:
            if entry["key"] == base:
                return dict(entry)
        return None

    def dojo_inventory_can_store(self, key: str) -> bool:
        player = self.player
        if player is None:
            return False
        return (key in player.inventory
                or len(player.inventory) < DOJO_INVENTORY_CAPACITY)

    def open_dojo_shop(self) -> bool:
        if self.player is None or self.level is None:
            return False
        # Every catalog ware is identified from the first time the counter opens.
        for entry in self.dojo_shop_catalog:
            key = entry["key"]
            self.player.mark_gear_known(key)
            self.player.identified_gear.add(key)
        if not self.dojo_shop_open:
            self._dojo_shop_prev_paused = bool(self.paused)
            self.dojo_shop_open = True
            self.dojo_shop_hover_key = None
            self._clear_path()
            self.paused = True
            self._sfx("ui_click", 0.55)
            self.log.add("Dojo-boltos: minden fegyver ingyenes, "
                         "azonosítva, +0, nem átkozott.", "system")
            self.notify("Dojo-boltos: ingyenes fegyverek")
        self._prepare_dojo_shop()
        return True

    def close_dojo_shop(self) -> None:
        if not self.dojo_shop_open:
            return
        self.dojo_shop_open = False
        self.dojo_shop_hover_key = None
        self.paused = bool(self._dojo_shop_prev_paused)
        self.log.add("Kiléptél a Dojo-boltos pultjától.", "system")

    def toggle_dojo_shop(self) -> bool:
        if self.dojo_shop_open:
            self.close_dojo_shop()
            return False
        return self.open_dojo_shop()

    def buy_dojo_weapon(self, key: str) -> dict | None:
        """Free, identified, +0, non-cursed weapon into inventory or ground."""
        offer = self.dojo_shop_offer(key)
        if offer is None or self.player is None:
            return None
        clean = offer["key"]
        if (is_cursed(clean) or split_upgrade(clean)[1] != 0
                or int(offer["price"]) != 0):
            return None
        player = self.player
        player.mark_gear_known(clean)
        player.identified_gear.add(clean)
        player.reveal_gear_metadata(clean)
        if self.dojo_shopkeeper is not None:
            origin_x, origin_y = self.dojo_shopkeeper.x, self.dojo_shopkeeper.y
        else:
            origin_x, origin_y = player.x, player.y
        destination = dojo_transfer_item(clean, player, self, origin_x, origin_y)
        if destination == "none":
            return None
        if self.engine is not None:
            self.engine.add_floating(
                origin_x, origin_y - 42,
                "INGYEN" if destination == "inventory" else "A FÖLDRE",
                (255, 228, 150))
        self._sfx("item_pickup", 0.8)
        name = item_display_name(clean, player)
        suffix = "" if destination == "inventory" else " (a hátizsák tele: a földre)"
        self.log.add(f"Dojo-boltos: {name} (ingyen, azonosítva){suffix}.",
                     "loot")
        self.notify(f"Dojo-boltos: {name} (ingyen)")
        result = {
            "key": clean,
            "name": name,
            "price": 0,
            "destination": destination,
            "identified": bool(gear_fully_identified(clean, player)
                               and clean in player.identified_gear),
            "upgrade": split_upgrade(clean)[1],
            "cursed": is_cursed(clean),
        }
        self.dojo_last_purchase = dict(result)
        return result

    def _loot_ground_item(self, item) -> str | None:
        """Unified click pickup for ground loot (including dropped items)."""
        if self.level is None or item not in getattr(self.level, "items", ()):
            return None
        key = str(getattr(item, "key", ""))
        label = item_display_name(key, self.player)
        if not self.dojo_inventory_can_store(key):
            self.notify("A hátizsák tele van.")
            self.log.add("A hátizsák tele van: előbb helyet kell csinálni.",
                         "system")
            return None
        try:
            self._give_item(key)
        except Exception:
            pass
        self.level.items.remove(item)
        self._sfx("item_pickup", 0.8)
        self.engine.add_floating(item.x, item.y - 18, "FELVÉVE",
                                 (255, 228, 150))
        self.log.add(f"Felvéve: {label}.", "loot")
        self.notify(f"Felvéve: {label}")
        return key

    def loot_container(self, container: DojoContainer | None = None) -> str | None:
        container = container or self._nearest_container()
        if container is None:
            return None
        if container.opened or not container.loot:
            container.opened = True
            container.has_item = False
            self.notify(f"{container.name}: üres. R: tartók újratöltése.")
            self.log.add(f"{container.name}: üres.", "system")
            return None
        state = ContainerLoot.from_container(container)
        key = state.loot_one(container, self.player, self)
        if key is None:
            return None
        try:
            self.player.mark_gear_known(key)
        except Exception:
            pass
        self._sfx("chest", 0.85)
        name = item_display_name(key, self.player)
        self.engine.add_floating(container.x, container.y - 20, "FELVÉVE",
                                 (255, 228, 150))
        self.log.add(f"{container.name}: {name}.", "system")
        self.notify(f"{container.name}: {name}")
        return key

    def _open_chest(self, chest) -> None:
        """Dojo chest override: one-of-one deterministic ContainerLoot."""
        if getattr(chest, "opened", False):
            return
        chest.opened = True
        state = ContainerLoot.from_container(chest)
        key = state.loot_one(chest, self.player, self)
        if key is not None:
            try:
                self.player.mark_gear_known(key)
            except Exception:
                pass
            self._sfx("chest", 0.9)
            self.log.add(f"Láda: {item_display_name(key, self.player)}.",
                         "system")
            self.notify(f"Láda: {item_display_name(key, self.player)}")

    def reset_containers(self) -> int:
        """Reset the remaining supply containers (there are no racks)."""
        if self.level is None:
            return 0
        container_count = 0
        for container in getattr(self.level, "dojo_containers", ()):
            container.reset()
            container_count += 1
        if self.engine is not None and self.player is not None:
            self.engine.add_floating(self.player.x, self.player.y - 34,
                                     "KONTÉNEREK ÚJRATÖLTVE", (255, 228, 150))
        self.log.add(
            f"Konténerek újratöltve / Reset: {container_count} konténer.",
            "system")
        self.notify("Konténerek újratöltve / Reset.")
        return container_count

    def _interact_nearby(self) -> None:
        keeper = self._nearest_shopkeeper()
        if keeper is not None:
            self.open_dojo_shop()
            return
        container = self._nearest_container()
        if container is not None:
            self.loot_container(container)
            return
        super()._interact_nearby()

    # ------------------------------------------------------------------
    # Unified loot interaction layer (hover outline + click / auto-approach)
    # ------------------------------------------------------------------
    def _build_loot_targets(self) -> list[LootInteractable]:
        """Build one LootInteractable list for every lootable Dojo object."""
        if self.level is None:
            return []
        targets: list[LootInteractable] = []
        keeper = getattr(self.level, "dojo_shopkeeper", None)
        if keeper is not None:
            targets.append(LootInteractable(
                kind="shopkeeper", target=keeper, name=keeper.name,
                x=keeper.x, y=keeper.y, half_w=0.30, half_d=0.24,
                z_low=0.02, z_high=1.32, reach=2.8 * TILE, hit_min=46,
                has_item_fn=lambda _keeper: True,
                loot_fn=lambda game, _target: game.open_dojo_shop(),
            ))
        for container in getattr(self.level, "dojo_containers", ()):
            kind = getattr(container, "kind", "chest")
            half = {"chest": 0.28, "barrel": 0.20, "urn": 0.17,
                    "crate": 0.25}.get(kind, 0.22)
            height = {"chest": 0.58, "barrel": 0.74, "urn": 0.66,
                      "crate": 0.46}.get(kind, 0.6)
            targets.append(LootInteractable(
                kind=kind, target=container, name=container.name,
                x=container.x, y=container.y, half_w=half, half_d=half,
                z_low=0.02, z_high=height, reach=1.9 * TILE, hit_min=34,
                has_item_fn=lambda c: bool(c.has_item and c.loot
                                           and not c.opened),
                loot_fn=lambda game, target: game.loot_container(target.target),
            ))
        for chest in getattr(self.level, "chests", ()):
            if getattr(chest, "consumed", False):
                continue
            targets.append(LootInteractable(
                kind="chest", target=chest, name="Láda",
                x=chest.x, y=chest.y, half_w=0.28, half_d=0.22,
                z_low=0.02, z_high=0.58, reach=1.9 * TILE, hit_min=34,
                has_item_fn=lambda c: not bool(c.opened),
                loot_fn=lambda game, target: game._open_chest(target.target),
            ))
        for item in list(getattr(self.level, "items", ())):
            key = str(getattr(item, "key", ""))
            targets.append(LootInteractable(
                kind="ground", target=item,
                name=item_display_name(key, self.player),
                x=item.x, y=item.y, half_w=0.15, half_d=0.15,
                z_low=0.10, z_high=0.46, reach=1.2 * TILE, hit_min=28,
                key=key,
                has_item_fn=lambda it: it in getattr(self.level, "items", ()),
                loot_fn=lambda game, target: game._loot_ground_item(
                    target.target),
            ))
        return targets

    def refresh_loot_targets(self) -> list[LootInteractable]:
        self.dojo_loot_targets = self._build_loot_targets()
        self.loot_controller.set_targets(self.dojo_loot_targets)
        return self.dojo_loot_targets

    def _loot_pointer_blocked(self, canvas_pos) -> bool:
        """HUD, minimap, console, modal and camera-drag never hover loot."""
        if self.modal_active() or getattr(self, "_drag", None) is not None:
            return True
        x, y = canvas_pos
        if y >= self.view_h:
            return True
        if self.minimap.rect.collidepoint(canvas_pos):
            return True
        for rect, _action in self.dojo_hud_hits:
            if rect.collidepoint(x, y):
                return True
        return False

    def update_loot_hover(self, canvas_pos=None) -> LootInteractable | None:
        """Refresh the unified hover state from the pointer position."""
        if self.level is None or self.player is None:
            self.hovered_loot = None
            return None
        if canvas_pos is None:
            canvas_pos = self._canvas_from_ui(self.mouse_pos)
        self.refresh_loot_targets()
        hovered = self.loot_controller.refresh_hover(
            canvas_pos, self.renderer.camera,
            enabled=not self._loot_pointer_blocked(canvas_pos))
        self.hovered_loot = hovered
        return hovered

    def set_dojo_pointer(self, canvas_pos) -> LootInteractable | None:
        """Set the logical pointer for tests/screenshots and refresh hover."""
        self.mouse_pos = self._ui_mouse(canvas_pos)
        return self.update_loot_hover(canvas_pos)

    def loot_target_at(self, canvas_pos) -> LootInteractable | None:
        """Unified hitbox lookup; empty targets still win over the container."""
        if self.level is None or self.player is None:
            return None
        self.refresh_loot_targets()
        return self.loot_controller.target_at(
            canvas_pos, self.renderer.camera, available_only=False)

    def _loot_in_reach(self, target: LootInteractable) -> bool:
        if self.player is None:
            return False
        return math.hypot(target.x - self.player.x,
                          target.y - self.player.y) <= target.reach

    def _perform_loot_target(self, target: LootInteractable) -> bool:
        """Run one-of-one loot through the shared controller and sync HUD."""
        if not target.is_available():
            self.notify(f"{target.name}: üres. R: tartók újratöltése.")
            return False
        key = target.loot_once(self, target)
        self.refresh_loot_targets()
        if key is not None:
            # State + HUD sync: availability, model, tooltip and log are live.
            self.update_loot_hover()
            return True
        self.update_loot_hover()
        return False

    def _handle_loot_click(self, target: LootInteractable,
                           canvas_pos) -> bool:
        """Click handler shared by every lootable element."""
        if not target.is_available():
            self.notify(f"{target.name}: üres. R: tartók újratöltése.")
            self.log.add(f"{target.name}: üres.", "system")
            return True
        if self._loot_in_reach(target):
            self._perform_loot_target(target)
            self.update_loot_hover(canvas_pos)
            return True
        # SBD click-to-move: walk to the loot and open it on arrival.
        if self.level is not None and self.player is not None:
            target_tile = (target.x / TILE, target.y / TILE)
            player_tile = (self.player.x / TILE, self.player.y / TILE)
            dx = player_tile[0] - target_tile[0]
            dy = player_tile[1] - target_tile[1]
            length = math.hypot(dx, dy)
            if length > 1e-6:
                step = min(0.95, max(0.55, target.reach / TILE * 0.45))
                dest = ((target_tile[0] + dx / length * step) * TILE,
                        (target_tile[1] + dy / length * step) * TILE)
            else:
                dest = (target.x, target.y)
            self._set_path(dest, ("dojo_loot", target), (target.x, target.y))
            self.notify(f"{target.name}: megközelítés...")
            self.update_loot_hover(canvas_pos)
            return True
        return False

    def _execute_interaction(self, kind: str, payload) -> None:
        if kind == "dojo_loot":
            target = payload
            if isinstance(target, LootInteractable) and target.is_available():
                self._perform_loot_target(target)
            elif isinstance(target, LootInteractable):
                self.notify(f"{target.name}: üres.")
            return
        super()._execute_interaction(kind, payload)

    # ------------------------------------------------------------------
    # F7: +1 on the weapon in hand, F8: armour class of the dummies
    # ------------------------------------------------------------------
    DUMMY_AC = ((10, "alap (AC 10)"), (4, "erős (AC 4)"), (0, "nagyon erős (AC 0)"))

    def upgrade_held_weapon(self) -> str | None:
        player = self.player
        if player is None or not player.weapon_key:
            self.notify("Nincs fegyver a kezedben.")
            return None
        base, level = split_upgrade(player.weapon_key)
        better = upgraded_key(base, level % 10 + 1)
        player.add_item(better, 1)
        player.mark_gear_known(better)
        player.identified_gear.add(better)
        self._equip_from_backpack(better)
        self.notify(f"Kézben: {item_display_name(player.weapon_key, player)}")
        return better

    def cycle_dummy_armor(self) -> int:
        self.dummy_ac_index = (getattr(self, "dummy_ac_index", 0) + 1) % len(self.DUMMY_AC)
        ac, label = self.DUMMY_AC[self.dummy_ac_index]
        for dummy in self.dojo_dummies:
            dummy.ac = ac
            dummy.reset_stats()
        self.notify(f"Bábuk páncélja: {label}")
        return ac

    def modal_active(self) -> bool:
        """The Dojo shop panel is modal like every other counter."""
        if getattr(self, "dojo_shop_open", False):
            return True
        return super().modal_active()

    # ------------------------------------------------------------------
    # Input: F1-F4 class swap, F5 no-cooldown, F6 settings, R reset
    # ------------------------------------------------------------------
    def _on_key(self, key: int, char: str = "") -> None:
        if getattr(self, "show_console", False):
            super()._on_key(key, char)
            return
        if self.dojo_shop_open:
            if key in (pygame.K_ESCAPE, pygame.K_e) or self._bound("menu", key):
                self.close_dojo_shop()
            return
        if (self.mode == "playing" and not getattr(self, "show_console", False)
                and not self.modal_active()):
            if key in DOJO_FKEYS:
                self.switch_class(DOJO_FKEYS[key])
                return
            if key == pygame.K_F5:
                self.toggle_no_ability_cooldown()
                return
            if key == pygame.K_F6:
                self.dojo_settings_open = not self.dojo_settings_open
                return
            if key == pygame.K_r:
                self.reset_containers()
                return
            if key == pygame.K_F7:
                self.upgrade_held_weapon()
                return
            if key == pygame.K_F8:
                self.cycle_dummy_armor()
                return
            if key == pygame.K_b:
                keeper = self._nearest_shopkeeper()
                if keeper is not None:
                    self.open_dojo_shop()
                    return
        super()._on_key(key, char)

    def _on_click(self, pos, button: int = 1) -> None:
        # Free Dojo shop panel: left click on a cell buys, close/outside exits.
        if self.dojo_shop_open:
            if button != 1:
                return
            if DOJO_SHOP_CLOSE.collidepoint(pos) or \
                    not DOJO_SHOP_PANEL.collidepoint(pos):
                self.close_dojo_shop()
                return
            entry = self.dojo_shop_entry_at(pos)
            if entry is not None:
                self.buy_dojo_weapon(entry["key"])
            return
        # Overlays (console, inventory drag-and-drop, menus) and camera drags
        # keep their own pointer handling; only a clean left click loots.
        if (button == 1 and self.mode == "playing"
                and not self.modal_active()
                and getattr(self, "_drag", None) is None):
            canvas_pos = self._canvas_from_ui(pos)
            for rect, action in self.dojo_hud_hits:
                if rect.collidepoint(canvas_pos):
                    if action == "toggle_no_cooldown":
                        self.toggle_no_ability_cooldown()
                    elif action == "reset_containers":
                        self.reset_containers()
                    elif action == "toggle_settings":
                        self.dojo_settings_open = not self.dojo_settings_open
                    return
            # Every lootable element (shopkeeper, chest, barrel, crate, urn,
            # ground loot) goes through the same hover/click controller.
            target = self.loot_target_at(canvas_pos)
            if target is not None:
                self._handle_loot_click(target, canvas_pos)
                return
        super()._on_click(pos, button)

    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        super().update(dt)
        if self.no_ability_cooldown:
            self._apply_no_cooldown()
        for dummy in self.dojo_dummies:
            dummy.update_training(dt)

    # ------------------------------------------------------------------
    # Overlay: class banner, per-dummy stats, cooldown toggle, reset buttons
    # ------------------------------------------------------------------
    def _draw_dojo_overlay(self) -> None:
        canvas = self.canvas
        if self.player is None or self.level is None:
            return
        self.dojo_hud_hits = []
        for dummy in self.dojo_dummies:
            if dummy.flash > 0.0:
                point = self.renderer.camera.project(
                    (dummy.x / TILE, dummy.y / TILE, 0.95))
                if point is not None:
                    radius = int(20 + 10 * dummy.flash / 0.16)
                    pygame.draw.circle(canvas, (255, 232, 170),
                                       (int(point[0]), int(point[1])),
                                       radius, 2)
                    pygame.draw.circle(canvas, (214, 92, 66),
                                       (int(point[0]), int(point[1])),
                                       max(4, radius - 7), 2)
        now = float(self.engine.time) if self.engine is not None else 0.0
        panel_x, panel_y = 14, 78
        panel_w = 416
        row_h = 54
        panel_h = 58 + row_h * len(self.dojo_dummies) + 76
        overlay = self._dojo_overlay
        if overlay is None or overlay.get_size() != (panel_w, panel_h):
            overlay = self._dojo_overlay = pygame.Surface(
                (panel_w, panel_h), pygame.SRCALPHA)
        overlay.fill((18, 15, 12, 214))
        pygame.draw.rect(overlay, (184, 154, 92),
                         (0, 0, panel_w, panel_h), 2)
        pygame.draw.line(overlay, (112, 92, 56), (8, 28),
                         (panel_w - 8, 28), 1)
        chosen = hero_class(self.player.hero_class)
        title = self._dojo_font.render(
            f"EDZŐUDVAR · {chosen.name} · F1-F4 kaszt",
            True, (236, 214, 158))
        overlay.blit(title, (12, 8))
        y = 34
        for dummy in self.dojo_dummies:
            info = dummy.snapshot(now)
            line1 = self._dojo_small.render(
                f"{info['name']}  ·  DPS {info['dps']:.1f}  ·  "
                f"össz {info['damage']}  ·  találat {info['hits']}",
                True, (224, 208, 172))
            line2 = self._dojo_small.render(
                f"combo {info['combo']} (max {info['best_combo']})  ·  "
                f"krit {info['crits']}  ·  max {info['max_hit']}  ·  "
                f"státusz {info['status_procs']}",
                True, (184, 202, 170) if dummy.status_procs == 0
                else (190, 228, 178))
            overlay.blit(line1, (14, y))
            overlay.blit(line2, (14, y + 18))
            bar = pygame.Rect(14, y + 38, panel_w - 28, 5)
            pygame.draw.rect(overlay, (40, 34, 26), bar)
            fill = min(1.0, float(info["combo"]) / max(1, info["best_combo"]))
            pygame.draw.rect(overlay, (206, 168, 92),
                             (bar.x, bar.y, int(bar.w * fill), bar.h))
            y += row_h
        # Quick HUD toggle for no-cooldown (clickable).
        cd_on = bool(self.no_ability_cooldown)
        toggle_rect = pygame.Rect(14, y + 2, panel_w - 28, 24)
        pygame.draw.rect(overlay, (64, 86, 52, 240) if cd_on
                         else (42, 34, 26, 240), toggle_rect, border_radius=3)
        pygame.draw.rect(overlay, (150, 198, 118) if cd_on else (120, 100, 66),
                         toggle_rect, 1, border_radius=3)
        cd_text = self._dojo_small.render(
            f"Nincs cooldown (Képességek): {'BE' if cd_on else 'KI'}  ·  [F5]",
            True, (236, 238, 218) if cd_on else (224, 208, 172))
        overlay.blit(cd_text, (toggle_rect.x + 8, toggle_rect.y + 5))
        self.dojo_hud_hits.append((
            pygame.Rect(panel_x + toggle_rect.x, panel_y + toggle_rect.y,
                        toggle_rect.w, toggle_rect.h),
            "toggle_no_cooldown"))
        reset_rect = pygame.Rect(14, y + 30, 198, 22)
        pygame.draw.rect(overlay, (42, 34, 26, 240), reset_rect, border_radius=3)
        pygame.draw.rect(overlay, (120, 100, 66), reset_rect, 1, border_radius=3)
        overlay.blit(self._dojo_small.render(
            "Konténerek reset [R]", True, (224, 208, 172)),
            (reset_rect.x + 8, reset_rect.y + 4))
        self.dojo_hud_hits.append((
            pygame.Rect(panel_x + reset_rect.x, panel_y + reset_rect.y,
                        reset_rect.w, reset_rect.h),
            "reset_containers"))
        settings_rect = pygame.Rect(220, y + 30, 168, 22)
        pygame.draw.rect(overlay, (42, 34, 26, 240), settings_rect,
                         border_radius=3)
        pygame.draw.rect(overlay, (120, 100, 66), settings_rect, 1,
                         border_radius=3)
        overlay.blit(self._dojo_small.render(
            "Beállítások [F6]", True, (224, 208, 172)),
            (settings_rect.x + 8, settings_rect.y + 4))
        self.dojo_hud_hits.append((
            pygame.Rect(panel_x + settings_rect.x, panel_y + settings_rect.y,
                        settings_rect.w, settings_rect.h),
            "toggle_settings"))
        hint = self._dojo_small.render(
            "E: bolt / loot · F7: fegyver +1 · F8: bábuk páncélja · 0: konzol",
            True, (160, 146, 118))
        overlay.blit(hint, (14, panel_h - 21))
        canvas.blit(overlay, (panel_x, panel_y))

        # Dojo settings panel (F6): no-cooldown + shop/container states.
        if self.dojo_settings_open:
            sw, sh = 360, 196
            spanel = self._dojo_settings_panel
            if spanel is None or spanel.get_size() != (sw, sh):
                spanel = self._dojo_settings_panel = pygame.Surface(
                    (sw, sh), pygame.SRCALPHA)
            spanel.fill((20, 16, 12, 232))
            pygame.draw.rect(spanel, (184, 154, 92), (0, 0, sw, sh), 2)
            spanel.blit(self._dojo_font.render(
                "Dojo beállítások", True, (236, 214, 158)), (12, 10))
            spanel.blit(self._dojo_small.render(
                f"Nincs cooldown (Képességek): {'BE' if cd_on else 'KI'}",
                True, (224, 228, 204) if cd_on else (224, 208, 172)),
                (14, 42))
            sr = pygame.Rect(14, 64, sw - 28, 24)
            pygame.draw.rect(spanel, (64, 86, 52) if cd_on else (42, 34, 26), sr)
            pygame.draw.rect(spanel, (150, 198, 118) if cd_on else (120, 100, 66),
                             sr, 1)
            spanel.blit(self._dojo_small.render(
                "Kattints a kapcsoláshoz (vagy F5)", True,
                (236, 238, 218) if cd_on else (224, 208, 172)), (22, 69))
            self.dojo_hud_hits.append((
                pygame.Rect(420 + sr.x, 86 + sr.y, sr.w, sr.h),
                "toggle_no_cooldown"))
            spanel.blit(self._dojo_small.render(
                "Konténerek: " + " · ".join(
                    f"{c.name}={'van' if c.has_item else 'üres'}"
                    for c in self.dojo_containers),
                True, (190, 176, 150)), (14, 100))
            spanel.blit(self._dojo_small.render(
                f"Bolt: {len(self.dojo_shop_catalog)} ingyenes fegyver",
                True, (190, 176, 150)), (14, 122))
            spanel.blit(self._dojo_small.render(
                "Minden tárgy azonosítva, +0, nem átkozott",
                True, (190, 176, 150)), (14, 144))
            spanel.blit(self._dojo_small.render(
                "F6: bezárás", True, (160, 146, 118)), (14, 170))
            canvas.blit(spanel, (420, 86))

        # Unified hover layer: a thin light-blue contour only on the available
        # lootable under the cursor; it vanishes as soon as the item is empty.
        if not self.dojo_shop_open:
            self.update_loot_hover()
            self.loot_controller.draw_hover(canvas, self.renderer.camera)

    # ------------------------------------------------------------------
    # Free Dojo weapon shop panel (BG1-style frame, all 63 wares on one page)
    # ------------------------------------------------------------------
    def _dojo_shop_layout(self) -> list[tuple[pygame.Rect, dict]]:
        """Build the 9x7 cell layout once and reuse the cached rect list."""
        if self._dojo_shop_layout_cache is not None:
            return self._dojo_shop_layout_cache
        panel = DOJO_SHOP_PANEL
        gap = 6
        grid_x = panel.x + 20
        grid_y = panel.y + 92
        grid_w = panel.w - 40
        grid_h = panel.h - 92 - 38
        cell_w = (grid_w - gap * (DOJO_SHOP_COLUMNS - 1)) // DOJO_SHOP_COLUMNS
        cell_h = (grid_h - gap * (DOJO_SHOP_ROWS - 1)) // DOJO_SHOP_ROWS
        layout: list[tuple[pygame.Rect, dict]] = []
        limit = DOJO_SHOP_COLUMNS * DOJO_SHOP_ROWS
        for index, entry in enumerate(self.dojo_shop_catalog[:limit]):
            col = index % DOJO_SHOP_COLUMNS
            row = index // DOJO_SHOP_COLUMNS
            rect = pygame.Rect(grid_x + col * (cell_w + gap),
                               grid_y + row * (cell_h + gap),
                               cell_w, cell_h)
            layout.append((rect, entry))
        self._dojo_shop_layout_cache = layout
        return layout

    def _prepare_dojo_shop(self) -> None:
        if self._dojo_shop_prepared and self._dojo_shop_base is not None:
            return
        layout = self._dojo_shop_layout()
        self.dojo_shop_cells = {entry["key"]: rect for rect, entry in layout}
        self.dojo_shop_hits = [(rect, "buy", entry["key"])
                               for rect, entry in layout]
        self.dojo_shop_hits.append((DOJO_SHOP_CLOSE, "close", ""))
        if self._dojo_shop_base is None:
            self._dojo_shop_base = self._build_dojo_shop_base()
            self._dojo_shop_base_gold = int(getattr(self.player, "gold", 0))
            self._dojo_shop_overlay_valid = False
        self._dojo_shop_prepared = True
        self._dojo_shop_cache_key = None

    def dojo_shop_entry_at(self, pos) -> dict | None:
        for rect, entry in self._dojo_shop_layout():
            if rect.collidepoint(pos):
                return entry
        return None

    def _build_dojo_shop_base(self) -> pygame.Surface:
        surface = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        surface.fill((0, 0, 0, 0))
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 170))
        surface.blit(dim, (0, 0))
        panel = DOJO_SHOP_PANEL
        T.panel(surface, panel, (25, 21, 17), T.GOLD, 3)
        pygame.draw.rect(surface, (96, 78, 48), panel.inflate(-10, -10), 1)
        for cx, cy in ((panel.left + 12, panel.top + 12),
                       (panel.right - 12, panel.top + 12),
                       (panel.left + 12, panel.bottom - 12),
                       (panel.right - 12, panel.bottom - 12)):
            pygame.draw.circle(surface, (196, 158, 82), (cx, cy), 4)
            pygame.draw.circle(surface, (40, 32, 22), (cx, cy), 2)
        T.text(surface, "Dojo-boltos · Ingyenes fegyverek",
               (panel.x + 24, panel.y + 12), 24, T.GOLD_BRIGHT, bold=True,
               title=True)
        T.text(surface,
               "Minden tárgy ingyen van · azonosítva · +0 (nem fejlesztett) · "
               "nem átkozott", (panel.x + 26, panel.y + 42), 13, T.PARCHMENT)
        legend_x = panel.x + 26
        for group in DOJO_GROUP_ORDER:
            color = DOJO_GROUP_COLORS[group]
            pygame.draw.rect(surface, color,
                             (legend_x, panel.y + 66, 12, 12), border_radius=2)
            count = sum(1 for entry in self.dojo_shop_catalog
                        if entry.get("group") == group)
            label = f"{DOJO_GROUP_LABELS[group]} {count}"
            T.text(surface, label, (legend_x + 18, panel.y + 65), 12, T.PARCHMENT)
            legend_x += 18 + T.text_width(label, 12) + 24
        T.panel(surface, DOJO_SHOP_CLOSE, (46, 32, 26), T.GOLD_DIM, 2)
        T.text(surface, "Bezárás (Esc)",
               (DOJO_SHOP_CLOSE.centerx, DOJO_SHOP_CLOSE.y + 7), 13,
               T.PARCHMENT, bold=True, align="center")
        pygame.draw.line(surface, T.GOLD_DIM, (panel.x + 18, panel.y + 86),
                         (panel.right - 18, panel.y + 86), 1)
        player = self.player
        for rect, entry in self._dojo_shop_layout():
            group_color = DOJO_GROUP_COLORS[entry["group"]]
            T.panel(surface, rect, (33, 28, 22), (88, 72, 48), 1,
                    inner=False)
            pygame.draw.rect(surface, group_color,
                             (rect.x + 1, rect.y + 1, rect.w - 2, 3))
            icon_rect = pygame.Rect(rect.x + 4, rect.y + 6,
                                    rect.w - 8, rect.h - 32)
            try:
                self.hud._grid_icon(surface, "weapon", entry["key"],
                                    player, icon_rect)
            except Exception:
                pass
            name = str(entry["name"])
            max_w = rect.w - 6
            while name and T.text_width(name, 10) > max_w:
                name = name[:-1]
            if name != entry["name"]:
                name = name[:-1] + "…"
            T.text(surface, name, (rect.centerx, rect.bottom - 25), 10,
                   T.PARCHMENT, align="center", shadow=False)
            T.text(surface, "Ingyen", (rect.centerx, rect.bottom - 12), 10,
                   (150, 214, 132), bold=True, align="center", shadow=False)
        T.text(surface,
               f"Arany: {player.gold} · Bal klikk: ingyenes átvétel · "
               "minden tárgy azonnal használható a bábukon",
               (panel.centerx, panel.bottom - 24), 11, T.GOLD, align="center")
        return surface

    def _draw_dojo_shop(self) -> None:
        self._prepare_dojo_shop()
        gold = int(getattr(self.player, "gold", 0))
        if self._dojo_shop_base_gold != gold:
            # Gold changed (console): rebuild only the cached static panel.
            self._dojo_shop_base = self._build_dojo_shop_base()
            self._dojo_shop_base_gold = gold
            self._dojo_shop_cache_key = None
            self._dojo_shop_overlay_valid = False
        mouse = self.mouse_pos
        if self._dojo_shop_hover_pos != mouse:
            # Layout is cached: one linear scan only when the pointer moves.
            hovered = None
            for rect, entry in self._dojo_shop_layout():
                if rect.collidepoint(mouse):
                    hovered = entry
                    break
            self._dojo_shop_hover_pos = mouse
            self._dojo_shop_hover_entry = hovered
        hovered = self._dojo_shop_hover_entry
        hover_key = hovered["key"] if hovered is not None else None
        self.dojo_shop_hover_key = hover_key
        close_hover = DOJO_SHOP_CLOSE.collidepoint(mouse)
        cache_key = (tuple(mouse), hover_key, close_hover)
        overlay = self._dojo_shop_overlay
        if overlay is None or overlay.get_size() != (LOGICAL_W, LOGICAL_H):
            overlay = self._dojo_shop_overlay = pygame.Surface(
                (LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
            self._dojo_shop_cache_key = None
            self._dojo_shop_overlay_valid = False
        if cache_key != self._dojo_shop_cache_key or self._dojo_shop_base is None:
            # Rebuild only the changed hover/tooltip areas, not the whole page.
            if not self._dojo_shop_overlay_valid:
                overlay.fill((0, 0, 0, 0))
                overlay.blit(self._dojo_shop_base, (0, 0))
                self._dojo_shop_overlay_valid = True
                self._dojo_shop_dynamic_rects = []
            else:
                bounds = overlay.get_rect()
                for old_rect in self._dojo_shop_dynamic_rects:
                    clip = old_rect.clip(bounds)
                    if clip.width > 0 and clip.height > 0:
                        # Replace pixels exactly (fill first: the base has
                        # semi-transparent dim pixels, so a plain blit would
                        # blend alpha instead of restoring it).
                        overlay.fill((0, 0, 0, 0), clip)
                        overlay.blit(self._dojo_shop_base, clip.topleft, clip)
                self._dojo_shop_dynamic_rects = []
            dynamic: list[pygame.Rect] = []
            if hovered is not None:
                rect = self.dojo_shop_cells.get(hover_key)
                if rect is not None:
                    outline = rect.inflate(2, 2)
                    pygame.draw.rect(overlay, T.GOLD_BRIGHT, outline, 2)
                    dynamic.append(outline.inflate(4, 4))
            if close_hover:
                T.panel(overlay, DOJO_SHOP_CLOSE, (74, 40, 32),
                        T.GOLD_BRIGHT, 2)
                T.text(overlay, "Bezárás (Esc)",
                       (DOJO_SHOP_CLOSE.centerx, DOJO_SHOP_CLOSE.y + 7), 13,
                       T.PARCHMENT, bold=True, align="center")
                # T.panel corner studs extend 2 px past the rect.
                dynamic.append(DOJO_SHOP_CLOSE.inflate(8, 8))
            if hovered is not None:
                try:
                    tip_rect = self.hud._item_tooltip(
                        overlay, self, mouse, "weapon", hovered["key"],
                        footer="Bal klikk: ingyenes átvétel (0 arany, azonosítva)")
                    if tip_rect is not None:
                        # T.panel corner studs extend 2 px past the rect.
                        dynamic.append(pygame.Rect(tip_rect).inflate(8, 8))
                except Exception:
                    pass
            self._dojo_shop_dynamic_rects = dynamic
            self._dojo_shop_cache_key = cache_key
        self._composite_menu_overlay(overlay)

    def draw(self) -> None:
        super().draw()
        if self.mode == "playing" and self.level is not None \
                and self.player is not None:
            self._draw_dojo_overlay()
            if self.dojo_shop_open:
                self._draw_dojo_shop()

    # ------------------------------------------------------------------
    def demo_hits(self) -> None:
        """Apply representative hits so tests and screenshots show stats."""
        if not self.dojo_dummies or self.engine is None:
            return
        dummies = self.dojo_dummies
        for index, dummy in enumerate(dummies):
            for hit in range(4 + index):
                amount = 9 + index * 4 + hit * 3
                self.engine.time += 0.25
                self.engine.apply_damage(
                    dummy, amount, "physical" if index != 2 else "fire",
                    self.player, crit=(hit == 1 or index == 2 and hit == 0),
                    show=True)
            dummy.statuses.add(make_effect(
                "burn" if index == 2 else "bleed", duration=4.0))
        self.engine.time += 0.2
        for dummy in dummies:
            dummy.flash = 0.14

    def shop_coverage(self) -> dict:
        """Shop catalog coverage: every WEAPONS key offered once."""
        keys = [entry["key"] for entry in self.dojo_shop_catalog]
        return {
            "covered": sorted(set(keys)),
            "missing": sorted(set(WEAPONS) - set(keys)),
            "duplicates": sorted({key for key in keys if keys.count(key) > 1}),
            "total_slots": len(keys),
            "groups": {group: sum(1 for entry in self.dojo_shop_catalog
                                  if entry.get("group") == group)
                       for group in DOJO_GROUP_ORDER},
        }

    def shop_catalog_audit(self) -> list[dict]:
        """Per-entry strict audit: 0 gold, identified, +0 and non-cursed."""
        player = self.player
        rows = []
        for entry in self.dojo_shop_catalog:
            key = entry["key"]
            rows.append({
                "key": key,
                "group": entry["group"],
                "price": int(entry["price"]),
                "identified": bool(
                    entry.get("identified")
                    and (player is None or gear_fully_identified(key, player))),
                "upgrade": split_upgrade(key)[1],
                "cursed": is_cursed(key),
                "enchantment": "~" in key,
            })
        return rows

    def smoke_test(self) -> dict:
        if not self.dojo_started:
            self.start_dojo("harcos")
        self.demo_hits()
        for _ in range(6):
            self.update(0.05)
            self.draw()
        coverage = self.shop_coverage()
        audit = self.shop_catalog_audit()
        return {
            "ok": True, "classes": list(DOJO_CLASS_KEYS),
            "dummies": len(self.dojo_dummies),
            "racks": 0,
            "floor": self.floor,
            "zone": self.level.zone.key if self.level is not None else None,
            "dojo_sandbox_only": bool(
                getattr(self.level, "dojo_sandbox_only", False)),
            "generator_loaded": self.generator is not None,
            "levels": sorted(self.levels),
            "shopkeeper": (self.dojo_shopkeeper.name
                           if self.dojo_shopkeeper is not None else None),
            "shop_offers": len(self.dojo_shop_catalog),
            "shop_all_free": all(row["price"] == 0 for row in audit),
            "shop_all_identified": all(row["identified"] for row in audit),
            "shop_all_plus_zero": all(row["upgrade"] == 0 for row in audit),
            "shop_none_cursed": all(not row["cursed"] for row in audit),
            "containers": len(self.dojo_containers),
            "container_kinds": [c.kind for c in self.dojo_containers],
            "shop_coverage": coverage,
            "no_ability_cooldown": bool(self.no_ability_cooldown),
            "chasm_tiles": sum(1 for row in self.level.tiles
                               for tile in row if tile == CHASM),
            "dummy_stats": [d.snapshot(self.engine.time)
                            for d in self.dojo_dummies],
            "loot_targets": len(self.dojo_loot_targets),
            "hovered_loot": (self.hovered_loot.kind
                             if self.hovered_loot is not None else None),
            "hero": self.player.hero_class,
        }


def start_headless() -> None:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def _bench_pct(values, p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1,
                max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return ordered[index]


def _bench_summarize(samples: list[dict]) -> dict:
    active = [s["active_ms"] for s in samples]
    loop = [s["loop_ms"] for s in samples]
    return {
        "frames": len(samples),
        "active_ms_mean": round(statistics.fmean(active), 3),
        "active_ms_median": round(statistics.median(active), 3),
        "active_ms_p95": round(_bench_pct(active, 95), 3),
        "active_ms_p99": round(_bench_pct(active, 99), 3),
        "active_ms_max": round(max(active), 3),
        "update_ms_mean": round(statistics.fmean(s["update_ms"] for s in samples), 3),
        "draw_ms_mean": round(statistics.fmean(s["draw_ms"] for s in samples), 3),
        "present_ms_mean": round(statistics.fmean(s["present_ms"] for s in samples), 3),
        "flip_ms_mean": round(statistics.fmean(s["flip_ms"] for s in samples), 3),
        "loop_ms_mean": round(statistics.fmean(loop), 3),
        "loop_ms_p95": round(_bench_pct(loop, 95), 3),
        "loop_ms_p99": round(_bench_pct(loop, 99), 3),
        "loop_ms_max": round(max(loop), 3),
        "slow_frames_over_20ms": sum(1 for v in loop if v > 20.0),
        "slow_frames_over_25ms": sum(1 for v in loop if v > 25.0),
    }


def run_benchmark(args) -> int:
    """Real-window FPS benchmark, also usable inside the frozen Dojo exe."""
    os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    temp_root = Path(os.environ.get("TEMP", "/tmp"))
    os.environ.setdefault("DOTEYE_SETTINGS_DIR",
                          str(temp_root / "sbd_bench_settings"))
    os.environ.setdefault("DOTEYE_SAVE_DIR",
                          str(temp_root / "sbd_bench_saves"))
    game = DojoGame(seed=args.seed, fullscreen=False)
    screen = pygame.display.set_mode(
        (args.benchmark_width, args.benchmark_height), 0)
    game.screen = screen
    game.fullscreen = False
    game._configure_viewport()
    game.start_dojo("harcos")
    game.demo_hits()
    shop_cells: list[pygame.Rect] = []
    if args.shop_open:
        game.open_dojo_shop()
        shop_cells = list(game.dojo_shop_cells.values())
        if shop_cells:
            game.mouse_pos = game._ui_mouse(shop_cells[0].center)
        game.draw()
    scene_info = {
        "scene": "dojo",
        "dummies": len(game.dojo_dummies),
        "racks": sum(1 for t in game.refresh_loot_targets()
                     if t.kind.startswith("rack")),
        "shopkeeper": (game.dojo_shopkeeper.name
                       if game.dojo_shopkeeper is not None else None),
        "shop_offers": len(game.dojo_shop_catalog),
        "shop_weapons_bought": 0,
        "shop_open": bool(args.shop_open),
        "shop_hover_move": bool(args.shop_hover_move),
        "loot_targets": len(game.refresh_loot_targets()),
        "chasm_tiles": sum(1 for row in game.level.tiles
                           for tile in row if tile == CHASM),
        "hero_class": game.player.hero_class,
    }
    game.running = True
    clock = pygame.time.Clock()
    pacer = FramePacer(60)
    hover_index = 0

    def one_frame(limit: bool) -> dict:
        nonlocal hover_index
        if limit:
            tick_ms = pacer.wait()
            dt = min(1.0 / 20.0, tick_ms / 1000.0)
        else:
            tick_ms = clock.tick()
            dt = 1.0 / 60.0
        t0 = time.perf_counter()
        game.fps = (min(60.0, 1000.0 / tick_ms) if limit and tick_ms > 0.001
                    else (clock.get_fps() or 60.0))
        game.mouse_pos = game._mouse_logical()
        if args.shop_open and shop_cells:
            if args.shop_hover_move:
                hover_index = (hover_index + 1) % len(shop_cells)
            game.mouse_pos = game._ui_mouse(shop_cells[hover_index].center)
        game.handle_events()
        t1 = time.perf_counter()
        game.update(dt)
        t2 = time.perf_counter()
        game.draw()
        t3 = time.perf_counter()
        game.present()
        t4 = time.perf_counter()
        pygame.display.flip()
        t5 = time.perf_counter()
        return {
            "update_ms": round((t2 - t1) * 1000.0, 3),
            "draw_ms": round((t3 - t2) * 1000.0, 3),
            "present_ms": round((t4 - t3) * 1000.0, 3),
            "flip_ms": round((t5 - t4) * 1000.0, 3),
            "active_ms": round((t5 - t0) * 1000.0, 3),
            "frame_end": t5,
            "loop_ms": 0.0,
        }

    for _ in range(max(0, args.benchmark_warmup)):
        one_frame(True)
    capped: list[dict] = []
    wall_start = time.perf_counter()
    prev_end = None
    for _ in range(max(1, args.benchmark_frames)):
        sample = one_frame(True)
        if prev_end is not None:
            sample["loop_ms"] = round(
                (sample["frame_end"] - prev_end) * 1000.0, 3)
        prev_end = sample["frame_end"]
        capped.append(sample)
    wall_secs = time.perf_counter() - wall_start
    for sample in capped:
        if sample["loop_ms"] == 0.0:
            sample["loop_ms"] = sample["active_ms"]
    capped_fps = len(capped) / wall_secs if wall_secs > 0 else 0.0
    uncapped: list[dict] = []
    u_start = time.perf_counter()
    u_prev = None
    for _ in range(max(1, args.benchmark_uncapped_frames)):
        sample = one_frame(False)
        if u_prev is not None:
            sample["loop_ms"] = round(
                (sample["frame_end"] - u_prev) * 1000.0, 3)
        u_prev = sample["frame_end"]
        uncapped.append(sample)
    u_wall = time.perf_counter() - u_start
    for sample in uncapped:
        if sample["loop_ms"] == 0.0:
            sample["loop_ms"] = sample["active_ms"]
    uncapped_fps = len(uncapped) / u_wall if u_wall > 0 else 0.0
    result = {
        "mode": "exe" if getattr(sys, "frozen", False) else "script",
        "executable": Path(sys.executable).name,
        "scene": "dojo",
        "display": {
            "driver": pygame.display.get_driver(),
            "presentation": "window",
            "requested_size": [args.benchmark_width,
                               args.benchmark_height],
            "surface_size": list(screen.get_size()),
            "desktop_sizes": [list(pair)
                              for pair in pygame.display.get_desktop_sizes()],
        },
        "scene_info": scene_info,
        "python": sys.version.split()[0],
        "pygame": pygame.version.ver,
        "capped": {
            "wall_seconds": round(wall_secs, 4),
            "fps": round(capped_fps, 2),
            "stats": _bench_summarize(capped),
        },
        "uncapped": {
            "wall_seconds": round(u_wall, 4),
            "fps": round(uncapped_fps, 2),
            "stats": _bench_summarize(uncapped),
        },
    }
    if args.benchmark_out:
        out_path = Path(args.benchmark_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    cs = result["capped"]["stats"]
    us = result["uncapped"]["stats"]
    print(f"BENCH {result['mode']} {args.benchmark_width}x{args.benchmark_height} "
          f"dojo: surface={list(screen.get_size())} | "
          f"capped={result['capped']['fps']:.2f} FPS "
          f"(active {cs['active_ms_mean']:.2f} ms mean / {cs['active_ms_p95']:.2f} p95 / "
          f"{cs['active_ms_max']:.2f} max; slow>20ms {cs['slow_frames_over_20ms']}) | "
          f"uncapped={result['uncapped']['fps']:.1f} FPS "
          f"(work {us['active_ms_mean']:.2f} ms)", flush=True)
    try:
        game._teardown_after_run()
    except Exception:
        pass
    pygame.display.quit()
    pygame.quit()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DOJO_SEED)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--screenshot", default=None,
                        help="save one headless canvas screenshot and exit")
    parser.add_argument("--demo", action="store_true",
                        help="apply representative dummy hits before running")
    parser.add_argument("--benchmark", action="store_true",
                        help="measure real-window FPS and exit")
    parser.add_argument("--benchmark-out", default=None,
                        help="JSON path for the benchmark result")
    parser.add_argument("--benchmark-width", type=int, default=1920)
    parser.add_argument("--benchmark-height", type=int, default=1080)
    parser.add_argument("--benchmark-frames", type=int, default=180)
    parser.add_argument("--benchmark-warmup", type=int, default=60)
    parser.add_argument("--benchmark-uncapped-frames", type=int, default=90)
    parser.add_argument("--shop-open", action="store_true",
                        help="benchmark with the free shop panel open")
    parser.add_argument("--shop-hover-move", action="store_true",
                        help="benchmark with the shop pointer moving each frame")
    args = parser.parse_args(argv)
    if args.benchmark:
        return run_benchmark(args)
    if args.smoke_test or args.headless or args.screenshot:
        start_headless()
    game = DojoGame(seed=args.seed, fullscreen=args.fullscreen)
    game.start_dojo("harcos")
    if args.demo or args.smoke_test or args.screenshot:
        game.demo_hits()
    if args.screenshot:
        for _ in range(6):
            game.update(0.05)
            game.draw()
        target = Path(args.screenshot)
        target.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(game.canvas, str(target))
        print(f"Dojo screenshot saved: {target}")
        return 0
    if args.smoke_test:
        info = game.smoke_test()
        print("Dojo smoke test OK -", info)
        return 0
    game.run()
    return 0


if __name__ == "__main__":
    multiprocessing_safe = True
    raise SystemExit(main())
