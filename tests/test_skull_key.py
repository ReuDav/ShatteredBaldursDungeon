"""The bronze key with the skull: Goo's gate, Tengu's cell, and old saves."""

import unittest

from game.config import TILE
from game.core import skull_key
from game.core import tengu_fight as T
from game.core.pathfinding import find_path
from game.render3d.models import build_model
from tests.test_tengu_fight import put, run, start

CELL_ROOMS = {(6, 10), (12, 10), (6, 16), (12, 16)}


class TestTengu(unittest.TestCase):
    def test_the_key_waits_in_one_of_the_four_cells_and_can_be_reached(self):
        seen = set()
        for seed in range(12):
            level, player, _engine, _fight, _boss = start(seed)
            keys = [item for item in level.items if item.key == skull_key.KEY]
            self.assertEqual((len(level.items), len(keys)), (1, 1))
            tile = int(keys[0].x // TILE), int(keys[0].y // TILE)
            room = [(r.x, r.y) for r in level.rooms if (r.x, r.y) in CELL_ROOMS
                    and r.x <= tile[0] < r.x + r.w and r.y <= tile[1] < r.y + r.h]
            self.assertEqual(len(room), 1)
            seen.add(room[0])
            self.assertTrue(find_path(level, player.x, player.y, keys[0].x, keys[0].y))
            again = start(seed)[0].items[0]
            self.assertEqual((again.x, again.y), (keys[0].x, keys[0].y))
        self.assertGreaterEqual(len(seen), 3)

    def test_the_cell_opens_only_to_the_key(self):
        level, player, engine, fight, _boss = start()
        put(level, player, (10, 22))
        run(engine, 0.3)
        self.assertFalse(level.can_stand(*T.middle(T.CELL_DOOR), 8))
        self.assertEqual(fight.saved_state(), "start")
        skull_key.clear(level)
        player.add_item(skull_key.KEY)
        run(engine, 0.1)
        self.assertTrue(level.can_stand(*T.middle(T.CELL_DOOR), 8))
        self.assertEqual(player.item_count(skull_key.KEY), 0)
        self.assertEqual(fight.saved_state(), "open")
        put(level, player, (10, 24))
        run(engine, 0.1)
        self.assertEqual(fight.state, "cell")

    def test_a_save_from_before_the_key_is_not_stuck(self):
        level, player, engine, fight, _boss = start()
        level.items.clear()
        fight.restore("start")
        put(level, player, (10, 22))
        run(engine, 0.1)
        self.assertTrue(level.can_stand(*T.middle(T.CELL_DOOR), 8))

    def test_it_survives_a_save(self):
        from tests.test_tengu_fight import TestSaving
        level = start()[0]
        fresh = TestSaving.reload(None, level)
        self.assertEqual([item.key for item in fresh.items], [skull_key.KEY])
        self.assertIn(T.CELL_DOOR, fresh.locked_doors)
        level.items.clear()                     # picked up, door still shut
        fresh = TestSaving.reload(None, level)
        self.assertEqual(fresh.items, [])
        self.assertIn(T.CELL_DOOR, fresh.locked_doors)


class TestGoo(unittest.TestCase):
    def setUp(self):
        from game.game import Game
        self.game = game = Game(seed=5)
        game.start_new_game("harcos", seed=5)
        game.load_floor(5)
        game.engine._sfx = lambda *_a, **_k: None

    def kill(self):
        game = self.game
        game.engine.apply_damage(game.level.boss, 9999, "physical", game.player)
        game.engine.update(0.05)

    def keys(self):
        return [item for item in self.game.level.items if item.key == skull_key.KEY]

    def test_goo_drops_it_and_it_opens_the_way_down(self):
        game = self.game
        self.assertEqual(self.keys(), [])
        self.kill()
        self.assertEqual(len(self.keys()), 1)
        game.level.sanitize_boss_floor()
        self.assertEqual(len(self.keys()), 1)
        game._use_stairs("down")
        self.assertEqual(game.floor, 5)
        self.assertIn("szintkulcs", str(game.popup).lower())
        game.popup = None
        skull_key.clear(game.level)
        game._give_item(skull_key.KEY)
        self.assertEqual(game.player.item_count(skull_key.KEY), 1)
        game._use_stairs("down")
        self.assertEqual(game.floor, 6)
        self.assertEqual(game.player.item_count(skull_key.KEY), 0)

    def test_without_any_key_the_way_is_free(self):
        self.kill()                             # an old save: Goo died long ago
        skull_key.clear(self.game.level)
        self.game._use_stairs("down")
        self.assertEqual(self.game.floor, 6)


class TestModels(unittest.TestCase):
    def test_three_different_keys_without_a_broken_face(self):
        meshes = [build_model(f"item_{key}") for key in ("floor_key", "diamond_key", "skull_key")]
        self.assertEqual(len({len(mesh.faces) for mesh in meshes}), 3)
        for mesh in meshes:
            self.assertGreater(len(mesh.faces), 200)
            self.assertTrue(0.45 < max(v[2] for v in mesh.vertices) < 0.60)
            self.assertTrue(all(0 <= i < len(mesh.vertices) for f in mesh.faces for i in f.indices))

    def test_the_viewer_shows_the_upgraded_looks(self):
        import pygame

        from helper.item_viewer import ItemViewer, has_looks, sprite_of
        viewer = ItemViewer()
        viewer.index = [e["key"] for e in viewer.entries].index("katana")
        viewer.draw(0.0)
        self.assertEqual(len(viewer.look_rects), 4)
        for rect, number in reversed(viewer.look_rects):
            viewer.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center))
            self.assertEqual(viewer.look, number)
            self.assertEqual(sprite_of(viewer.current, number), "item_katana" + (f"@{number}" if number else ""))
        viewer.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_3))
        self.assertEqual(viewer.look, 3)
        self.assertFalse(has_looks("epic_armor") or has_looks("skull_key"))
        viewer._select_category([name for name, _ in viewer.catalog].index("Kulcsok"))
        viewer.draw(0.0)
        self.assertEqual(viewer.look_rects, [])


class TestBladeEdge(unittest.TestCase):
    def test_curved_blades_lead_with_the_outer_side_of_their_curve(self):
        from game.data.items import WEAPONS
        from game.render3d.models import build_weapon_in_hand
        from game.render3d.weapon_pose import _TWIST, _TWIST_DEFAULT
        for key in ("katana", "wakizashi", "scimitar"):
            mesh = build_weapon_in_hand(key, WEAPONS[key].color)
            top = max(v[2] for v in mesh.vertices)
            tip = [v[0] for v in mesh.vertices if v[2] > top * 0.95]
            self.assertLess(sum(tip) / len(tip), 0.0, key)      # bends towards its spine, -x
            self.assertLess(_TWIST[key], 0.0, key)              # so +x is turned forward
        self.assertGreater(_TWIST_DEFAULT, 0.0)

    def test_the_wrist_turns_the_edge_into_every_cut(self):
        from game.render3d.hero_anim import blow
        from game.render3d.renderer3d import edge_roll
        from game.render3d.weapon_pose import off_hand_grip_z, weapon_family

        def roll(key, count):
            return edge_roll(key, off_hand_grip_z(key), blow(weapon_family(key), count, key))
        # A cut from the other side needs the other side of the wrist.
        self.assertLess(roll("katana", 0) * roll("katana", 1), 0.0)
        self.assertNotEqual(roll("battle_axe", 1), 0.0)
        for key in ("club", "war_hammer", "spear", "bow"):
            self.assertEqual(roll(key, 0), 0.0, key)


if __name__ == "__main__":
    unittest.main()
