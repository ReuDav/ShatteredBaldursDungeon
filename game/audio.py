"""Background music playback with an overlapping cross-fade.

Every track lives in ``assets/audio`` inside the project, so a checkout runs
without any extra download.  Frozen builds (PyInstaller) unpack the same folder
into ``sys._MEIPASS``; both locations are checked here.

The old and the new track play on two reserved mixer channels, so a region
change really overlaps them: the new track fades in while the old one fades
out over the same time.  Each track loops forever (``loops=-1``).  Volume and
mute apply to both channels, so they keep working during and after a change.

The score in ``assets/audio/zene`` replaces the region tracks: a calm, a
tense and a boss piece per region, each in one or more variants
(``sewers_a.ogg``, ``sewers_boss_b.ogg``).  They are several minutes long, so
they are *streamed* from disk through ``pygame.mixer.music``: a decoded one
would take 40-80 MB, the stream takes well under one.  Their ends are joined
to their starts, so the endless loop has no audible seam.  Without the folder
everything works as before.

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
from functools import lru_cache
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


# File name stem of a region's own pieces.
TRACK_NAMES: dict[str, str] = {
    "sewers": "sewers", "prison": "prison", "caves": "caves",
    "dwarven": "city", "hell": "halls", "final": "halls",
    "finale": "finale",             # the run is won
}
MOODS = {"ambient": "", "tense": "_tense", "boss": "_boss"}
STREAM_GAP = 0.05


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


@lru_cache(maxsize=64)
def track_paths(zone_key: str, mood: str = "ambient") -> tuple[Path, ...]:
    """All variants of a region's piece for one mood, in name order."""
    name = TRACK_NAMES.get(str(zone_key or "").lower())
    if name is None or mood not in MOODS:
        return ()
    stem = f"{name}{MOODS[mood]}"
    return tuple(sorted((_audio_dir() / "zene").glob(f"{stem}_[a-z].ogg")))


# ----------------------------------------------------------------------
# SFX library: the original SPD 3.3.8 sounds (assets/audio/sfx/*.mp3).
# The game's own SFX keys (enemy_<key>_<suffix>, weapon_<family>_<suffix>,
# misc names) are mapped onto those SPD sounds by kind.
# ----------------------------------------------------------------------
SFX_MISC: dict[str, str] = {
    "ui_click": "click",
    "ui_page": "click",
    "item_pickup": "item",
    "gold": "gold",
    "scroll": "read",
    "rage": "challenge",
    "mirror_image": "meld",
    "potion": "drink",
    "eat": "eat",
    "alert": "alert",
    "key": "unlock",
    "chest": "unlock",
    "door_open": "door_open",
    "door_close": "door_open",
    "trap": "trap",
    "bones": "bones",
    "chasm": "falling",
    "level_up": "levelup",
    "ankh": "charms",
    "armor_on": "sturdy",
    "armor_off": "sturdy",
    "helm_on": "sturdy",
    "helm_off": "sturdy",
    "shield_on": "sturdy",
    "shield_off": "sturdy",
    # DM-300 arena: permanent wall smash, gate-sink cutscene and death blast.
    "wall_break": "rocks",
    "stone_break": "rocks",
    # Gate cutscene uses a low mechanical descent rumble, never stone break.
    "gate_sink": "descend",
    "boss_explosion": "boss",
    "boss_aggro": "boss",
    # Strict one-shot "Boss Slain" sting (guarded per boss by bossSlainPlayed).
    "boss_slain": "boss",
}

# Weapon swing: a miss whoosh, except the ranged weapons with an own SPD shot.
SFX_WEAPON_ATTACK: dict[str, str] = {
    "bow": "atk_spiritbow",
    "crossbow": "atk_crossbow",
}
SFX_WEAPON_DEFAULT_ATTACK = "miss"

SFX_WEAPON_HIT: dict[str, str] = {
    "whip": "hit_slash",
    "dagger": "hit_stab",
    "sword": "hit_slash",
    "two_handed_sword": "hit_slash",
    "axe": "hit_slash",
    "blunt": "hit_crush",
    "fist": "hit",
    "polearm": "hit_stab",
    "sweep_polearm": "hit_stab",
    "staff": "hit_crush",
    "thrown": "hit_arrow",
    "bow": "hit_arrow",
    "crossbow": "hit_arrow",
    "unarmed": "hit",
}
SFX_WEAPON_DEFAULT_HIT = "hit"

# Enemy kind by bestiary template (or boss key).
SFX_ENEMY_PROFILE: dict[str, str] = {
    "abyss_mage": "demon",
    "acidic_scorpio": "small",
    "albino_rat": "small",
    "armored_brute": "beast",
    "bat": "small",
    "blood_demon": "demon",
    "bone_skeleton": "undead",
    "caustic_slime": "ooze",
    "cave_spinner": "small",
    "crab": "small",
    "crawler": "small",
    "crazy_bandit": "humanoid",
    "crazy_thief": "humanoid",
    "cultist": "humanoid",
    "demon": "demon",
    "demon_guard": "demon",
    "demon_spawner": "ooze",
    "dm100": "metal",
    "dm200": "metal",
    "dm201": "metal",
    "dm300": "boss",
    "dwarf_evoker": "humanoid",
    "dwarf_guard": "humanoid",
    "dwarf_king": "boss",
    "dwarf_monk": "humanoid",
    "dwarf_warlock": "humanoid",
    "elemental_chaos": "humanoid",
    "elemental_fire": "humanoid",
    "elemental_frost": "humanoid",
    "elemental_shock": "humanoid",
    "evil_eye": "humanoid",
    "ghoul_dwarf": "undead",
    "ghoul_warden": "undead",
    "gnoll": "beast",
    "gnoll_brute": "beast",
    "gnoll_exile": "beast",
    "gnoll_shaman": "humanoid",
    "goblin": "humanoid",
    "golem": "metal",
    "goo": "ooze",
    "hellhound": "demon",
    "hermit_crab": "small",
    "mimic": "metal",
    "necromancer": "undead",
    "piranha": "small",
    "rat": "small",
    "ripper": "demon",
    "royal_ghoul": "undead",
    "scorpio": "small",
    "senior_monk": "humanoid",
    "sewer_snake": "small",
    "skeleton": "undead",
    "slime": "ooze",
    "spectral_necromancer": "undead",
    "spider": "small",
    "succubus": "demon",
    "elite_succubus": "demon",
    "swarm_of_flies": "small",
    "tengu": "boss",
    "wraith": "undead",
    "yog_dzewa": "boss",
    "yog_spawn": "boss",
    "zombie": "undead",
}

# Enemies with a ranged or magic attack use the zap sound when they attack.
SFX_ENEMY_CASTER = frozenset({
    "abyss_mage", "dm100", "dm200", "dm201", "dm300", "dwarf_evoker",
    "dwarf_warlock", "elemental_chaos", "elemental_fire", "elemental_frost",
    "elemental_shock", "evil_eye", "gnoll_shaman", "necromancer",
    "spectral_necromancer", "succubus", "tengu", "yog_dzewa", "yog_spawn",
})

SFX_ENEMY_HURT: dict[str, str] = {
    "undead": "hit_crush",
    "metal": "hit_parry",
    "demon": "hit_strong",
    "ooze": "hit",
    "small": "hit",
    "beast": "hit_slash",
    "humanoid": "hit_stab",
    "boss": "hit_strong",
}

# The death sound belongs to the hero alone (game over).  Enemies fall with
# their own kind of sound: bones, glass, a ghostly wail or a heavy collapse.
SFX_ENEMY_DEATH: dict[str, str] = {
    "undead": "bones",
    "metal": "shatter",
    "demon": "ghost",
    "ooze": "shatter",
    "small": "puff",
    "beast": "falling",
    "humanoid": "falling",
    "boss": "rocks",
}

SFX_SPD_NAMES: frozenset[str] = frozenset({
    "alert", "atk_crossbow", "atk_spiritbow", "badge", "beacon", "bee",
    "blast", "bones", "boss", "burning", "chains", "challenge",
    "chargeup", "charms", "click", "cursed", "death", "debuff", "degrade",
    "descend", "dewdrop", "door_open", "drink", "eat", "evoke", "falling",
    "gas", "ghost", "gold", "grass", "health_critical", "health_warn",
    "hit", "hit_arrow", "hit_crush", "hit_magic", "hit_parry", "hit_slash",
    "hit_stab", "hit_strong", "item", "levelup", "lightning", "lullaby",
    "mastery", "meld", "mimic", "mine", "miss", "plant", "puff", "ray",
    "read", "rocks", "scan", "secret", "shatter", "sheep", "step",
    "sturdy", "teleport", "tomb", "trample", "trap", "unlock", "water",
    "zap",
})


def spd_sfx_name(name: str) -> str:
    """SPD sound name (no extension) for one of the game's SFX keys."""
    key = str(name or "").strip().lower().replace(" ", "_")
    if key in SFX_SPD_NAMES:
        return key
    if key in SFX_MISC:
        return SFX_MISC[key]
    if key.startswith("weapon_"):
        body = key[len("weapon_"):]
        if body.endswith("_attack"):
            family = body[: -len("_attack")]
            return SFX_WEAPON_ATTACK.get(family, SFX_WEAPON_DEFAULT_ATTACK)
        if body.endswith("_hit"):
            family = body[: -len("_hit")]
            return SFX_WEAPON_HIT.get(family, SFX_WEAPON_DEFAULT_HIT)
    if key.startswith("enemy_"):
        body = key[len("enemy_"):]
        for suffix in ("attack", "hurt", "death"):
            tail = "_" + suffix
            if body.endswith(tail):
                enemy = body[: -len(tail)]
                profile = SFX_ENEMY_PROFILE.get(enemy, "humanoid")
                if suffix == "attack":
                    return "zap" if enemy in SFX_ENEMY_CASTER else "miss"
                if suffix == "hurt":
                    return SFX_ENEMY_HURT.get(profile, "hit")
                return SFX_ENEMY_DEATH.get(profile, "falling")
    return "hit"


def sfx_path(name: str) -> Path:
    """Path of one SFX file in the dedicated asset folder."""
    sound = spd_sfx_name(name)
    return _audio_dir() / "sfx" / f"{sound}.mp3"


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
    except (pygame.error, AttributeError, NotImplementedError):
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
        # Last playing position (seconds) of the active music channel; kept
        # while the mixer is paused/stopped so a time-of-day clock can freeze.
        self._last_playback_position = 0.0
        self._play_started_at = 0.0
        self.paused = False
        # The streamed piece: what plays, and what waits for its fade-out.
        self._stream: str | None = None
        self._next_stream: tuple[Path, str, int, float] | None = None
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
        except (pygame.error, AttributeError, NotImplementedError):
            # NotImplementedError: pygame has no mixer on this machine (a missing
            # system library on Linux).  The game then runs silently.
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
        if path is None or not path.exists() or track_paths(zone_key):
            return False                # its piece is streamed: nothing to decode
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
        self._stop_stream(fade)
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
        self._last_playback_position = 0.0
        self._play_started_at = time.monotonic()
        self.paused = False
        return True

    # ------------------------------------------------------------------
    # Streamed score
    # ------------------------------------------------------------------
    def _stop_stream(self, fade_ms: int) -> None:
        self._next_stream = None
        if self._stream is None:
            return
        self._stream = None
        try:
            pygame.mixer.music.fadeout(max(1, int(fade_ms)))
        except (pygame.error, AttributeError):
            pass

    def _play_stream(self, path: Path, label: str, fade_ms: int) -> bool:
        """Loop a long piece straight from disk.

        SDL has a single music stream.  A piece on a channel cross-fades with
        it; two streamed pieces follow each other: ``update`` starts the new
        one when the old one has faded out, so nothing ever waits.
        """
        fade = max(1, int(fade_ms))
        if self._stream is not None:
            self._next_stream = (path, label, fade, time.monotonic() + fade / 1000 + STREAM_GAP)
            try:
                pygame.mixer.music.fadeout(fade)
            except (pygame.error, AttributeError):
                return False
        elif not self._start_stream(path, label, fade):
            return False
        for channel in self.channels:
            if channel.get_busy():
                channel.set_volume(self.effective_volume)
                channel.fadeout(fade)
        self._active = None
        self.current_track = label
        self.paused = False
        return True

    def _start_stream(self, path: Path, label: str, fade: int) -> bool:
        try:
            music = pygame.mixer.music
            music.load(str(path))
            music.set_volume(self.effective_volume)
            music.play(loops=-1, fade_ms=fade)
        except (pygame.error, AttributeError, OSError):
            self._stream = None
            return False
        self._stream = label
        return True

    def update(self) -> None:
        """Once per frame: start the piece that waited for a fade-out."""
        waiting = self._next_stream
        if waiting is None or self.paused or time.monotonic() < waiting[3]:
            return
        self._next_stream = None
        self._start_stream(*waiting[:3])

    def _stream_call(self, name: str) -> None:
        if self._stream is not None:
            try:
                getattr(pygame.mixer.music, name)()
            except (pygame.error, AttributeError):
                pass

    def pause(self) -> None:
        """Pause all music channels and freeze the reported position."""
        if self.paused:
            return
        self._last_playback_position = self.playback_position
        self.paused = True
        self._stream_call("pause")
        for channel in self.channels:
            try:
                channel.pause()
            except pygame.error:
                pass

    def resume(self) -> None:
        """Resume paused music channels from the frozen position."""
        if not self.paused:
            return
        self.paused = False
        self._stream_call("unpause")
        self._play_started_at = time.monotonic() - self._last_playback_position
        for channel in self.channels:
            try:
                channel.unpause()
            except pygame.error:
                pass

    @property
    def track_duration(self) -> float:
        """Length in seconds of the current music track (0.0 if none)."""
        if not self.enabled or self._active is None:
            return 0.0
        sound = self._sounds.get(self._active)
        if sound is None:
            return 0.0
        try:
            return max(0.0, float(sound.get_length()))
        except pygame.error:
            return 0.0

    @property
    def track_playing(self) -> bool:
        """True while the active music channel advances (False when paused)."""
        if not self.enabled or self._active is None:
            return False
        try:
            if not self._active.get_busy() or self.paused:
                return False
            return True
        except pygame.error:
            return False

    @property
    def playback_position(self) -> float:
        """Position in seconds inside the current loop of the active track.

        A paused/stopped channel keeps returning its last sampled position, so
        callers that map this to a day cycle freeze on the current phase.
        """
        if not self.enabled or self._active is None:
            return 0.0
        if self.paused:
            return float(self._last_playback_position)
        try:
            if not self._active.get_busy():
                return float(self._last_playback_position)
        except pygame.error:
            return float(self._last_playback_position)
        duration = self.track_duration
        elapsed = max(0.0, time.monotonic() - self._play_started_at)
        pos = elapsed % duration if duration > 0.0 else elapsed
        self._last_playback_position = max(0.0, float(pos))
        return float(self._last_playback_position)

    @property
    def effective_volume(self) -> float:
        return 0.0 if self.muted else self.volume

    @property
    def effective_sfx_volume(self) -> float:
        return 0.0 if self.sfx_muted else self.sfx_volume

    def _apply_volume(self) -> None:
        if getattr(self, "_stream", None) is not None:
            try:
                pygame.mixer.music.set_volume(self.effective_volume)
            except (pygame.error, AttributeError):
                pass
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

    def play_zone(self, zone_key: str, fade_ms: int = CROSSFADE_MS,
                  mood: str = "ambient", pick: int = 0) -> bool:
        """Loop the region's music, cross-fading from whatever plays now.

        ``mood`` is ``ambient``, ``tense`` or ``boss``; ``pick`` chooses among
        the variants.  Without the score every mood is the plain region track.
        """
        label = f"zone:{str(zone_key or '').lower()}"
        variants = (track_paths(zone_key, mood) or track_paths(zone_key)) if self.enabled else ()
        if variants:
            path = variants[pick % len(variants)]
            piece = f"{label}:{path.stem}"
            if self.current_track == piece and (
                    self._stream == piece or self._next_stream is not None):
                return True
            if self._play_stream(path, piece, fade_ms):
                self.playing_menu = False
                return True
        path = zone_theme_path(zone_key)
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
        self._stream_call("stop")
        self._stream = self._next_stream = None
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
           "MENU_TRACK", "ZONE_TRACKS", "MOODS", "track_paths", "DEFAULT_VOLUME", "DEFAULT_SFX_VOLUME",
           "CROSSFADE_MS", "SOUND_CACHE_LIMIT", "SFX_POOL_SIZE"]
