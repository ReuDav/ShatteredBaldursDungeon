"""Background music playback with an overlapping cross-fade.

Every track lives in ``assets/audio`` inside the project, so a checkout runs
without any extra download.  Frozen builds (PyInstaller) unpack the same folder
into ``sys._MEIPASS``; both locations are checked here.

The old and the new track play on two reserved mixer channels, so a region
change really overlaps them: the new track fades in while the old one fades
out over the same time.  Each track loops forever (``loops=-1``).  Volume and
mute apply to both channels, so they keep working during and after a change.

Every mixer call is defensive: a machine without an audio device (or a
headless SDL driver), and a missing or broken file, must still run the game.
"""

from __future__ import annotations

import sys
import threading
from collections import OrderedDict
from pathlib import Path

import pygame

MENU_TRACK = "menu_theme.mp3"
DEFAULT_VOLUME = 0.55
CROSSFADE_MS = 900
# Decoded tracks are large (one full song in memory), so only the current and
# the next one are kept.  The old track survives a cross-fade because its
# channel still holds a reference.
SOUND_CACHE_LIMIT = 2
_SOUND_CACHE: "OrderedDict[Path, pygame.mixer.Sound]" = OrderedDict()
_SOUND_LOCK = threading.Lock()
_PRELOADING: set[Path] = set()

# One optimized OGG per region.  The final throne room shares the demon halls
# track: it is the same halls, one floor deeper.
ZONE_TRACKS: dict[str, str] = {
    "sewers": "zone_sewers.ogg",
    "prison": "zone_prison.ogg",
    "caves": "zone_caves.ogg",
    "dwarven": "zone_dwarven.ogg",
    "hell": "zone_hell.ogg",
    "final": "zone_hell.ogg",
}


def _bundle_root() -> Path:
    frozen = getattr(sys, "_MEIPASS", None)
    if frozen:
        return Path(frozen)
    return Path(__file__).resolve().parents[1]


def _audio_dir() -> Path:
    return _bundle_root() / "assets" / "audio"


def menu_theme_path() -> Path:
    return _audio_dir() / MENU_TRACK


def zone_theme_path(zone_key: str) -> Path | None:
    """Path of a zone track, or ``None`` when the zone has no track."""
    name = ZONE_TRACKS.get(str(zone_key or "").lower())
    if not name:
        return None
    return _audio_dir() / name


class AudioManager:
    """Menu and zone music on two channels, with volume and mute control."""

    def __init__(self, volume: float = DEFAULT_VOLUME) -> None:
        self.volume = max(0.0, min(1.0, float(volume)))
        self.muted = False
        self.enabled = False
        self.playing_menu = False
        self.current_track: str | None = None
        self.channels: list[pygame.mixer.Channel] = []
        self._active: pygame.mixer.Channel | None = None
        self._sounds: dict[pygame.mixer.Channel, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                # A fresh mixer invalidates Sounds decoded by an earlier one.
                _SOUND_CACHE.clear()
                pygame.mixer.init(frequency=44100, size=-16, channels=2,
                                  buffer=1024)
            count = pygame.mixer.get_num_channels()
            if count >= 2:
                # Two channels stay free for the music; game sounds never
                # steal them.
                pygame.mixer.set_reserved(2)
                self.channels = [pygame.mixer.Channel(0),
                                 pygame.mixer.Channel(1)]
            elif count == 1:
                self.channels = [pygame.mixer.Channel(0)]
            self._apply_volume()
            self.enabled = True
        except (pygame.error, AttributeError):
            self.enabled = False

    # ------------------------------------------------------------------
    def _load_sound(self, path: Path) -> pygame.mixer.Sound | None:
        if not self.enabled or not path.exists():
            return None
        with _SOUND_LOCK:
            cached = _SOUND_CACHE.get(path)
            if cached is not None:
                _SOUND_CACHE.move_to_end(path)
                return cached
        try:
            sound = pygame.mixer.Sound(str(path))
        except (pygame.error, OSError):
            return None
        with _SOUND_LOCK:
            _SOUND_CACHE[path] = sound
            _SOUND_CACHE.move_to_end(path)
            while len(_SOUND_CACHE) > SOUND_CACHE_LIMIT:
                _SOUND_CACHE.popitem(last=False)
        return sound

    def preload_zone(self, zone_key: str) -> bool:
        """Decode the next zone's track in the background.

        The main thread never waits: a region change right at a zone boundary
        only starts the cross-fade once the track is ready, and by then it
        usually already is.  If the player gets there first, ``play_zone``
        falls back to loading it on the spot.
        """
        if not self.enabled:
            return False
        path = zone_theme_path(zone_key)
        if path is None or not path.exists():
            return False
        with _SOUND_LOCK:
            if path in _SOUND_CACHE or path in _PRELOADING:
                return False
            _PRELOADING.add(path)
        threading.Thread(target=self._preload_worker, args=(path,),
                         name=f"music-preload-{zone_key}", daemon=True).start()
        return True

    def _preload_worker(self, path: Path) -> None:
        try:
            self._load_sound(path)
        finally:
            with _SOUND_LOCK:
                _PRELOADING.discard(path)

    def _other_channel(self) -> pygame.mixer.Channel | None:
        """The channel that does not hold the current track."""
        if not self.channels:
            return None
        if len(self.channels) == 1:
            return self.channels[0]
        return self.channels[1] if self._active is self.channels[0] \
            else self.channels[0]

    def _play(self, path: Path, label: str, fade_ms: int) -> bool:
        sound = self._load_sound(path)
        channel = self._other_channel()
        if sound is None or channel is None:
            return False
        fade = max(0, int(fade_ms))
        # Both tracks run at the same time: the old one fades out while the
        # new one fades in on its own channel.
        for other in self.channels:
            if other is not channel and other.get_busy():
                # End any running fade-in first: SDL ignores a fade-out on a
                # channel that is still fading in, which would leave both
                # tracks playing at full volume after two quick changes.
                other.set_volume(self.effective_volume)
                other.fadeout(max(1, fade))
        channel.stop()
        channel.set_volume(self.effective_volume)
        try:
            channel.play(sound, loops=-1, fade_ms=fade)
        except pygame.error:
            return False
        self._sounds[channel] = sound
        self._active = channel
        self.current_track = label
        return True

    @property
    def effective_volume(self) -> float:
        return 0.0 if self.muted else self.volume

    def _apply_volume(self) -> None:
        for channel in self.channels:
            try:
                channel.set_volume(self.effective_volume)
            except pygame.error:
                pass

    def play_menu(self, fade_ms: int = 700) -> None:
        """Start the main-menu theme with ``loop = true`` (endless loop)."""
        if not self.enabled:
            return
        if self.playing_menu and self.current_track == "menu" \
                and self._active is not None and self._active.get_busy():
            return
        self.playing_menu = self._play(menu_theme_path(), "menu", fade_ms)

    def stop_menu(self, fade_ms: int = 500) -> None:
        """Fade the theme out when the dungeon (or settings) takes over."""
        if not self.playing_menu:
            return
        self.playing_menu = False
        if self.current_track != "menu":
            return
        self.current_track = None
        if self._active is not None:
            try:
                self._active.fadeout(max(1, int(fade_ms)))
            except pygame.error:
                pass

    def play_zone(self, zone_key: str, fade_ms: int = CROSSFADE_MS) -> bool:
        """Loop the region track, cross-fading from whatever plays now."""
        path = zone_theme_path(zone_key)
        label = f"zone:{str(zone_key or '').lower()}"
        if path is None:
            return False
        if self.current_track == label and self._active is not None \
                and self._active.get_busy():
            return True
        self.playing_menu = False
        started = self._play(path, label, fade_ms)
        if not started:
            # Missing or broken track: fall back to the menu theme, still
            # endless, so the dungeon is never silent for no reason.
            self.play_menu(fade_ms)
        return started

    def set_volume(self, value: float) -> None:
        self.volume = max(0.0, min(1.0, float(value)))
        self._apply_volume()

    def nudge_volume(self, delta: float) -> float:
        self.set_volume(self.volume + delta)
        if self.muted and self.volume > 0.0:
            self.muted = False
            self.set_volume(self.volume)
        return self.volume

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        self._apply_volume()
        return self.muted

    def shutdown(self) -> None:
        self.playing_menu = False
        self.current_track = None
        self._active = None
        for channel in self.channels:
            try:
                channel.stop()
            except pygame.error:
                pass
        self._sounds.clear()


__all__ = ["AudioManager", "menu_theme_path", "zone_theme_path",
           "MENU_TRACK", "ZONE_TRACKS", "DEFAULT_VOLUME", "CROSSFADE_MS",
           "SOUND_CACHE_LIMIT"]
