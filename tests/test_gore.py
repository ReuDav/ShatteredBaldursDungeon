"""Blows far beyond what was left tear an enemy apart; Kai makes the rest run."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np

from game.config import TILE
from game.core import gore
from game.core.status import make_effect
from game.core.world import CHASM, WALL
from game.data.bestiary import TEMPLATES, make_monster
from game.game import Game
from game.render3d.gore_fx import Heap
from tests.test_grass_surprise_doors import at, scene


class TestWhen(unittest.TestCase):
    def kill(self, key="crab", left=10, amount=15, crit=True, kai=False, source="hero", kind="physical"):
        _level, hero, foe, engine = scene(key=key, gap=1)
        if kai:
            hero.statuses.add(make_effect("kai", duration=10.0))
        foe.hp = left
        engine.apply_damage(foe, amount, kind, hero if source == "hero" else None, crit=crit, perfect=kai)
        return engine, foe

    def test_one_and_a_half_times_what_was_left(self):
        for left, amount, crit, bursts in ((10, 15, True, 1), (10, 14, True, 0), (10, 90, False, 0), (1, 2, True, 1)):
            engine, foe = self.kill(left=left, amount=amount + foe_armour(), crit=crit)
            self.assertFalse(foe.alive)
            self.assertEqual((len(engine.remains), len(engine.fallen)), (bursts, 1 - bursts), (left, amount, crit))

    def test_only_the_hero_does_it(self):
        engine, _foe = self.kill(amount=99, source="fire")
        self.assertEqual(len(engine.remains), 0)

    def test_bosses_and_risers_stay_whole(self):
        engine, foe = self.kill(key="ghoul_warden", amount=900)
        self.assertEqual(len(engine.remains), 0)
        self.assertTrue(engine.level.corpses or not foe.alive)
        _level, hero, foe, engine = scene(gap=1)
        foe.hp, foe.is_boss = 5, True
        gore.judge(engine, foe, hero, 500, True)
        self.assertFalse(foe.burst)

    def test_a_real_critical_blow(self):
        _level, hero, foe, engine = scene(key="crab", gap=1)
        foe.hp = 1
        engine._melee_attack(hero, foe, hero.attack_style(), force_crit=True, bonus_damage=20, power=1.0)
        while foe.alive:
            engine._melee_attack(hero, foe, hero.attack_style(), force_crit=True, bonus_damage=20)
        self.assertEqual(len(engine.remains), 1)

    def test_what_it_is_made_of(self):
        for key, stuff in (("rat", "flesh"), ("skeleton", "bone"), ("golem", "stone"), ("elemental_fire", "spark")):
            if key in TEMPLATES or key == "rat":
                self.assertEqual(gore.stuff_of(make_monster(key, 0, 0, 3)), stuff, key)


def foe_armour():
    """Nothing is taken off here: ``apply_damage`` gets the final amount."""
    return 0


class TestKai(unittest.TestCase):
    def crowd(self):
        level, hero, foe, engine = scene(key="crab", gap=1)
        near, far = make_monster("goblin", *at(9, 8), 1), make_monster("goblin", *at(18, 8), 1)
        post = make_monster("goblin", *at(7, 10), 1)
        post.ai_kind = "stationary"
        boss = make_monster("goblin", *at(5, 9), 1)
        boss.is_boss = True
        for one in (near, far, post, boss):
            one.max_hp = one.hp = 500
        level.entities[:] = [foe, near, far, post, boss]
        foe.hp = 3
        return level, hero, foe, engine, near, far, post, boss

    def test_those_near_run_for_three_seconds(self):
        _level, hero, foe, engine, near, far, post, boss = self.crowd()
        hero.statuses.add(make_effect("kai", duration=20.0))
        hero.thac0 = -20
        while foe.alive:
            engine._melee_attack(hero, foe, hero.attack_style(), bonus_damage=10)
        self.assertEqual(len(engine.remains), 1)
        self.assertEqual([one.statuses.has("terror") for one in (near, far, post, boss)], [True, False, False, False])
        before, seen = near.distance_to(hero), 0.0
        for step in range(50):
            engine.update(0.05)
            if near.statuses.has("terror"):
                seen += 0.05
                self.assertIsNone(near.pending)
        self.assertGreater(near.distance_to(hero), before + 1.5 * TILE)
        for _ in range(20):
            engine.update(0.05)
            seen += 0.05 * near.statuses.has("terror")
        self.assertAlmostEqual(seen, gore.FEAR_SECONDS, delta=0.15)
        self.assertFalse(near.statuses.has("terror"))

    def test_without_kai_nobody_runs(self):
        _level, hero, foe, engine, near, *_rest = self.crowd()
        engine.apply_damage(foe, 50, "physical", hero, crit=True)
        self.assertEqual(len(engine.remains), 1)
        self.assertFalse(near.statuses.has("terror"))


class TestPieces(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=5)
        self.addCleanup(self.game.audio.shutdown)
        self.game.audio.muted = True
        self.game.start_new_game("harcos", seed=5)
        self.game.transition = self.game.popup = None
        self.game.draw()

    def heap(self, level, key="crab", stuff="flesh", push=(1.0, 0.0), where=(8, 8)):
        foe = make_monster(key, *at(*where), 2)
        arrays, _fade = self.game.renderer._fallen_piece(self.game.level, foe, 0.0) or (None, 0)
        return Heap(arrays, level, push, stuff, 7)

    def near(self):
        """A monster right beside the hero, where the camera can see it."""
        hero = self.game.player
        return hero.x / TILE, hero.y / TILE

    def test_they_fly_and_lie_still_on_the_floor(self):
        level, *_rest = scene()
        heap = self.heap(level)
        start, mid, end = heap.at(0.0), heap.at(0.25), heap.at(9.0)
        for verts, normals, centers, corners, counts, colors, glow in (start, mid, end):
            self.assertTrue(np.isfinite(verts).all())
            self.assertEqual(len({len(part) for part in (normals, centers, corners, counts, colors, glow)}), 1)
            self.assertLess(corners.max(), len(verts))
            self.assertGreater(verts[:, 2].min(), -0.01)
        spread = lambda shot: float(np.ptp(shot[0][:, 0]) + np.ptp(shot[0][:, 1]))
        self.assertGreater(spread(end), 2.5 * spread(start))
        self.assertGreater(mid[0][:, 2].max(), end[0][:, 2].max())
        self.assertLess(end[0][:, 2].max(), 0.75)
        self.assertIs(heap.at(12.0), heap.at(15.0))     # costs nothing any more
        red = (end[5][:, 0] > 2.0 * end[5][:, 1]).mean()
        self.assertGreater(red, 0.3)

    def test_walls_stop_them_and_chasms_swallow_them(self):
        level, *_rest = scene()
        for ty in range(level.h):
            level.tiles[ty][10] = WALL
        verts = self.heap(level).at(9.0)[0]
        self.assertLess(verts[:, 0].max(), 10.25)
        level, *_rest = scene()
        for ty in range(6, 18):
            for tx in range(9, 21):
                level.tiles[ty][tx] = CHASM
        heap = self.heap(level)
        self.assertTrue(heap.lost.any())
        _v, _n, centers, *_more = heap.at(9.0)
        self.assertLess(centers[:, 0].max(), 9.3)

    def test_bones_and_stones_do_not_bleed(self):
        level, *_rest = scene()
        for stuff in ("bone", "stone", "spark"):
            self.assertEqual(self.heap(level, stuff=stuff).stains, [])

    def test_every_creature_can_burst_on_screen(self):
        game = self.game
        hero, engine = game.player, game.engine
        for key in TEMPLATES:
            foe = make_monster(key, hero.x + 30, hero.y, 2)
            if getattr(foe, "inanimate", False):
                continue
            foe.burst = True
            gore.burst(engine, foe)
            for _ in range(2):
                gore.tick(engine, 0.2)
                game.draw()
            self.assertTrue(engine.remains[-1].pieces is not None, key)
        self.assertLessEqual(len(engine.remains), gore.MOST)
        gore.tick(engine, gore.LIE_SECONDS)
        self.assertEqual(engine.remains, [])
        self.assertTrue(math.isclose(gore.Remains(None, (1, 0), "flesh", 1, age=gore.LIE_SECONDS).fade, 0.0))


if __name__ == "__main__":
    unittest.main()
