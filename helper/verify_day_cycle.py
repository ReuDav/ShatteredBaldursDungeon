"""Verify and capture the music-driven main-menu day cycle.

The day cycle is a pure function of the active menu music track:
t = clamp(playback_position / track_duration, 0.0, 1.0) and one central phase
table.  This script renders the real MainMenu headlessly at all nine phase
anchors of a 180 s track, then checks loop/new-track continuation and pause
freezing.  Screenshots and a markdown table go to verification_screenshots/.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from game.ui.main_menu import (  # noqa: E402
    DAY_CYCLE_LUT, DAY_PHASE_TABLE, MainMenu, day_cycle_phase_index,
    music_phase,
)

OUT = ROOT / "verification_screenshots"
TRACK_SECONDS = 180.0


class FakeAudio:
    """Stand-in for AudioManager with only the music clock state."""

    volume = 0.55
    muted = False
    sfx_volume = 0.80
    sfx_muted = False

    def __init__(self, duration: float = TRACK_SECONDS) -> None:
        self.track_duration = duration
        self.playback_position = 0.0
        self.track_playing = True


class FakeGame:
    def __init__(self, audio: FakeAudio) -> None:
        self.audio = audio


def render(menu: MainMenu, surface: pygame.Surface, game: FakeGame) -> None:
    menu.draw(surface, game, (-100, -100))


def main() -> int:
    pygame.init()
    surface = pygame.Surface((1280, 720))
    menu = MainMenu()
    audio = FakeAudio(TRACK_SECONDS)
    game = FakeGame(audio)
    rows = []
    ok = True
    for index, (key, name, anchor, wash) in enumerate(DAY_PHASE_TABLE, 1):
        position = anchor * TRACK_SECONDS
        audio.playback_position = position
        audio.track_playing = True
        render(menu, surface, game)
        expected_t = music_phase(position, TRACK_SECONDS)
        expected_index = day_cycle_phase_index(expected_t)
        expected_name = DAY_PHASE_TABLE[expected_index][1]
        expected_lut = DAY_CYCLE_LUT[int(round(expected_t * 255))]
        state_ok = (
            abs(menu.day_phase_t - expected_t) < 1e-6
            and menu.day_phase_name == expected_name
            and menu._day_wash == expected_lut
            and menu.music_track_duration == TRACK_SECONDS
            and abs(menu.music_playback_position - position) < 1e-6
        )
        ok = ok and state_ok
        fname = f"day_cycle_{index:02d}_{key}.png"
        pygame.image.save(surface, str(OUT / fname))
        rows.append((index, fname, name, TRACK_SECONDS, position, expected_t,
                     menu.day_phase_name, wash, state_ok))

    checks = []
    # A new menu track length takes over immediately (no fixed seconds).
    audio.track_duration = 90.0
    audio.playback_position = 45.0
    render(menu, surface, game)
    checks.append(("new track 90 s @ 45 s -> Délután", menu.day_phase_name == "Délután"
                   and abs(menu.day_phase_t - 0.5) < 1e-6,
                   f"t={menu.day_phase_t:.3f} phase={menu.day_phase_name}"))
    audio.track_duration = 240.0
    audio.playback_position = 60.0
    render(menu, surface, game)
    checks.append(("new track 240 s @ 60 s -> Reggel", menu.day_phase_name == "Reggel"
                   and abs(menu.day_phase_t - 0.25) < 1e-6,
                   f"t={menu.day_phase_t:.3f} phase={menu.day_phase_name}"))
    # Loop restart: the same track starts again from position 0.
    audio.track_duration = TRACK_SECONDS
    audio.playback_position = TRACK_SECONDS * 0.9
    render(menu, surface, game)
    evening_phase = menu.day_phase_name
    audio.playback_position = 0.0
    render(menu, surface, game)
    checks.append(("loop restart 90% -> 0%", evening_phase == "Este"
                   and menu.day_phase_name == "Éjféli sötétség"
                   and abs(menu.day_phase_t) < 1e-6,
                   f"before={evening_phase} after={menu.day_phase_name}"))
    # Pause freezes the phase on its current position.
    audio.playback_position = TRACK_SECONDS * 0.5
    render(menu, surface, game)
    paused_phase = menu.day_phase_name
    paused_t = menu.day_phase_t
    audio.track_playing = False
    audio.playback_position = TRACK_SECONDS * 0.8
    render(menu, surface, game)
    checks.append(("paused music freezes the day cycle",
                   menu.day_phase_name == paused_phase
                   and abs(menu.day_phase_t - paused_t) < 1e-9
                   and menu.music_playing is False,
                   f"phase={menu.day_phase_name} t={menu.day_phase_t:.3f}"))
    # Resuming on the new position continues by the same formula.
    audio.track_playing = True
    render(menu, surface, game)
    checks.append(("resume continues from playback position",
                   menu.day_phase_name == "Naplemente"
                   and abs(menu.day_phase_t - 0.8) < 1e-6,
                   f"t={menu.day_phase_t:.3f} phase={menu.day_phase_name}"))

    md = ["# Main-menu day-cycle verification (music-clock driven)", ""]
    md.append(f"- Track used for captures: **{TRACK_SECONDS:.0f} s**; "
              "formula `t = clamp(playback_position / track_duration, 0.0, 1.0)`.")
    md.append("- Central table: 9 phases (`DAY_PHASE_TABLE`), smoothstep colours from "
              f"a precomputed {len(DAY_CYCLE_LUT)}-entry LUT, pooled full-viewport wash surface.")
    md.append("- Screenshots: 1280x720 headless render of the real `MainMenu`.")
    md.append("")
    md.append("| # | Phase | Music position (s) | t | State phase | LUT wash RGB | Screenshot | OK |")
    md.append("|---:|---|---:|---:|---|---|---|:---:|")
    for (index, fname, name, dur, pos, t, state_name, wash, state_ok) in rows:
        md.append(f"| {index} | {name} | {pos:.1f} / {dur:.0f} | {t:.3f} | "
                  f"{state_name} | {wash} | `{fname}` | {'PASS' if state_ok else 'FAIL'} |")
    md.append("")
    md.append("## Dynamic checks")
    md.append("")
    md.append("| Check | Result | Observed |")
    md.append("|---|---|---|")
    for label, passed, observed in checks:
        ok = ok and passed
        md.append(f"| {label} | {'PASS' if passed else 'FAIL'} | {observed} |")
    md.append("")
    md.append(f"Overall result: **{'PASS' if ok else 'FAIL'}**")
    md.append("")
    (OUT / "DAY_CYCLE_VERIFICATION.md").write_text("\n".join(md), encoding="utf-8")
    for label, passed, observed in checks:
        print(f"[{'PASS' if passed else 'FAIL'}] {label}: {observed}")
    print(f"Overall: {'PASS' if ok else 'FAIL'}; wrote {len(rows)} screenshots and DAY_CYCLE_VERIFICATION.md")
    pygame.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
