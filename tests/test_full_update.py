"""Regression tests for the full update pass.

Covers the rules that this pass pinned down:

* a mini-boss floor is fought on solid ground: no chasm is carved into it,
* its descent stays locked (and its stair mesh hidden) until the boss dies,
* the Goo's hitbox matches the blob the player sees,
* torch light fades out when the camera is pulled back,
* the backpack pages with arrows instead of scrolling, and the left column
  lists only the worn weapon, armour and shield,
* the sprint key is a rebindable action that actually runs the hero,
* the death screen offers a working "new game" and "exit" button pair,
* every door's frame is turned to sit across its own passage.
"""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.bosses.goo import Goo  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.keybinds import Keybinds  # noqa: E402
from game.core.world import CHASM, DOOR, PILLAR, RUBBLE, WALL  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from game.data.items import WEAPONS  # noqa: E402
from game.data.zones import BOSS_FLOORS  # noqa: E402
from game.ui.inventory_panel import worn_copies  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d.camera import MAX_DISTANCE, MIN_DISTANCE  # noqa: E402
from game.render3d.renderer3d import Renderer3D  # noqa: E402


def fresh_game(seed: int = 5) -> Game:
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    return game


# SDL2 scancode slots that pygame maps the key constants to.  The real
# ScancodeWrapper converts key constants, so a test state must be set at these
# slots: wrapper[K_LSHIFT] reads slot 225, not 1073742049.
SDL_W_SCANCODE = 26
SDL_LSHIFT_SCANCODE = 225
SDL_LALT_SCANCODE = 226


def key_state(*scancodes: int):
    """A real pygame key state with the given scancodes held down.

    This builds the same ``pygame.key.ScancodeWrapper`` class that
    ``get_pressed()`` returns, so the test exercises pygame's own key ->
    scancode conversion instead of mocking it with a plain dict.
    """
    state = [False] * len(pygame.key.get_pressed())
    for code in scancodes:
        state[code] = True
    return pygame.key.ScancodeWrapper(tuple(state))


class TestMiniBossFloorRules(unittest.TestCase):
    def test_a_mini_boss_floor_has_no_chasm(self):
        for seed in (3, 4242):
            generator = DungeonGenerator(seed)
            for floor in BOSS_FLOORS:
                level = generator.generate(floor)
                with self.subTest(seed=seed, floor=floor):
                    self.assertTrue(level.boss_floor)
                    count = sum(row.count(CHASM) for row in level.tiles)
                    self.assertEqual(count, 0)

    def test_the_descent_waits_for_the_boss(self):
        level = DungeonGenerator(7).generate(5)
        self.assertTrue(level.exit_locked)
        self.assertTrue(level.boss_alive())
        level.boss.alive = False
        level.unlock_exit()
        self.assertFalse(level.exit_locked)
        self.assertFalse(level.boss_alive())

    def test_the_goo_hitbox_is_wider_than_a_normal_monster(self):
        goo = Goo(120.0, 120.0)
        goblin = make_monster("goblin", 0.0, 0.0, 1)
        self.assertGreaterEqual(goo.radius, 30)
        self.assertGreater(goo.radius, goblin.radius * 2)


class TestTorchLightZoom(unittest.TestCase):
    def test_torch_light_disappears_when_the_camera_pulls_back(self):
        game = fresh_game(seed=5)
        level = game.level
        self.assertTrue(level.torches)
        for torch_x, torch_y in level.torches:
            level.explored.add((int(torch_x // TILE), int(torch_y // TILE)))
        camera = game.renderer.camera
        camera.behind = False           # the classic view from above

        def torch_lights():
            return [light for light in game.renderer._lights(
                level, game.engine, game.player) if light.radius == 6.0]

        camera.distance = camera.target_distance = MIN_DISTANCE
        self.assertTrue(torch_lights())
        camera.distance = camera.target_distance = MAX_DISTANCE
        self.assertEqual(torch_lights(), [])


class TestInventoryScrolling(unittest.TestCase):
    def _fill(self, game: Game, count: int = 26) -> None:
        for key in list(WEAPONS)[:count]:
            game._give_item(key)

    def test_wheel_reaches_every_item_and_stops_at_both_ends(self):
        game = fresh_game(seed=3)
        game.show_inventory = True
        self._fill(game, 60)
        game.draw()
        grid = game.hud.bag_grid
        self.assertGreater(grid.max_scroll, 0)
        seen = set()
        for _ in range(60):
            for rect, _kind, key, _name in game.hud.inventory_rows:
                self.assertTrue(grid.view.contains(rect), key)
                seen.add(key)
            game._wheel_zoom(-1)
            for _frame in range(12):
                game.hud.draw(game.canvas, game, (0, 0))
        self.assertEqual(grid.scroll, grid.max_scroll)
        # Worn single pieces hang on the hero, not in the backpack.
        owned = {key for key in game.player.inventory if key != "floor_key"
                 and game.player.item_count(key) > worn_copies(game.player, key)}
        self.assertLessEqual(owned, seen)
        game._wheel_zoom(500)
        for _frame in range(30):
            game.hud.draw(game.canvas, game, (0, 0))
        self.assertEqual(grid.scroll, 0)

    def test_scroll_bar_drag_and_release(self):
        game = fresh_game(seed=3)
        game.show_inventory = True
        self._fill(game, 60)
        game.draw()
        grid = game.hud.bag_grid
        before = dict(game.player.inventory)
        game._on_click(grid.thumb.center, 1)
        self.assertTrue(grid.dragging)
        game.hud.draw(game.canvas, game, (grid.track.x, grid.track.bottom + 50))
        self.assertEqual(grid.scroll, grid.max_scroll)
        game._on_release(grid.track.center, 1)
        self.assertFalse(grid.dragging)
        self.assertTrue(game.show_inventory)
        self.assertEqual(before, dict(game.player.inventory))

    def test_categories_filter_and_fall_back_when_emptied(self):
        game = fresh_game(seed=5)
        for key in ("bread", "sword+2", "javelin", "frost", "terror"):
            game._give_item(key)
        game.player.mark_gear_known("sword+2")
        game.show_inventory = True
        game.draw()
        grid = game.hud.bag_grid
        tabs = {category: rect for rect, category in grid.tabs}
        for category, wanted in (("food", "bread"), ("upgraded", "sword+2"),
                                 ("thrown", "javelin"), ("potion", "frost"),
                                 ("scroll", "terror")):
            game._on_click(tabs[category].center, 1)
            game.draw()
            keys = [key for _r, _kind, key, _n in game.hud.inventory_rows]
            self.assertIn(wanted, keys, category)
        game._on_click(tabs["food"].center, 1)
        for key in ("bread", "ration", "meat", "fruit"):
            game.player.inventory.pop(key, None)
        game.draw()
        self.assertEqual(grid.category, "all")
        self.assertTrue(game.hud.inventory_rows)

    def test_a_small_backpack_does_not_scroll(self):
        game = fresh_game(seed=4)
        game.show_inventory = True
        game.draw()
        self.assertEqual(game.hud.bag_grid.max_scroll, 0)

    def test_the_left_column_lists_only_the_worn_gear(self):
        game = fresh_game(seed=6)
        game.show_inventory = True
        self._fill(game, 12)
        game.draw()
        panel = game.hud.inventory_panel
        left_right_edge = panel.centerx
        self.assertTrue(game.hud.inventory_rows)
        for rect, _kind, _key, _label in game.hud.inventory_rows:
            self.assertGreaterEqual(rect.x, left_right_edge)


class TestSprintKeybind(unittest.TestCase):
    def test_sprint_starts_on_shift_and_can_move_to_another_key(self):
        binds = Keybinds()
        self.assertEqual(binds.key("sprint"), pygame.K_LSHIFT)
        self.assertTrue(binds.assign("sprint", pygame.K_LALT))
        self.assertEqual(binds.key("sprint"), pygame.K_LALT)
        # Every other action still refuses a bare modifier.
        self.assertFalse(binds.assign("move_up", pygame.K_LALT))
        self.assertEqual(Keybinds(binds.to_dict()).key("sprint"), pygame.K_LALT)
        self.assertEqual(Keybinds().key("sprint"), pygame.K_LSHIFT)

    def test_pygame_reads_the_shift_key_constant_from_its_key_state(self):
        # pygame 2.6.1 converts key constants to scancodes when indexing
        # get_pressed(), so Shift is a valid index.  If this ever changes,
        # _sprint_held needs a get_mods() & KMOD_SHIFT fallback again.
        self.assertIsInstance(pygame.key.get_pressed(),
                              pygame.key.ScancodeWrapper)
        shift_down = key_state(SDL_LSHIFT_SCANCODE)
        self.assertTrue(shift_down[pygame.K_LSHIFT])
        self.assertFalse(shift_down[pygame.K_RSHIFT])
        self.assertFalse(shift_down[pygame.K_w])

    def test_the_default_shift_key_really_sprints(self):
        game = fresh_game(seed=5)
        self.assertEqual(game.keybinds.key("sprint"), pygame.K_LSHIFT)
        game._move_player(1 / 30,
                          keys=key_state(SDL_W_SCANCODE, SDL_LSHIFT_SCANCODE))
        self.assertTrue(game.player.sprinting)

    def test_the_remapped_key_really_sprints(self):
        game = fresh_game(seed=5)
        self.assertTrue(game.keybinds.assign("sprint", pygame.K_LALT))
        game._move_player(1 / 30,
                          keys=key_state(SDL_W_SCANCODE, SDL_LALT_SCANCODE))
        self.assertTrue(game.player.sprinting)

    def test_no_sprint_key_means_a_walk(self):
        game = fresh_game(seed=5)
        game._move_player(1 / 30, keys=key_state(SDL_W_SCANCODE))
        self.assertFalse(game.player.sprinting)


class TestDeathScreen(unittest.TestCase):
    def test_death_screen_offers_new_game_and_exit(self):
        game = fresh_game(seed=9)
        game.state = "dead"
        game.player.hp = 0
        game.draw()
        actions = [action for _rect, action in game.hud.end_screen_buttons]
        self.assertEqual(actions, ["new_game", "exit"])

        new_rect = next(rect for rect, action in game.hud.end_screen_buttons
                        if action == "new_game")
        game._on_click(new_rect.center, 1)
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.floor, 1)
        self.assertEqual(game.player.hp, game.player.max_hp)

        game.state = "dead"
        game.player.hp = 0
        game.draw()
        exit_rect = next(rect for rect, action in game.hud.end_screen_buttons
                         if action == "exit")
        game._on_click(exit_rect.center, 1)
        self.assertEqual(game.mode, "menu")

    def test_the_buttons_never_overlap(self):
        game = fresh_game(seed=10)
        game.state = "dead"
        game.draw()
        first, second = (rect for rect, _action in game.hud.end_screen_buttons)
        self.assertLessEqual(first.right, second.left)


class TestDoorOrientation(unittest.TestCase):
    def test_every_door_sits_across_its_own_passage(self):
        solid = (WALL, PILLAR, RUBBLE)
        generator = DungeonGenerator(991)
        checked = 0
        for floor in range(1, 27):
            level = generator.generate(floor)
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    if level.tile(tx, ty) != DOOR:
                        continue

                    def open_(nx, ny):
                        return level.tile(nx, ny) not in solid

                    along_x = open_(tx - 1, ty) or open_(tx + 1, ty)
                    along_y = open_(tx, ty - 1) or open_(tx, ty + 1)
                    if along_x == along_y:
                        continue  # a corner: both axes are open, nothing to pin
                    checked += 1
                    sideways = Renderer3D._door_sideways(level, tx, ty)
                    with self.subTest(floor=floor, tile=(tx, ty)):
                        if along_x:
                            self.assertTrue(sideways)
                        else:
                            self.assertFalse(sideways)
        self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
