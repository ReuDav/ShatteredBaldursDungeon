"""Main-menu Kilépés: immediate, save-free, dialog-free exit tests."""

import hashlib
import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.game import Game  # noqa: E402
from game.ui.main_menu import MainMenuExitMode  # noqa: E402

FIXED_NS = 1_700_000_000_123_456_700


def _snapshot(directory: Path) -> dict:
    """Names, sizes, mtimes and SHA-256 of every file below directory."""
    result = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        stat = path.stat()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result[str(path.relative_to(directory))] = (
            stat.st_size, stat.st_mtime_ns, digest)
    return result


class TestMainMenuExit(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.save_dir = root / "saves"
        self.settings_dir = root / "settings"
        self.save_dir.mkdir()
        self.settings_dir.mkdir()
        self._old_env = {key: os.environ.get(key) for key in (
            "DOTEYE_SAVE_DIR", "DOTEYE_SETTINGS_DIR")}
        os.environ["DOTEYE_SAVE_DIR"] = str(self.save_dir)
        os.environ["DOTEYE_SETTINGS_DIR"] = str(self.settings_dir)
        # Existing save slots and settings with fixed old timestamps.
        for name in ("slot1.sav", "slot2.sav", "slot3.sav"):
            path = self.save_dir / name
            path.write_bytes(f"sentinel-{name}".encode("ascii"))
            os.utime(path, ns=(FIXED_NS, FIXED_NS))
        settings = self.settings_dir / "settings.json"
        settings.write_text('{"music_volume": 0.5, "seed": 4242}',
                            encoding="utf-8")
        os.utime(settings, ns=(FIXED_NS, FIXED_NS))
        pygame.init()
        pygame.event.clear()

    def tearDown(self):
        pygame.event.clear()
        for key, value in self._old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmp.cleanup()

    def _assert_dirs_unchanged(self, before: dict, label: str):
        after = _snapshot(self.save_dir)
        self.assertEqual(after, before, f"save dir changed: {label}")
        for rel, (_size, mtime_ns, _digest) in after.items():
            self.assertEqual(mtime_ns, FIXED_NS, f"mtime changed: {rel}")
        settings_after = _snapshot(self.settings_dir)
        self.assertEqual(settings_after, self.settings_before,
                         f"settings dir changed: {label}")

    def test_policy_defaults_enforce_no_save_on_exit(self):
        game = Game(seed=2024)
        self.assertEqual(game.main_menu_exit_mode,
                         MainMenuExitMode.QUIT_WITHOUT_SAVE)
        self.assertIs(game.allowSaveOnExit, False)
        self.assertEqual(game.menu.exit_mode,
                         MainMenuExitMode.QUIT_WITHOUT_SAVE)
        self.assertIs(game.menu.allowSaveOnExit, False)
        self.assertTrue(game._main_menu_exit_without_save())
        # Guard off / confirmation mode falls back to the dialog only then.
        game.allowSaveOnExit = True
        self.assertFalse(game._main_menu_exit_without_save())
        game.allowSaveOnExit = False
        game.menu.exit_mode = MainMenuExitMode.CONFIRM
        self.assertFalse(game._main_menu_exit_without_save())
        game.menu.exit_mode = MainMenuExitMode.QUIT_WITHOUT_SAVE
        self.assertTrue(game._main_menu_exit_without_save())

    def test_kilepes_hitbox_exits_cleanly_and_writes_no_file(self):
        game = Game(seed=2024)
        game.draw()
        hit = next(((rect, action, payload) for rect, action, payload
                    in game.menu.hits if action == "quit"), None)
        self.assertIsNotNone(hit, "Kilépés hitbox missing")
        rect, action, _payload = hit
        self.assertEqual(action, "quit")
        self.settings_before = _snapshot(self.settings_dir)
        before = _snapshot(self.save_dir)
        self.assertEqual(len(before), 3)
        game.running = True
        # Real mouse-click path: logical click -> menu.click(canvas point).
        game._on_click(game._ui_mouse(rect.center), 1)
        self.assertFalse(game.running)
        self.assertFalse(game.quit_confirm)
        self.assertIsNone(game.save_slot_menu)
        self.assertTrue(game._exited_from_main_menu)
        self.assertEqual(game.mode, "menu")
        self.assertEqual(game.state, "menu")
        self.assertFalse(game.show_menu)
        # Teardown releases audio/render pools and does not flush settings.
        game._teardown_after_run()
        self.assertFalse(game.running)
        self.assertFalse(game.audio.playing_menu)
        self.assertEqual(len(game.audio._sounds), 0)
        self.assertIsNone(game._present_surface)
        self.assertIsNone(game._menu_overlay)
        self.assertIsNone(game._fade_surface)
        self._assert_dirs_unchanged(before, "after Kilépés")

    def test_run_loop_kilepes_stops_before_frame_and_tears_down(self):
        game = Game(seed=2024)
        game.draw()
        self.settings_before = _snapshot(self.settings_dir)
        before = _snapshot(self.save_dir)
        # Cover the current cursor with a quit hitbox so the real event loop
        # translates the mouse click into the Kilépés action.
        canvas_pos = game._canvas_from_ui(game._mouse_logical())
        cx, cy = int(canvas_pos[0]), int(canvas_pos[1])
        game.menu.hits = [(pygame.Rect(cx - 8, cy - 8, 16, 16), "quit", None)]
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, {"pos": (cx, cy), "button": 1}))
        game.run(max_frames=5)
        self.assertFalse(game.running)
        self.assertFalse(game.quit_confirm)
        self.assertIsNone(game.save_slot_menu)
        self.assertTrue(game._exited_from_main_menu)
        # The loop stopped before update/draw: zero frame samples recorded.
        self.assertEqual(game._frame_sample_count, 0)
        self.assertFalse(game.audio.playing_menu)
        self.assertEqual(len(game.audio._sounds), 0)
        self.assertIsNone(game._present_surface)
        self._assert_dirs_unchanged(before, "after run loop Kilépés")

    def test_esc_on_root_menu_also_exits_without_dialog(self):
        game = Game(seed=2024)
        game.running = True
        self.settings_before = _snapshot(self.settings_dir)
        before = _snapshot(self.save_dir)
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.running)
        self.assertFalse(game.quit_confirm)
        self.assertTrue(game._exited_from_main_menu)
        game._teardown_after_run()
        self._assert_dirs_unchanged(before, "after Esc on root menu")

    def test_in_game_exit_keeps_confirmation_and_explicit_save_still_writes(self):
        game = Game(seed=2024, fullscreen=False)
        game.start_new_game("harcos", seed=2024)
        game.paused = False
        self.assertEqual(game.mode, "playing")
        game.running = True
        game.request_quit()
        # In game the Save / Cancel / Exit dialog remains in charge.
        self.assertTrue(game.quit_confirm)
        self.assertTrue(game.running)
        self.assertFalse(game._exited_from_main_menu)
        game._quit_action("quit_exit")  # explicit Exit without saving
        self.assertFalse(game.quit_confirm)
        self.assertFalse(game.running)
        self.assertFalse((self.save_dir / "slot1.sav").read_bytes()
                         .startswith(b"sentinel-slot1.sav-saved"))
        # Explicit in-game save still works and is the only save writer.
        self.assertTrue(game.save_current_game(1))
        self.assertTrue((self.save_dir / "slot1.sav").exists())
        self.assertNotEqual((self.save_dir / "slot1.sav").read_bytes(),
                            b"sentinel-slot1.sav")
        # Explicit save writes only the chosen slot; other slots stay intact.
        self.assertEqual((self.save_dir / "slot2.sav").read_bytes(),
                         b"sentinel-slot2.sav")


if __name__ == "__main__":
    unittest.main()
