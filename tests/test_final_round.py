"""Tests for the final balance round: Ankh, backpack, DM-300 crystals,
one-loot-per-room, cave mushroom clusters, wide-opening props and resale."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.bosses.dm300 import DM300  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.dice_and_rules import Dice  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.core.world import CHASM, FLOOR, WALL  # noqa: E402
from game.game import Game  # noqa: E402


class TestAnkhRevival(unittest.TestCase):
    def _game_with_ankh(self, seed=21):
        game = Game(seed=seed)
        game.start_new_game("harcos", seed=seed)
        player = game.player
        player.add_item("ankh")
        player.add_item("bread", 3)
        player.add_item("heal_potion", 2)
        player.add_item("upgrade_scroll")
        player.hp = 0
        player.alive = False
        game.engine.player_dead = True
        return game

    def test_ankh_revives_with_two_items_and_a_green_backpack(self):
        game = self._game_with_ankh()
        player, level = game.player, game.level
        player.add_item("ration", 2)
        total_before = sum(player.inventory.values())  # includes the Ankh
        self.assertTrue(game._try_ankh_revival())
        self.assertTrue(player.alive)
        self.assertFalse(game.engine.player_dead)
        self.assertEqual(player.item_count("ankh"), 0)
        # Exactly two stacks survive (the worn weapon and armour).
        self.assertEqual(sum(player.inventory.values()), 2)
        self.assertGreaterEqual(player.hp, int(player.max_hp * 0.35) - 1)
        self.assertLessEqual(player.hp, int(player.max_hp * 0.50) + 1)
        self.assertGreaterEqual(player.invulnerable_timer, 3.0)
        self.assertLessEqual(player.invulnerable_timer, 5.0)
        # Everything else is in the green rucksack somewhere on the floor.
        self.assertTrue(level.backpacks)
        lost = sum(len(bp.items) for bp in level.backpacks)
        self.assertEqual(lost, total_before - 3)  # Ankh + the two kept stacks
        # The map is forgotten: only the current line of sight is known.
        self.assertEqual(level.explored, set(level.visible))
        # The revival grace really eats damage.
        before = player.hp
        self.assertEqual(game.engine.apply_damage(player, 20, "physical", None), 0)
        self.assertEqual(player.hp, before)

    def test_empty_ankh_does_not_revive(self):
        game = Game(seed=22)
        game.start_new_game("harcos", seed=22)
        game.player.hp = 0
        game.player.alive = False
        game.engine.player_dead = True
        self.assertFalse(game._try_ankh_revival())
        self.assertFalse(game.player.alive)

    def test_backpack_returns_every_lost_item(self):
        game = self._game_with_ankh(seed=23)
        game.player.add_item("greater_heal", 2)
        game._try_ankh_revival()
        backpack = game.level.backpacks[0]
        self.assertFalse(backpack.opened)
        count = len(backpack.items)
        self.assertGreater(count, 0)
        game._open_backpack(backpack)
        self.assertTrue(backpack.opened)
        self.assertEqual(backpack.items, [])
        self.assertEqual(game.player.item_count("greater_heal"), 2)

    def test_backpack_survives_a_floor_state_round_trip(self):
        game = self._game_with_ankh(seed=24)
        game._try_ankh_revival()
        state = game.level.snapshot_state()
        fresh = DungeonGenerator(seed=24).generate(game.floor)
        fresh.apply_state(state)
        self.assertEqual(len(fresh.backpacks), len(game.level.backpacks))
        self.assertEqual(fresh.backpacks[0].items, game.level.backpacks[0].items)


class TestRoomLootRule(unittest.TestCase):
    def test_rooms_hold_a_chest_or_a_pile_rarely_both_and_sometimes_neither(self):
        both_rooms = 0
        empty_rooms = 0
        total_rooms = 0
        generator = DungeonGenerator(seed=31)
        for floor in (2, 4, 8, 13, 18, 23):
            level = generator.generate(floor)
            occupied: dict[int, set[str]] = {}
            for chest in level.chests:
                for index, room in enumerate(level.rooms):
                    if room.contains(int(chest.x // TILE), int(chest.y // TILE)):
                        occupied.setdefault(index, set()).add("chest")
            for pile in level.bone_piles:
                for index, room in enumerate(level.rooms):
                    if room.contains(int(pile.x // TILE), int(pile.y // TILE)):
                        occupied.setdefault(index, set()).add("pile")
            total_rooms += len(level.rooms)
            for index in range(len(level.rooms)):
                kinds = occupied.get(index, set())
                if kinds == {"chest", "pile"}:
                    both_rooms += 1
                if not kinds:
                    empty_rooms += 1
        # The diamond vault deliberately holds both (key heap + chest); every
        # other room should almost never do so.
        self.assertLess(both_rooms, total_rooms * 0.15)
        self.assertGreater(empty_rooms, 0)
        self.assertLess(empty_rooms, total_rooms)


class TestCaveClustersAndBarricades(unittest.TestCase):
    def test_cave_mushroom_blocks_are_small_corner_clusters(self):
        level = DungeonGenerator(seed=41).generate(12)
        self.assertEqual(level.zone.key, "caves")
        self.assertTrue(level.mushroom_blocks)
        for tx, ty, count in level.mushroom_blocks:
            self.assertGreaterEqual(count, 3)
            self.assertLessEqual(count, 10)
            self.assertEqual(level.tile(tx, ty), FLOOR)
            # Corner growth: within one tile of a room border, never diagonal.
            self.assertTrue(any(room.contains(tx, ty) and
                                (abs(tx - room.x) <= 1 or
                                 abs(tx - (room.x + room.w - 1)) <= 1 or
                                 abs(ty - room.y) <= 1 or
                                 abs(ty - (room.y + room.h - 1)) <= 1)
                                for room in level.rooms))

    def test_wide_openings_get_barricades_or_columns(self):
        found = False
        for seed in (3, 4, 5, 6):
            generator = DungeonGenerator(seed=seed)
            for floor in (2, 3, 4, 7, 9):
                level = generator.generate(floor)
                for tx, ty, kind, scale in level.barricades:
                    self.assertIn(kind, ("barricade", "stone_column"))
                    self.assertEqual(level.tile(tx, ty), FLOOR)
                    self.assertGreater(scale, 0.5)
                    found = True
        self.assertTrue(found)


class TestDM300Crystals(unittest.TestCase):
    def _engine(self):
        level = DungeonGenerator(seed=15).generate(15)
        player = Player(level.start[0], level.start[1], "harcos")
        engine = CombatEngine(level, player, CombatLog(), seed=1515)
        engine.update(0.05)
        return level, player, engine

    def test_shielded_crystals_and_core_take_zero_damage(self):
        level, player, engine = self._engine()
        boss = level.boss
        self.assertIsInstance(boss, DM300)
        self.assertEqual(len(boss.crystals), 4)
        current = boss.crystals[0]
        other = boss.crystals[1]
        self.assertFalse(current.shielded)
        self.assertTrue(other.shielded)
        self.assertEqual(engine.apply_damage(other, 40, "physical", player), 0)
        self.assertEqual(engine.apply_damage(boss, 400, "physical", player), 0)
        self.assertGreater(engine.apply_damage(current, 40, "physical", player), 0)

    def test_breaking_all_four_opens_the_core(self):
        level, player, engine = self._engine()
        boss = level.boss
        for _index in range(4):
            boss.crystals[0].alive = False
            boss.update_boss(0.01, engine)
        self.assertGreater(engine.apply_damage(boss, 30, "physical", player), 0)

    def test_guaranteed_stun_circle_stuns_for_two_to_five_seconds(self):
        level, player, engine = self._engine()
        engine.spawn_circle(player.x, player.y, 1.0, 0.01, Dice(1, 4), None,
            label="teszt", status_key="stun", status_duration=4.0,
            status_guaranteed=True)
        engine._update_circles(0.02)
        stun = player.statuses.get("stun")
        self.assertIsNotNone(stun)
        self.assertGreaterEqual(stun.remaining, 3.9)
        self.assertLessEqual(stun.remaining, 4.1)


class TestResaleDisplay(unittest.TestCase):
    def _shop_game(self, seed=51):
        game = Game(seed=seed)
        game.start_new_game("harcos", seed=seed)
        game.load_floor(6)
        return game

    def test_sold_item_is_put_out_on_a_freed_pedestal(self):
        game = self._shop_game(51)
        shop = game.level.shop
        self.assertIsNotNone(shop)
        # Buy one ware to free its pedestal, then sell something back.
        entry = shop["stock"][0]
        game.player.gold = 999
        self.assertTrue(game._shop_buy(0))
        self.assertTrue(entry["sold"])
        game.player.add_item("bread", 2)
        self.assertTrue(game._shop_sell("bread"))
        displays = [row.get("display_key") for row in shop["stock"]
                    if row.get("sold")]
        self.assertIn("bread", displays)
        row = next(row for row in shop["stock"]
                   if row.get("display_key") == "bread")
        self.assertTrue(row.get("sold_by_player"))
        self.assertFalse(row.get("cursed"))
        self.assertGreater(row.get("display_price", 0), 0)

    def test_player_sold_cursed_item_is_listed_flagged_and_survives_save(self):
        from game.core import save_txt
        from game.data.items import is_cursed, with_curse
        game = self._shop_game(51)
        shop = game.level.shop
        cursed = with_curse("longsword", 2)
        game.player.add_item(cursed, 1)
        # No prior purchase: the cursed sale still enters the shop list.
        self.assertTrue(game._shop_sell(cursed))
        entry = next((row for row in shop["stock"]
                      if row.get("display_key") == cursed), None)
        self.assertIsNotNone(entry)
        self.assertTrue(entry.get("sold_by_player"))
        self.assertTrue(entry.get("cursed"))
        self.assertTrue(is_cursed(entry["display_key"]))
        # The scrolling shop grid shows the resale as its own cell.
        game.player.x, game.player.y = shop["keeper"]
        game._update_shop()
        self.assertTrue(game.shop_open)
        game.draw()
        # Scroll through the whole counter: the resale has to turn up.
        grid = game.hud.shop_buy_grid
        found = False
        while True:
            game.hud.draw(game.canvas, game, (0, 0))
            found |= any(tag == "resale" for _rect, tag, _p in game.hud.shop_rows)
            if found or grid.scroll >= grid.max_scroll:
                break
            grid.scroll = grid._target = min(grid.max_scroll, grid.scroll + 60)
        self.assertTrue(found)
        game._close_shop(log=False)
        # Floor snapshot/apply keeps the sold_by_player / cursed distinction.
        state = game.level.snapshot_state()
        fresh = DungeonGenerator(seed=51).generate(6)
        fresh.apply_state(state)
        fresh_entry = next(row for row in fresh.shop["stock"]
                           if row.get("display_key") == cursed)
        self.assertTrue(fresh_entry.get("sold_by_player"))
        self.assertTrue(fresh_entry.get("cursed"))
        # Save-text roundtrip carries field 19; old 19-field saves still decode.
        payload = save_txt._encode_floor_state(state).split("=", 1)[1]
        decoded = save_txt._decode_floor_state(payload)
        self.assertIsNotNone(decoded)
        restored = [row for row in decoded["shop_resales"] if row[1] == cursed]
        self.assertEqual(len(restored), 1)
        self.assertEqual((restored[0][3], restored[0][4]), (1, 1))
        legacy = ";".join(payload.split(";")[:19])
        self.assertIsNotNone(save_txt._decode_floor_state(legacy))

    def test_player_sold_item_can_be_bought_back(self):
        from game.data.items import with_curse
        game = self._shop_game(52)
        shop = game.level.shop
        cursed = with_curse("dagger", 2)
        game.player.add_item(cursed, 1)
        game.player.gold = 10000
        self.assertTrue(game._shop_sell(cursed))
        entry = next(row for row in shop["stock"]
                     if row.get("display_key") == cursed)
        index = next(i for i, row in enumerate(shop["stock"]) if row is entry)
        price = int(entry["display_price"])
        gold = game.player.gold
        self.assertTrue(game._shop_buy(index))
        self.assertEqual(game.player.gold, gold - price)
        self.assertEqual(game.player.item_count(cursed), 1)
        self.assertNotIn("display_key", entry)
        self.assertFalse(entry.get("sold_by_player"))


if __name__ == "__main__":
    unittest.main()
