"""The elite succubus: her whip in every blow, her reach, her place in the halls."""

import unittest

import numpy as np

from game.config import TILE
from game.data.bestiary import TEMPLATES, make_monster
from game.data.spd_parity import spawn_weights_for_depth
from game.render3d import mob_moves
from game.render3d.lash import LINKS, settle
from game.render3d.mob_models import MOB_BUILDERS
from game.render3d.mob_rig import transforms
from game.render3d.renderer3d import _mesh_arrays
from tests.test_succubus_console import fresh_engine

WINDUP, TOTAL = 0.42, 0.82


class TestTheWhip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh = MOB_BUILDERS["elite_succubus"]((232, 104, 168))
        cls.rig, cls.arrays = cls.mesh.rig, _mesh_arrays(cls.mesh)
        cls.names = np.array([cls.rig.names[i] for i in cls.rig.owner])

    def blow(self, count, moment):
        rest = mob_moves.stance(self.rig, 0.3, False)
        time = moment * WINDUP if moment <= 1 else WINDUP + (moment - 1) * (TOTAL - WINDUP)
        return mob_moves.striking(self.rig, rest, time, WINDUP, TOTAL, count)

    def tip(self, pose):
        return mob_moves.bend(self.rig, pose, self.arrays)[0][self.names == f"lash{LINKS - 1}"].mean(axis=0)

    def test_every_attack_has_its_own_lash_and_reaches_the_hero(self):
        self.assertEqual(len(set(self.rig.attacks)), 4)
        paths = []
        for count, name in enumerate(self.rig.attacks):
            with self.subTest(attack=name):
                hit = self.tip(self.blow(count, 1.0))
                self.assertGreater(hit[1], 1.7)             # in front of her
                self.assertLess(abs(hit[0]), 0.5)
                paths.append(np.array([self.tip(self.blow(count, t)) for t in (.7, .9, 1.3)]))
        for i, one in enumerate(paths):
            for other in paths[i + 1:]:
                self.assertGreater(np.abs(one - other).max(), 0.5)

    def test_the_whip_stays_whole_in_her_hand_and_above_the_floor(self):
        rig, whip = self.rig, self.rig.options["lash"]
        thong = np.char.startswith(self.names.astype(str), "lash")
        for count in range(4):
            for step in range(21):
                pose = self.blow(count, step / 10)
                verts = mob_moves.bend(rig, pose, self.arrays)[0]
                self.assertGreater(verts[thong][:, 2].min(), -0.01)
                turns, moves = transforms(rig, settle(rig, pose))

                def at(bone, place):
                    i = rig.index[bone]
                    return turns[i] @ np.array(place) + moves[i]
                np.testing.assert_allclose(at("foreR", whip["hand"]), at("lash0", whip["hand"]), atol=1e-6)
                for i in range(LINKS - 1):
                    joint = rig.pivots[rig.index[f"lash{i + 1}"]]
                    if at(f"lash{i + 1}", joint)[2] > 0.03:
                        np.testing.assert_allclose(at(f"lash{i}", joint), at(f"lash{i + 1}", joint), atol=1e-6)


class TestTheFight(unittest.TestCase):
    def test_she_strikes_from_two_tiles_and_takes_turns_with_her_blows(self):
        level, player, engine = fresh_engine()
        player.max_hp = player.hp = 10 ** 6
        she = make_monster("elite_succubus", player.x + 1.9 * TILE, player.y, 22)
        she.provoked, she.blink_timer = True, 99.0
        level.entities.append(she)
        far, blows = [], set()
        for _ in range(int(9 / 0.05)):
            engine.update(0.05)
            player.statuses.clear_all()
            if getattr(she, "attack_anim_elapsed", -1.0) >= 0.0:
                far.append(she.distance_tiles(player))
                blows.add(int(she.attack_anim_count) % 4)
        self.assertLess(player.hp, player.max_hp)
        self.assertGreater(max(far), 1.6)
        self.assertGreaterEqual(len(blows), 3)

    def test_her_blows_hurt_more_and_two_in_three_bleed(self):
        dealt, bled, blows = {}, 0, 900
        for key in ("succubus", "elite_succubus"):
            _level, player, engine = fresh_engine()
            player.max_hp = player.hp = 10 ** 7
            she = make_monster(key, player.x + TILE, player.y, 1)
            hits = []
            for _ in range(blows):
                before = player.hp
                player.statuses.clear_all()
                engine._melee_attack(she, player, she.attack)
                if player.hp < before:
                    hits.append(before - player.hp)
                    bled += key == "elite_succubus" and player.statuses.has("bleed")
            dealt[key] = sum(hits) / len(hits)
            count = len(hits)
        self.assertAlmostEqual(dealt["elite_succubus"] / dealt["succubus"], 1.25, delta=0.12)
        self.assertAlmostEqual(bled / count, 0.67, delta=0.08)

    def test_she_blinks_like_her_sisters(self):
        level, player, engine = fresh_engine()
        she = make_monster("elite_succubus", player.x + 4 * TILE, player.y, 22)
        level.entities.append(she)
        engine.update(0.05)
        self.assertLessEqual(she.distance_tiles(player), 2.0)
        self.assertGreater(she.blink_timer, 9.0)

    def test_her_charm_lasts_fifteen_seconds(self):
        for key, seconds in (("succubus", 10.0), ("elite_succubus", 15.0)):
            level, player, engine = fresh_engine()
            she = make_monster(key, player.x + TILE, player.y, 22)
            level.entities.append(she)
            engine._charm_hero(she, player)
            self.assertEqual(she.charm_timer, seconds)
            self.assertAlmostEqual(player.statuses.get("charm").duration, seconds)
            player.attack_cooldown = 0.0
            self.assertFalse(engine.player_attack(she))


class TestHerPlace(unittest.TestCase):
    def test_stronger_and_rarer_than_a_succubus(self):
        elite, plain = TEMPLATES["elite_succubus"], TEMPLATES["succubus"]
        self.assertEqual(elite.name, "Elit Succubus")
        self.assertEqual(make_monster("elite_succubus", 0, 0, 22, elite=True).name, "Elit Succubus")
        self.assertEqual(elite.hp, plain.hp * 1.5)
        self.assertEqual(elite.dice, plain.dice)
        self.assertAlmostEqual(elite.damage_scale / plain.damage_scale, 1.25)
        self.assertGreater(elite.reach, plain.reach)
        self.assertGreater(elite.xp, plain.xp)
        for depth in range(1, 27):
            weights = spawn_weights_for_depth(depth)
            self.assertEqual("elite_succubus" in weights, 21 <= depth <= 25)
            if depth in range(21, 26):
                self.assertAlmostEqual(weights["elite_succubus"] / sum(weights.values()), 0.01, places=6)


if __name__ == "__main__":
    unittest.main()
