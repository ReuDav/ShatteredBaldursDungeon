"""Tests for the standalone SBD Dojo scene."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.data.classes import CLASS_ORDER, HERO_CLASSES  # noqa: E402
from game.data.items import (  # noqa: E402
    WEAPONS, gear_fully_identified, is_cursed, split_upgrade,
)
from game.core.save_txt import save_block_reason  # noqa: E402
from tools.dojo.runner import (  # noqa: E402
    DOJO_FKEYS, DOJO_GROUP_ORDER, DOJO_INVENTORY_CAPACITY, DOJO_SHOP_CATALOG,
    DOJO_SHOP_CLOSE, DOJO_SHOP_PANEL, DojoGame,
    ContainerLoot, TrainingDummy,
)


def _dojo(seed=2026):
    game = DojoGame(seed=seed)
    game.start_dojo("harcos")
    return game


class TestDojoScene(unittest.TestCase):
    def test_scene_covers_every_weapon_and_has_three_dummies(self):
        game = _dojo()
        self.assertEqual(game.player.hero_class, "harcos")
        self.assertTrue(game.godmode)
        self.assertTrue(game.player.godmode)
        # Step 6.1: no physical weapon rack system remains anywhere.
        self.assertFalse(hasattr(game.level, "weapon_racks"))
        self.assertFalse(hasattr(game, "dojo_racks"))
        self.assertIsNotNone(game.level.dojo_shopkeeper)
        self.assertEqual(game.level.dojo_shopkeeper.name, "Dojo-boltos")
        self.assertEqual(len(game.dojo_dummies), 3)
        # Step 6.2: the shopkeeper catalog covers every weapon, grouped.
        self.assertEqual(len(game.dojo_shop_catalog), len(WEAPONS))
        self.assertEqual(len(DOJO_SHOP_CATALOG), len(WEAPONS))
        coverage = game.shop_coverage()
        self.assertEqual(coverage["missing"], [])
        self.assertEqual(coverage["duplicates"], [])
        self.assertEqual(set(coverage["covered"]), set(WEAPONS))
        self.assertEqual(coverage["total_slots"], len(WEAPONS))
        for group in DOJO_GROUP_ORDER:
            self.assertGreater(coverage["groups"][group], 0)
        self.assertTrue(all(d.alive and d.hp == d.max_hp
                            for d in game.dojo_dummies))
        self.assertEqual(set(DOJO_FKEYS.values()), set(CLASS_ORDER))
        # Strict isolation: no chasm blocks, no campaign stairs on the floor.
        self.assertTrue(game.is_dojo_mode)
        self.assertTrue(game.level.dojo_sandbox_only)
        self.assertIsNone(game.generator)
        self.assertEqual(sum(1 for row in game.level.tiles
                             for tile in row if tile == 8), 0)

    def test_class_hot_swap_syncs_player_hud_and_engine(self):
        game = _dojo()
        old = game.player
        for index, key in enumerate(CLASS_ORDER):
            fkey = next(k for k, v in DOJO_FKEYS.items() if v == key)
            if index == 0:
                # F1 on the active class is a no-op (same class).
                before = game.player
                game._on_key(fkey)
                self.assertIs(game.player, before)
                continue
            game._on_key(fkey)
            player = game.player
            self.assertIsNot(player, old)
            self.assertEqual(player.hero_class, key)
            self.assertEqual(player.class_name, HERO_CLASSES[key].name)
            self.assertIs(game.engine.player, player)
            self.assertIn(player, game.level.entities)
            self.assertNotIn(old, game.level.entities)
            self.assertTrue(player.godmode)
            self.assertEqual(player.quick_slots[0], "attack")
            self.assertEqual(len(player.quick_slots), 6)
            self.assertTrue(player.abilities)
            self.assertEqual(player.sprite, f"player_{key}")
            old = player
        game.draw()

    def test_new_dummies_have_their_own_models_and_look_at_the_hero(self):
        from game.render3d.models import model_for_entity
        game = _dojo()
        self.assertEqual([dummy.sprite for dummy in game.dojo_dummies],
                         ["dummy_straw", "dummy_armor", "dummy_target"])
        for dummy in game.dojo_dummies:
            self.assertGreater(len(model_for_entity(dummy)[0].faces), 30)
            self.assertEqual(dummy.facing, (-1.0, 0.0))

    def test_f7_upgrades_the_weapon_and_f8_the_dummies(self):
        game = _dojo()
        base = split_upgrade(game.player.weapon_key)[0]
        game._on_key(pygame.K_F7)
        self.assertEqual(split_upgrade(game.player.weapon_key), (base, 1))
        seen = set()
        for _ in game.DUMMY_AC:
            game._on_key(pygame.K_F8)
            seen.add(game.dojo_dummies[0].ac)
        self.assertEqual(seen, {10, 4, 0})

    def test_training_dummy_never_dies_and_tracks_stats(self):
        game = _dojo()
        dummy = game.dojo_dummies[0]
        hp_before = dummy.hp
        game.engine.time = 10.0
        dealt = game.engine.apply_damage(dummy, 17, "physical", game.player,
                                         crit=True, show=False)
        self.assertEqual(dealt, 17)
        self.assertTrue(dummy.alive)
        self.assertEqual(dummy.hp, hp_before)
        self.assertEqual(dummy.hits, 1)
        self.assertEqual(dummy.crits, 1)
        self.assertEqual(dummy.damage_total, 17)
        self.assertEqual(dummy.max_hit, 17)
        self.assertEqual(dummy.combo, 1)
        # A second hit inside the combo window grows the combo and DPS.
        game.engine.time = 10.5
        dummy2 = game.engine.apply_damage(dummy, 9, "physical", game.player,
                                          show=False)
        self.assertEqual(dummy2, 9)
        self.assertGreaterEqual(dummy.combo, 1)
        self.assertGreater(dummy.dps(game.engine.time), 0.0)
        self.assertEqual(dummy.best_combo, dummy.combo)
        # Status procs are counted through the dummy's tracked StatusSet.
        dummy.statuses.add(make_effect("bleed", duration=4.0))
        self.assertEqual(dummy.status_procs, 1)
        self.assertEqual(dummy.last_status, "bleed")
        # Even a huge direct slice cannot kill the dummy.
        game.engine.apply_damage(dummy, 99999, "fire", game.player,
                                 show=False)
        self.assertTrue(dummy.alive)
        self.assertEqual(dummy.hp, hp_before)
        info = dummy.snapshot(game.engine.time)
        for field in ("dps", "hits", "crits", "combo", "best_combo",
                      "status_procs", "max_hit", "damage"):
            self.assertIn(field, info)
        self.assertTrue(info["alive"])

    def test_dummy_flash_and_knockback_decay(self):
        dummy = TrainingDummy(5.0 * TILE, 5.0 * TILE)
        dummy.record_damage(12, crit=False, now=1.0,
                            source=type("S", (), {"x": 4.0 * TILE,
                                                  "y": 5.0 * TILE})())
        self.assertGreater(dummy.flash, 0.0)
        self.assertGreater(dummy.knock_t, 0.0)
        dummy.update_training(0.05)
        self.assertGreater(dummy.x, dummy.home_x)
        for _ in range(6):
            dummy.update_training(0.05)
        self.assertEqual((dummy.x, dummy.y), (dummy.home_x, dummy.home_y))
        self.assertEqual(dummy.flash, 0.0)

    def test_shop_catalog_all_free_identified_plus_zero_non_cursed(self):
        game = _dojo()
        self.assertTrue(game.open_dojo_shop())
        self.assertTrue(game.dojo_shop_open)
        self.assertTrue(game.paused)
        self.assertTrue(game.modal_active())
        catalog = game.dojo_shop_catalog
        keys = [entry["key"] for entry in catalog]
        self.assertEqual(set(keys), set(WEAPONS))
        self.assertEqual(len(keys), len(set(keys)))
        # Every ware is 0 gold, identified, +0 and never cursed.
        for entry in catalog:
            key = entry["key"]
            self.assertEqual(entry["price"], 0)
            self.assertTrue(entry["identified"])
            self.assertEqual(entry["upgrade"], 0)
            self.assertFalse(entry["cursed"])
            self.assertNotIn("+", key)
            self.assertNotIn("!", key)
            self.assertNotIn("~", key)
            self.assertEqual(split_upgrade(key)[1], 0)
            self.assertFalse(is_cursed(key))
            self.assertIn(key, game.player.known_gear)
            self.assertTrue(gear_fully_identified(key, game.player))
        audit = game.shop_catalog_audit()
        self.assertEqual(len(audit), len(WEAPONS))
        self.assertTrue(all(row["price"] == 0 for row in audit))
        self.assertTrue(all(row["identified"] for row in audit))
        self.assertTrue(all(row["upgrade"] == 0 for row in audit))
        self.assertFalse(any(row["cursed"] for row in audit))
        self.assertFalse(any(row["enchantment"] for row in audit))
        # Upgraded / cursed keys are strictly rejected by the offer lookup.
        for bad in ("sword+1", "sword+5", "sword!curse1", "sword~fire", "nope"):
            self.assertIsNone(game.dojo_shop_offer(bad))
            self.assertIsNone(game.buy_dojo_weapon(bad))
        self.assertIsNone(game.dojo_last_purchase)

    def test_shop_open_ui_lists_every_weapon_and_click_buys(self):
        game = _dojo()
        keeper = game.level.dojo_shopkeeper
        self.assertTrue(game.open_dojo_shop())
        game.set_dojo_pointer((640, 360))
        game.draw()
        self.assertEqual(len(game.dojo_shop_cells), len(WEAPONS))
        self.assertEqual(len(game.dojo_shop_hits), len(WEAPONS) + 1)
        self.assertIn((DOJO_SHOP_CLOSE, "close", ""), game.dojo_shop_hits)
        for entry in game.dojo_shop_catalog:
            rect = game.dojo_shop_cells[entry["key"]]
            self.assertTrue(DOJO_SHOP_PANEL.contains(rect))
        # Hovering a cell highlights it and shows the identified 0-gold tooltip.
        target_key = "longbow"
        cell = game.dojo_shop_cells[target_key]
        game.set_dojo_pointer(cell.center)
        game.draw()
        self.assertEqual(game.dojo_shop_hover_key, target_key)
        # Left click on the cell buys one identified, +0, uncursed copy.
        before = game.player.item_count(target_key)
        game._on_click(cell.center, 1)
        self.assertEqual(game.player.item_count(target_key), before + 1)
        result = game.dojo_last_purchase
        self.assertEqual(result["key"], target_key)
        self.assertEqual(result["price"], 0)
        self.assertEqual(result["destination"], "inventory")
        self.assertTrue(result["identified"])
        self.assertEqual(result["upgrade"], 0)
        self.assertFalse(result["cursed"])
        self.assertTrue(game.dojo_shop_open)
        # Close button and Esc both close the modal counter.
        game._on_click(DOJO_SHOP_CLOSE.center, 1)
        self.assertFalse(game.dojo_shop_open)
        self.assertFalse(game.paused)
        self.assertFalse(game.modal_active())
        game.open_dojo_shop()
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.dojo_shop_open)
        self.assertFalse(game.paused)
        # A click outside the panel closes it too.
        game.open_dojo_shop()
        game._on_click((4, 4), 1)
        self.assertFalse(game.dojo_shop_open)
        self.assertIsNotNone(keeper)

    def test_shop_sample_purchases_usable_on_training_dummy(self):
        game = _dojo()
        game.open_dojo_shop()
        game.player.stats["STR"] = 18
        dummy = game.dojo_dummies[0]
        samples = (("club", "melee"), ("crossbow", "ranged"),
                   ("dart", "thrown"))
        for key, group in samples:
            with self.subTest(weapon=key, group=group):
                entry = game.dojo_shop_offer(key)
                self.assertIsNotNone(entry)
                self.assertEqual(entry["group"], group)
                self.assertEqual(entry["price"], 0)
                result = game.buy_dojo_weapon(key)
                self.assertIsNotNone(result)
                self.assertEqual(result["destination"], "inventory")
                self.assertEqual(result["upgrade"], 0)
                self.assertFalse(result["cursed"])
                self.assertTrue(result["identified"])
                player = game.player
                self.assertGreaterEqual(player.item_count(key), 1)
                self.assertIn(key, player.identified_gear)
                self.assertTrue(gear_fully_identified(key, player))
                self.assertEqual(player.equip(key), key)
                self.assertEqual(player.weapon_key, key)
                self.assertEqual(split_upgrade(player.weapon_key)[1], 0)
                self.assertFalse(is_cursed(player.weapon_key))
                self.assertTrue(gear_fully_identified(player.weapon_key, player))
                # Immediately usable on the endless-HP dummy: attack lands.
                player.x = dummy.x - 1.2 * TILE
                player.y = dummy.y
                player.attack_cooldown = 0.0
                player.pending = None
                hits_before = dummy.hits
                self.assertTrue(game.engine.player_attack(dummy), key)
                for _ in range(80):
                    game.engine.update(0.05)
                    if dummy.hits > hits_before:
                        break
                self.assertGreater(dummy.hits, hits_before, key)
                self.assertTrue(dummy.alive)

    def test_shop_full_inventory_drops_to_ground_one_per_tile_no_chasm(self):
        game = _dojo()
        player = game.player
        game.open_dojo_shop()
        # Fill the backpack to its 150-stack capacity with unrelated entries.
        player.inventory = {f"filler_{i}": 1
                            for i in range(DOJO_INVENTORY_CAPACITY)}
        self.assertFalse(game.dojo_inventory_can_store("longbow"))
        picked = ("longbow", "shortbow", "javelin")
        for key in picked:
            cell = game.dojo_shop_cells[key]
            game._on_click(cell.center, 1)
            result = game.dojo_last_purchase
            self.assertEqual(result["key"], key)
            self.assertEqual(result["destination"], "ground")
            self.assertEqual(result["upgrade"], 0)
            self.assertFalse(result["cursed"])
            self.assertTrue(result["identified"])
            self.assertNotIn(key, player.inventory)
        ground = list(game.level.items)
        self.assertEqual(len(ground), len(picked))
        self.assertEqual({item.key for item in ground}, set(picked))
        tiles = [(int(item.x // TILE), int(item.y // TILE)) for item in ground]
        self.assertEqual(len(tiles), len(set(tiles)))  # 1 item per tile
        self.assertTrue(all(not item.fallen for item in ground))
        self.assertEqual(game.level.chasm_falls, [])
        self.assertEqual(sum(1 for row in game.level.tiles
                             for tile in row if tile == 8), 0)
        # R only resets the containers now (there are zero racks).
        for container in game.level.dojo_containers:
            container.opened = True
            container.has_item = False
        game.close_dojo_shop()
        game.reset_containers()
        self.assertFalse(hasattr(game, "dojo_racks"))
        self.assertTrue(all(c.has_item for c in game.level.dojo_containers))

    def test_console_parity_and_experienced(self):
        game = _dojo()
        game._on_key(pygame.K_0)
        self.assertTrue(game.show_console)
        game._console_key(pygame.K_ESCAPE, "")
        game.show_console = False
        # The 'experienced' command identifies owned gear and syncs the UI.
        result = game.reveal_experienced()
        self.assertIsInstance(result, str)
        self.assertIn("azonosítva", result.lower())
        for potion in ("heal_potion",):
            self.assertIn(potion, game.player.identified_potions)

    def test_no_chasm_overflow_and_knockback(self):
        game = _dojo()
        level = game.level
        # 1 item per tile: two drops on one free tile overflow deterministically.
        first = level.drop_item("dagger", "weapon", 9.5 * TILE, 14.5 * TILE)
        second = level.drop_item("bread", "consumable", 9.5 * TILE,
                                 14.5 * TILE)
        self.assertFalse(first.fallen)
        self.assertFalse(second.fallen)
        self.assertNotEqual((int(first.x // TILE), int(first.y // TILE)),
                            (int(second.x // TILE), int(second.y // TILE)))
        # The former pit coordinate is ordinary floor now: no CHASM anywhere.
        dropped = level.drop_item("dart", "weapon", 25.5 * TILE, 9.5 * TILE)
        self.assertFalse(dropped.fallen)
        self.assertEqual(level.chasm_falls, [])
        # Knockback cannot create or reveal a chasm block.
        dummy = game.dojo_dummies[0]
        dummy.record_damage(12, crit=False, now=1.0, source=game.player)
        for _ in range(5):
            game.update(0.05)
        game.draw()
        self.assertEqual(sum(1 for row in level.tiles
                             for tile in row if tile == 8), 0)

    def test_isolation_blocks_next_floor_and_campaign_save(self):
        game = _dojo()
        self.assertIsNone(game.load_floor(2))
        self.assertIsNone(game._use_stairs("down"))
        self.assertFalse(game.descend_floor())
        self.assertFalse(game.DescendFloor())
        self.assertFalse(game.LevelTransition())
        self.assertEqual(game.floor, 1)
        self.assertEqual(game.level.zone.key, "dojo")
        self.assertIn("Dojo mód: nincs további szint.",
                      game._dojo_block_events)
        # Console goto is rejected too; console stays open and functional.
        game.open_console()
        game.console.buffer = "goto 2"
        game.console.submit(game)
        self.assertIn("Dojo mód: nincs további szint.",
                      game.console.output[-1])
        self.assertEqual(game.floor, 1)
        game.console.buffer = ""
        game.close_console()
        # Campaign save writes are hard-blocked by the Dojo policy.
        self.assertIsNotNone(save_block_reason(game))
        self.assertFalse(game.save_current_game(1))

    def test_no_cooldown_toggle_console_and_instant_recasts(self):
        game = _dojo()
        self.assertFalse(game.no_ability_cooldown)
        # Console commands turn the switch on/off and stay open.
        game.open_console()
        for command, expected in (("nocooldown", True),
                                  ("cooldown_on", False),
                                  ("cooldown_off", True)):
            game.console.buffer = command
            game.console.submit(game)
            self.assertEqual(game.no_ability_cooldown, expected)
            self.assertTrue(game.show_console)
        game.console.buffer = ""
        game.close_console()
        game.set_no_ability_cooldown(True)
        for hero_class in CLASS_ORDER:
            game.switch_class(hero_class)
            self.assertTrue(game.player.no_ability_cooldown)
            for ability_key in list(game.player.abilities):
                self.assertTrue(game.engine.begin_ability(ability_key))
                self.assertEqual(game.player.cooldowns.get(ability_key, 0.0), 0.0)
                # Immediate second cast works on the same tick.
                self.assertTrue(game.engine.begin_ability(ability_key))
                self.assertIsNone(game.player.pending)
            game.engine.player_attack(None, aim=(game.player.x + 60,
                                                 game.player.y))
            self.assertEqual(game.player.attack_cooldown, 0.0)
        # F5 toggles it off again; new classes inherit the current setting.
        game._on_key(pygame.K_F5)
        self.assertFalse(game.no_ability_cooldown)
        game._on_key(pygame.K_F5)
        self.assertTrue(game.no_ability_cooldown)
        game.switch_class("harcos")
        self.assertTrue(game.player.no_ability_cooldown)

    def test_container_loot_one_of_one_chest_barrel_crate_urn(self):
        game = _dojo()
        kinds = {c.kind for c in game.level.dojo_containers}
        self.assertEqual(kinds, {"chest", "barrel", "crate", "urn"})
        for container in game.level.dojo_containers:
            preset = tuple(container.preset)
            self.assertEqual(len(preset), 1)
            game.player.x, game.player.y = container.x, container.y + 20
            key = game.loot_container(container)
            self.assertEqual(key, preset[0])
            self.assertTrue(container.opened)
            self.assertFalse(container.has_item)
            self.assertEqual(container.loot, [])
            # A second loot attempt can never duplicate the item.
            self.assertIsNone(game.loot_container(container))
            state = ContainerLoot.from_container(container)
            self.assertIsNone(state.loot_one(container, game.player, game))
        game.reset_containers()
        for container in game.level.dojo_containers:
            self.assertFalse(container.opened)
            self.assertTrue(container.has_item)
            self.assertEqual(tuple(container.loot), container.preset)

    def test_container_loot_full_inventory_overflows_to_ground(self):
        game = _dojo()
        player = game.player
        player.inventory = {f"filler_{i}": 1
                            for i in range(DOJO_INVENTORY_CAPACITY)}
        item = game.level.drop_item("bread", "consumable",
                                    9.5 * TILE, 14.5 * TILE)
        chest = next(c for c in game.level.dojo_containers
                     if c.kind == "chest")
        key = chest.preset[0]
        player.x, player.y = chest.x, chest.y + 20
        got = game.loot_container(chest)
        self.assertEqual(got, key)
        self.assertTrue(chest.opened)
        self.assertFalse(chest.has_item)
        self.assertEqual(chest.loot, [])
        ground = [it for it in game.level.items if it.key == key]
        self.assertEqual(len(ground), 1)
        self.assertNotIn(key, player.inventory)
        self.assertFalse(ground[0].fallen)
        self.assertEqual(game.level.chasm_falls, [])
        tiles = [(int(it.x // TILE), int(it.y // TILE))
                 for it in game.level.items]
        self.assertEqual(len(tiles), len(set(tiles)))
        self.assertIn(item, game.level.items)
        self.assertEqual(sum(1 for row in game.level.tiles
                             for tile in row if tile == 8), 0)

    def test_unified_loot_hover_outline_and_click(self):
        from game.core.loot_interaction import (
            LOOT_OUTLINE_COLOR, LootInteractionController,
        )
        game = _dojo()
        keeper = game.level.dojo_shopkeeper
        self.assertFalse(hasattr(game.level, "weapon_racks"))
        game.player.x, game.player.y = keeper.x, keeper.y + TILE
        game._clear_path()
        game.level.update_fov(game.player.x, game.player.y, force=True)
        game.renderer.focus(game.player)
        for _ in range(3):
            game.update(0.05)
            game.draw()
        self.assertIsInstance(game.loot_controller, LootInteractionController)
        targets = game.refresh_loot_targets()
        kinds = {target.kind for target in targets}
        # Unified targets: one shopkeeper NPC + the four light containers.
        self.assertEqual(kinds, {"shopkeeper", "chest", "barrel", "crate", "urn"})
        self.assertFalse(any(kind.startswith("rack") for kind in kinds))
        keeper_target = next(t for t in targets if t.kind == "shopkeeper")
        self.assertTrue(keeper_target.is_available())
        rect = keeper_target.screen_rect(game.renderer.camera)
        self.assertIsNotNone(rect)
        # Hover: thin light-blue contour appears only under the cursor.
        game.set_dojo_pointer((10, 300))
        game.draw()
        self.assertIsNone(game.hovered_loot)
        hovered = game.set_dojo_pointer(rect.center)
        game.draw()
        self.assertIsNotNone(hovered)
        self.assertIsNotNone(game.hovered_loot)
        self.assertEqual(game.hovered_loot.kind, "shopkeeper")
        self.assertIs(game.hovered_loot.target, keeper)
        outline_pixels = sum(
            1 for y in range(max(0, rect.top - 4), min(game.canvas.get_height(), rect.bottom + 4))
            for x in range(max(0, rect.left - 4), min(game.canvas.get_width(), rect.right + 4))
            if game.canvas.get_at((x, y))[:3] == LOOT_OUTLINE_COLOR)
        self.assertGreater(outline_pixels, 20)
        # Left click opens the modal free shop; Esc closes it again.
        game._on_click(rect.center, 1)
        self.assertTrue(game.dojo_shop_open)
        self.assertTrue(game.modal_active())
        game.set_dojo_pointer(rect.center)
        game.draw()
        self.assertIsNone(game.hovered_loot)
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.dojo_shop_open)
        self.assertFalse(game.paused)
        # Console, inventory and camera-drag block loot clicks.
        chest = next(c for c in game.level.dojo_containers
                     if c.kind == "chest")
        game.player.x, game.player.y = chest.x, chest.y - TILE * 0.8
        game._clear_path()
        game.renderer.camera.snap_to(chest.x / TILE, chest.y / TILE)
        game.update(0.05)
        game.draw()
        chest_target = next(t for t in game.refresh_loot_targets()
                            if t.target is chest)
        chest_rect = chest_target.screen_rect(game.renderer.camera)
        game.show_inventory = True
        game._on_click(chest_rect.center, 1)
        self.assertFalse(chest.opened)
        game.show_inventory = False
        game._drag = {"button": 2, "pos": (0, 0), "origin": (0, 0),
                      "distance": 0.0, "pan": False}
        game._on_click(chest_rect.center, 1)
        self.assertFalse(chest.opened)
        game._drag = None
        # Hover + left click on the chest loots it once and turns the outline off.
        game.set_dojo_pointer(chest_rect.center)
        game.draw()
        self.assertEqual(game.hovered_loot.kind, "chest")
        game._on_click(chest_rect.center, 1)
        self.assertTrue(chest.opened)
        self.assertFalse(chest.has_item)
        self.assertEqual(chest.loot, [])
        game.set_dojo_pointer(chest_rect.center)
        game.draw()
        self.assertIsNone(game.hovered_loot)
        # Far click auto-approaches through the shared pending interaction.
        barrel = next(c for c in game.level.dojo_containers
                      if c.kind == "barrel")
        game.player.x, game.player.y = barrel.x, barrel.y - TILE * 0.8
        game._clear_path()
        game.renderer.camera.snap_to(barrel.x / TILE, barrel.y / TILE)
        game.update(0.05)
        game.draw()
        barrel_target = next(t for t in game.refresh_loot_targets()
                             if t.target is barrel)
        barrel_rect = barrel_target.screen_rect(game.renderer.camera)
        game.player.x = barrel.x - 6 * TILE
        game._on_click(barrel_rect.center, 1)
        self.assertFalse(barrel.opened)
        self.assertIsNotNone(game.pending_interaction)
        self.assertEqual(game.pending_interaction[0], "dojo_loot")
        self.assertEqual(game.pending_interaction[1].kind, "barrel")
        self.assertIs(game.pending_interaction[1].target, barrel)
        game._execute_interaction(*game.pending_interaction)
        game._clear_path()
        self.assertTrue(barrel.opened)
        self.assertFalse(barrel.has_item)
        # Ground loot uses the same hover/click controller.
        item = game.level.drop_item("bread", "consumable",
                                    barrel.x, barrel.y - TILE)
        game.renderer.camera.snap_to(barrel.x / TILE, barrel.y / TILE)
        game.update(0.05)
        game.draw()
        ground_target = next(t for t in game.refresh_loot_targets()
                             if t.target is item)
        ground_rect = ground_target.screen_rect(game.renderer.camera)
        game.player.x, game.player.y = item.x - 10, item.y
        game.set_dojo_pointer(ground_rect.center)
        game.draw()
        self.assertEqual(game.hovered_loot.kind, "ground")
        game._on_click(ground_rect.center, 1)
        self.assertNotIn(item, game.level.items)
        self.assertIsNone(game.hovered_loot)

    def test_dojo_draws_and_smoke_test(self):
        game = _dojo()
        info = game.smoke_test()
        self.assertTrue(info["ok"])
        self.assertEqual(info["hero"], "harcos")
        self.assertEqual(info["racks"], 0)
        self.assertEqual(info["floor"], 1)
        self.assertEqual(info["zone"], "dojo")
        self.assertTrue(info["dojo_sandbox_only"])
        self.assertFalse(info["generator_loaded"])
        self.assertEqual(info["levels"], [1])
        self.assertEqual(info["shop_offers"], len(WEAPONS))
        self.assertEqual(info["shopkeeper"], "Dojo-boltos")
        self.assertTrue(info["shop_all_free"])
        self.assertTrue(info["shop_all_identified"])
        self.assertTrue(info["shop_all_plus_zero"])
        self.assertTrue(info["shop_none_cursed"])
        self.assertEqual(info["loot_targets"], 5)
        self.assertEqual(info["shop_coverage"]["missing"], [])
        self.assertEqual(info["shop_coverage"]["duplicates"], [])
        self.assertEqual(info["chasm_tiles"], 0)
        self.assertEqual(len(info["dummy_stats"]), 3)
        for stats in info["dummy_stats"]:
            self.assertGreater(stats["hits"], 0)
            self.assertGreater(stats["damage"], 0)
            self.assertGreater(stats["status_procs"], 0)
            self.assertTrue(stats["alive"])


if __name__ == "__main__":
    unittest.main()
