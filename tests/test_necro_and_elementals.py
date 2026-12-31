"""Focused tests for the necromancer, the elementals and the new statuses."""

import math
import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402


def make_engine(floor=7, seed=11):
    level = DungeonGenerator(seed=seed).generate(floor)
    player = Player(level.start[0], level.start[1], "harcos")
    engine = CombatEngine(level, player, CombatLog(), seed=seed * 100 + floor)
    return level, player, engine


class TestNecromancer(unittest.TestCase):
    def test_it_never_strikes_the_hero_and_raises_one_grey_skeleton(self):
        level, player, engine = make_engine()
        spot = level.snap_to_floor(player.x + 3 * TILE, player.y, 8) or (player.x, player.y)
        necro = make_monster("necromancer", spot[0], spot[1], 7)
        level.entities = [player, necro]
        hp_before = player.hp
        for _ in range(100):                       # five seconds
            engine.update(0.05)
        self.assertEqual(player.hp, hp_before)
        skeletons = [e for e in level.entities
                     if getattr(e, "template_key", "") == "bone_skeleton"]
        self.assertEqual(len(skeletons), 1)
        ordinary = make_monster("skeleton", 0.0, 0.0, 7).max_hp
        self.assertEqual(skeletons[0].max_hp, int(ordinary * 1.25))
        self.assertLessEqual(math.hypot(skeletons[0].x - necro.x,
                                        skeletons[0].y - necro.y), 4.2 * TILE)
        # While it lives, no second summon starts.
        for _ in range(100):
            engine.update(0.05)
        self.assertEqual(len([e for e in level.entities
                              if getattr(e, "template_key", "") == "bone_skeleton"]), 1)

    def test_the_purple_ray_heals_five_to_ten_every_one_and_a_half_seconds(self):
        level, player, engine = make_engine()
        spot = level.snap_to_floor(player.x + 3 * TILE, player.y, 8) or (player.x, player.y)
        necro = make_monster("necromancer", spot[0], spot[1], 7)
        level.entities = [player, necro]
        skeleton = engine.spawn_monster("bone_skeleton", spot[0] + TILE, spot[1])
        necro.summoned_skeleton = skeleton
        skeleton.x, skeleton.y = engine._summon_spot(necro)
        skeleton.hp = 1
        for _ in range(31):                        # 1.55 seconds: one ray fires
            engine.update(0.05)
        self.assertGreaterEqual(skeleton.hp, 6)
        self.assertLessEqual(skeleton.hp, 11)
        self.assertTrue(engine.heal_beams)
        for _ in range(10):                        # the ray fades on its own
            engine.update(0.05)
        self.assertEqual(engine.heal_beams, [])

    def test_a_strayed_skeleton_is_recalled_not_healed_from_afar(self):
        level, player, engine = make_engine()
        spot = level.snap_to_floor(player.x + 3 * TILE, player.y, 8) or (player.x, player.y)
        necro = make_monster("necromancer", spot[0], spot[1], 7)
        level.entities = [player, necro]
        skeleton = engine.spawn_monster("bone_skeleton", spot[0], spot[1])
        necro.summoned_skeleton = skeleton
        skeleton.hp = 1
        far = max(((tx, ty) for ty in range(level.h) for tx in range(level.w)
                   if level.can_stand((tx + 0.5) * TILE, (ty + 0.5) * TILE, 11)),
                  key=lambda t: math.hypot(t[0] * TILE - necro.x, t[1] * TILE - necro.y))
        skeleton.x, skeleton.y = (far[0] + 0.5) * TILE, (far[1] + 0.5) * TILE
        necro.heal_timer = 1.5
        engine.update(0.05)
        self.assertEqual(skeleton.hp, 1)
        self.assertEqual(engine.heal_beams, [])
        self.assertLessEqual(necro.distance_tiles(skeleton), 4.2)

    def test_the_skeleton_falls_with_its_necromancer(self):
        level, player, engine = make_engine()
        spot = level.snap_to_floor(player.x + 3 * TILE, player.y, 8) or (player.x, player.y)
        necro = make_monster("necromancer", spot[0], spot[1], 7)
        level.entities = [player, necro]
        skeleton = engine.spawn_monster("bone_skeleton", spot[0], spot[1])
        necro.summoned_skeleton = skeleton
        engine.apply_damage(necro, 999, "physical", player)
        self.assertFalse(skeleton.alive)

    def test_killing_it_during_the_cast_stops_the_summon(self):
        level, player, engine = make_engine()
        spot = level.snap_to_floor(player.x + 3 * TILE, player.y, 8) or (player.x, player.y)
        necro = make_monster("necromancer", spot[0], spot[1], 7)
        level.entities = [player, necro]
        engine.update(0.05)
        self.assertIsNotNone(necro.summon_cast)
        engine.apply_damage(necro, 999, "physical", player)
        for _ in range(100):
            engine.update(0.05)
        self.assertEqual([e for e in level.entities
                          if getattr(e, "template_key", "") == "bone_skeleton"], [])


class TestElementalMagic(unittest.TestCase):
    def _hit(self, engine, key):
        source = make_monster(key, 0.0, 0.0, 18)
        return SimpleNamespace(source=source)

    def test_fire_elemental_burns_the_hero(self):
        level, player, engine = make_engine(18)
        hit = self._hit(engine, "elemental_fire")
        for _ in range(40):
            engine._elemental_hit(hit, player)
            if player.statuses.has("burn"):
                break
        self.assertTrue(player.statuses.has("burn"))
        self.assertAlmostEqual(player.statuses.get("burn").duration, 5.0, delta=0.01)

    def test_shock_blindness_does_not_stack(self):
        level, player, engine = make_engine(18)
        hit = self._hit(engine, "elemental_shock")
        engine._elemental_hit(hit, player)
        first = player.statuses.get("blind").remaining
        for _ in range(10):
            engine._elemental_hit(hit, player)
        self.assertEqual(sum(1 for e in player.statuses.effects.values()
                             if e.key == "blind"), 1)
        self.assertAlmostEqual(player.statuses.get("blind").remaining, first, delta=0.01)

    def test_frost_freezes_the_hero_and_any_new_blow_shatters_the_ice(self):
        level, player, engine = make_engine(18)
        self.assertEqual(engine._elemental_hit(self._hit(engine, "elemental_frost"),
                                               player), None)
        # First he goes numb, then the ice closes, never for more than 5 s.
        self.assertTrue(player.statuses.has("chill"))
        self.assertFalse(player.statuses.has("freeze"))
        level.entities, level.traps = [player], []
        for _ in range(42):
            engine.update(0.05)
        self.assertFalse(player.statuses.has("chill"))
        self.assertTrue(player.statuses.has("freeze"))
        self.assertLessEqual(player.statuses.get("freeze").remaining, 5.0)
        engine.apply_damage(player, 1, "physical", None)
        self.assertFalse(player.statuses.has("freeze"))
        # A thawed hero can act before the cold may take him again.
        engine._elemental_hit(self._hit(engine, "elemental_frost"), player)
        self.assertFalse(player.statuses.has("chill"))

    def test_blind_narrows_the_hero_view_to_a_fifth(self):
        level, player, engine = make_engine(3)
        level.entities = [player]
        engine.update(0.05)
        normal = len(level.visible)
        player.statuses.add(make_effect("blind", duration=6.0))
        engine.update(0.05)
        self.assertLess(len(level.visible), normal)
        self.assertLessEqual(len(level.visible), 13)


class TestRareVariantsAndBottle(unittest.TestCase):
    def test_a_rare_variant_always_carries_its_fixed_drop(self):
        import random
        from game.data.bestiary import RARE_VARIANTS, maybe_rare_variant
        rng = random.Random(3)
        found = None
        for _ in range(600):
            monster = make_monster("rat", 0.0, 0.0, 4)
            before = monster.max_hp
            maybe_rare_variant(monster, rng)
            if getattr(monster, "rare_variant", False):
                found = monster
                self.assertGreater(monster.max_hp, before)
                break
        self.assertIsNotNone(found)
        self.assertEqual(found.loot, [RARE_VARIANTS["rat"].drop])
        self.assertEqual(found.name, RARE_VARIANTS["rat"].name)

    def test_the_levitation_draught_is_a_bottle(self):
        from game.render3d.models import build_model
        potion = build_model("item_heal_potion")
        levitation = build_model("item_levitation")
        def size(mesh):
            xs = [v[0] for v in mesh.vertices]
            zs = [v[2] for v in mesh.vertices]
            return max(xs) - min(xs), max(zs) - min(zs)
        self.assertAlmostEqual(size(levitation)[0], size(potion)[0], delta=0.08)
        self.assertAlmostEqual(size(levitation)[1], size(potion)[1], delta=0.10)
        self.assertGreaterEqual(len(levitation.faces), 30)


if __name__ == "__main__":
    unittest.main()
