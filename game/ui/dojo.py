"""The dojo: a safe hall for trying every weapon, class and upgrade.

It runs on the real ``Game`` loop (``Game.viewer`` slot, like the floor
viewer), so hits, damage, animations and items are exactly the game's own.
Dummies never die or strike back, the keeper hands out everything for free,
and the board on the left measures what the weapon really does.

    python main.py --dojo            python helper/dojo_main.py

Keys: B shop, V next class, U +1 on the weapon in hand, R reset the board,
      N dummies' armour class, X hide the board.
"""

from __future__ import annotations

import collections
import dataclasses
import math

import pygame

from game.config import TILE
from game.core.entities import Monster
from game.core.world import FLOOR, WALL, Level, Room
from game.data.classes import CLASS_ORDER, HERO_CLASSES
from game.data.items import (ARMORS, CONSUMABLES, SHIELDS, WEAPONS,
                             item_display_name, split_upgrade, upgraded_key)
from game.data.zones import zone_for
from game.ui import theme as T

FLOOR_NO = 17                       # the dwarven city's stone and carpets
WINDOW = 10.0                       # seconds of the running damage average
_SKIP = ("tengu_mask",)


class TrainingDummy(Monster):
    """Takes real damage, remembers it, sways, and never falls."""

    def __init__(self, x, y, name, sprite, ac, flat_dr=0, facing=(0.0, 1.0),
                 rail: float = 0.0) -> None:
        super().__init__(x, y, name=name, team="enemy", max_hp=500, ac=ac,
                         speed=0.0, radius=12, sprite=sprite, xp=0,
                         ai_kind="stationary", aggro_range=0.0)
        self.flat_dr = flat_dr
        self.base_ac = ac
        self.rest = facing
        self.facing = facing
        self.anchor = (float(x), float(y))
        self.rail = rail            # tiles travelled to each side
        self.clock = 0.0
        self.since_hit = 99.0
        self.hits: list[int] = []   # taken since the board last looked

    def can_act(self) -> bool:
        return False

    def take_damage(self, amount: int) -> int:
        dealt = max(0, int(amount))
        self.hits.append(dealt)
        self.since_hit = 0.0
        self.hp = self.hp - dealt if self.hp > dealt else self.max_hp
        return dealt

    def tick(self, dt: float) -> None:
        self.clock += dt
        self.since_hit += dt
        if self.since_hit > 3.0:
            self.hp = self.max_hp
        sway = 0.0
        if self.since_hit < 0.8:
            sway = 0.45 * (1.0 - self.since_hit / 0.8) * math.sin(self.since_hit * 26.0)
        angle = math.atan2(self.rest[1], self.rest[0]) + sway
        self.facing = (math.cos(angle), math.sin(angle))
        self.x, self.y = self.anchor
        if self.rail:
            self.x += math.sin(self.clock * 0.9) * self.rail * TILE


class Board:
    """What the hero's blows are worth."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.clock = 0.0
        self.total = self.count = self.best = self.last = 0
        self.recent: collections.deque = collections.deque()

    def add(self, damage: int) -> None:
        self.total += damage
        self.count += 1
        self.last = damage
        self.best = max(self.best, damage)
        self.recent.append((self.clock, damage))

    def tick(self, dt: float) -> None:
        self.clock += dt
        while self.recent and self.clock - self.recent[0][0] > WINDOW:
            self.recent.popleft()

    @property
    def dps(self) -> float:
        if not self.recent:
            return 0.0
        span = min(WINDOW, max(1.0, self.clock - self.recent[0][0]))
        return sum(damage for _t, damage in self.recent) / span

    @property
    def average(self) -> float:
        return self.total / self.count if self.count else 0.0


def build_hall(seed: int = 0) -> Level:
    """One hall: dummies in the north, the keeper and his racks in the south."""
    width, height = 25, 19
    tiles = [[WALL] * width for _ in range(height)]
    hall = Room(2, 2, 21, 15)
    for ty in range(hall.y, hall.y + hall.h):
        for tx in range(hall.x, hall.x + hall.w):
            tiles[ty][tx] = FLOOR
    center = ((12 + 0.5) * TILE, (11 + 0.5) * TILE)
    # The stairs lie outside the walls: nobody leaves the dojo by accident.
    zone = dataclasses.replace(zone_for(FLOOR_NO), name="Dojo")
    level = Level(FLOOR_NO, zone, tiles, [hall], center,
                  (0.5 * TILE, 0.5 * TILE), seed)
    level.stairs_up = (1.5 * TILE, 0.5 * TILE)
    level.boss_floor = False
    for tx in range(9, 16):
        for ty in range(7, 13):
            edge = tx in (9, 15) or ty in (7, 12)
            level.carpets[(tx, ty)] = "edge" if edge else "center"
    for tx in (4, 8, 12, 16, 20):
        level.torches.append(((tx + 0.5) * TILE, (2 + 0.5) * TILE))
    for ty in (8, 13):
        for tx in (2, 22):
            level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
    level.torch_tiles = {(int(x // TILE), int(y // TILE)) for x, y in level.torches}

    def at(tx, ty):
        return (tx + 0.5) * TILE, (ty + 0.5) * TILE

    level.entities.extend((
        TrainingDummy(*at(10, 5), "Szalmabábu", "dummy_straw", 10),
        TrainingDummy(*at(14, 5), "Páncélos bábu", "dummy_armor", 3, flat_dr=2),
        TrainingDummy(*at(4, 6), "Szalmabábu", "dummy_straw", 10, facing=(1.0, 0.0)),
        TrainingDummy(*at(4, 7), "Szalmabábu", "dummy_straw", 10, facing=(1.0, 0.0)),
        TrainingDummy(*at(4, 8), "Szalmabábu", "dummy_straw", 10, facing=(1.0, 0.0)),
        TrainingDummy(*at(20, 4), "Céltábla", "dummy_target", 12),
        TrainingDummy(*at(18, 4), "Mozgó céltábla", "dummy_target", 12, rail=1.3),
    ))
    for index, entity in enumerate(level.entities):
        entity.uid = index
    level.next_uid = len(level.entities)
    level.shop = {"keeper": at(12, 15), "stock": free_stock(at),
                  "door": None, "keeper_facing": (0.0, -1.0)}
    return level


def free_stock(at) -> list[dict]:
    """Every ware once, price 0; the finest stand on pedestals by the wall."""
    keys = list(WEAPONS) + list(ARMORS) + list(SHIELDS) + [
        key for key in CONSUMABLES if key not in _SKIP]
    shown = [at(tx, 16) for tx in (4, 6, 8, 16, 18, 20)]
    display = [key for key in ("greataxe", "greatsword", "katana", "glaive",
                               "war_scythe", "assassins_blade") if key in WEAPONS]
    places = dict(zip(display, shown))
    return [{"key": key, "price": 0, "sold": False, "cursed": False,
             "sold_by_player": False,
             "x": places[key][0] if key in places else None,
             "y": places[key][1] if key in places else None} for key in keys]


class Dojo:
    """Occupies ``Game.viewer``: rules of the hall, keys and the board."""

    AC_STEPS = (0, -4, 4)

    def __init__(self, game) -> None:
        self.game = game
        self.active = False
        self.input_active = False   # part of the viewer interface
        self.board = Board()
        self.show_board = True
        self.ac_index = 0
        self._weapon = None

    # -- life ----------------------------------------------------------
    def activate(self, hero_class: str = "harcos") -> None:
        game = self.game
        if game.player is None or game.player.hero_class != hero_class:
            game.start_new_game(hero_class, seed=game.seed)
        self.active = True
        game.viewer = self
        game.floor_viewer = True
        game.levels[FLOOR_NO] = build_hall()
        game.load_floor(FLOOR_NO, intro=False)
        self.board.reset()
        self.ac_index = 0
        self._weapon = game.player.weapon_key
        game.level.explored.update(
            (tx, ty) for ty in range(game.level.h) for tx in range(game.level.w))
        game.log.add("Üdv a dojóban! A bábuk tűrik, a boltos mindent ingyen ad.",
                     "system")
        game.notify("Dojo: üsd a bábukat, B: ingyen bolt")
        self.enforce()

    @property
    def dummies(self) -> list[TrainingDummy]:
        level = self.game.level
        return [] if level is None else [
            entity for entity in level.entities if isinstance(entity, TrainingDummy)]

    def enforce(self) -> None:
        game = self.game
        player = game.player
        if player is None or game.level is None:
            return
        player.viewer_invulnerable = True
        player.alive = True
        player.hp = player.max_hp
        player.stamina = float(player.max_stamina)
        player.stamina_exhausted = False
        player.hunger = player.starving_timer = 0.0
        game.level.exit_locked = False
        if game.engine is not None:
            game.engine.player_dead = False
        for entry in game.level.shop["stock"]:
            if not entry.get("sold_by_player"):
                entry["sold"] = False       # the rack refills itself

    def tick(self, dt: float) -> None:
        self.enforce()
        player = self.game.player
        if player is not None and player.weapon_key != self._weapon:
            self._weapon = player.weapon_key
            self.board.reset()              # a new weapon starts a new measurement
        if self.game.modal_active() or self.game.paused:
            return
        self.board.tick(dt)
        for dummy in self.dummies:
            dummy.tick(dt)
            for damage in dummy.hits:
                self.board.add(damage)
            dummy.hits.clear()

    # -- keys ----------------------------------------------------------
    def handle_key(self, key: int, char: str = "") -> bool:
        game = self.game
        if not self.active or game.modal_active():
            return False
        if key == pygame.K_b:
            game._open_shop_counter()
        elif key == pygame.K_v:
            order = list(CLASS_ORDER)
            now = order.index(game.player.hero_class)
            self.activate(order[(now + 1) % len(order)])
            game.notify(f"Kaszt: {HERO_CLASSES[game.player.hero_class].name}")
        elif key == pygame.K_u:
            self._upgrade_weapon()
        elif key == pygame.K_n:
            self.ac_index = (self.ac_index + 1) % len(self.AC_STEPS)
            for dummy in self.dummies:
                dummy.ac = dummy.base_ac + self.AC_STEPS[self.ac_index]
            self.board.reset()
            game.notify(f"Bábuk páncélja: {self._ac_label()}")
        elif key == pygame.K_r:
            self.board.reset()
            game.notify("Mérés nullázva")
        elif key == pygame.K_x:
            self.show_board = not self.show_board
        else:
            return False
        return True

    def _ac_label(self) -> str:
        return ("alap", "erős (AC -4)", "gyenge (AC +4)")[self.ac_index]

    def _upgrade_weapon(self) -> None:
        game, player = self.game, self.game.player
        if not player.weapon_key:
            game.notify("Nincs fegyver a kezedben.")
            return
        base, level = split_upgrade(player.weapon_key)
        better = upgraded_key(base, level % 10 + 1)
        game._give_item(better)
        player.mark_gear_known(better)
        game._equip_from_backpack(better)
        game.notify(f"Kézben: {item_display_name(better, player)}")

    # -- board ---------------------------------------------------------
    def draw(self, canvas, game) -> None:
        if not self.active or not self.show_board or game.modal_active():
            return
        player, board = game.player, self.board
        panel = pygame.Rect(16, 82, 252, 318)
        T.panel(canvas, panel, (24, 21, 18), T.GOLD, 2)
        T.text(canvas, "Dojo", (panel.x + 16, panel.y + 8), 24, T.GOLD_BRIGHT, bold=True)
        T.text(canvas, player.class_name, (panel.right - 14, panel.y + 16), 13,
               T.PARCHMENT, align="right")
        pygame.draw.line(canvas, T.GOLD_DIM, (panel.x + 12, panel.y + 42),
                         (panel.right - 12, panel.y + 42), 1)
        weapon = (item_display_name(player.weapon_key, player)
                  if player.weapon_key else "Puszta kéz")
        T.text(canvas, weapon[:26], (panel.x + 14, panel.y + 48), 14, T.PARCHMENT)
        T.text(canvas, f"{board.dps:.1f}", (panel.x + 14, panel.y + 70), 26,
               T.GOLD_BRIGHT)
        T.text(canvas, "sebzés / mp (10 mp)", (panel.right - 14, panel.y + 82), 11,
               T.PARCHMENT_DIM, align="right")
        # Bars of the latest blows, scaled to the strongest one.
        chart = pygame.Rect(panel.x + 14, panel.y + 106, panel.width - 28, 46)
        pygame.draw.rect(canvas, (16, 14, 12), chart)
        blows = [damage for _t, damage in board.recent][-22:]
        top = max(blows, default=1) or 1
        for index, damage in enumerate(blows):
            tall = max(2, int((chart.height - 6) * damage / top))
            pygame.draw.rect(canvas, T.GOLD if damage < top else T.GOLD_BRIGHT,
                             (chart.x + 3 + index * 10, chart.bottom - 2 - tall, 8, tall))
        pygame.draw.rect(canvas, (70, 60, 44), chart, 1)
        rows = (("Utolsó", board.last), ("Legnagyobb", board.best),
                ("Átlag", f"{board.average:.1f}"), ("Találat", board.count),
                ("Összes", board.total), ("Bábuk", self._ac_label()))
        for index, (label, value) in enumerate(rows):
            x = panel.x + 14 + index % 2 * 116
            y = panel.y + 158 + index // 2 * 20
            T.text(canvas, f"{label}:", (x, y), 11, T.PARCHMENT_DIM)
            T.text(canvas, str(value), (x + T.text_width(f"{label}: ", 11) + 3, y), 11,
                   T.PARCHMENT)
        pygame.draw.line(canvas, T.GOLD_DIM, (panel.x + 12, panel.y + 222),
                         (panel.right - 12, panel.y + 222), 1)
        helps = (("B", "ingyen bolt"), ("U", "fegyver +1"), ("V", "kasztváltás"),
                 ("N", "bábuk páncélja"), ("R", "mérés újra"), ("X", "tábla ki/be"))
        for index, (key, label) in enumerate(helps):
            x = panel.x + 14 + index % 2 * 112
            y = panel.y + 232 + index // 2 * 26
            cap = pygame.Rect(x, y, 20, 20)
            pygame.draw.rect(canvas, (52, 42, 28), cap)
            pygame.draw.rect(canvas, T.GOLD_DIM, cap, 1)
            T.text(canvas, key, (cap.centerx, cap.y + 4), 11, T.GOLD_BRIGHT,
                   align="center", shadow=False)
            T.text(canvas, label, (x + 25, y + 4), 11, T.PARCHMENT)
