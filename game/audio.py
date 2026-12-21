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

import io
import math
import struct
import sys
import threading
import time
import wave
from collections import OrderedDict
from pathlib import Path

import pygame

MENU_TRACK = "menu_theme.mp3"
DEFAULT_VOLUME = 0.55
DEFAULT_SFX_VOLUME = 0.80
SFX_POOL_SIZE = 16
SFX_COOLDOWN = 0.035
SFX_MAX_VOICES = 3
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


def sfx_path(name: str) -> Path:
    """Path of one SFX file in the dedicated asset folder."""
    safe = str(name or "").strip().lower().replace(" ", "_")
    return _audio_dir() / "sfx" / f"{safe}.wav"


def _synth_fallback_sfx(name: str) -> pygame.mixer.Sound | None:
    """Short synthetic blip used when an SFX asset file is missing."""
    seed = sum(ord(ch) for ch in str(name)) % 97
    base = 240 + seed * 9
    rate = 22050
    frames = int(rate * 0.11)
    data = bytearray()
    phase = 0.0
    for i in range(frames):
        t = i / rate
        freq = base * (1.0 - 0.45 * i / frames)
        phase += math.tau * freq / rate
        sample = math.sin(phase) * 0.32 * math.exp(-t / 0.045)
        value = int(max(-1.0, min(1.0, sample)) * 30000)
        data += struct.pack("<hh", value, value)
    try:
        return pygame.mixer.Sound(buffer=bytes(data))
    except (pygame.error, AttributeError):
        return None


class AudioManager:
    """Menu and zone music on two channels, with volume and mute control."""

    def __init__(self, volume: float = DEFAULT_VOLUME) -> None:
        self.volume = max(0.0, min(1.0, float(volume)))
        self.muted = False
        self.sfx_volume = DEFAULT_SFX_VOLUME
        self.sfx_muted = False
        self.enabled = False
        self.playing_menu = False
        self.current_track: str | None = None
        self.channels: list[pygame.mixer.Channel] = []
        self.sfx_channels: list[pygame.mixer.Channel] = []
        self._active: pygame.mixer.Channel | None = None
        self._sounds: dict[pygame.mixer.Channel, pygame.mixer.Sound] = {}
        self._sfx_cache: dict[str, pygame.mixer.Sound | None] = {}
        self._sfx_last: dict[str, float] = {}
        self._sfx_channel_key: dict[pygame.mixer.Channel, str] = {}
        try:
            if not pygame.mixer.get_init():
                # A fresh mixer invalidates Sounds decoded by an earlier one.
                _SOUND_CACHE.clear()
                pygame.mixer.init(frequency=44100, size=-16, channels=2,
                                  buffer=1024)
            count = pygame.mixer.get_num_channels()
            if count < SFX_POOL_SIZE + 2:
                pygame.mixer.set_num_channels(SFX_POOL_SIZE + 2)
                count = pygame.mixer.get_num_channels()
            if count >= 2:
                # Two channels stay free for the music; game sounds never
                # steal them.
                pygame.mixer.set_reserved(2)
                self.channels = [pygame.mixer.Channel(0),
                                 pygame.mixer.Channel(1)]
                self.sfx_channels = [
                    pygame.mixer.Channel(index)
                    for index in range(2, min(count, 2 + SFX_POOL_SIZE))]
            elif count == 1:
                self.channels = [pygame.mixer.Channel(0)]
            self._apply_volume()
            self._apply_sfx_volume()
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

    @property
    def effective_sfx_volume(self) -> float:
        return 0.0 if self.sfx_muted else self.sfx_volume

    def _apply_volume(self) -> None:
        for channel in self.channels:
            try:
                channel.set_volume(self.effective_volume)
            except pygame.error:
                pass

    def _apply_sfx_volume(self) -> None:
        level = self.effective_sfx_volume
        for channel in self.sfx_channels:
            try:
                channel.set_volume(level)
            except pygame.error:
                pass

    # ------------------------------------------------------------------
    # Sound effects: pooled channels, cooldown, polyphony cap, fallback
    # ------------------------------------------------------------------
    def _load_sfx(self, name: str) -> pygame.mixer.Sound | None:
        if name in self._sfx_cache:
            return self._sfx_cache[name]
        if not self.enabled:
            self._sfx_cache[name] = None
            return None
        sound = None
        path = sfx_path(name)
        if path.exists():
            try:
                sound = pygame.mixer.Sound(str(path))
            except (pygame.error, OSError):
                sound = None
        if sound is None:
            sound = _synth_fallback_sfx(name)
        self._sfx_cache[name] = sound
        return sound

    def play_sfx(self, name: str, volume: float = 1.0,
                 cooldown: float = SFX_COOLDOWN,
                 max_voices: int = SFX_MAX_VOICES) -> bool:
        """Play one sound on the SFX pool without touching the music."""
        if not name:
            return False
        key = str(name)
        now = time.monotonic()
        last = self._sfx_last.get(key)
        if last is not None and now - last < cooldown:
            return False
        self._sfx_last[key] = now
        if not self.enabled or not self.sfx_channels:
            return False
        level = self.effective_sfx_volume
        if level <= 0.0:
            return False
        sound = self._load_sfx(key)
        if sound is None:
            return False
        # Limit how many copies of the same sound can overlap.
        active_same = 0
        free = None
        for channel in self.sfx_channels:
            if channel.get_busy():
                if self._sfx_channel_key.get(channel) == key:
                    active_same += 1
            elif free is None:
                free = channel
        if active_same >= max(0, int(max_voices)):
            return False
        if free is None:
            return False
        try:
            free.set_volume(level * max(0.0, min(1.0, float(volume))))
            free.play(sound)
            self._sfx_channel_key[free] = key
        except pygame.error:
            return False
        return True

    def set_sfx_volume(self, value: float) -> None:
        self.sfx_volume = max(0.0, min(1.0, float(value)))
        self._apply_sfx_volume()

    def nudge_sfx_volume(self, delta: float) -> float:
        self.set_sfx_volume(self.sfx_volume + delta)
        if self.sfx_muted and self.sfx_volume > 0.0:
            self.sfx_muted = False
            self._apply_sfx_volume()
        return self.sfx_volume

    def toggle_sfx_mute(self) -> bool:
        self.sfx_muted = not self.sfx_muted
        self._apply_sfx_volume()
        return self.sfx_muted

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
        for channel in self.sfx_channels:
            try:
                channel.stop()
            except pygame.error:
                pass
        self._sfx_channel_key.clear()


__all__ = ["AudioManager", "menu_theme_path", "zone_theme_path", "sfx_path",
           "MENU_TRACK", "ZONE_TRACKS", "DEFAULT_VOLUME", "DEFAULT_SFX_VOLUME",
           "CROSSFADE_MS", "SOUND_CACHE_LIMIT", "SFX_POOL_SIZE"]
