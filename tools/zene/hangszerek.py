"""Instruments made of recorded notes: finds, tunes and plays the samples.

The recordings are the *Versilian Studios Chamber Orchestra 2 CE* and the
*Versilian Community Sample Library*, both CC0 (public domain):

    git clone https://github.com/sgossner/VSCO-2-CE
    git clone https://github.com/sgossner/VCSL
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter, sosfilt

SR = 44100
NAMES = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
_NOTE = re.compile(r"(?:^|_)([A-G])(#?)(\d)(?=_|\.)")


@dataclass(frozen=True)
class Voice:
    """Where an instrument's notes are and how it is played."""

    where: str                          # library folder
    take: str = ""                      # only files with this in the name
    pluck: bool = False                 # rings by itself, is never looped
    attack: float = 0.02
    release: float = 0.25
    pan: float = 0.5                    # 0 left .. 1 right
    room: float = 0.5                   # reverb send
    low: float = 60.0                   # low cut
    longest: float = 9.0
    top: float = 0.0                    # tames a shrill recording above this
    boost: float = 1.0
    octave: int | None = None           # set where the pitch is too low to measure


V, C = "vsco/", "vcsl/"
EDGE = C + "Aerophones/Edge-blown Aerophones/"
STR = V + "Strings/"
VOICES: dict[str, Voice] = {
    # plucked
    "lant": Voice(C + "Chordophones/Zithers/Harpsichord, English/Sustains/Lute", pluck=True,
                  pan=.40, room=.35, low=80, longest=4),
    "koboz": Voice(C + "Chordophones/Composite Chordophones/Strumstick/Finger", "vl2",
                   pluck=True, pan=.62, room=.35, low=80, longest=4),
    "harfa": Voice(C + "Chordophones/Composite Chordophones/Folk Harp", "Normal", pluck=True,
                   pan=.33, room=.55, low=60, longest=6),
    "citera": Voice(C + "Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck", pluck=True,
                    pan=.68, room=.6, low=150, longest=5, top=5000),
    # winds
    "furulya": Voice(EDGE + "Baroque Tenor Recorder/SusVib", attack=.03, release=.16, pan=.55,
                     room=.6, low=180),
    "basszusfurulya": Voice(EDGE + "Baroque Bass Recorder/Sustain", attack=.04, release=.18,
                            pan=.45, room=.6, low=120),
    "okarina": Voice(EDGE + "Ocarina, Typical/Sustains/SusVib", attack=.03, release=.16,
                     pan=.56, room=.7, low=200),
    "oboa": Voice(V + "Woodwinds/Oboe/Vib", attack=.03, release=.16, pan=.58, room=.6, low=180),
    "fagott": Voice(V + "Woodwinds/Bassoon/vib", attack=.03, release=.18, pan=.46, room=.5),
    "orgona": Voice(EDGE + "Renaissance Organ/8'", attack=.12, release=.5, pan=.5, room=.7),
    # strings
    "vonos_psz": Voice(C + "Chordophones/Zithers/Psaltery, Bowed and Plucked/LongBow",
                       attack=.06, release=.35, pan=.60, room=.75, low=180, top=2300),
    "hegedu": Voice(STR + "Solo Violin/Arco Vib", attack=.05, release=.25, pan=.36, room=.6,
                    low=180, top=6500),
    "hegeduk": Voice(STR + "Violin Section/susVib", attack=.12, release=.45, pan=.32, room=.6,
                     low=170),
    "bracsak": Voice(STR + "Viola Section/susvib", attack=.12, release=.45, pan=.58, room=.55,
                     low=110),
    "csellok": Voice(STR + "Cello Section/susvib", attack=.10, release=.45, pan=.66, room=.5,
                     low=55),
    "bogo": Voice(STR + "Solo Contrabass/SusVib", attack=.12, release=.45, pan=.56, room=.35,
                  low=30, octave=2),
    "remego": Voice(STR + "Violin Section/Trem", boost=3.6, attack=.25, release=.5, pan=.34, room=.7,
                    low=180),
    "remego_cs": Voice(STR + "Cello Section/trem", boost=2.6, attack=.25, release=.5, pan=.64, room=.6,
                       low=55),
    "csello_spic": Voice(STR + "Cello Section/spic", pluck=True, pan=.64, room=.35, low=60,
                         longest=1.2),
    "bracsa_spic": Voice(STR + "Viola Section/spic", pluck=True, pan=.55, room=.35, low=110,
                         longest=1.2),
    "hegedu_spic": Voice(STR + "Violin Section/Spic", pluck=True, pan=.33, room=.4, low=180,
                         longest=1.2),
    "csello_pizz": Voice(STR + "Cello Section/pizzT", pluck=True, pan=.62, room=.4, low=60,
                         longest=2),
    # muffled ones: the same players behind a wall
    "t_lant": Voice(C + "Chordophones/Zithers/Harpsichord, English/Sustains/Lute", pluck=True,
                    pan=.36, room=.40, low=70, longest=3, top=1870),
    "t_koboz": Voice(C + "Chordophones/Composite Chordophones/Strumstick/Finger", "vl2",
                     pluck=True, pan=.66, room=.40, low=70, longest=3, top=2210),
    "t_harfa": Voice(C + "Chordophones/Composite Chordophones/Folk Harp", "Normal", pluck=True,
                     pan=.30, room=.6, low=50, longest=5, top=1700),
    "t_fuvola": Voice(EDGE + "Baroque Bass Recorder/Sustain", attack=.07, release=.25, pan=.44,
                      room=.8, low=110, top=2210),
    "t_okarina": Voice(EDGE + "Ocarina, Typical/Sustains/SusVib", attack=.06, release=.25,
                       pan=.60, room=.9, low=160, top=2380),
    "t_csello": Voice(STR + "Cello Section/susvib", attack=.12, release=.45, pan=.58, room=.55,
                      low=50, top=1700),
    "t_bracsa": Voice(STR + "Viola Section/susvib", attack=.12, release=.45, pan=.38, room=.6,
                      low=90, top=2210),
    "t_remego": Voice(STR + "Cello Section/trem", boost=2.2, attack=.3, release=.6, pan=.66,
                      room=.7, low=50, top=2040),
    "t_spic": Voice(STR + "Cello Section/spic", pluck=True, pan=.60, room=.3, low=55,
                    longest=.8, top=2550),
    "t_pizz": Voice(STR + "Cello Section/pizzT", pluck=True, pan=.50, room=.3, low=45, longest=2,
                    top=1530),
    "t_bogo": Voice(STR + "Solo Contrabass/SusVib", attack=.10, release=.35, pan=.5, room=.25,
                    low=28, octave=2, top=1190),
    "t_harsona": Voice(V + "Brass/Tenor Trombone/sus", attack=.05, release=.25, pan=.62, room=.7,
                       low=55, top=1615),
    "t_kurt": Voice(V + "Brass/F Horn/sus", attack=.06, release=.3, pan=.36, room=.8, low=60,
                    top=1700),
    "t_orgona": Voice(EDGE + "Renaissance Organ/8'", attack=.25, release=.7, pan=.5, room=.7,
                      top=1530),
    # brass, bells
    "kurt": Voice(V + "Brass/F Horn/sus", attack=.04, release=.25, pan=.38, room=.7, low=70),
    "harsona": Voice(V + "Brass/Tenor Trombone/sus", attack=.03, release=.22, pan=.62, room=.6,
                     low=60),
    "harsona_st": Voice(V + "Brass/Tenor Trombone/stac", pluck=True, pan=.62, room=.55, low=60,
                        longest=1.4),
    "tuba": Voice(V + "Brass/Tuba/sus", attack=.04, release=.25, pan=.54, room=.45, low=35),
    "harang": Voice(C + "Idiophones/Struck Idiophones/Tubular Bells 1", "_p", pluck=True,
                    pan=.44, room=.9, low=120, longest=8),
}

#: Drums: files (one is chosen per blow, so repeats differ), pan, room.
HITS: dict[str, tuple[str, str, float, float]] = {
    "keret": (C + "Membranophones/Struck Membranophones/Frame Drum", r"HDrumL_Hit_", .46, .5),
    "keret_t": (C + "Membranophones/Struck Membranophones/Frame Drum", r"HDrumS_HitMuted", .54,
                .4),
    "darb": (C + "Membranophones/Struck Membranophones/Darbuka", r"Darbuka_1_hit_vl2", .60, .35),
    "darb_t": (C + "Membranophones/Struck Membranophones/Darbuka", r"Darbuka_[34]_hit", .63, .35),
    "nagydob": (C + "Membranophones/Struck Membranophones/Bass Drum 2", r"hit_(f|ff|mf\d)\.", .5,
                .55),
    "ostob": (V + "VSCO 1 Percussion/drums/other/ethnic/giant/hand", r"hit_f", .47, .5),
    "tam_f": (C + "Membranophones/Struck Membranophones/Tom 1", r"TomH_HitM_v4", .36, .5),
    "tam_a": (C + "Membranophones/Struck Membranophones/Tom 2", r"TomL_HitM_v4", .64, .5),
    "ullo": (C + "Idiophones/Struck Idiophones/Anvil", r"v[23]", .70, .7),
    "melydob": (V + "VSCO 1 Percussion/drums/other/ethnic/giant/hand", r"hit_(f|ff)_", .5, .45),
    "tenyer": (V + "VSCO 1 Percussion/drums/other/ethnic/giant/hand", r"hit_mp|brush", .56, .4),
    "kong": (V + "VSCO 1 Percussion/drums/other/ethnic/congo/open", r".", .40, .4),
    "kong_t": (V + "VSCO 1 Percussion/drums/other/ethnic/congo/muted", r".", .63, .35),
    "kaparas": (C + "Idiophones/Struck Idiophones/Gong 1", r"scrape", .5, .8),
    "gong": (C + "Idiophones/Struck Idiophones/Gong 1", r"gong_(mf|f)\.", .5, .7),
    "tanyer": (C + "Idiophones/Struck Idiophones/Suspended Cymbal 1", r"cresc_(2|4)s", .42,
               .6),
    "csorgo": (C + "Idiophones/Struck Idiophones/Shaker, Large", r".", .70, .3),
    "csorgod": (C + "Idiophones/Struck Idiophones/Tambourine 1", r"(?i)hit", .68, .4),
}


#: Muffled heads: cut above this many hertz when the piece is a dark one.
DARK = {"melydob": 2520, "tenyer": 3240, "kong": 3960, "kong_t": 4680, "keret": 3420,
        "nagydob": 1800, "ostob": 2700, "kaparas": 2700}
#: Little drums speak in their attack only and need more level.
SMALL = {"tenyer", "kong_t", "darb_t", "keret_t", "csorgo", "csorgod", "tam_f", "ullo"}


def midi(name: str) -> int:
    """``"f#4"`` -> 66."""
    name = name.lower()
    step = NAMES[name[0]] + name.count("#") - name[1:].count("b")
    return 12 * (int(name[-1]) + 1) + step


def _read(path: Path, longest: float) -> np.ndarray:
    rate, data = wavfile.read(path)
    kind = data.dtype
    data = data.astype(np.float32)
    if kind == np.int16:
        data /= 2 ** 15
    elif kind == np.int32:
        data /= 2 ** 31
    if data.ndim == 1:
        data = np.repeat(data[:, None], 2, 1)
    data = data[:, :2]
    if rate != SR:
        at = np.arange(int(len(data) * SR / rate)) * rate / SR
        data = np.stack([np.interp(at, np.arange(len(data)), data[:, c]) for c in (0, 1)], 1)
    # Cut the silence before the note; two thousandths of a second stay.
    loud = np.abs(data).max(1)
    start = int(np.argmax(loud > loud.max() * 0.04))
    data = data[max(0, start - 90):max(0, start - 90) + int(longest * SR)]
    return data.astype(np.float32)


def _steady(sound: np.ndarray) -> np.ndarray:
    """Even out a held note, so that a long one does not pump."""
    size = 2205
    blocks = len(sound) // size
    if blocks < 12:
        return sound
    env = np.sqrt((sound[:blocks * size] ** 2).reshape(blocks, -1).mean(1)) + 1e-7
    soft = np.convolve(np.pad(env, 4, "edge"), np.hanning(11)[1:-1] / 5, "valid")
    alive = np.nonzero(soft > soft.max() * .12)[0]
    goal = np.median(soft[alive[0]:alive[-1] + 1])
    gain = np.clip((goal / soft) ** .75, .5, 2.4)
    gain[:3] = np.linspace(1, gain[3], 3)
    gain[alive[-1]:] = gain[alive[-1]]
    curve = np.interp(np.arange(len(sound)) / size - .5, np.arange(blocks), gain)
    return sound * curve.astype(np.float32)[:, None]


def _weigh(sound: np.ndarray) -> float:
    """Loudness roughly as an ear hears it: little bass, a bit more presence."""
    mono = sound.mean(1)
    thin = lfilter([1, -1], [1, -0.985], mono)              # ~100 Hz high pass
    size = 2205
    power = np.add.reduceat(thin ** 2, np.arange(0, len(thin), size)) / size
    power = np.sort(power)[::-1]
    return float(np.sqrt(power[:max(1, min(8, len(power)))].mean()) + 1e-7)


def _pitch(sound: np.ndarray, step: int, octaves=range(1, 9)) -> float:
    """Measured MIDI pitch of a note whose pitch class is known."""
    mono = sound[int(.08 * SR):int(1.1 * SR)].mean(1)
    if len(mono) < 6000:
        mono = sound.mean(1)
    mono = (mono - mono.mean()) * np.hanning(len(mono))
    size = 2 ** int(np.ceil(np.log2(len(mono) * 2)))
    same = np.fft.irfft(np.abs(np.fft.rfft(mono, size)) ** 2)[:len(mono) // 2 + 1]
    taper = np.fft.irfft(np.abs(np.fft.rfft(np.hanning(len(mono)), size)) ** 2)[:len(same)]
    same = same / taper / (same[0] / taper[0])
    found = []
    for octave in octaves:
        base = 12 * octave + step
        fine = base + np.arange(-60, 61, 2) / 100
        lags = SR / (440 * 2 ** ((fine - 69) / 12))
        if lags.max() >= len(same) - 2 or lags.min() < 4:
            continue
        value = np.interp(lags, np.arange(len(same)), same)
        best = int(np.argmax(value))
        found.append((float(value[best]), float(fine[best])))
    if not found:
        return 12.0 * octaves[0] + step
    top = max(value for value, _ in found)
    return max(pitch for value, pitch in found if value > top * 0.90)


class Instrument:
    """All notes of one voice, tuned and equally loud."""

    def __init__(self, root: Path, voice: Voice) -> None:
        self.voice = voice
        self.notes: dict[int, list[tuple[float, float, np.ndarray]]] = {}
        folder = root / voice.where
        read = []
        for path in sorted(folder.rglob("*.wav")):
            if voice.take and voice.take not in path.name:
                continue
            hit = _NOTE.search(path.stem.replace("-", "_") + "_")
            if hit is None:
                continue
            sound = _read(path, voice.longest)
            if len(sound) < 2000:
                continue
            step = NAMES[hit[1].lower()] + (1 if hit[2] else 0)
            if voice.top:
                tame = butter(3, voice.top, fs=SR, output="sos")
                sound = sosfilt(tame, sound, axis=0).astype(np.float32)
            if not voice.pluck:
                sound = _steady(sound)
            read.append((step, int(hit[3]), sound))
        if not read:
            raise FileNotFoundError(f"nincs hangminta: {folder}")
        # Libraries count octaves differently: most of the notes decide.
        shift = voice.octave if voice.octave is not None else round(float(np.median([(_pitch(sound, step) - step) / 12 - octave
                                       for step, octave, sound in read])))
        for step, octave, sound in read:
            pitch = _pitch(sound, step, (octave + shift,))
            named = 12 * (octave + shift) + step
            if abs(pitch - named) > 0.45:       # not a clear tone: trust the name
                pitch = float(named)
            weight = _weigh(sound)
            self.notes.setdefault(named, []).append((weight, pitch, sound / weight * .1))
        for takes in self.notes.values():
            takes.sort(key=lambda take: take[0])
        self.low, self.high = min(self.notes), max(self.notes)

    def play(self, pitch: float, seconds: float, power: float, turn: int = 0) -> np.ndarray:
        """One stereo note; ``power`` 0..1 picks the take and the loudness."""
        voice = self.voice
        near = min(self.notes, key=lambda n: (abs(n - pitch), n))
        takes = self.notes[near]
        # Takes of about the same strength alternate, strong ones wait for power.
        index = min(len(takes) - 1, int(power * len(takes)))
        if index and turn % 2 and takes[index - 1][0] > takes[index][0] * .7:
            index -= 1
        _weight, own, sound = takes[index]
        ratio = 2 ** ((pitch - own) / 12)
        want = int((seconds + voice.release) * SR)
        if voice.pluck:
            want = min(want if seconds > 0 else 10 ** 9, int(len(sound) / ratio) - 2)
            body = sound
        else:
            body = _lengthen(sound, int(want * ratio) + 8)
        at = np.arange(max(64, want), dtype=np.float64) * ratio
        at = at[at < len(body) - 1]
        left = at.astype(np.int64)
        part = (at - left).astype(np.float32)[:, None]
        out = body[left] * (1 - part) + body[left + 1] * part
        rise = min(len(out) // 3, int((0.002 if voice.pluck else voice.attack) * SR))
        fall = min(len(out) // 2, int(voice.release * SR))
        out[:rise] *= np.linspace(0, 1, rise, dtype=np.float32)[:, None] ** 1.5
        out[-fall:] *= np.linspace(1, 0, fall, dtype=np.float32)[:, None] ** 1.5
        # Quiet notes are darker, as on the real instrument.
        if power < 0.55:
            soft = 0.55 - power
            out = lfilter([1 - soft], [1, -soft], out, axis=0).astype(np.float32)
        return out * power ** 1.3 * voice.boost


def _lengthen(sound: np.ndarray, size: int) -> np.ndarray:
    """Hold a sustained note by joining its steady middle to itself."""
    if len(sound) >= size + SR // 5:
        return sound
    loud = np.sqrt(np.convolve((sound ** 2).mean(1), np.ones(4410) / 4410, "same"))
    alive = np.nonzero(loud > loud.max() * 0.45)[0]
    a, b = int(alive[0] + .30 * (alive[-1] - alive[0])), int(alive[-1] * .94)
    fade = min(int(.35 * SR), (b - a) // 3)
    if fade < 800:
        return sound
    ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
    pieces = [sound[:b - fade]]
    have = b - fade
    tail = sound[b - fade:b]
    probe = tail[:4096].mean(1)
    while have < size:
        # Slightly different joints each time, so no pattern can be heard.
        near = a + int((len(pieces) * 0.381 % 1) * max(0, b - a - 2 * fade - 2000) * .5)
        # Join where the waves lie on top of each other, or the tone would dip.
        field = sound[near:near + 1800 + len(probe)].mean(1)
        match = np.correlate(field, probe, "valid")
        energy = np.sqrt(np.convolve(field ** 2, np.ones(len(probe)), "valid")) + 1e-9
        best = int(np.argmax(match / energy))
        alike = float(np.clip(match[best] / energy[best] / (np.linalg.norm(probe) + 1e-9), 0, 1))
        start = near + best
        bend = .5 + .5 * alike                      # straight for like waves, round for others
        pieces.append(tail * (1 - ramp) ** bend + sound[start:start + fade] * ramp ** bend)
        pieces.append(sound[start + fade:b - fade])
        have += b - fade - start
    return np.concatenate(pieces)


class Orchestra:
    """Loads instruments when they are first needed."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self._ready: dict[str, Instrument] = {}

    def __getitem__(self, name: str) -> Instrument:
        if name not in self._ready:
            self._ready[name] = Instrument(self.root, VOICES[name])
        return self._ready[name]

    @lru_cache(maxsize=None)
    def hits(self, name: str, dark: bool = False) -> list[np.ndarray]:
        folder, pattern, _pan, _room = HITS[name]
        files = [path for path in sorted((self.root / folder).rglob("*.wav"))
                 if re.search(pattern, path.name)]
        if not files:
            raise FileNotFoundError(f"nincs hangminta: {self.root / folder} ({pattern})")
        out = []
        for path in files[:10]:
            sound = _read(path, 7.0 if name in ("gong", "tanyer", "kaparas") else 3.5)
            if dark:
                tame = butter(2, DARK.get(name, 3000), fs=SR, output="sos")
                sound = sosfilt(tame, sound, axis=0).astype(np.float32)
            sound = sound / (np.abs(sound).max() + 1e-9) * (.9 if name in SMALL else .5)
            tail = min(len(sound) // 2, 8000)
            sound[-tail:] *= np.linspace(1, 0, tail, dtype=np.float32)[:, None]
            out.append(sound)
        return out
