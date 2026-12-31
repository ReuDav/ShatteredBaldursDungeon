"""Common weapons change their look with the first three known upgrades."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.data.items import UNIQUE_LOOKS, WEAPONS, item_visual, weapon_look
from game.game import Game
from game.render3d.models import build_dressed_in_hand, build_model, build_weapon_in_hand

COMMON = [key for key in WEAPONS if key not in UNIQUE_LOOKS]


def _span(mesh, axis):
    values = [vertex[axis] for vertex in mesh.vertices]
    return min(values), max(values)


class TestLooks(unittest.TestCase):
    def test_every_common_weapon_has_four_different_looks(self):
        for key in COMMON:
            color = WEAPONS[key].color
            looks = [build_model(f"item_{key}" + (f"@{level}" if level else ""), color) for level in range(4)]
            painted = {tuple((face.indices, face.color) for face in mesh.faces) for mesh in looks}
            self.assertEqual(len(painted), 4, key)
            for mesh in looks[1:]:
                self.assertGreater(len(mesh.faces), len(looks[0].faces), key)
                self.assertLess(len(mesh.faces), len(looks[0].faces) + 520, key)

    def test_ornaments_stay_on_the_weapon(self):
        """Neither the grip nor the length may change much, on the ground or in hand."""
        for key in COMMON:
            color = WEAPONS[key].color
            for plain, dressed in ((build_model(f"item_{key}", color), build_model(f"item_{key}@3", color)),
                                   (build_weapon_in_hand(key, color), build_dressed_in_hand(key, 3, color))):
                size = max(_span(plain, axis)[1] - _span(plain, axis)[0] for axis in range(3))
                for axis in range(3):
                    old, new = _span(plain, axis), _span(dressed, axis)
                    self.assertLess(old[0] - new[0], size * 0.17, (key, axis))
                    self.assertLess(new[1] - old[1], size * 0.17, (key, axis))

    def test_plain_and_famous_weapons_are_untouched(self):
        for key in UNIQUE_LOOKS:
            self.assertIs(build_dressed_in_hand(key, 0, (190, 190, 190)), build_weapon_in_hand(key, (190, 190, 190)))
        self.assertEqual(item_visual("sword"), "item_sword")
        self.assertEqual(item_visual("sword+2"), "item_sword")          # nobody knows it yet


class TestInTheGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=8)
        cls.game.audio.muted = True
        cls.game.start_new_game("harcos", seed=8)
        cls.player = cls.game.player

    @classmethod
    def tearDownClass(cls):
        cls.game.audio.shutdown()

    def test_the_look_waits_for_identification(self):
        self.player.add_item("mace+2")
        self.assertEqual(weapon_look("mace+2", self.player), 0)
        self.player.mark_gear_known("mace+2")
        self.assertEqual(weapon_look("mace+2", self.player), 2)
        self.assertEqual(item_visual("mace+2", self.player), "item_mace@2")

    def test_scrolls_change_it_step_by_step(self):
        player, seen = self.player, []
        player.add_item("sword")
        player.mark_gear_known("sword")
        player.equip("sword")
        for _ in range(5):
            seen.append(weapon_look(player.weapon_key, player))
            player.add_item("upgrade_scroll")
            self.game._apply_upgrade(("weapon", player.weapon_key))
        self.assertEqual(seen, [0, 1, 2, 3, 3])
        self.game.transition = self.game.popup = None
        self.game.draw()                                # in hand
        self.game.show_inventory = True
        self.game.draw()                                # figure and icons
        self.game.show_inventory = False
        self.game.level.drop_item(player.weapon_key, "weapon", player.x + 20, player.y, dropped=True)
        self.game.draw()                                # on the ground

    def test_famous_weapons_never_change(self):
        self.player.add_item("runic_blade+3")
        self.player.mark_gear_known("runic_blade+3")
        self.assertEqual(item_visual("runic_blade+3", self.player), "item_runic_blade")


if __name__ == "__main__":
    unittest.main()
