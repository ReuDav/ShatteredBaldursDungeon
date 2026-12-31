"""Common armour, helmets and shields change with their first three known upgrades."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.data.items import ARMORS, SHIELDS, UNIQUE_GEAR_LOOKS, gear_look, is_helm, item_visual, worn_key
from game.game import Game
from game.render3d.models import build_model, build_player_geared, build_player_parts

COMMON = [key for key in (*ARMORS, *SHIELDS) if key not in UNIQUE_GEAR_LOOKS]
HERO = ("player_harcos", (150, 132, 108), None)


def _color(key):
    return (ARMORS.get(key) or SHIELDS[key]).color


def _span(mesh, axis):
    values = [vertex[axis] for vertex in mesh.vertices]
    return min(values), max(values)


def _worn(key, look):
    named = f"{key}@{look}" if look else key
    slots = {"shield_key": named} if key in SHIELDS else {"helm_key": named} if is_helm(key) else {"armor_key": named}
    return build_player_geared(*HERO, **slots)


class TestLooks(unittest.TestCase):
    def test_four_different_looks_on_the_ground_and_on_the_hero(self):
        for key in COMMON:
            ground = [build_model(f"item_{key}" + (f"@{n}" if n else ""), _color(key)) for n in range(4)]
            for looks in (ground, [_worn(key, n) for n in range(4)]):
                self.assertEqual(len({tuple((f.indices, f.color) for f in m.faces) for m in looks}), 4, key)
                for mesh in looks[1:]:
                    self.assertLess(len(mesh.faces), len(looks[0].faces) + 900, key)

    def test_ornaments_stay_on_the_gear(self):
        for key in COMMON:
            plain, dressed = build_model(f"item_{key}", _color(key)), build_model(f"item_{key}@3", _color(key))
            size = max(_span(plain, axis)[1] - _span(plain, axis)[0] for axis in range(3))
            for axis in range(3):
                old, new = _span(plain, axis), _span(dressed, axis)
                self.assertLess(old[0] - new[0], size * 0.25, (key, axis))
                self.assertLess(new[1] - old[1], size * 0.25, (key, axis))

    def test_kite_shield_is_pointed_and_hangs_on_the_left_arm(self):
        mesh = build_model("item_kite", _color("kite"))
        low, high = _span(mesh, 2)
        width = lambda z0, z1: max(abs(v[0]) for v in mesh.vertices if z0 <= v[2] <= z1)
        self.assertGreater(low, 0.0)
        self.assertLess(width(low, low + 0.05), 0.35 * width(low + 0.4, high))
        bare = build_player_parts(*HERO)["arm_l"][0]
        arm = build_player_parts(*HERO, shield_key="kite")["arm_l"][0]
        self.assertGreater(len(arm.faces), len(bare.faces) + 200)
        self.assertLess(_span(arm, 0)[0], _span(bare, 0)[0])

    def test_large_shield_is_square_cornered_in_every_look(self):
        for look in range(4):
            mesh = build_model("item_large_shield" + (f"@{look}" if look else ""), _color("large_shield"))
            low, high = _span(mesh, 2)
            for bottom, top in ((low, low + 0.08), (high - 0.08, high)):
                wide = [abs(v[0]) for v in mesh.vertices if bottom <= v[2] <= top]
                self.assertGreater(max(wide), 0.18, look)
        gold = [f for f in build_model("item_large_shield@3", _color("large_shield")).faces
                if f.color[0] > f.color[1] > 1.5 * f.color[2]]
        self.assertGreater(len(gold), 300)              # the griffin and its frame


class TestInTheGame(unittest.TestCase):
    def test_the_look_waits_for_identification_and_follows_the_scrolls(self):
        game = Game(seed=8)
        self.addCleanup(game.audio.shutdown)
        game.audio.muted = True
        game.start_new_game("harcos", seed=8)
        player = game.player
        player.stats["STR"] = 19
        player.add_item("plate+2")
        self.assertEqual(gear_look("plate+2", player), 0)
        self.assertEqual(worn_key("plate+2", player), "plate+2")
        for key in ("plate+2", "great_helm+1", "kite+3"):
            player.add_item(key)
            player.mark_gear_known(key)
            player.equip(key)
        self.assertEqual(item_visual("plate+2", player), "item_plate@2")
        self.assertEqual(worn_key("kite+3", player), "kite@3")
        self.assertEqual(gear_look("kite+7", player), 0 if not player.gear_fully_identified("kite+7") else 3)
        player.add_item("upgrade_scroll")
        game._apply_upgrade(("armor", player.armor_key))
        self.assertEqual(worn_key(player.armor_key, player), "plate@3")
        game.transition = game.popup = None
        game.draw()
        game.show_inventory = True
        game.draw()

    def test_legendary_gear_never_changes(self):
        self.assertEqual({"epic_armor", "epic_shield", "antler_guard_helm", "none"}, set(UNIQUE_GEAR_LOOKS))


if __name__ == "__main__":
    unittest.main()
