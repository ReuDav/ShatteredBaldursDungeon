"""Tests for the encrypted ``slot<N>.sav`` save slots.

The payload is still line oriented text, but it is sealed: a slot has its own
derived key, the ciphertext is signed, and a damaged or hand-edited file is
deleted with a readable notice instead of being loaded.
"""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.data.traps import TRAP_TYPES  # noqa: E402
from game.core.save_txt import (  # noqa: E402
    SaveError, SaveIntegrityError, list_saves, list_slots, load_game_file,
    parse_save, read_save, save_block_reason, save_game, serialize_game,
    take_save_notices,
)
from game.core.status import make_effect  # noqa: E402
from game.game import Game  # noqa: E402


def _flip_body_char(text: str) -> str:
    """Change one ciphertext character, as a hand edit or a damaged disk would."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("BODY="):
            body = line[5:]
            middle = len(body) // 2
            replacement = "A" if body[middle] != "A" else "B"
            lines[index] = "BODY=" + body[:middle] + replacement + body[middle + 1:]
            return "\n".join(lines) + "\n"
    raise AssertionError("no BODY line in the sealed save")


class TestSaveTxt(unittest.TestCase):
    def setUp(self):
        take_save_notices()
        self.tmp = Path(tempfile.mkdtemp(prefix="doteye-save-"))
        self.game = Game(seed=4242)

    def tearDown(self):
        take_save_notices()
        for path in self.tmp.glob("*"):
            path.unlink(missing_ok=True)
        self.tmp.rmdir()

    def test_roundtrip_preserves_character_and_floor(self):
        game = self.game
        game.start_new_game("zsivany", seed=4242)
        game.load_floor(3, intro=False)
        player = game.player
        player.hp = 19
        player.gold = 57
        player.gain_xp(250, game.engine.roller)
        player.add_item("heal_potion", 2)
        player.equip("dagger")
        player.statuses.add(make_effect("shield"))
        player.x, player.y = 321.5, 654.25

        path = save_game(game, slot=2, directory=self.tmp)
        self.assertEqual(path.name, "slot2.sav")
        text = path.read_text(encoding="utf-8")
        # The file is a sealed container, not readable game state.
        self.assertIn("SBDSAV=2", text)
        self.assertIn("MAC=", text)
        self.assertNotIn("CLASS=", text)
        self.assertNotIn("heal_potion", text)
        self.assertNotIn("A Mélység Vándora", text)

        other = Game(seed=1)
        other.start_new_game("harcos", seed=1)
        loaded = load_game_file(other, path)
        self.assertEqual(loaded.hero_class, "zsivany")
        self.assertEqual(other.player.class_name, "Zsivány")
        self.assertEqual(other.floor, 3)
        self.assertEqual(other.player.x, 321.5)
        self.assertEqual(other.player.y, 654.25)
        self.assertEqual(other.player.hp, player.hp)
        self.assertEqual(other.player.gold, 57)
        self.assertEqual(other.player.weapon_key, "dagger")
        self.assertIn("shield", other.player.statuses.effects)
        self.assertGreaterEqual(other.player.item_count("heal_potion"), 3)

    def test_poisoned_dagger_count_roundtrip(self):
        game = self.game
        game.start_new_game("zsivany", seed=4242)
        player = game.player
        player.add_item("poisoned_dagger")
        player.add_item("poisoned_dagger")
        count = player.item_count("poisoned_dagger")
        self.assertEqual(count, 2)   # the rogue starts with a plain dagger
        path = save_game(game, slot=1, directory=self.tmp)
        self.assertEqual(read_save(path).items["poisoned_dagger"], count)

        other = Game(seed=9)
        other.start_new_game("harcos", seed=9)
        load_game_file(other, path)
        self.assertEqual(other.player.item_count("poisoned_dagger"), count)

    def test_trap_states_roundtrip(self):
        game = self.game
        game.start_new_game("harcos", seed=4242)
        game.load_floor(2, intro=False)
        traps = game.level.traps
        self.assertGreaterEqual(len(traps), 3)
        hidden = next(i for i, trap in enumerate(traps) if TRAP_TYPES[trap.key].hidden)
        seen, sprung = [i for i in range(len(traps)) if i != hidden][:2]
        traps[hidden].armed, traps[hidden].revealed = True, False
        traps[seen].armed, traps[seen].revealed = True, True
        traps[sprung].armed, traps[sprung].revealed = False, True

        path = save_game(game, slot=4, directory=self.tmp)
        data = read_save(path)
        states = dict(data.floor_states[2]["trap_states"])
        self.assertNotIn(hidden, states)
        self.assertEqual(states[seen], "discovered")
        self.assertEqual(states[sprung], "triggered")

        other = Game(seed=1)
        other.start_new_game("harcos", seed=1)
        load_game_file(other, path)
        loaded = other.level.traps
        self.assertFalse(loaded[hidden].revealed)
        self.assertEqual(loaded[hidden].state, "undiscovered")
        self.assertTrue(loaded[seen].armed)
        self.assertTrue(loaded[seen].revealed)
        self.assertEqual(loaded[seen].state, "discovered")
        self.assertFalse(loaded[sprung].armed)
        self.assertTrue(loaded[sprung].revealed)
        self.assertEqual(loaded[sprung].state, "triggered")

    def test_opened_door_state_roundtrip(self):
        from game.core.world import DOOR
        game = self.game
        game.start_new_game("harcos", seed=4242)
        level = game.level
        door = next(((tx, ty) for ty in range(level.h) for tx in range(level.w)
                     if level.tile(tx, ty) == DOOR), None)
        self.assertIsNotNone(door)
        level.open_door(*door)
        path = save_game(game, slot=3, directory=self.tmp)
        other = Game(seed=1)
        other.start_new_game("harcos", seed=1)
        load_game_file(other, path)
        self.assertIn(door, other.level.opened_doors)

    def test_clean_save_roundtrip_has_no_warnings(self):
        game = self.game
        game.start_new_game("harcos", seed=4242)
        game.player.add_item("upgrade_scroll", 2)
        path = save_game(game, slot=2, directory=self.tmp)
        data = read_save(path)
        # The writer's own fields must never be reported as unknown on load.
        self.assertEqual(data.warnings, [])
        self.assertEqual(dict(data.items).get("upgrade_scroll"), 2)

    def test_comments_blank_lines_and_unknown_fields(self):
        game = self.game
        game.start_new_game("varazslo", seed=11)
        text = serialize_game(game)
        text = "# fejléc\n\n" + text + "\nUNKNOWN_FIELD=hello\n\n# lábjegyzet\n"
        data = parse_save(text, source="teszt.txt")
        self.assertEqual(data.hero_class, "varazslo")
        self.assertTrue(any("UNKNOWN_FIELD" in warning for warning in data.warnings))

    def test_missing_required_field_is_reported(self):
        with self.assertRaises(SaveError) as context:
            parse_save("VERSION=1\nSEED=1\nDUNGEON_LEVEL=1\n")
        self.assertIn("hiányzó", str(context.exception))

    def test_bad_number_is_reported(self):
        game = self.game
        game.start_new_game("harcos", seed=5)
        text = serialize_game(game).replace("HP=", "HP=not_a_number", 1)
        with self.assertRaises(SaveError) as context:
            parse_save(text)
        self.assertIn("HP", str(context.exception))

    def test_unknown_class_falls_back_with_warning(self):
        game = self.game
        game.start_new_game("harcos", seed=5)
        text = serialize_game(game).replace("CLASS=harcos", "CLASS=dragon")
        data = parse_save(text)
        self.assertEqual(data.hero_class, "harcos")
        self.assertTrue(any("kaszt" in warning.lower() for warning in data.warnings))

    def test_corrupt_slot_is_deleted_and_reported(self):
        game = self.game
        game.start_new_game("koborlo", seed=8)
        save_game(game, slot=1, directory=self.tmp)
        broken = self.tmp / "slot2.sav"
        broken.write_text("VERSION=1\nSEED=x\n", encoding="utf-8")

        metas = list_saves(self.tmp)
        self.assertEqual(len(metas), 1)
        self.assertTrue(metas[0].valid)
        self.assertEqual(metas[0].class_name, "Kóborló")
        self.assertFalse(broken.exists())
        notices = take_save_notices()
        self.assertTrue(any("slot2.sav" in notice and "törölte" in notice
                            for notice in notices), notices)

    def test_hand_edited_save_fails_the_signature_and_is_deleted(self):
        game = self.game
        game.start_new_game("harcos", seed=12)
        path = save_game(game, slot=1, directory=self.tmp)
        path.write_text(_flip_body_char(path.read_text(encoding="utf-8")),
                        encoding="utf-8")
        with self.assertRaises(SaveIntegrityError):
            read_save(path)
        # list_slots also refuses it and removes every corrupt file.
        self.assertEqual(list_slots(self.tmp), [None, None, None])
        self.assertFalse(path.exists())
        self.assertTrue(any("módosít" in notice for notice in take_save_notices()))

    def test_a_slot_copied_to_another_number_is_rejected(self):
        game = self.game
        game.start_new_game("harcos", seed=13)
        first = save_game(game, slot=1, directory=self.tmp)
        (self.tmp / "slot2.sav").write_text(first.read_text(encoding="utf-8"),
                                            encoding="utf-8")
        slots = list_slots(self.tmp)
        self.assertIsNotNone(slots[0])
        self.assertIsNone(slots[1])
        self.assertFalse((self.tmp / "slot2.sav").exists())
        self.assertTrue((self.tmp / "slot1.sav").exists())

    def test_zero_hp_is_never_written_and_never_loaded(self):
        game = self.game
        game.start_new_game("harcos", seed=14)
        game.player.hp = 0
        self.assertIsNotNone(save_block_reason(game))
        with self.assertRaises(SaveError) as context:
            save_game(game, slot=1, directory=self.tmp)
        self.assertIn("0 HP", str(context.exception))
        self.assertFalse((self.tmp / "slot1.sav").exists())

        # A hand-made payload with a dead hero is invalid on the way in too.
        text = serialize_game(game)
        with self.assertRaises(SaveError) as context:
            parse_save(text)
        self.assertIn("0 HP", str(context.exception))

    def test_death_state_blocks_saving_even_above_zero_hp(self):
        game = self.game
        game.start_new_game("harcos", seed=15)
        self.assertIsNone(save_block_reason(game))
        game.state = "dead"
        self.assertIsNotNone(save_block_reason(game))
        with self.assertRaises(SaveError):
            save_game(game, slot=1, directory=self.tmp)

    def test_legacy_plain_text_slot_is_migrated_once(self):
        game = self.game
        game.start_new_game("koborlo", seed=16)
        legacy = self.tmp / "slot_2.txt"
        legacy.write_text(serialize_game(game), encoding="utf-8")

        slots = list_slots(self.tmp)
        self.assertIsNone(slots[0])
        self.assertIsNotNone(slots[1])
        self.assertEqual(slots[1].slot_name, "slot2")
        self.assertFalse(legacy.exists())
        migrated = self.tmp / "slot2.sav"
        self.assertTrue(migrated.exists())
        self.assertEqual(read_save(migrated).hero_class, "koborlo")

    def test_missing_file_raises(self):
        with self.assertRaises(SaveError):
            load_game_file(self.game, self.tmp / "nope.sav")


class TestOverlayInput(unittest.TestCase):
    """An overlay (and the death screen) must swallow background clicks."""

    def setUp(self):
        take_save_notices()
        self.game = Game(seed=31)
        self.game.start_new_game("harcos", seed=31)

    def test_death_screen_hides_the_save_button(self):
        game = self.game
        game.draw()
        save_rect = next(rect for rect, action in game.hud.top_buttons
                         if action == "save")
        game.state = "dead"
        game.player.hp = 0
        game.draw()
        self.assertEqual(game.hud.top_buttons, [])
        game._on_click(save_rect.center, 1)
        self.assertIsNone(game.save_slot_menu)

    def test_overlay_hides_the_background_buttons(self):
        game = self.game
        game.draw()
        self.assertTrue(game.hud.top_buttons)
        game.save_slot_menu = {"after": "close", "confirm": 0, "slots": []}
        game.draw()
        self.assertEqual(game.hud.top_buttons, [])
        self.assertTrue(game.modal_active())

    def test_out_of_hp_click_says_why_and_opens_no_picker(self):
        game = self.game
        game.player.hp = 0
        game.draw()
        save_rect = next(rect for rect, action in game.hud.top_buttons
                         if action == "save")
        game._on_click(save_rect.center, 1)
        self.assertIsNone(game.save_slot_menu)
        self.assertIn("0 HP", game.toast_text)


class TestSandboxedSettings(unittest.TestCase):
    """The suite must never read or overwrite the developer's settings.json."""

    def test_settings_path_lives_in_the_temporary_test_folder(self):
        from game.paths import SETTINGS_DIR_ENV, settings_path, user_data_dir

        override = os.environ.get(SETTINGS_DIR_ENV)
        self.assertTrue(override)
        self.assertEqual(settings_path().resolve(), (Path(override) / "settings.json").resolve())
        self.assertNotEqual(settings_path().resolve(),
                            (user_data_dir() / "settings.json").resolve())

    def test_settings_override_roundtrip_stays_in_the_given_folder(self):
        from unittest.mock import patch

        from game.paths import SETTINGS_DIR_ENV, load_settings, save_settings, settings_path

        with tempfile.TemporaryDirectory(prefix="doteye-settings-") as tmp:
            with patch.dict(os.environ, {SETTINGS_DIR_ENV: tmp}):
                save_settings({"probe": "sandbox"})
                self.assertEqual(settings_path().resolve(), (Path(tmp) / "settings.json").resolve())
                self.assertEqual(load_settings(), {"probe": "sandbox"})


class TestSandboxedSaveDir(unittest.TestCase):
    """The suite and its save menu must never touch the real ``saves/`` folder."""

    def test_default_save_dir_points_outside_the_project(self):
        from game.paths import project_root, save_dir

        path = save_dir()
        self.assertEqual(path.name, "saves")
        self.assertTrue(path.is_dir())
        self.assertNotEqual(path.resolve(), (project_root() / "saves").resolve())

    def test_save_menu_listing_leaves_the_project_saves_untouched(self):
        from game.paths import project_root, save_dir
        from game.ui.main_menu import MainMenu

        real = project_root() / "saves"
        before = sorted(p.name for p in real.glob("*")) if real.is_dir() else []
        menu = MainMenu()
        menu.refresh_saves()
        self.assertEqual(len(menu.slots), 3)
        after = sorted(p.name for p in real.glob("*")) if real.is_dir() else []
        self.assertEqual(after, before)
        self.assertNotEqual(save_dir().resolve(), real.resolve())


if __name__ == "__main__":
    unittest.main()
