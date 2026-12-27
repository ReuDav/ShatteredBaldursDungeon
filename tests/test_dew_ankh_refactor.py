"""Tests for the Dew Vial / Dewdrop / Ankh blessing / Ankh revival refactor."""

import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.core.dew import (  # noqa: E402
    BLESSED_ANKH_FX_LIFE, BLESSED_ANKH_INVULNERABLE_SECONDS, DEWDROP_SPRITES,
    DEWDROP_DROP_CHANCE, DEW_VIAL_MAX, STANDARD_ANKH_SAFE_TILES, clamp_dew,
    dew_vial_heal_amount, dew_vial_sprite, dew_vial_stage,
    min_distance_to_hostiles_tiles,
)
from game.core.dew_diag import (  # noqa: E402
    assert_dew_ankh_assets, dew_model_diagnostics, dew_player_diagnostics,
)
from game.data.items import (  # noqa: E402
    item_display_color, item_display_name, item_visual,
)
from game.game import Game  # noqa: E402
from game.render3d.models import build_model  # noqa: E402


class _SfxRecorder:
    def __init__(self):
        self.events = []

    def play_sfx(self, name, volume=1.0, **_kwargs):
        self.events.append(name)
        return True

    def names(self):
        return [event for event in self.events]


class _FakeHostile:
    alive = True
    team = "enemy"

    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)


def _new_game(seed=101, cls="harcos"):
    game = Game(seed=seed)
    game.start_new_game(cls, seed=seed)
    return game


def _attach_sfx(game):
    """Recorder for both the Game-level and engine-level SFX calls."""
    sfx = _SfxRecorder()
    game.audio = sfx
    game.engine.audio = sfx
    return sfx


class TestDewModels(unittest.TestCase):
    def test_all_dew_assets_pass_diagnostics(self):
        report = assert_dew_ankh_assets()
        self.assertTrue(report["ok"])
        for name, info in report["vials"].items():
            self.assertGreaterEqual(info["faces"], 100, name)
            self.assertTrue(info["watertight"], name)
            self.assertGreater(info["signed_volume"], 0.0, name)
            self.assertTrue(info["uv_ok"], name)

    def test_vial_variants_are_distinct_and_uv_mapped(self):
        meshes = [build_model(name) for name in (
            "item_dew_vial_empty", "item_dew_vial_half", "item_dew_vial_full")]
        self.assertEqual(len({len(mesh.faces) for mesh in meshes}), 3)
        for mesh in meshes:
            self.assertEqual(len(mesh.uvs), len(mesh.vertices))
            self.assertTrue(all(0.0 <= u <= 1.0 and 0.0 <= v <= 1.0
                                for u, v in mesh.uvs))

    def test_vial_stage_sprites_and_build_cache(self):
        self.assertEqual(dew_vial_sprite(0), "item_dew_vial_empty")
        self.assertEqual(dew_vial_sprite(6), "item_dew_vial_empty")
        self.assertEqual(dew_vial_sprite(7), "item_dew_vial_half")
        self.assertEqual(dew_vial_sprite(19), "item_dew_vial_half")
        self.assertEqual(dew_vial_sprite(20), "item_dew_vial_full")
        self.assertEqual(dew_vial_stage(0), "empty")
        self.assertIs(build_model("item_dew_vial_full"),
                      build_model("item_dew_vial_full"))
        self.assertIs(build_model("dewdrop_2"), build_model("dewdrop_2"))

    def test_dewdrop_variants_have_no_eyeball_meshes(self):
        report = dew_model_diagnostics()
        droptops = set()
        for name in DEWDROP_SPRITES:
            info = report["dewdrops"][name]
            self.assertEqual(info["eyeball_faces"], 0, name)
            self.assertTrue(info["watertight"], name)
            self.assertGreaterEqual(info["faces"], 50, name)
            droptops.add(info["faces"])
        # Three distinct droplet silhouettes.
        self.assertEqual(len(droptops), 3)
        self.assertNotIn("eye", " ".join(DEWDROP_SPRITES))
        self.assertNotIn("eyeball", " ".join(
            str(part.id).lower() for part in build_model("dewdrop_1").parts))

    def test_blessed_ankh_model_is_ornate_white_and_watertight(self):
        info = dew_model_diagnostics()["blessed_ankh"]
        self.assertTrue(info["watertight"])
        self.assertGreater(info["white_faces"], 0)
        self.assertGreater(info["glow_faces"], 0)
        self.assertGreater(info["faces"], info["plain_ankh_faces"])


class TestDewTrampling(unittest.TestCase):
    def test_ten_percent_drop_rate_over_seeded_rolls(self):
        game = _new_game(seed=201)
        rng = random.Random(4242)
        hits = 0
        variants = set()
        trials = 3000
        for index in range(trials):
            variant = game._trample_dewdrop_roll(index, 0, rng)
            if variant is not None:
                hits += 1
                variants.add(variant)
        expected = trials * DEWDROP_DROP_CHANCE
        self.assertAlmostEqual(DEWDROP_DROP_CHANCE, 0.10)
        self.assertGreaterEqual(hits, expected - 35)
        self.assertLessEqual(hits, expected + 35)
        self.assertEqual(variants, {0, 1, 2})

    def test_trampling_collects_up_to_cap_20_and_swaps_stage(self):
        game = _new_game(seed=202)
        player = game.player
        sfx = _attach_sfx(game)
        level = game.level
        self.assertEqual(player.dew_charge, 0)
        self.assertEqual(player.item_count("dew_vial"), 1)
        for index in range(30):
            game.collect_dewdrop(index, 0, index % 3)
        self.assertEqual(player.dew_charge, DEW_VIAL_MAX)
        self.assertEqual(clamp_dew(player.dew_charge), 20)
        self.assertEqual(player.dew_charge, 20)
        self.assertEqual(item_visual("dew_vial", player), "item_dew_vial_full")
        self.assertEqual(item_display_name("dew_vial", player),
                         "Harmatfiola (20/20)")
        # Every collection within the cap rings the SFX.
        self.assertGreaterEqual(sfx.names().count("dewdrop"), 20)
        # Stage changes as the vial fills (empty -> half -> full).
        game.player.dew_charge = 5
        self.assertEqual(item_visual("dew_vial", player), "item_dew_vial_empty")
        game.player.dew_charge = 12
        self.assertEqual(item_visual("dew_vial", player), "item_dew_vial_half")
        # Trampling events are drained by the game update path.
        game.engine.rng = random.Random(777)
        level.trample_events.extend((i, 1) for i in range(400))
        game._collect_grass_tramples()
        self.assertEqual(level.trample_events, [])
        self.assertEqual(game.player.dew_charge, 20)

    def test_trample_grass_records_event_on_all_floors(self):
        game = _new_game(seed=203)
        level = game.level
        self.assertTrue(level.vegetation, "starter floor has tall grass")
        veg = level.vegetation[0]
        level.trample_events.clear()
        self.assertTrue(level.trample_grass(veg.tx, veg.ty))
        self.assertIn((veg.tx, veg.ty), level.trample_events)
        # Already trampled grass never fires again.
        self.assertFalse(level.trample_grass(veg.tx, veg.ty))
        self.assertEqual(level.trample_events.count((veg.tx, veg.ty)), 1)
        # A boss floor keeps the same grass-trample pipeline.
        game.load_floor(15)
        boss_level = game.level
        if boss_level.vegetation:
            event_veg = boss_level.vegetation[0]
            boss_level.trample_events.clear()
            self.assertTrue(boss_level.trample_grass(event_veg.tx,
                                                     event_veg.ty))
            self.assertIn((event_veg.tx, event_veg.ty),
                          boss_level.trample_events)


class TestDewDrinking(unittest.TestCase):
    def test_proportional_heal_math(self):
        self.assertEqual(dew_vial_heal_amount(80, 5), 20)
        self.assertEqual(dew_vial_heal_amount(80, 20), 80)
        self.assertEqual(dew_vial_heal_amount(80, 10), 40)
        self.assertEqual(dew_vial_heal_amount(80, 0), 0)
        self.assertEqual(dew_vial_heal_amount(100, 1), 5)
        self.assertEqual(dew_vial_heal_amount(80, 99), 80)

    def test_drink_heals_proportionally_and_empties_the_vial(self):
        game = _new_game(seed=204)
        player = game.player
        player.max_hp = 80
        player.hp = 30
        player.dew_charge = 5
        sfx = _attach_sfx(game)
        self.assertTrue(game.engine.use_item("dew_vial"))
        self.assertEqual(player.hp, 50)          # 30 + round(80 * 5 / 20)
        self.assertEqual(player.dew_charge, 0)   # consumed on drink
        self.assertEqual(player.item_count("dew_vial"), 1)  # vial stays
        self.assertIn("drink", sfx.names())

    def test_full_vial_heals_to_max_and_never_overheals(self):
        game = _new_game(seed=205)
        player = game.player
        player.max_hp = 80
        player.hp = 1
        player.dew_charge = 20
        self.assertTrue(game.engine.use_item("dew_vial"))
        self.assertEqual(player.hp, 80)
        self.assertEqual(player.dew_charge, 0)
        # Already full HP: heal is capped at max HP.
        player.hp = 80
        player.dew_charge = 20
        self.assertTrue(game.engine.use_item("dew_vial"))
        self.assertEqual(player.hp, 80)
        self.assertEqual(player.dew_charge, 0)

    def test_empty_vial_does_not_drink(self):
        game = _new_game(seed=206)
        player = game.player
        player.dew_charge = 0
        player.hp = 10
        self.assertFalse(game.engine.use_item("dew_vial"))
        self.assertEqual(player.hp, 10)
        self.assertEqual(player.dew_charge, 0)


class TestAnkhBlessing(unittest.TestCase):
    def test_blessing_requires_full_vial_and_consumes_it(self):
        game = _new_game(seed=207)
        player = game.player
        player.add_item("ankh")
        player.dew_charge = 19
        self.assertFalse(game.bless_ankh())
        self.assertFalse(player.ankh_blessed)
        self.assertEqual(player.dew_charge, 19)
        self.assertEqual(item_visual("ankh", player), "item_ankh")
        player.dew_charge = 20
        self.assertTrue(game.bless_ankh())
        self.assertTrue(player.ankh_blessed)
        self.assertEqual(player.dew_charge, 0)
        self.assertEqual(player.item_count("ankh"), 1)
        self.assertEqual(item_visual("ankh", player), "item_ankh_blessed")
        self.assertEqual(item_display_name("ankh", player), "Megáldott Ankh")
        color = item_display_color("ankh", player)
        self.assertTrue(all(channel >= 245 for channel in color))
        # Blessing again is rejected while already blessed.
        player.dew_charge = 20
        self.assertFalse(game.bless_ankh())
        self.assertEqual(player.dew_charge, 20)

    def test_use_item_routes_ankh_click_to_blessing(self):
        game = _new_game(seed=208)
        player = game.player
        player.add_item("ankh")
        player.dew_charge = 20
        game._use_item("ankh")
        self.assertTrue(player.ankh_blessed)
        self.assertEqual(player.dew_charge, 0)

    def test_ui_tooltip_and_blink_draw_with_blessed_ankh(self):
        from game.ui.inventory_panel import _draw_blessed_ankh_blink
        game = _new_game(seed=209)
        player = game.player
        player.add_item("ankh")
        player.dew_charge = 20
        self.assertTrue(game.bless_ankh())
        player.dew_charge = 12
        surf = pygame.Surface((1280, 720))
        # Must not raise for the blessed Ankh or the Dew Vial tooltips.
        game.hud._item_tooltip(surf, game, (300, 300), "consumable", "ankh")
        game.hud._item_tooltip(surf, game, (300, 300), "consumable",
                               "dew_vial")
        cell = pygame.Rect(40, 40, 72, 72)
        _draw_blessed_ankh_blink(surf, cell)
        diag = dew_player_diagnostics(game)
        self.assertTrue(diag["ankh_blessed"])
        self.assertEqual(diag["ankh_sprite"], "item_ankh_blessed")
        self.assertEqual(diag["vial_sprite"], "item_dew_vial_half")


class TestBlessedAnkhRevival(unittest.TestCase):
    def _prepared_game(self, seed=301):
        game = _new_game(seed=seed)
        player = game.player
        player.add_item("ankh")
        player.add_item("bread", 3)
        player.add_item("heal_potion", 2)
        player.dew_charge = 20
        self.assertTrue(game.bless_ankh())
        self.assertTrue(player.ankh_blessed)
        self.assertEqual(player.dew_charge, 0)
        return game

    def test_blessed_revival_preserves_floor_and_revives_in_place(self):
        game = self._prepared_game(seed=301)
        player, level, engine = game.player, game.level, game.engine
        sfx = _attach_sfx(game)
        start_x, start_y = player.x, player.y
        explored_before = set(level.explored)
        entities_before = list(level.entities)
        enemy_positions = [(m.x, m.y) for m in level.entities
                           if m is not player and getattr(m, "alive", False)]
        items_before = sum(player.inventory.values())
        backpacks_before = len(level.backpacks)
        # The hero falls.
        player.hp = 0
        player.alive = False
        engine.player_dead = True
        self.assertTrue(game._try_ankh_revival())
        # Ankh removed at once; inventory and vials kept intact.
        self.assertEqual(player.item_count("ankh"), 0)
        self.assertFalse(player.ankh_blessed)
        self.assertEqual(sum(player.inventory.values()), items_before - 1)
        self.assertEqual(player.item_count("bread"), 3)
        self.assertTrue(player.alive)
        self.assertFalse(engine.player_dead)
        # Revived in place at 70-100% max HP with 5 s invulnerability.
        self.assertEqual((player.x, player.y), (start_x, start_y))
        self.assertGreaterEqual(player.hp, int(player.max_hp * 0.70) - 1)
        self.assertLessEqual(player.hp, player.max_hp)
        self.assertAlmostEqual(player.invulnerable_timer,
                               BLESSED_ANKH_INVULNERABLE_SECONDS)
        self.assertEqual(player.invulnerable_timer, 5.0)
        # Damage is eaten during the 5 s grace.
        before = player.hp
        self.assertEqual(engine.apply_damage(player, 25, "physical", None), 0)
        self.assertEqual(player.hp, before)
        # Entire floor state preserved: exploration, enemies, loot, position.
        self.assertEqual(level.explored, explored_before)
        self.assertEqual(len(level.entities), len(entities_before))
        self.assertEqual(len(level.backpacks), backpacks_before)
        self.assertEqual(
            [(m.x, m.y) for m in level.entities
             if m is not player and getattr(m, "alive", False)],
            enemy_positions)
        # Golden light bursts, rain and SFX.
        self.assertGreaterEqual(len(engine.visuals), 3)
        self.assertGreater(engine.ankh_rain_timer, 0.0)
        self.assertIn("ankh", sfx.names())
        info = game.ankh_revival_info
        self.assertTrue(info["floor_preserved"])
        self.assertTrue(info["removed"])

    def test_rising_blessed_ankh_fx_lasts_exactly_two_seconds(self):
        game = self._prepared_game(seed=302)
        player, engine = game.player, game.engine
        player.hp = 0
        player.alive = False
        engine.player_dead = True
        self.assertTrue(game._try_ankh_revival())
        fx = engine.blessed_ankh_fx
        self.assertIsNotNone(fx)
        self.assertEqual(fx["life"], BLESSED_ANKH_FX_LIFE)
        self.assertEqual(fx["life"], 2.0)
        self.assertGreater(fx["rise_tiles"], 0.0)
        self.assertEqual(fx["age"], 0.0)
        self.assertAlmostEqual(fx["x"], player.x)
        self.assertAlmostEqual(fx["y"], player.y)
        engine._update_blessed_ankh_fx(1.0)
        self.assertIs(engine.blessed_ankh_fx, fx)
        self.assertAlmostEqual(fx["age"], 1.0)
        self.assertAlmostEqual(1.0 - (fx["age"] / fx["life"]) ** 2, 0.75)
        engine._update_blessed_ankh_fx(0.99)
        self.assertIsNotNone(engine.blessed_ankh_fx)
        engine._update_blessed_ankh_fx(0.02)
        self.assertIsNone(engine.blessed_ankh_fx)

    def test_normal_engine_update_ages_the_fx(self):
        game = self._prepared_game(seed=303)
        player, engine = game.player, game.engine
        player.hp = 0
        player.alive = False
        engine.player_dead = True
        self.assertTrue(game._try_ankh_revival())
        self.assertIsNotNone(engine.blessed_ankh_fx)
        # The engine clamps one tick to 0.05 s: 10 ticks = 0.5 s.
        for _ in range(10):
            engine.update(0.05)
        self.assertIsNotNone(engine.blessed_ankh_fx)
        self.assertAlmostEqual(engine.blessed_ankh_fx["age"], 0.5, places=3)
        for _ in range(31):
            engine.update(0.05)
        self.assertIsNone(engine.blessed_ankh_fx)

    def test_low_hp_revive_fraction_stays_in_range(self):
        game = self._prepared_game(seed=304)
        player, engine = game.player, game.engine
        for _ in range(8):
            player.dew_charge = 20
            player.ankh_blessed = False
            player.add_item("ankh")
            self.assertTrue(game.bless_ankh())
            player.hp = 0
            player.alive = False
            engine.player_dead = True
            self.assertTrue(game._try_ankh_revival())
            self.assertGreaterEqual(player.hp,
                                    int(player.max_hp * 0.70) - 1)
            self.assertLessEqual(player.hp, player.max_hp)


class TestStandardAnkhSafePlacement(unittest.TestCase):
    def test_standard_revival_places_hero_20_tiles_from_hostiles(self):
        game = _new_game(seed=401)
        player, level = game.player, game.level
        player.add_item("ankh")
        player.add_item("bread", 2)
        # A hostile right next to the hero makes the old random spot unsafe.
        level.entities.append(_FakeHostile(player.x + TILE, player.y))
        level.entities.append(_FakeHostile(player.x, player.y + TILE))
        player.hp = 0
        player.alive = False
        game.engine.player_dead = True
        self.assertTrue(game._try_ankh_revival())
        self.assertFalse(player.ankh_blessed)
        hostiles = [(e.x, e.y) for e in level.entities
                    if getattr(e, "alive", False)
                    and getattr(e, "team", "enemy") != "player"]
        distance = min_distance_to_hostiles_tiles(player.x, player.y,
                                                  hostiles, TILE)
        self.assertGreaterEqual(distance, STANDARD_ANKH_SAFE_TILES - 1e-6)
        info = game.ankh_revival_info
        self.assertEqual(info["kind"], "standard")
        self.assertFalse(info["fallback"])

    def test_standard_revival_fallback_logs_explicit_diagnostic(self):
        game = _new_game(seed=402)
        player, level = game.player, game.level
        player.add_item("ankh")
        # Pack hostiles densely over the whole floor: no tile can be 20 away.
        step = max(1, int(STANDARD_ANKH_SAFE_TILES // 2))
        for ty in range(0, level.h, step):
            for tx in range(0, level.w, step):
                level.entities.append(_FakeHostile((tx + 0.5) * TILE,
                                                   (ty + 0.5) * TILE))
        player.hp = 0
        player.alive = False
        game.engine.player_dead = True
        self.assertTrue(game._try_ankh_revival())
        info = game.ankh_revival_info
        self.assertTrue(info["fallback"])
        self.assertGreater(info["safe_distance_tiles"], 0.0)
        # Diagnostics stay out of the combat log history (and out of the
        # visible stream), but the debug channel keeps the explicit record.
        texts = [text for text in game.log.diagnostics
                 if "[ankh]" in text]
        self.assertTrue(any("tartalék" in text for text in texts), texts)
        self.assertFalse(any("[ankh]" in entry.text
                             for entry in game.log.entries))
        # The chosen tile is the farthest/safest verified tile on the floor.
        hostiles = [(e.x, e.y) for e in level.entities
                    if e is not player and getattr(e, "alive", False)
                    and getattr(e, "team", "enemy") != "player"]
        chosen = min_distance_to_hostiles_tiles(player.x, player.y,
                                                hostiles, TILE)
        self.assertGreaterEqual(chosen,
                                info["safe_distance_tiles"] - 1e-6)
        safe_count = 0
        radius = getattr(player, "radius", 11)
        for ty in range(1, level.h - 1):
            for tx in range(1, level.w - 1):
                cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not level.is_on_floor(cx, cy, radius):
                    continue
                if min_distance_to_hostiles_tiles(
                        cx, cy, hostiles, TILE) >= STANDARD_ANKH_SAFE_TILES:
                    safe_count += 1
        self.assertEqual(safe_count, 0)

    def test_blessed_revival_skips_standard_relocation(self):
        game = _new_game(seed=403)
        player = game.player
        player.add_item("ankh")
        player.add_item("bread", 2)
        player.dew_charge = 20
        self.assertTrue(game.bless_ankh())
        start = (player.x, player.y)
        player.hp = 0
        player.alive = False
        game.engine.player_dead = True
        self.assertTrue(game._try_ankh_revival())
        self.assertEqual((player.x, player.y), start)
        self.assertEqual(player.item_count("bread"), 2)


class TestDewAnkhSaveRoundTrip(unittest.TestCase):
    def test_dew_charge_and_blessed_ankh_survive_save_load(self):
        from game.core.save_txt import apply_save, save_game, read_save
        import tempfile
        from pathlib import Path
        game = _new_game(seed=601)
        player = game.player
        player.add_item("ankh")
        player.dew_charge = 14
        player.ankh_blessed = True
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(game, slot=1, directory=Path(tmp))
            data = read_save(path)
            self.assertEqual(data.warnings, [])
            self.assertEqual(data.dew_charge, 14)
            self.assertTrue(data.ankh_blessed)
            fresh = _new_game(seed=602)
            apply_save(fresh, data)
            self.assertEqual(fresh.player.dew_charge, 14)
            self.assertTrue(fresh.player.ankh_blessed)
            self.assertGreaterEqual(fresh.player.item_count("dew_vial"), 1)
            self.assertEqual(item_visual("ankh", fresh.player),
                             "item_ankh_blessed")


class TestDewAnkhRendering(unittest.TestCase):
    def test_dewdrop_and_blessed_ankh_fx_draw_without_error(self):
        game = _new_game(seed=501)
        player, engine = game.player, game.engine
        player.add_item("ankh")
        player.dew_charge = 20
        self.assertTrue(game.bless_ankh())
        engine.spawn_dewdrop_fx(player.x, player.y, 2)
        game.draw()
        self.assertIsNotNone(renderer_overlay(game))
        # Revive trigger with the rising FX and draw at two ages.
        player.hp = 0
        player.alive = False
        engine.player_dead = True
        self.assertTrue(game._try_ankh_revival())
        game.draw()
        engine.update(0.6)
        game.draw()
        self.assertIsNotNone(engine.blessed_ankh_fx)
        # Expired FX leave nothing to draw and must not raise.
        engine._update_blessed_ankh_fx(2.0)
        game.draw()
        self.assertIsNone(engine.blessed_ankh_fx)


def renderer_overlay(game):
    """True when the renderer drew FX through its reusable overlay."""
    size = game.screen.get_size()
    overlay = getattr(game.renderer, "_fx_overlay", None)
    return overlay if overlay is not None and overlay.get_size() == size \
        else None


if __name__ == "__main__":
    unittest.main()
