"""Background music playback (main-menu theme).

The track lives in ``assets/audio/menu_theme.mp3`` inside the project, so a
checkout runs without any extra download.  Frozen builds (PyInstaller) unpack
the same folder into ``sys._MEIPASS``; both locations are checked here.

The menu theme loops forever on its own music channel, fades out cleanly when
the player enters the dungeon and fades back in on the main menu.  Every mixer
call is defensive: a machine without an audio device (or a headless SDL driver)
must still run the game.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pygame

MENU_TRACK = "menu_theme.mp3"
DEFAULT_VOLUME = 0.55


def _bundle_root() -> Path:
    frozen = getattr(sys, "_MEIPASS", None)
    if frozen:
        return Path(frozen)
    return Path(__file__).resolve().parents[1]


def menu_theme_path() -> Path:
    return _bundle_root() / "assets" / "audio" / MENU_TRACK


class AudioManager:
    """Menu music with a volume control and graceful muting."""

    def __init__(self, volume: float = DEFAULT_VOLUME) -> None:
        self.volume = max(0.0, min(1.0, float(volume)))
        self.muted = False
        self.enabled = False
        self.playing_menu = False
        self._loaded = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2,
                                  buffer=1024)
            pygame.mixer.music.set_volume(self.volume)
            self.enabled = True
        except (pygame.error, AttributeError):
            self.enabled = False

    # ------------------------------------------------------------------
    def _load(self) -> bool:
        if self._loaded:
            return True
        if not self.enabled:
            return False
        path = menu_theme_path()
        if not path.exists():
            return False
        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.set_volume(self.effective_volume)
            self._loaded = True
        except pygame.error:
            self.enabled = False
            return False
        return True

    @property
    def effective_volume(self) -> float:
        return 0.0 if self.muted else self.volume

    def play_menu(self, fade_ms: int = 700) -> None:
        """Start the main-menu theme with ``loop = true`` (endless loop)."""
        if not self._load():
            return
        try:
            if self.playing_menu and pygame.mixer.music.get_busy():
                return
            pygame.mixer.music.set_volume(self.effective_volume)
            pygame.mixer.music.play(loops=-1, fade_ms=max(0, int(fade_ms)))
            self.playing_menu = True
        except pygame.error:
            self.playing_menu = False

    def stop_menu(self, fade_ms: int = 500) -> None:
        """Fade the theme out when the dungeon (or settings) takes over."""
        if not self.playing_menu:
            return
        self.playing_menu = False
        try:
            if fade_ms > 0:
                pygame.mixer.music.fadeout(int(fade_ms))
            else:
                pygame.mixer.music.stop()
        except pygame.error:
            pass

    def set_volume(self, value: float) -> None:
        self.volume = max(0.0, min(1.0, float(value)))
        if self.muted:
            return
        try:
            pygame.mixer.music.set_volume(self.volume)
        except pygame.error:
            pass

    def nudge_volume(self, delta: float) -> float:
        self.set_volume(self.volume + delta)
        if self.muted and self.volume > 0.0:
            self.muted = False
            self.set_volume(self.volume)
        return self.volume

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        try:
            pygame.mixer.music.set_volume(self.effective_volume)
        except pygame.error:
            pass
        return self.muted

    def shutdown(self) -> None:
        self.playing_menu = False
        try:
            pygame.mixer.music.stop()
        except (pygame.error, AttributeError):
            pass


__all__ = ["AudioManager", "menu_theme_path", "MENU_TRACK", "DEFAULT_VOLUME"]
