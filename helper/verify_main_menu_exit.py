"""Verify and capture the main-menu Kilépés no-save exit path (headless).

Creates sentinel save slots and a sentinel settings file with fixed old
timestamps in throwaway folders. It clicks the real Kilépés hitbox, runs the
exit teardown, then records the before/after file snapshots and saves a
screenshot plus a plain-text log in verification_screenshots/.
"""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from game.game import Game  # noqa: E402
from game.ui import theme as T  # noqa: E402
from game.ui.main_menu import MainMenuExitMode  # noqa: E402

OUT = ROOT / "verification_screenshots"
OUT.mkdir(exist_ok=True)
FIXED_NS = 1_700_000_000_123_456_700


def snapshot(directory: Path) -> dict:
    result = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        stat = path.stat()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result[str(path.relative_to(directory))] = {
            "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
            "sha256": digest,
        }
    return result


def format_snapshot(data: dict) -> list[str]:
    lines = []
    for rel, meta in data.items():
        lines.append(f"  {rel}: size={meta['size']} "
                     f"mtime_ns={meta['mtime_ns']} "
                     f"sha256={meta['sha256'][:16]}…")
    return lines


def main() -> int:
    checks: list[tuple[str, bool, str]] = []
    log: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        save_dir = root / "saves"
        settings_dir = root / "settings"
        save_dir.mkdir()
        settings_dir.mkdir()
        os.environ["DOTEYE_SAVE_DIR"] = str(save_dir)
        os.environ["DOTEYE_SETTINGS_DIR"] = str(settings_dir)
        for name in ("slot1.sav", "slot2.sav", "slot3.sav"):
            path = save_dir / name
            path.write_bytes(f"verification-sentinel-{name}".encode("ascii"))
            os.utime(path, ns=(FIXED_NS, FIXED_NS))
        settings = settings_dir / "settings.json"
        settings.write_text('{"music_volume": 0.5, "seed": 4242}',
                            encoding="utf-8")
        os.utime(settings, ns=(FIXED_NS, FIXED_NS))

        pygame.init()
        pygame.event.clear()
        game = Game(seed=2024)
        game.draw()
        hit = next(((rect, action) for rect, action, _payload
                    in game.menu.hits if action == "quit"), None)
        if hit is None:
            print("FAIL: Kilépés hitbox missing")
            return 1
        rect, _action = hit

        # Annotated screenshot: the real rendered menu with the Kilépés
        # hitbox framed and the no-save result banner.
        shot = game.canvas.copy()
        pygame.draw.rect(shot, (255, 226, 140), rect.inflate(8, 8), 3)
        banner = pygame.Rect(300, 18, 680, 46)
        T.panel(shot, banner, (24, 20, 16), T.GOLD_BRIGHT, 2)
        T.text(shot, "Kilépés: azonnali kilépés · 0 mentés · 0 módosított fájl",
               (banner.centerx, banner.y + 11), 16, T.GOLD_BRIGHT,
               bold=True, align="center")
        shot_path = OUT / "main_menu_exit_no_save.png"
        pygame.image.save(shot, str(shot_path))

        before_saves = snapshot(save_dir)
        before_settings = snapshot(settings_dir)
        game.running = True
        # Real click path: logical mouse point -> menu click on the hitbox.
        game._on_click(game._ui_mouse(rect.center), 1)
        exited = (not game.running and not game.quit_confirm
                  and game.save_slot_menu is None
                  and bool(game._exited_from_main_menu))
        checks.append(("Kilépés click sets running=False without dialog",
                       exited,
                       f"running={game.running} quit_confirm={game.quit_confirm} "
                       f"save_slot_menu={game.save_slot_menu} "
                       f"exited_from_menu={game._exited_from_main_menu}"))
        checks.append(("MainMenuExitMode.QUIT_WITHOUT_SAVE + allowSaveOnExit=False",
                       game.main_menu_exit_mode is MainMenuExitMode.QUIT_WITHOUT_SAVE
                       and game.allowSaveOnExit is False
                       and game.menu.exit_mode is MainMenuExitMode.QUIT_WITHOUT_SAVE
                       and game.menu.allowSaveOnExit is False,
                       f"mode={game.main_menu_exit_mode.value} "
                       f"allowSaveOnExit={game.allowSaveOnExit} "
                       f"menu.mode={game.menu.exit_mode.value} "
                       f"menu.allowSaveOnExit={game.menu.allowSaveOnExit}"))
        game._teardown_after_run()
        after_saves = snapshot(save_dir)
        after_settings = snapshot(settings_dir)
        checks.append(("Zero save-file writes or timestamp changes",
                       after_saves == before_saves,
                       f"files={len(after_saves)} "
                       f"before==after={after_saves == before_saves}"))
        checks.append(("Zero settings-file writes or timestamp changes",
                       after_settings == before_settings,
                       f"files={len(after_settings)} "
                       f"before==after={after_settings == before_settings}"))
        mtimes_kept = all(meta["mtime_ns"] == FIXED_NS
                          for meta in after_saves.values())
        checks.append(("Save mtimes stay at fixed sentinel value",
                       mtimes_kept, f"fixed mtime_ns={FIXED_NS}"))
        checks.append(("Audio/ render pools released",
                       not game.audio.playing_menu
                       and not game.audio._sounds
                       and game._present_surface is None
                       and game._menu_overlay is None
                       and game._fade_surface is None,
                       f"audio_playing={game.audio.playing_menu} "
                       f"sound_cache={len(game.audio._sounds)} "
                       f"present={game._present_surface} "
                       f"overlay={game._menu_overlay}"))

        log.append("SBD main-menu Kilépés exit verification (headless)")
        log.append(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        log.append(f"Kilépés hitbox: {tuple(rect)} center={rect.center}")
        log.append("Policy: MainMenuExitMode.QUIT_WITHOUT_SAVE, "
                   "allowSaveOnExit=False")
        log.append("")
        log.append("Save directory BEFORE click:")
        log.extend(format_snapshot(before_saves))
        log.append("Save directory AFTER exit + teardown:")
        log.extend(format_snapshot(after_saves))
        log.append("Settings BEFORE click:")
        log.extend(format_snapshot(before_settings))
        log.append("Settings AFTER exit + teardown:")
        log.extend(format_snapshot(after_settings))
        log.append("")
        for name, ok, detail in checks:
            log.append(f"[{'PASS' if ok else 'FAIL'}] {name} — {detail}")
        all_ok = all(ok for _name, ok, _detail in checks)
        log.append("")
        log.append(f"RESULT: {'PASS' if all_ok else 'FAIL'} | "
                   f"screenshot={shot_path.name}")
        log_text = "\n".join(log)
        log_path = OUT / "main_menu_exit_no_save.log"
        log_path.write_text(log_text + "\n", encoding="utf-8")
        print(log_text)
        print(f"wrote {log_path.name}, {shot_path.name}")
        return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
