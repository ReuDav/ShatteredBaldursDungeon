"""Tests for click-to-move, props, stairs, slots, keybinds and fog of war."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import GAME_TITLE, TILE  # noqa: E402
from game.core.keybinds import Keybinds  # noqa: E402
from game.core.pathfinding import find_path  # noqa: E402
from game.core.save_txt import list_slots, save_game  # noqa: E402
from game.core.world import BonePile  # noqa: E402
from game.game import Game  # noqa: E402
from game.ui.portraits import class_portrait, has_portrait  # noqa: E402


class TestPathfinding(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=77)
        self.game.start_new_game("harcos", seed=77)

    def test_path_to_stairs_exists(self):
        game = self.game
        path = find_path(game.level, game.player.x, game.player.y,
                         game.level.stairs[0], game.level.stairs[1],
                         game.player.radius)
        self.assertGreater(len(path), 3)
        last = path[-1]
        self.assertLess(abs(last[0] - game.level.stairs[0]), TILE)
        self.assertLess(abs(last[1] - game.level.stairs[1]), TILE)

    def test_unreachable_destination_returns_empty(self):
        path = find_path(self.game.level, self.game.player.x, self.game.player.y,
                         -500, -500, self.game.player.radius)
        self.assertEqual(path, [])


class TestClickMoveAndProps(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=91)
        self.game.start_new_game("koborlo", seed=91)

    def _open_tile_near_player(self):
        game = self.game
        px, py = game.player.x, game.player.y
        for radius in range(2, 8):
            for ox in range(-radius, radius + 1):
                for oy in range(-radius, radius + 1):
                    x, y = px + ox * TILE, py + oy * TILE
                    if game.level.can_stand(x, y, game.player.radius) and \
                            game.level.tile(int(x // TILE), int(y // TILE)) in (1, 4):
                        return x, y
        return px, py

    def test_set_path_sets_green_marker_and_arrives(self):
        game = self.game
        x, y = self._open_tile_near_player()
        game._set_path((x, y))
        self.assertTrue(game.path)
        self.assertEqual(game.move_marker, (x, y))
        for _ in range(600):
            game.update(1 / 30)
            if not game.path:
                break
        self.assertFalse(game.path)
        self.assertIsNone(game.move_marker)

    def test_chest_opens_and_gives_loot(self):
        game = self.game
        chest = game.level.chests[0]
        game.player.x, game.player.y = chest.x, chest.y
        before_gold = game.player.gold
        before = len(game.player.weapons) + sum(game.player.inventory.values())
        game._interact_nearby()
        self.assertTrue(chest.opened)
        self.assertGreater(game.player.gold, before_gold)
        after = len(game.player.weapons) + sum(game.player.inventory.values())
        self.assertGreaterEqual(after, before + len(chest.loot))

    def test_clicked_chest_walks_over_and_opens(self):
        game = self.game
        game.level.entities = [e for e in game.level.entities if e is game.player]
        chest = game.level.chests[0]
        game.player.x, game.player.y = game.level.start
        game.level.update_fov(game.player.x, game.player.y, force=True)
        game._click_move((chest.x, chest.y))
        self.assertEqual(game.pending_interaction[0], "chest")
        for _ in range(1200):
            game.update(1 / 30)
            if chest.opened:
                break
        self.assertTrue(chest.opened)
        self.assertIsNone(game.move_marker)

    def test_blocked_step_keeps_loot_interaction(self):
        game = self.game
        chest = game.level.chests[0]
        game._set_path((chest.x, chest.y), ("chest", chest))
        game.player.move = lambda *args, **kwargs: False
        game._move_player(1 / 30)
        self.assertEqual(game.pending_interaction[0], "chest")
        self.assertTrue(game.path)

    def test_bone_pile_is_disturbed(self):
        game = self.game
        if not game.level.bone_piles:       # not every floor has one
            x, y = self._open_tile_near_player()
            game.level.bone_piles.append(BonePile(x=x, y=y, gold=5))
        pile = game.level.bone_piles[0]
        game.player.x, game.player.y = pile.x, pile.y
        game._interact_nearby()
        self.assertTrue(pile.disturbed)

    def test_minimap_travel_only_to_explored_walkable_tiles(self):
        game = self.game
        game.draw()
        mm = game.minimap
        start = (game.player.x, game.player.y)
        # An unexplored wall tile must be rejected without moving the hero.
        pos = (mm.origin[0] + 0.5 * mm.cell, mm.origin[1] + 0.5 * mm.cell)
        self.assertNotIn((0, 0), game.level.explored)
        self.assertFalse(game._minimap_travel(pos))
        self.assertEqual((game.player.x, game.player.y), start)

        target = None
        for (tx, ty) in sorted(game.level.explored):
            if not game.level.can_stand((tx + 0.5) * TILE, (ty + 0.5) * TILE,
                                        game.player.radius):
                continue
            if abs(tx - int(game.player.x // TILE)) + abs(ty - int(game.player.y // TILE)) < 3:
                continue
            target = (tx, ty)
            break
        self.assertIsNotNone(target)
        tx, ty = target
        pos = (mm.origin[0] + (tx + 0.5) * mm.cell,
               mm.origin[1] + (ty + 0.5) * mm.cell)
        start = (game.player.x, game.player.y)
        self.assertTrue(game._minimap_travel(pos))
        # No teleport: the click only sets a path and the green cross.
        self.assertEqual((game.player.x, game.player.y), start)
        self.assertTrue(game.path)
        self.assertEqual(game.move_marker, ((tx + 0.5) * TILE, (ty + 0.5) * TILE))
        game.level.entities = [e for e in game.level.entities if e is game.player]
        for _ in range(2000):
            game.update(1 / 30)
            if not game.path:
                break
        self.assertFalse(game.path)
        self.assertEqual(int(game.player.x // TILE), tx)
        self.assertEqual(int(game.player.y // TILE), ty)

    def test_pickup_does_not_auto_equip_armor_or_weapon(self):
        game = self.game
        armor_before = game.player.armor_key
        weapon_before = game.player.weapon_key
        game._give_item("plate")
        game._give_item("broadsword")
        self.assertEqual(game.player.armor_key, armor_before)
        self.assertEqual(game.player.weapon_key, weapon_before)
        self.assertEqual(game.player.item_count("plate"), 1)
        self.assertEqual(game.player.item_count("broadsword"), 1)
        # Manual selection swaps the slot and keeps the old piece in the bag.
        game.player.equip("plate")
        self.assertEqual(game.player.armor_key, "plate")
        self.assertGreaterEqual(game.player.item_count(armor_before), 1)

    def test_worn_armor_changes_the_player_mesh(self):
        from game.core.player import Player
        from game.render3d.models import model_for_entity
        plain = Player(0, 0, "harcos")
        plain.armor_key = "robes"
        plain.shield_key = None
        base, _ = model_for_entity(plain)
        plain.armor_key = "plate"
        plate, _ = model_for_entity(plain)
        plain.shield_key = "kite"
        geared, _ = model_for_entity(plain)
        self.assertGreater(len(plate.faces), len(base.faces))
        self.assertGreater(len(geared.faces), len(plate.faces))

    def test_closed_door_blocks_sight_until_crossed(self):
        from types import SimpleNamespace
        from game.core.world import DOOR, FLOOR, WALL, Level, Room
        tiles = [[WALL for _ in range(8)] for _ in range(8)]
        for ty in range(1, 7):
            for tx in range(1, 7):
                tiles[ty][tx] = FLOOR
        tiles[3][3] = DOOR
        level = Level(1, SimpleNamespace(key="sewers"), tiles, [Room(1, 1, 6, 6)],
                      (2.5 * TILE, 3.5 * TILE), (6.5 * TILE, 6.5 * TILE), 1)
        self.assertFalse(level.has_los((2.5 * TILE, 3.5 * TILE),
                                       (5.5 * TILE, 3.5 * TILE)))
        level.update_fov(2.5 * TILE, 3.5 * TILE, force=True)
        self.assertNotIn((5, 3), level.visible)
        level.update_fov(3.5 * TILE, 3.5 * TILE, force=True)
        self.assertIn((3, 3), level.opened_doors)
        self.assertTrue(level.has_los((3.5 * TILE, 3.5 * TILE),
                                      (5.5 * TILE, 3.5 * TILE)))
        self.assertIn((5, 3), level.visible)

    def test_floor_one_up_stairs_popup_and_escape(self):
        game = self.game
        game._use_stairs("up")
        self.assertIsNotNone(game.popup)
        self.assertIn("főellenség", game.popup["text"])
        game.popup = None
        game.final_boss_defeated = True
        game._use_stairs("up")
        self.assertEqual(game.state, "escaped")

    def test_both_stairs_models_are_built(self):
        game = self.game
        game.draw()
        kinds = {face.kind for face in game.renderer._static}
        self.assertIn("stairs_up", kinds)
        self.assertIn("stairs_down", kinds)

    def test_up_stairs_from_floor_two(self):
        game = self.game
        game.load_floor(2)
        game._use_stairs("up")
        self.assertEqual(game.floor, 1)
        self.assertGreater(game._transition_cooldown, 0)


class TestThreeSlotsAndKeybinds(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="doteye-slots-"))
        self.game = Game(seed=13)
        self.game.start_new_game("varazslo", seed=13)

    def tearDown(self):
        for path in self.tmp.glob("*"):
            path.unlink(missing_ok=True)
        self.tmp.rmdir()

    def test_three_slots_empty_then_filled(self):
        self.assertEqual(list_slots(self.tmp), [None, None, None])
        save_game(self.game, slot=1, directory=self.tmp)
        save_game(self.game, slot=3, directory=self.tmp)
        slots = list_slots(self.tmp)
        self.assertIsNotNone(slots[0])
        self.assertIsNone(slots[1])
        self.assertIsNotNone(slots[2])
        self.assertEqual(slots[0].slot_name, "slot1")

    def test_save_menu_draws_upgraded_weapon_keys(self):
        # A pre-upgraded drop stores its exact key (``spear+9``) in the save
        # metadata; the slot preview must not index WEAPONS with it.
        from game.ui import hud as hud_mod
        player = self.game.player
        player.inventory["spear+9"] = 1
        player.weapons.append("spear+9")
        player.weapon_upgrades["spear+9"] = 9
        player.weapon_upgrades["spear"] = 9
        save_game(self.game, slot=1, directory=self.tmp)
        self.assertIn("spear+9", list_slots(self.tmp)[0].upgrades)
        pygame.font.init()
        hud = hud_mod.HUD()
        surface = pygame.Surface((1280, 720))
        original = hud_mod.list_slots
        hud_mod.list_slots = lambda directory=None, count=3: list_slots(self.tmp, count)
        try:
            hud._draw_save_slots(surface, self.game, (0, 0))
        finally:
            hud_mod.list_slots = original

    def test_final_boss_flag_roundtrip(self):
        from game.core.save_txt import read_save
        self.game.final_boss_defeated = True
        path = save_game(self.game, slot=2, directory=self.tmp)
        loaded = read_save(path)
        self.assertTrue(loaded.final_boss_defeated)

    def test_keybind_assign_swaps_conflicts(self):
        binds = Keybinds()
        binds.assign("pause", pygame.K_p)
        self.assertEqual(binds.key("pause"), pygame.K_p)
        binds.assign("inventory", pygame.K_p)
        self.assertEqual(binds.key("inventory"), pygame.K_p)
        self.assertNotEqual(binds.key("pause"), pygame.K_p)

    def test_saved_duplicate_bindings_are_repaired(self):
        # Old settings could save E for both Interact and Camera right.
        binds = Keybinds({"interact": pygame.K_e,
                          "camera_right": pygame.K_e})
        self.assertEqual(binds.key("camera_right"), pygame.K_e)
        self.assertEqual(binds.key("interact"), pygame.K_LCTRL)
        values = list(binds.to_dict().values())
        self.assertEqual(len(values), len(set(values)))

    def test_settings_of_the_old_layout_move_over(self):
        old = {"interact": pygame.K_e, "bolt_door": pygame.K_q,
               "camera_left": pygame.K_COMMA, "camera_right": pygame.K_PERIOD}
        new = Keybinds.from_settings({"keybinds": old})
        self.assertEqual([new.key(a) for a in old], [pygame.K_LCTRL, pygame.K_b, pygame.K_q, pygame.K_e])
        # What the player chose stays, and no key gets two owners.
        mine = Keybinds.from_settings({"keybinds": {**old, "interact": pygame.K_x, "sprint": pygame.K_LCTRL,
                                                    "search": pygame.K_b}})
        self.assertEqual([mine.key(a) for a in ("interact", "sprint", "search", "camera_right")],
                         [pygame.K_x, pygame.K_LCTRL, pygame.K_b, pygame.K_e])
        self.assertEqual(len(set(mine.map.values())), len(mine.map))
        # Once saved in the new layout, even the old keys are a choice.
        again = Keybinds.from_settings({"keybinds": {**new.to_dict(), **old}, "keys_layout": 2})
        self.assertEqual(again.key("interact"), pygame.K_e)

    def test_saved_swapped_bindings_roundtrip_without_change(self):
        binds = Keybinds()
        binds.assign("pause", pygame.K_i)  # swaps with inventory's key
        restored = Keybinds(binds.to_dict())
        self.assertEqual(restored.to_dict(), binds.to_dict())

    def test_menu_settings_rebinds_key(self):
        game = Game(seed=3)
        game.draw()
        for rect, action, _payload in game.menu.hits:
            if action == "settings":
                game._on_click(rect.center)
                break
        game.draw()
        self.assertEqual(game.menu.state, "settings")
        for rect, action, payload in game.menu.hits:
            if action == "bind" and payload == "pause":
                game._on_click(rect.center)
                break
        self.assertEqual(game.menu.capture, "pause")
        game.menu.key(pygame.K_p, game)
        self.assertEqual(game.keybinds.key("pause"), pygame.K_p)


class TestFogOfWar(unittest.TestCase):
    def test_unexplored_torch_casts_no_light(self):
        game = Game(seed=21)
        game.start_new_game("harcos", seed=21)
        level = game.level
        self.assertTrue(level.torches)
        level.explored = {(int(game.player.x // TILE), int(game.player.y // TILE))}
        lights = game.renderer._lights(level, game.engine, game.player)
        torch_lights = [light for light in lights if abs(light.radius - 6.0) < 0.01]
        self.assertEqual(torch_lights, [])
        torch = level.torches[0]
        level.explored.add((int(torch[0] // TILE), int(torch[1] // TILE)))
        lights = game.renderer._lights(level, game.engine, game.player)
        torch_lights = [light for light in lights if abs(light.radius - 6.0) < 0.01]
        self.assertGreaterEqual(len(torch_lights), 1)


class TestHungerDoorsAndDrops(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=131)
        self.game.start_new_game("harcos", seed=131)

    def test_dropped_item_is_not_auto_collected_but_f_picks_it_up(self):
        game = self.game
        game.level.entities = [e for e in game.level.entities if e is game.player]
        game.player.add_item("plate")
        before = game.player.item_count("plate")
        self.assertTrue(game._drop_item("armor", "plate"))
        dropped = [item for item in game.level.items if item.dropped]
        self.assertEqual(len(dropped), 1)
        game.player.x, game.player.y = dropped[0].x, dropped[0].y
        game._collect_loot()
        self.assertIn(dropped[0], game.level.items)
        self.assertEqual(game.player.item_count("plate"), before - 1)
        self.assertTrue(game._pickup_dropped_nearby())
        self.assertNotIn(dropped[0], game.level.items)
        self.assertEqual(game.player.item_count("plate"), before)

    def test_hunger_phases_and_food_stacks(self):
        player = self.game.player
        player.tick_hunger(299.0)
        self.assertEqual(player.hunger_state, "satiated")
        player.tick_hunger(2.0)
        self.assertEqual(player.hunger_state, "hungry")
        damage = player.tick_hunger(300.0)
        self.assertEqual(player.hunger_state, "starving")
        self.assertGreaterEqual(damage, 1)
        player.hp = player.max_hp
        for _ in range(11):
            player.add_item("bread")
        # Every loaf is worth 30 s and stacks on the hunger clock.
        self.assertTrue(self.game.engine.use_item("bread"))
        self.assertAlmostEqual(player.hunger, 571.0)
        self.assertEqual(player.hunger_state, "hungry")
        for _ in range(10):
            # Every bite respects the shared 2 second food/potion cooldown.
            player.tick_cooldowns(2.0)
            # This test measures the hunger clock only; the no-repeat food
            # rule has its own test, so the memorised last bite is cleared.
            player.use_cooldown = 0.0
            self.assertTrue(self.game.engine.use_item("bread"))
        self.assertAlmostEqual(player.hunger, 271.0)
        self.assertEqual(player.hunger_state, "satiated")
        self.assertEqual(player.starving_timer, 0.0)

    def test_satiety_stacks_but_caps_at_five_minutes(self):
        player = self.game.player
        player.hunger = 300.0
        player.feed(120.0)
        self.assertAlmostEqual(player.hunger, 180.0)
        player.feed(120.0)
        self.assertAlmostEqual(player.hunger, 60.0)
        player.feed(120.0)
        self.assertEqual(player.hunger, 0.0)   # 5:00 satiety, never above

    def test_opened_door_keeps_open_mesh_geometry(self):
        game = self.game
        game.draw()
        kinds = {face.kind for face in game.renderer._static}
        self.assertIn("door", kinds)
        self.assertIn("door_open", kinds)
        from game.core.world import DOOR
        door = next(((tx, ty) for ty in range(game.level.h)
                     for tx in range(game.level.w)
                     if game.level.tile(tx, ty) == DOOR))
        game.level.open_door(*door)
        game.draw()
        self.assertTrue(any(face.tile == door for face in game.renderer._static
                            if face.kind == "door_open"))

    def test_camera_follows_walking_hero_and_drops_manual_pan(self):
        game = self.game
        game.level.entities = [e for e in game.level.entities if e is game.player]
        camera = game.renderer.camera
        camera.pan(6.0, 4.0)
        start = tuple(camera.target)

        # Walking is what reclaims the pan, so drive the movement step directly
        # (the headless dummy video driver holds no keys down for us).
        def walking_step(dt):
            game.player.moving = True
            game.player.move(game.level, 1.0, 0.0, dt)

        game._move_player = walking_step
        for _ in range(120):
            game.update(1 / 30)
        self.assertGreater(camera.target[0], start[0] + 0.2)
        self.assertLess(abs(camera.offset[0]), 3.0)

    def test_super_ability_burst_fades_and_disappears(self):
        game = self.game
        key = list(game.player.abilities)[2]
        self.assertTrue(game.engine.begin_ability(key))
        self.assertTrue(game.engine.visuals)
        burst = game.engine.visuals[0]
        for _ in range(80):
            game.engine._update_visuals(1 / 30)
        self.assertNotIn(burst, game.engine.visuals)

    def test_killed_monster_stays_dead_on_revisit(self):
        game = self.game
        victim = next(e for e in game.level.entities if not e.is_player)
        uid = victim.uid
        game.engine.apply_damage(victim, 999999, "physical", game.player)
        game.engine.update(0.02)
        self.assertIn(uid, game.level.snapshot_state()["dead"])
        game.load_floor(2, intro=False)
        game.load_floor(1, intro=False)
        self.assertFalse(any(getattr(e, "uid", None) == uid and e.alive
                             for e in game.level.entities))

    def test_every_floor_has_food_supply(self):
        from game.data.items import FOOD_KEYS
        game = self.game
        for floor in (1, 6, 12, 18, 24):
            game.load_floor(floor, intro=False)
            food = [item for item in game.level.items if item.key in FOOD_KEYS]
            self.assertGreaterEqual(len(food), 3, floor)


class TestTitleAndPortraits(unittest.TestCase):
    def test_official_title(self):
        self.assertEqual(GAME_TITLE, "Shattered Baldurs' Dungeon")

    def test_all_class_portraits_exist_and_load(self):
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        pygame.display.set_mode((320, 240))
        for key in ("harcos", "koborlo", "varazslo", "zsivany"):
            self.assertTrue(has_portrait(key), key)
            image = class_portrait(key, (80, 120))
            self.assertIsNotNone(image)
            self.assertEqual(image.get_size(), (80, 120))


if __name__ == "__main__":
    unittest.main()
