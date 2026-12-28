"""Gold and diamond chests, their mimics, the well of wisdom, the gnoll soldier."""

import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.world import Chest, make_trap  # noqa: E402
from game.data.bestiary import make_mimic, make_monster  # noqa: E402
from game.data.items import (  # noqa: E402
    is_cursed, item_display_name, item_is_equipment, split_upgrade,
)
from game.data.spd_parity import GOLDEN_MIMIC_CHANCE  # noqa: E402
from game.data.wands import is_wand  # noqa: E402
from game.data.zones import zone_for  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d import enemy_anim  # noqa: E402
from game.render3d.chest_models import BUILDERS, chest_model  # noqa: E402
from game.render3d.models import build_model, model_for_entity  # noqa: E402

KINDS = ({}, {"locked": True}, {"diamond_locked": True})


def new_game(floor=7):
    game = Game(seed=11)
    game.start_new_game("harcos", seed=11)
    game.load_floor(floor, intro=False)
    game.show_covers = False
    return game


class TestChestModels(unittest.TestCase):
    def test_every_state_has_its_own_model(self):
        names = {chest_model(Chest(x=0, y=0, **kind, **state)) for kind in KINDS
                 for state in ({}, {"opened": True}, {"mimic": True})}
        self.assertEqual(len(names), 9)
        shapes = {name: (len(build_model(name).faces), build_model(name).bounds())
                  for name in names}
        self.assertEqual(len(set(map(str, shapes.values()))), 9)
        self.assertTrue(set(BUILDERS) <= names)

    def test_a_golden_mimic_in_a_plain_spot_poses_as_a_gold_chest(self):
        chest = Chest(x=0, y=0, mimic=True, golden_mimic=True)
        self.assertEqual(chest_model(chest), "mimic_chest_gold")

    def test_chests_fit_their_tile(self):
        for name in ("chest_locked", "chest_diamond", "mimic_chest_gold",
                     "mimic_chest_diamond"):
            width, depth, height = build_model(name).bounds()
            self.assertLess(max(width, depth), 0.95, name)
            self.assertLess(height, 0.85, name)


class TestMimics(unittest.TestCase):
    def test_each_rank_is_tougher(self):
        for floor in (2, 12, 25):
            plain, gold, diamond = (make_mimic(0, 0, floor, rank) for rank in range(3))
            self.assertAlmostEqual(gold.max_hp / plain.max_hp, 1.5, delta=0.02)
            self.assertAlmostEqual(diamond.max_hp / plain.max_hp, 2.0, delta=0.02)
            bonus = [m.attack.dice.bonus for m in (plain, gold, diamond)]
            self.assertTrue(bonus[0] < bonus[1] < bonus[2], bonus)
            self.assertTrue(plain.flat_dr < gold.flat_dr < diamond.flat_dr)
            self.assertEqual(len({m.sprite for m in (plain, gold, diamond)}), 3)
            self.assertEqual({m.template_key for m in (plain, gold, diamond)}, {"mimic"})

    def test_loot_gets_better_with_the_rank(self):
        game = new_game()
        for rank, kind in enumerate(KINDS):
            chest = Chest(x=game.player.x + TILE, y=game.player.y, gold=50, mimic=True,
                          golden_mimic=rank > 0, loot=["sword!curse2?a1", "upgrade_scroll"],
                          generated=True, **kind)
            game._spawn_mimic(chest)
            mimic = game.level.entities[-1]
            gear = [key for key in mimic.mimic_loot if item_is_equipment(key)]
            self.assertNotIn("upgrade_scroll", mimic.mimic_loot)
            self.assertEqual(len(gear), 2)
            if rank:
                self.assertFalse(any(is_cursed(key) for key in gear), gear)
                self.assertIn("sword+1?a1", gear)
                self.assertGreaterEqual(split_upgrade(gear[1])[1], rank)
                self.assertLessEqual(split_upgrade(gear[1])[1], rank + 1)
            self.assertEqual(any(map(is_wand, mimic.mimic_loot)), rank == 2)
            self.assertEqual("experience" in mimic.mimic_loot, rank == 2)
            self.assertGreaterEqual(mimic.gold, 50 * (2 + rank))

    def test_sealed_chests_really_hide_mimics(self):
        sealed = mimics = 0
        for seed in range(6):
            generator = DungeonGenerator(seed)
            for floor in range(2, 25):
                for chest in generator.generate(floor).chests:
                    if chest.locked or chest.diamond_locked:
                        sealed += 1
                        mimics += chest.mimic
        self.assertGreater(sealed, 60)
        self.assertGreater(mimics, 0)
        self.assertAlmostEqual(mimics / sealed, GOLDEN_MIMIC_CHANCE, delta=0.09)

    def test_lid_and_body_move_apart_for_every_rank(self):
        for sprite in ("mimic", "mimic_gold", "mimic_diamond"):
            self.assertEqual(enemy_anim.RIGS[sprite]["style"], "chomp")


class TestWisdomWell(unittest.TestCase):
    def test_it_identifies_everything_and_shows_the_secrets(self):
        game = new_game()
        level, player = game.level, game.player
        for key in ("sword+2!curse1?w1", "haste", "lullaby"):
            player.add_item(key)
        trap = make_trap("alarm", player.x + 9 * TILE, player.y)
        level.traps.append(trap)
        level.well, level.well_kind, level.well_used = (player.x, player.y), "wisdom", False
        player.hp = 5
        game._update_well()
        self.assertTrue(level.well_used)
        self.assertEqual(player.hp, 5)              # this one does not heal
        self.assertTrue(player.knows_item("haste") and player.knows_item("lullaby"))
        self.assertEqual(item_display_name("sword+2!curse1?w1", player),
                         "Kard (átkozott -1) +2")
        self.assertTrue(trap.revealed)
        self.assertFalse(level.secret_doors)
        marks = [fx for fx in game.engine.fx if fx["kind"] == "question"]
        self.assertEqual(len(marks), 1)
        self.assertIs(marks[0]["target"], player)
        self.assertTrue(3.0 <= marks[0]["life"] <= 4.0)

    def test_the_blue_water_seeps_away_in_five_seconds(self):
        game = new_game()
        level, player, renderer = game.level, game.player, game.renderer
        level.entities[:] = [player]
        level.well, level.well_kind, level.well_used = (player.x, player.y), "wisdom", False
        renderer._ensure_static(level)
        tile = int(player.x // TILE), int(player.y // TILE)

        def water():
            faces = [f for f in renderer._static_faces_by_tile[tile] if f.kind == "well"
                     and f.color[2] > 1.5 * f.color[0]]
            return faces[0].center[2] if faces else None

        self.assertAlmostEqual(water(), 0.20, places=2)
        game._update_well()
        heights = []
        for _ in range(5):
            for _ in range(11):
                level.update_environment(0.1, game.engine)
            game.draw()
            heights.append(water())
        self.assertEqual(level.well_fill, 0.0)
        self.assertIsNone(heights[-1])                  # dry
        self.assertEqual(heights[:-1], sorted(heights[:-1], reverse=True))
        self.assertLess(heights[-2], 0.08)
        self.assertTrue(any(f.kind == "well" for f in renderer._static_faces_by_tile[tile]))

    def test_a_used_well_is_dry_after_loading(self):
        game = new_game()
        level = game.level
        level.well, level.well_kind, level.well_used = (99.0, 99.0), "wisdom", True
        state = level.snapshot_state()
        level.well_fill = 1.0
        level.apply_state(state)
        self.assertEqual(level.well_fill, 0.0)

    def test_both_wells_are_rare_and_equally_so(self):
        found = {"heal": 0, "wisdom": 0}
        generator = DungeonGenerator(1)
        base = generator.generate(3)
        start = base.rooms[0]
        for index in range(6000):
            base.well, base.seed = None, index
            generator._place_well(random.Random(index), base, start, None)
            if base.well is not None:
                found[base.well_kind] += 1
        for kind, count in found.items():
            self.assertTrue(0.012 <= count / 6000 <= 0.028, (kind, count))

    def test_the_kind_follows_from_the_seed(self):
        for seed in range(8):
            a, b = (DungeonGenerator(seed).generate(7) for _ in range(2))
            self.assertEqual((a.well, a.well_kind), (b.well, b.well_kind))


class TestGnollEyes(unittest.TestCase):
    @staticmethod
    def eyes(key, **state):
        monster = make_monster(key, 0, 0, 12)
        for name, value in state.items():
            setattr(monster, name, value)
        mesh, _scale = model_for_entity(monster)
        return {face.color for face in mesh.faces if face.glow}, mesh

    def test_scout_black_shaman_and_brutes_red(self):
        glowing, mesh = self.eyes("gnoll")
        self.assertFalse(glowing)
        self.assertTrue(any(max(face.color) < 24 for face in mesh.faces))
        self.assertFalse(any(face.color[:2] == (242, 206) for face in mesh.faces))
        for key in ("gnoll_shaman", "gnoll_brute", "armored_brute"):
            glowing, _mesh = self.eyes(key)
            self.assertTrue(glowing, key)
            for r, g, b in glowing:
                self.assertTrue(r > 3 * g and r > 3 * b, (key, (r, g, b)))

    def test_risen_brutes_look_with_white_eyes(self):
        for key in ("gnoll_brute", "armored_brute"):
            glowing, _mesh = self.eyes(key, raging=True)
            self.assertTrue(glowing, key)
            for color in glowing:
                self.assertLess(max(color) - min(color), 12, (key, color))


class TestGnollSoldier(unittest.TestCase):
    def test_rare_in_the_caves(self):
        table = dict(zone_for(12).monsters)
        self.assertLess(table["armored_brute"] / sum(table.values()), 0.04)

    def test_model_wears_red_with_boots_and_carries_spear_and_shield(self):
        mesh = build_model("armored_brute", (140, 128, 112))
        red = [f for f in mesh.faces if f.color[0] > 90 and f.color[0] > 3 * f.color[1]]
        self.assertGreater(len(red), 60)
        records = [(f.indices, (0, 0, 1), (0, 0, 0), f.color, f.glow) for f in mesh.faces]
        bones = enemy_anim._Skeleton("armored_brute", mesh, records, 0.0).bones
        self.assertTrue({"weapon", "arm+", "arm-", "head", "leg+", "leg-"} <= set(bones), bones)
        self.assertLess(len(mesh.faces), 1600)


if __name__ == "__main__":
    unittest.main()
