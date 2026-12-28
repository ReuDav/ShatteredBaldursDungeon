"""Regression tests for the reported bug list (monsters, items, walls, Ankhs)."""
from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from tests.test_scroll_rage_mirror import fresh_engine  # noqa: E402


def _place(level, player, key, tiles=3, floor=12):
    monster = make_monster(key, player.x + tiles * TILE, player.y, floor)
    level.entities.append(monster)
    return monster


class TestBrutes(unittest.TestCase):
    def test_rage_revives_at_half_hp_and_drains_five_percent_a_second(self):
        for key, base in (("gnoll_brute", 1.0), ("armored_brute", 1.35)):
            with self.subTest(key=key):
                level, player, engine = fresh_engine()
                player.max_hp = player.hp = 10 ** 6
                brute = _place(level, player, key)
                self.assertAlmostEqual(brute.damage_scale, base)
                engine.apply_damage(brute, 9999, "physical", player)
                self.assertTrue(brute.alive)
                self.assertTrue(brute.raging)
                self.assertAlmostEqual(brute.hp, brute.max_hp * 0.5, delta=1)
                self.assertAlmostEqual(brute.damage_scale, base * 1.25)
                start = brute.hp
                for _ in range(40):
                    engine._update_raging_brutes(0.05)
                self.assertAlmostEqual(start - brute.hp, brute.max_hp * 0.10,
                                       delta=1.1)

    def test_only_the_heros_kill_pays_gold(self):
        for by_hero in (True, False):
            level, player, engine = fresh_engine()
            brute = _place(level, player, "gnoll_brute")
            engine.apply_damage(brute, 9999, "physical", player)
            gold = player.gold
            if by_hero:
                engine.apply_damage(brute, 9999, "physical", player)
            else:
                for _ in range(500):
                    engine._update_raging_brutes(0.05)
            self.assertFalse(brute.alive)
            if by_hero:
                self.assertTrue(100 <= player.gold - gold <= 400)
            else:
                self.assertEqual(player.gold, gold)

    def test_armored_brute_drops_unidentified_heavy_armor(self):
        level, player, engine = fresh_engine()
        brute = _place(level, player, "armored_brute")
        for _ in range(2):
            engine.apply_damage(brute, 9999, "physical", player)
        drops = [item for item in level.items
                 if item.key.split("!")[0].split("+")[0] in ("scale", "splint")]
        self.assertEqual(len(drops), 1)


class TestSwarm(unittest.TestCase):
    def _flies(self, level):
        return [e for e in level.entities if e.alive
                and getattr(e, "template_key", "") == "swarm_of_flies"]

    def test_physical_hit_splits_the_remaining_health(self):
        level, player, engine = fresh_engine()
        swarm = _place(level, player, "swarm_of_flies", floor=3)
        hp = swarm.hp
        dealt = engine.apply_damage(swarm, 2, "physical", player)
        flies = self._flies(level)
        self.assertGreater(len(flies), 1)
        self.assertLessEqual(sum(f.hp for f in flies), hp - dealt)

    def test_fire_does_not_split_it(self):
        level, player, engine = fresh_engine()
        swarm = _place(level, player, "swarm_of_flies", floor=3)
        engine.apply_damage(swarm, 2, "fire", player)
        self.assertEqual(len(self._flies(level)), 1)

    def test_only_the_last_one_drops_a_small_potion_half_the_time(self):
        drops = 0
        for seed in range(120):
            level, player, engine = fresh_engine(seed=seed)
            _place(level, player, "swarm_of_flies", floor=3)
            while flies := self._flies(level):
                self.assertFalse(level.items)
                engine.apply_damage(flies[0], 3, "physical", player)
                engine._cleanup()
            potions = [i for i in level.items if i.key == "small_heal"]
            drops += bool(potions)
        self.assertTrue(40 <= drops <= 80, drops)


class TestItems(unittest.TestCase):
    def test_haste_speeds_the_hero_up_even_while_slowed(self):
        _level, player, _engine = fresh_engine()
        base = player.speed_multiplier
        player.statuses.add(make_effect("slow"))
        slowed = player.speed_multiplier
        player.statuses.add(make_effect("haste"))
        self.assertLess(slowed, base)
        self.assertGreater(player.speed_multiplier, slowed)

    def test_terror_makes_enemies_flee(self):
        level, player, engine = fresh_engine()
        foe = _place(level, player, "goblin", 2, 1)
        foe.max_hp = foe.hp = 500
        player.inventory["terror"] = 1
        self.assertTrue(engine.use_item("terror"))
        before = foe.distance_tiles(player)
        for _ in range(20):
            engine.update(0.05)
        self.assertGreater(foe.distance_tiles(player), before)

    def test_invisible_hero_is_drawn_at_quarter_opacity(self):
        from game.render3d.renderer3d import HERO_INVISIBLE_ALPHA
        self.assertAlmostEqual(HERO_INVISIBLE_ALPHA / 255, 0.25, delta=0.005)

    def test_mirror_images_are_stronger_one_hp_copies(self):
        level, player, engine = fresh_engine()
        player.inventory["mirror_image"] = 1
        self.assertTrue(engine.use_item("mirror_image"))
        self.assertEqual(len(level.mirror_images), 2)
        for copy in level.mirror_images:
            self.assertEqual((copy.hp, copy.team), (1, player.team))
            self.assertAlmostEqual(copy.damage_scale, 1.25)
            self.assertAlmostEqual(copy.evade_multiplier, 1.25)


class TestAnkhs(unittest.TestCase):
    def test_a_second_ankh_is_not_blessed_by_the_first(self):
        _level, player, _engine = fresh_engine()
        player.inventory.pop("ankh", None)
        player.add_item("ankh")
        player.blessed_ankhs = 1
        player.add_item("ankh")
        self.assertEqual(player.item_count("ankh"), 2)
        self.assertEqual(player.blessed_ankhs, 1)
        self.assertFalse(player.ankhs_all_blessed)


class TestWallDecorations(unittest.TestCase):
    def test_every_wall_side_carries_at_most_one_decoration(self):
        from game.render3d import scenery
        from game.render3d.renderer3d import Renderer3D
        renderer = Renderer3D()
        ornaments = 0
        for floor in (2, 7, 12, 17, 22):
            level = DungeonGenerator(4242).generate(floor)
            fixed = scenery.wall_claims(level)
            renderer.reset_level()
            renderer._build_static(level)
            for tile, sides in renderer._scenery_walls.items():
                for side, items in sides.items():
                    ornaments += 1
                    self.assertEqual(len(items), 1, (floor, tile, side, items))
                    self.assertNotIn((tile, side), fixed, (floor, items))
        self.assertGreater(ornaments, 20)

    def test_the_prison_exit_gate_is_gone(self):
        from game.render3d.boss_decor_props import BOSS_DECOR_PROP_BUILDERS
        from game.render3d.renderer3d import Renderer3D
        self.assertFalse([k for k in BOSS_DECOR_PROP_BUILDERS if "prison_exit" in k])
        level = DungeonGenerator(4242).generate(10)
        renderer = Renderer3D()
        renderer.reset_level()
        kinds = {face.kind for face in renderer._build_static(level)}
        self.assertFalse([k for k in kinds if "exit_gate" in k])


if __name__ == "__main__":
    unittest.main()
