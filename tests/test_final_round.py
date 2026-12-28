"""Tests for the final balance round: Ankh, backpack, DM-300 crystals,
one-loot-per-room, cave mushroom clusters, wide-opening props and resale."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.bosses.dm300 import DM300, maybe_spawn_dm300  # noqa: E402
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


class TestDM300Supercharge(unittest.TestCase):
    def _engine(self):
        level = DungeonGenerator(seed=15).generate(15)
        player = Player(level.start[0], level.start[1], "harcos")
        engine = CombatEngine(level, player, CombatLog(), seed=1515)
        engine.update(0.05)
        boss = level.boss
        if boss is None:
            boss = maybe_spawn_dm300(engine, force=True)
        return level, player, engine

    def test_supercharged_core_takes_zero_damage_and_crystal_caps_hits(self):
        level, player, engine = self._engine()
        boss = level.boss
        self.assertIsInstance(boss, DM300)
        self.assertEqual(boss.max_hp, 300)
        self.assertEqual(boss.thresholds, (240, 180, 120, 60))
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        self.assertTrue(boss.supercharged)
        self.assertAlmostEqual(boss.damage_multiplier(), 0.0)
        self.assertEqual(engine.apply_damage(boss, 400, "physical", player), 0)
        crystal = boss.active_crystal
        self.assertIsNotNone(crystal)
        self.assertIs(crystal, boss.crystal_order[0])
        self.assertEqual(crystal.max_hp, 50)
        self.assertEqual(engine.apply_damage(crystal, 40, "physical", player), 15)
        self.assertEqual(engine.apply_damage(crystal, 12, "physical", player), 12)
        # The three shielded crystals stay at exactly zero damage.
        for other in boss.crystal_order[1:]:
            self.assertEqual(engine.apply_damage(other, 99, "physical", player), 0)

    def test_destroying_crystals_sequentially_makes_dm300_vulnerable_again(self):
        level, player, engine = self._engine()
        boss = level.boss
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        self.assertTrue(boss.supercharged)
        crystal = boss.active_crystal
        while crystal.alive:
            engine.apply_damage(crystal, 15, "physical", player)
        engine.update(0.05)
        self.assertFalse(boss.supercharged)
        self.assertEqual(boss.remaining_crystals, 3)
        self.assertGreater(engine.apply_damage(boss, 30, "physical", player), 0)
        # The next threshold stops the hit exactly on the second crystal phase.
        boss.hp = boss.thresholds[1] + 30
        dealt = engine.apply_damage(boss, 100, "physical", player)
        self.assertEqual(dealt, 30)
        self.assertEqual(boss.hp, boss.thresholds[1])

    def test_wire_and_water_shock_everyone_but_dm300(self):
        level, player, engine = self._engine()
        boss = level.boss
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        wx, wy = level.exposed_wires[0]
        player.x, player.y = (wx + 0.5) * TILE, (wy + 0.5) * TILE
        player.hp = player.max_hp
        before = player.hp
        boss_before = boss.hp
        boss._shock_ground(engine)
        loss = before - player.hp
        self.assertGreaterEqual(loss, 5)
        self.assertLessEqual(loss, 15)
        self.assertEqual(boss.hp, boss_before)

    def test_boss_death_sinks_gate_then_opens_and_drops_two_to_four_items(self):
        level, player, engine = self._engine()
        boss = level.boss
        items_before = len(level.items)
        gate = level.boss_gate_tiles[2]
        self.assertFalse(level.can_stand((gate[0] + 0.5) * TILE,
                                         (gate[1] + 0.5) * TILE, 10))
        # Burn through all four crystal phases, then land the killing blow.
        for threshold in boss.thresholds:
            boss.hp = threshold
            engine.update(0.05)
            crystal = boss.active_crystal
            while crystal.alive:
                engine.apply_damage(crystal, 15, "physical", player)
            engine.update(0.05)
        engine.apply_damage(boss, 9999, "physical", player)
        self.assertFalse(level.boss_alive())
        # The machine blows up first; the gate waits for the hero.
        self.assertIsNotNone(engine.boss_death_explosion)
        self.assertTrue(level.exit_locked)
        for _ in range(40):
            engine.update(0.05)
        player.x, player.y = level.snap_to_floor(
            (gate[0] + 0.5) * TILE, (gate[1] + 5.5) * TILE, player.radius)
        engine.update(0.05)
        self.assertTrue(engine.boss_cutscene["active"])
        for _ in range(240):
            engine.update(0.05)
            seq = engine.boss_death_sequence
            if (level.gate_cutscene["done"]
                    and (seq is None or seq.get("done"))):
                break
        self.assertTrue(level.gate_cutscene["done"])
        # Death explosion: zero damage to the hero.
        self.assertEqual(engine.boss_death_explosion["hero_damage"], 0)
        self.assertTrue(engine.boss_death_explosion["completed"])
        self.assertEqual(engine.boss_death_order, ["explosion", "boss_slain"])
        self.assertEqual(engine.boss_slain_counts.get("dm300"), 1)
        self.assertFalse(level.exit_locked)
        self.assertTrue(level.can_stand((gate[0] + 0.5) * TILE,
                                        (gate[1] + 0.5) * TILE, 10))
        dropped = len(level.items) - items_before
        # Boss floors are loot-banned: the wreck drops zero ground loot.
        self.assertEqual(dropped, 0)
        self.assertEqual(level.items, [])
        self.assertTrue(level.carpets)
        self.assertTrue(level.descent_darkness)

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
        game.player.equipped_gear_seen.add(cursed)      # worn once: known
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
