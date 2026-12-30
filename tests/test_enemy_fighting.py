"""Enemies fight as their kind does: own tiles, own tricks, own deaths."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np

from game.config import TILE
from game.core import mob_brain
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.player import Player
from game.core.status import charmed
from game.data.bestiary import TEMPLATES, make_monster
from game.data.items import WEAPONS
from game.render3d import mob_moves
from game.render3d.mob_models import MOB_BUILDERS, build_far
from game.render3d.renderer3d import _mesh_arrays
from game.render3d.smooth_weapons import SMOOTH
from tests.rig_checks import loose_joints
from tests.test_class_talents import open_level


class Arena:
    """One hero in the middle of an open floor, enemies around."""

    def __init__(self, *keys, gap=3.0, seed=4):
        self.level = open_level()
        self.hero = Player(20.5 * TILE, 16.5 * TILE, "harcos")
        self.hero.max_hp = self.hero.hp = 10 ** 6
        self.engine = CombatEngine(self.level, self.hero, CombatLog(), seed=seed)
        self.mobs = []
        for i, key in enumerate(keys):
            a = i * 2.4
            mob = make_monster(key, self.hero.x + math.cos(a) * (gap + i * .3) * TILE,
                               self.hero.y + math.sin(a) * (gap + i * .3) * TILE, 10)
            mob.max_hp = mob.hp = 9999
            mob.uid, mob.provoked = i + 1, True
            self.level.entities.append(mob)
            self.mobs.append(mob)

    def run(self, seconds, each=None, dt=1 / 30):
        for i in range(int(seconds / dt)):
            self.engine.update(dt)
            self.hero.statuses.clear_all()
            if each:
                each(i * dt)


class TestTheFight(unittest.TestCase):
    def test_a_crowd_takes_separate_places_and_faces_the_hero(self):
        arena = Arena(*["ghoul_dwarf"] * 6)
        gaps, turned = [], []

        def look(now):
            if now < 5.0:
                return
            for i, mob in enumerate(arena.mobs):
                gaps.extend(mob.distance_tiles(other) for other in arena.mobs[i + 1:])
                if mob.distance_tiles(arena.hero) < 2.0:
                    dx, dy = arena.hero.x - mob.x, arena.hero.y - mob.y
                    turned.append((mob.facing[0] * dx + mob.facing[1] * dy)
                                  / max(1e-6, math.hypot(*mob.facing) * math.hypot(dx, dy)))
        arena.run(9.0, look)
        self.assertGreater(min(gaps), 0.6)
        self.assertGreater(len(turned), 300)
        self.assertGreater(min(turned), 0.5)

    def test_a_scorpion_shoots_from_afar_and_backs_away(self):
        arena = Arena("scorpio", gap=2.0)
        arena.run(8.0)
        self.assertGreater(arena.mobs[0].distance_tiles(arena.hero), 3.0)
        self.assertLess(arena.hero.hp, arena.hero.max_hp)

    def test_a_thief_runs_and_his_loot_is_never_lost(self):
        arena = Arena("crazy_thief", gap=1.2)
        thief, hero, level = arena.mobs[0], arena.hero, arena.level
        hero.inventory["healing_potion"] = 1
        for _ in range(40):
            if getattr(thief, "stolen", None):
                break
            mob_brain._steal(arena.engine, thief, hero, "crazy_thief")
        stolen = thief.stolen
        self.assertTrue(stolen)
        worn = {hero.weapon_key, hero.armor_key}
        self.assertNotIn(stolen, worn)
        before = len(level.items)
        with mob_brain.loot_on_the_floor(level):
            self.assertIn(stolen, [item.key for item in level.items])
        self.assertEqual(len(level.items), before)
        start = thief.distance_tiles(hero)
        arena.run(2.0)
        self.assertGreater(thief.distance_tiles(hero), start)
        arena.engine.apply_damage(thief, 10 ** 6, "physical", hero)
        self.assertIn(stolen, [item.key for item in level.items])

    def test_slimes_swallow_heavy_blows(self):
        slime, rat = Arena("slime").mobs[0], Arena("rat").mobs[0]
        self.assertEqual(mob_brain.soak(slime, 4), 4)
        self.assertLess(mob_brain.soak(slime, 40), 14)
        self.assertEqual(mob_brain.soak(rat, 40), 40)

    def test_every_kind_can_fight_and_die(self):
        for key in TEMPLATES:
            with self.subTest(key=key):
                arena = Arena(key, gap=1.5)
                arena.run(2.0)
                mob = arena.mobs[0]
                getattr(mob, "traits", set()).discard("revive")
                for _ in range(4):
                    if mob.alive:
                        mob.statuses.clear_all()
                        arena.engine.apply_damage(mob, 10 ** 7, "physical", arena.hero)
                self.assertFalse(mob.alive)
                self.assertTrue(any(f.entity is mob for f in arena.engine.fallen))
                arena.run(6.0, dt=1 / 20)
                self.assertFalse(any(f.entity is mob for f in arena.engine.fallen))


class TestTheModels(unittest.TestCase):
    def test_every_new_model_has_two_attacks_a_walk_and_a_death(self):
        for sprite, build in MOB_BUILDERS.items():
            with self.subTest(sprite=sprite):
                mesh = build((150, 120, 90))
                rig, arrays = mesh.rig, _mesh_arrays(mesh)
                self.assertGreaterEqual(len(set(rig.attacks) | set(rig.ranged)), 2)
                rest = mob_moves.stance(rig, 0.3, False)
                still = mob_moves.bend(rig, rest, arrays)[0]
                walk = mob_moves.bend(rig, mob_moves.stance(rig, 0.45, True), arrays)[0]
                self.assertGreater(np.abs(walk - still).max(), 0.005)
                peaks = []
                for count in range(len(rig.attacks)):
                    pose = mob_moves.striking(rig, rest, 0.3, 0.3, 0.6, count)
                    peaks.append(mob_moves.bend(rig, pose, arrays)[0])
                    self.assertTrue(np.isfinite(peaks[-1]).all())
                    self.assertGreater(np.abs(peaks[-1] - still).max(), 0.03)
                if len(peaks) > 1:
                    self.assertGreater(np.abs(peaks[0] - peaks[1]).max(), 0.03)
                first, last = mob_moves.dying(rig, 0.0), mob_moves.dying(rig, 1.0)
                self.assertIn(rig.death, mob_moves.DEATHS)
                self.assertNotEqual((first.pose, first.flat, first.fade), (last.pose, last.flat, last.fade))

    def test_every_limb_hangs_on_its_body(self):
        for sprite, build in MOB_BUILDERS.items():
            with self.subTest(sprite=sprite):
                self.assertEqual(loose_joints(build((150, 120, 90))), [])

    def test_the_far_copy_is_lighter_and_moves_alike(self):
        for sprite, build in MOB_BUILDERS.items():
            with self.subTest(sprite=sprite):
                near, far = build((150, 120, 90)), build_far(sprite, (150, 120, 90))
                self.assertLess(len(far.faces), len(near.faces))
                self.assertLessEqual(set(far.rig.names), set(near.rig.names))      # fewer flames, no odd joints
                self.assertEqual(far.rig.attacks, near.rig.attacks)


class TestTheWeapons(unittest.TestCase):
    def test_blades_end_in_a_point_and_have_no_steps(self):
        for key in ("worn_shortsword", "dagger", "shortsword", "sword", "bastard_sword", "longsword",
                    "broadsword", "greatsword", "rapier", "dirk", "throwing_knife", "kunai"):
            with self.subTest(key=key):
                verts = SMOOTH[key]().vertices
                top = max(v[2] for v in verts)
                self.assertLess(max(abs(v[0]) for v in verts if v[2] > top - 0.002), 0.004)
                # Over the last tenth the edge only ever draws in.
                rows = {}
                for x, _y, z in verts:
                    if z > top * 0.9:
                        rows[round(z, 4)] = max(rows.get(round(z, 4), 0.0), abs(x))
                widths = [rows[z] for z in sorted(rows)]
                self.assertEqual(widths, sorted(widths, reverse=True))

    def test_every_smooth_weapon_is_in_use(self):
        from game.render3d.models import build_model
        for key, recipe in SMOOTH.items():
            with self.subTest(key=key):
                self.assertIn(key, WEAPONS)
                self.assertEqual(len(build_model("item_" + key, WEAPONS[key].color).faces), len(recipe().faces))


class TestCharm(unittest.TestCase):
    def test_hearts_and_the_portrait_show_it(self):
        import pygame
        from game.game import Game
        game = Game(seed=3)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=3)
        game.transition = None
        surface = pygame.Surface((game.renderer.camera.view_w, game.renderer.camera.view_h))

        def pinks():
            game.renderer.draw(surface, game.level, game.engine, game.player)
            rgb = pygame.surfarray.array3d(surface).astype(int)
            return int(((rgb[..., 0] > 200) & (rgb[..., 1] < 140) & (rgb[..., 2] > 110)).sum())
        before = pinks()
        game.player.statuses.add(charmed(5.0))
        self.assertGreater(pinks(), before + 40)


if __name__ == "__main__":
    unittest.main()
