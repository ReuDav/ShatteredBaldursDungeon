"""Tests for full-vial Dewdrop drinking, combat log cleanup and the dropdown
filter with Hungarian criteria."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.core.combat_log import (  # noqa: E402
    FILTER_KEYS, FILTER_LABELS, FILTER_OPTIONS, MAX_LOG_CHARS, CombatLog,
    is_log_noise, message_style_violations, sanitize_log_text,
)
from game.core.dew import (  # noqa: E402
    DEW_FULL_HP_MESSAGE, DEW_VIAL_MAX, dewdrop_drink_heal,
)
from game.game import Game  # noqa: E402


def _new_game(seed=701):
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    return game


class TestFullVialDewdropDrinking(unittest.TestCase):
    def test_scaled_heal_formula(self):
        expected = {1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3,
                    9: 4, 12: 5, 26: 9}
        for level, amount in expected.items():
            self.assertEqual(dewdrop_drink_heal(level), amount, level)
        self.assertEqual(dewdrop_drink_heal(0), 1)
        self.assertEqual(dewdrop_drink_heal(None), 1)

    def test_full_vial_drinks_dewdrop_for_level_scaled_heal(self):
        game = _new_game(seed=710)
        player = game.player
        player.max_hp = 100
        player.dew_charge = DEW_VIAL_MAX
        for level, heal in ((1, 1), (2, 1), (3, 2), (5, 2), (6, 3), (8, 3),
                            (9, 4)):
            player.level = level
            player.hp = 50
            self.assertTrue(game.collect_dewdrop(2, 2, 0), level)
            self.assertEqual(player.hp, 50 + heal, level)
            self.assertEqual(player.dew_charge, DEW_VIAL_MAX, level)
            self.assertTrue(any(entry.text ==
                                f"Harmatcsepp: +{heal} HP ({50 + heal}/100)."
                                for entry in game.log.entries))

    def test_heal_is_capped_at_max_hp(self):
        game = _new_game(seed=711)
        player = game.player
        player.max_hp = 40
        player.level = 12
        player.dew_charge = DEW_VIAL_MAX
        player.hp = 38
        self.assertTrue(game.collect_dewdrop(3, 3, 1))
        self.assertEqual(player.hp, 40)
        self.assertEqual(player.dew_charge, DEW_VIAL_MAX)

    def test_full_vial_and_full_hp_leaves_dewdrop_on_floor(self):
        game = _new_game(seed=712)
        player = game.player
        player.dew_charge = DEW_VIAL_MAX
        player.hp = player.max_hp
        before_entries = len(game.log.entries)
        self.assertFalse(game.collect_dewdrop(4, 5, 2))
        self.assertEqual(player.dew_charge, DEW_VIAL_MAX)
        self.assertEqual(player.hp, player.max_hp)
        # Not consumed: the Dewdrop is stored on the floor for later.
        self.assertIn({"tx": 4, "ty": 5, "variant": 2},
                      game.level.floor_dewdrops)
        new_texts = [entry.text for entry in game.log.entries[before_entries:]]
        self.assertIn(DEW_FULL_HP_MESSAGE, new_texts)
        self.assertEqual(DEW_FULL_HP_MESSAGE, "Teljesen egészséges vagy.")
        # Same full state again does not duplicate the floor entry.
        game.collect_dewdrop(4, 5, 2)
        self.assertEqual(len(game.level.floor_dewdrops), 1)
        # Later, at lower HP, walking to the tile consumes it and drinks it.
        player.hp = player.max_hp - 10
        player.level = 6
        player.x = (4 + 0.5) * TILE
        player.y = (5 + 0.5) * TILE
        game._collect_floor_dewdrops()
        self.assertEqual(game.level.floor_dewdrops, [])
        self.assertEqual(player.hp, player.max_hp - 10 + 3)
        self.assertEqual(player.dew_charge, DEW_VIAL_MAX)

    def test_floor_dewdrop_fills_vial_when_space_frees(self):
        game = _new_game(seed=713)
        player = game.player
        player.dew_charge = DEW_VIAL_MAX
        player.hp = player.max_hp
        game.collect_dewdrop(6, 6, 0)
        self.assertEqual(len(game.level.floor_dewdrops), 1)
        # Blessing empties the vial; the floor Dewdrop now fills it again.
        player.add_item("ankh")
        self.assertTrue(game.bless_ankh())
        self.assertEqual(player.dew_charge, 0)
        player.x = (6 + 0.5) * TILE
        player.y = (6 + 0.5) * TILE
        game._collect_floor_dewdrops()
        self.assertEqual(player.dew_charge, 1)
        self.assertEqual(game.level.floor_dewdrops, [])


class TestCombatLogCleanup(unittest.TestCase):
    def test_noise_is_dropped_and_kept_in_diagnostics(self):
        log = CombatLog()
        noise = (
            "[diag] DM-300 ellenőrzés -> OK",
            "[encounter] DM-300 aggro: látótér-aktiválás.",
            "[toxic] cél=(1, 2) sugár=3",
            "[sfx] Kőtörés SFX: DM-300 falbontás.",
            "[boss] Boss Slain SFX (goo) - játékok száma: 1.",
            "[cutscene] minden zárókapu eltűnt a mélyben",
            "[ankh] biztonságos hely: 20.0 mező",
            "[debug] dm300 phase: HP 100/100",
            "DEBUG: teljes gyógyítás.",
            "ez azért történt, mert azaz nagyon fontos",
        )
        for text in noise:
            self.assertIsNone(sanitize_log_text(text), text)
            self.assertIsNone(log.add(text, "system"))
        self.assertEqual(log.entries, [])
        self.assertEqual(log.visible(), [])
        # Every diagnostic/debug line is kept in the debug channel instead.
        self.assertEqual(len(log.diagnostics),
                         sum(1 for text in noise if is_log_noise(text)))
        self.assertTrue(is_log_noise("[diag] x"))

    def test_history_has_zero_verbose_or_debug_entries(self):
        log = CombatLog()
        log.add("Goo: vízből regenerálódik. Kerüld a robbanó csapást!", "boss")
        log.add("Patkány: 4 sebzés (32/40 HP).", "damage")
        log.add("Kis gyógyital: +12 HP (40/48 HP).", "heal")
        log.add("Teljesen egészséges vagy.", "system")
        self.assertEqual(log.style_violations(), [])
        self.assertEqual(message_style_violations(log.entries), [])
        for entry in log.entries:
            self.assertLessEqual(len(entry.text), MAX_LOG_CHARS)
            self.assertFalse(entry.text.startswith("["))
            self.assertFalse(entry.text.upper().startswith("DEBUG"))
        self.assertEqual(log.entries[0].text, "Goo: vízből regenerálódik.")
        self.assertIn("Teljesen egészséges vagy.", [e.text for e in log.entries])


class TestLogDropdownFilters(unittest.TestCase):
    def test_hungarian_filter_options(self):
        self.assertEqual(FILTER_KEYS,
                         ("all", "combat", "damage", "heal", "items",
                          "status", "system"))
        self.assertEqual(tuple(label for _k, label in FILTER_OPTIONS),
                         ("Mind", "Harc", "Sebzés", "Gyógyítás", "Tárgyak",
                          "Állapot", "Rendszer/Átkelés"))
        self.assertEqual(FILTER_LABELS["system"], "Rendszer/Átkelés")

    def test_filters_select_exact_entries(self):
        log = CombatLog()
        log.add("Patkány: 4 sebzés (32/40 HP).", "damage")
        log.add("Kard: 7 sebzés a goblinra.", "combat")
        log.add("DM-300 felébred!", "boss")
        log.add("Kis gyógyital: +12 HP (40/48 HP).", "heal")
        log.add("Harmatcsepp: +2 HP (30/48 HP).", "heal")
        log.add("Zsákmány: arany x12.", "loot")
        log.add("Méreg ital: 10 mp méreg.", "damage")
        log.add("Sietés: 20 mp.", "magic")
        log.add("--- 1. szint: Csatornarendszer ---", "system")
        log.add("Lejártál a 2. szintre.", "system")
        total = len(log.entries)
        self.assertEqual(len(log.visible()), total)
        expectations = {
            "combat": {"Kard: 7 sebzés a goblinra.", "DM-300 felébred!"},
            "damage": {"Patkány: 4 sebzés (32/40 HP).",
                       "Méreg ital: 10 mp méreg."},
            "heal": {"Kis gyógyital: +12 HP (40/48 HP).",
                     "Harmatcsepp: +2 HP (30/48 HP)."},
            "items": {"Zsákmány: arany x12."},
            "status": {"Sietés: 20 mp."},
            "system": {"--- 1. szint: Csatornarendszer ---",
                       "Lejártál a 2. szintre."},
        }
        for key, texts in expectations.items():
            log.set_filter(key)
            self.assertEqual({entry.text for entry in log.visible()}, texts,
                             key)
        log.set_filter("all")
        self.assertEqual(len(log.visible()), total)
        # The cached list is reused (zero allocation per visible() call).
        self.assertIs(log.visible(), log.visible())
        # Cycle order follows the dropdown options.
        log.set_filter("all")
        seen = [log.cycle_filter() for _ in range(len(FILTER_KEYS))]
        self.assertEqual(seen, list(FILTER_KEYS[1:]) + ["all"])

    def test_hud_dropdown_click_applies_filter_immediately(self):
        game = _new_game(seed=720)
        game.log.add("Kard: 7 sebzés.", "combat")
        game.log.add("Kis gyógyital: +12 HP (40/48 HP).", "heal")
        game.draw()
        self.assertFalse(game.hud.log_dropdown_open)
        btn = game.hud.log_filter_rect
        self.assertGreater(btn.width, 0)
        self.assertTrue(game.hud.log_filter_click(btn.center, game.log))
        game.draw()
        self.assertTrue(game.hud.log_dropdown_open)
        items = {key: row for row, key in game.hud.log_dropdown_items}
        self.assertEqual(set(items), set(FILTER_KEYS))
        self.assertTrue(game.hud.log_filter_click(items["heal"].center,
                                                 game.log))
        self.assertEqual(game.log.filter, "heal")
        self.assertFalse(game.hud.log_dropdown_open)
        self.assertEqual([e.text for e in game.log.visible()],
                         ["Kis gyógyital: +12 HP (40/48 HP)."])
        self.assertEqual(game.log.filter_label(), "Gyógyítás")
        game.draw()
        # Immediate: the filter button label now shows the Hungarian choice.
        self.assertGreater(game.hud.log_filter_rect.width, 0)


if __name__ == "__main__":
    unittest.main()
