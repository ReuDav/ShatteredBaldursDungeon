"""The twelve rings, their curses, bare fists and the crushing load."""

import os
import random
import unittest
from collections import Counter

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.config import TILE
from game.core import jewels, wealth
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dungeon_generator import DungeonGenerator
from game.core.keybinds import DEFAULT_BINDINGS
from game.core.player import Player
from game.data import weights
from game.data.items import dice_range, find_item, item_base_price, split_upgrade
from game.data.jewelry import RINGS, base_of, is_ring, modern_key, roll_ring
from game.game import Game
from game.render3d.models import build_model


def hero(*keys, kind="harcos") -> Player:
    player = Player(0, 0, kind)
    for key in keys:
        player.add_item(key)
        player.equip(key)
    return player


class TestPower(unittest.TestCase):
    def test_level_and_curse(self):
        for key, wanted in (("ring_might", 1), ("ring_might+2", 3), ("ring_might!curse1", 0), ("ring_might!curse2", -1),
                            ("ring_might!curse3?ab12", -2), ("ring_might+3!curse1", 0)):
            self.assertEqual(jewels.ring_power(key), wanted, key)
        self.assertEqual(jewels.power(hero("ring_might+1", "ring_might"), "might"), 3)

    def test_every_ring_helps_and_a_curse_turns_it_around(self):
        plain = hero()
        measures = {
            "accuracy": lambda p: sum(p.hit_mods()), "arcana": jewels.enchant_luck, "energy": jewels.recharge_pace,
            "elements": lambda p: -jewels.damage_share(p, "fire"), "evasion": lambda p: -jewels.hit_share(p),
            "furor": lambda p: -p.attack_style().cooldown, "haste": lambda p: p.speed_multiplier,
            "might": lambda p: p.strength + p.max_hp, "sharpshooting": lambda p: p.upgraded_dice("dart").bonus,
            "wealth": jewels.wealth}
        for name, measure in measures.items():
            self.assertGreater(measure(hero(f"ring_{name}+1")), measure(plain), name)
            self.assertEqual(measure(hero(f"ring_{name}!curse1")), measure(plain), name)
            self.assertLess(measure(hero(f"ring_{name}!curse3")), measure(plain), name)

    def test_tenacity_grows_with_the_wounds(self):
        player = hero("ring_tenacity+3")
        self.assertEqual(jewels.damage_share(player, "physical"), 1.0)
        player.hp = player.max_hp // 4
        self.assertLess(jewels.damage_share(player, "physical"), 0.75)

    def test_no_ring_makes_untouchable(self):
        self.assertGreaterEqual(jewels.hit_share(hero("ring_evasion+10", "ring_evasion+9")), 0.45)
        self.assertGreaterEqual(jewels.damage_share(hero("ring_elements+10"), "poison"), 0.25)

    def test_models_differ(self):
        looks = {tuple(build_model(f"item_{key}").vertices) for key in RINGS}
        self.assertEqual(len(looks), len(RINGS))
        self.assertEqual(len(RINGS), 12)


class TestKnowledgeAndCurse(unittest.TestCase):
    def test_what_the_hero_reads(self):
        player = Player(0, 0, "harcos")
        for key in ("ring_haste+2", "ring_haste!curse2"):
            player.add_item(key)
            self.assertEqual(jewels.effect_text(key, player), "???%")
        player.equip("ring_haste+2")
        self.assertEqual(jewels.effect_text("ring_haste+2", player), "+???%")
        player.equip("ring_haste!curse2")
        self.assertEqual(jewels.effect_text("ring_haste!curse2", player), "0% vagy -???%")
        player.identify_gear("ring_haste+2")
        self.assertIn("+60%", jewels.effect_text("ring_haste+2", player))

    def test_a_cursed_ring_stays_until_the_curse_breaks(self):
        player = hero("ring_might!curse2")
        self.assertIsNone(jewels.take_off(player, "ring_1"))
        player.add_item("ring_haste")
        self.assertFalse(jewels.put_on(player, "ring_haste", "ring_1"))
        self.assertTrue(jewels.put_on(player, "ring_haste"))            # the other finger is free
        self.assertEqual(player.ring_key_2, "ring_haste")
        whole = player.max_hp
        new, _curse, level = player.break_curse("ring_might!curse2")
        self.assertEqual((new, level, player.ring_key_1), ("ring_might+2", 2, None))
        self.assertEqual(player.max_hp, whole + 6)

    def test_upgrade_keeps_it_on_the_finger(self):
        player = hero("ring_might")
        self.assertEqual(player.upgrade_ring("ring_might"), 1)
        self.assertEqual((player.ring_key_1, player.strength), ("ring_might+1", 12))
        self.assertGreater(item_base_price("ring_might+1"), item_base_price("ring_might"))

    def test_old_names_still_mean_something(self):
        self.assertEqual(modern_key("ring_life"), "ring_might")
        self.assertEqual(modern_key("ring_guard+1!curse1"), "ring_evasion+1!curse1")
        self.assertEqual(modern_key("ring_ward"), "ring_ward")


class TestFound(unittest.TestCase):
    def test_rolls_follow_the_original(self):
        rng, rolls = random.Random(4), Counter()
        for _ in range(6000):
            key = roll_ring(rng)
            rolls["cursed"] += "!curse" in key
            rolls[split_upgrade(key)[1]] += 1
            rolls[base_of(key)] += 1
        self.assertAlmostEqual(rolls["cursed"] / 6000, 0.30, delta=0.03)
        self.assertAlmostEqual(rolls[0] / 6000, 2 / 3, delta=0.03)
        self.assertTrue(all(rolls[key] > 300 for key in RINGS))

    def test_diamond_chests_hold_rings(self):
        vaults = found = 0
        for seed in range(16):
            for floor in (2, 7):
                for chest in DungeonGenerator(seed).generate(floor).chests:
                    if chest.diamond_locked:
                        vaults += 1
                        found += any(is_ring(key) for key in chest.loot)
        self.assertGreater(vaults, 3)
        self.assertGreater(found, 0)


class TestWealth(unittest.TestCase):
    def test_extra_finds_come_with_a_flare(self):
        level = DungeonGenerator(3).generate(1)
        poor, rich = hero(), hero("ring_wealth+10")
        for player in (poor, rich):
            level.entities[:] = [player]
            engine = CombatEngine(level, player, CombatLog(), seed=1)
            finds = [key for key in (wealth.bonus_find(engine, 50, 50, wealth.CHEST) for _ in range(300)) if key]
            flares = [fx for fx in engine.fx if fx["kind"] == "wealth_flare"]
            self.assertEqual(bool(finds), player is rich)
            self.assertEqual(bool(flares), player is rich)
            for key in finds:
                find_item(key)
                self.assertNotIn(split_upgrade(key)[0], wealth.FORBIDDEN)
        self.assertGreater(len({fx["color"] for fx in flares}), 1)

    def test_never_a_lasting_boost(self):
        """Scrolls of upgrade and both draughts of strength: 0%, for ever."""
        self.assertEqual(wealth.FORBIDDEN, {"upgrade_scroll", "strength_potion", "might"})
        rng = random.Random(9)
        for zone in ("sewers", "prison", "caves", "dwarven", "hell", "final"):
            for grade in range(4):
                keys = {split_upgrade(wealth._pick(rng, grade, zone))[0] for _ in range(1500)}
                self.assertFalse(keys & wealth.FORBIDDEN, (zone, grade))

    def test_rings_stop_at_ten(self):
        player = hero("ring_haste+9")
        self.assertEqual(player.upgrade_ring("ring_haste+9"), 10)
        self.assertEqual(player.upgrade_ring("ring_haste+10"), 0)
        self.assertEqual(split_upgrade("ring_haste+15"), ("ring_haste", 10))
        self.assertEqual(split_upgrade("sword+15"), ("sword", 15))


class TestFists(unittest.TestCase):
    def test_a_ring_of_force_makes_them_weapons(self):
        bare, ring = hero(), hero("ring_force")
        for player in (bare, ring):
            player.stats["STR"] = 18
            self.assertTrue(player.empty_hands())
            self.assertEqual(player.weapon.name, "Puszta kéz")
        self.assertEqual(dice_range(bare.weapon.dice), (1, 4))
        self.assertGreater(sum(dice_range(ring.weapon.dice)), 2 * sum(dice_range(bare.weapon.dice)))
        for key in ("knuckleduster", "stone_gauntlet", "sword"):
            for player in (bare, ring):
                player.add_item(key)
                player.equip(key)
            self.assertEqual(ring.damage_bonus() - bare.damage_bonus(), int(key != "sword"), key)

    def test_no_swap_key(self):
        self.assertNotIn("swap_weapon", DEFAULT_BINDINGS)
        self.assertFalse(hasattr(Player, "swap_weapon"))


class TestInTheGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=5)
        cls.game.audio.muted = True

    @classmethod
    def tearDownClass(cls):
        cls.game.audio.shutdown()

    def setUp(self):
        self.game.start_new_game("harcos", seed=5)
        self.game.transition = self.game.popup = None
        self.player = self.game.player

    def test_fighting_with_bare_hands(self):
        level = DungeonGenerator(3).generate(1)
        player = hero("ring_force+2")
        player.x, player.y = level.start
        player.empty_hands()
        rat = next(e for e in level.entities if e.team == "enemy")
        rat.x, rat.y, rat.max_hp, rat.hp = player.x + TILE * 0.8, player.y, 500, 500
        level.entities[:] = [player, rat]
        engine = CombatEngine(level, player, CombatLog(), seed=1)
        for _ in range(20):
            engine._melee_attack(player, rat, player.attack_style())
        self.assertLess(rat.hp, 460)
        self.assertTrue(self.game._inventory_unequip_slot("weapon"))
        self.assertIsNone(self.player.weapon_key)
        self.game.draw()
        self.game.show_inventory = True
        self.game.draw()

    def walk(self) -> float:
        spot = self.player.x, self.player.y
        level, ways = self.game.level, ((1, 0), (-1, 0), (0, 1), (0, -1))
        dx, dy = next((x, y) for x, y in ways if level.can_stand(spot[0] + x * TILE, spot[1] + y * TILE, 11))
        self.game.path, self.game.path_target = [(spot[0] + dx * TILE, spot[1] + dy * TILE)], None
        held = Counter()
        for _ in range(4):
            self.game._move_player(1 / 30, held)
        moved = abs(self.player.x - spot[0]) + abs(self.player.y - spot[1])
        self.player.x, self.player.y = spot
        return moved

    def test_a_crushing_load_roots_the_hero(self):
        free = self.walk()
        self.assertGreater(free, 1.0)
        self.player.inventory["bread"] = int(1.6 * 2 * weights.limit_of(self.player))
        self.assertTrue(0.0 < self.walk() < free * 0.6)
        self.player.inventory["bread"] = int(1.9 * 2 * weights.limit_of(self.player))
        self.assertEqual(self.walk(), 0.0)
        self.assertIn("Mozdulni sem", self.game.toast_text)


if __name__ == "__main__":
    unittest.main()
