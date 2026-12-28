"""Dark-fantasy remixes of the game's music, longer and seamlessly looping.

    python tools/zene/remix.py --src <folder with ogg/mp3/flac/wav> --out <folder>
    python tools/zene/remix.py --src <file> --style boss --out <folder>
    python tools/zene/remix.py --loop <file> --out <folder>     # only make it loop

Needs ``numpy`` and ``ffmpeg`` on the PATH; no graphics card, no network.

What it does with a track:

1. finds tempo and first beat, slows it down and tunes it lower (rubberband);
2. reads the harmony bar by bar from the recording;
3. plays new layers on that harmony: strings, choir, low drone, harp, brass,
   ostinato strings, war drums;
4. arranges them over several passes: thin, full, breakdown, full, thin;
5. renders everything on a *circular* time line.  Notes, echoes and filters that
   run past the end come in again at the start, so the loop point is an
   ordinary moment of the music and needs no cross-fade.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import zlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

try:                                    # same transforms, two to four times faster
    from scipy.fft import irfft, rfft
except ImportError:
    from numpy.fft import irfft, rfft

SR = 44100
AUDIO = (".ogg", ".mp3", ".flac", ".wav", ".m4a", ".opus")


# ----------------------------------------------------------------------
# Files
# ----------------------------------------------------------------------
def _ffmpeg(args: list[str], data: bytes | None = None) -> bytes:
    done = subprocess.run(["ffmpeg", "-v", "error", *args], input=data,
                          capture_output=True, check=False)
    if done.returncode:
        raise RuntimeError(done.stderr.decode("utf-8", "replace").strip())
    return done.stdout


def load(path: Path, tempo: float = 1.0, semitones: float = 0.0) -> np.ndarray:
    """Stereo float samples, optionally slowed and tuned without artefacts."""
    chain = []
    if abs(tempo - 1.0) > 1e-3 or abs(semitones) > 1e-3:
        chain = ["-af", f"aresample={SR},rubberband=tempo={tempo:.6f}:pitch="
                        f"{2 ** (semitones / 12):.6f}:pitchq=quality:transients=smooth"]
    raw = _ffmpeg(["-i", str(path), *chain, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def save(path: Path, audio: np.ndarray, quality: float = 3.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    codec = {".ogg": ["-c:a", "libvorbis", "-q:a", str(quality)],
             ".mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
             ".flac": ["-c:a", "flac"]}.get(path.suffix.lower(), [])
    _ffmpeg(["-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", *codec, str(path)],
            audio.astype(np.float32).tobytes())


# ----------------------------------------------------------------------
# Listening: tempo and harmony
# ----------------------------------------------------------------------
def _spectra(mono: np.ndarray, size: int, hop: int) -> np.ndarray:
    padded = np.pad(mono, (size // 2, size // 2))
    frames = np.lib.stride_tricks.sliding_window_view(padded, size)[::hop]
    window = np.hanning(size).astype(np.float32)
    return np.concatenate([np.abs(rfft(part * window, axis=1)).astype(np.float32)
                           for part in np.array_split(frames, max(1, len(frames) // 512))])


def find_tempo(audio: np.ndarray, guess: float | None = None) -> tuple[float, float]:
    """``(beats per minute, seconds of the first beat)``."""
    hop = 256
    loud = np.log1p(50 * _spectra(audio.mean(1), 1024, hop))
    onset = np.maximum(np.diff(loud, axis=0), 0).sum(1)
    onset = np.maximum(onset - np.convolve(onset, np.ones(80) / 80, "same"), 0)
    rate = SR / hop
    line = np.arange(len(onset))

    def comb(bpm: float) -> tuple[float, float]:
        step = 60.0 / bpm * rate
        phases = np.arange(0, step, 1.0)
        beats = np.arange(int((len(onset) - 1) / step))
        hits = np.interp(phases[:, None] + beats[None, :] * step, line, onset).mean(1)
        best = int(np.argmax(hits))
        return float(hits[best]), float(phases[best] / rate)

    if guess is None:
        spectrum = np.abs(rfft(onset, len(onset) * 2)) ** 2
        same = irfft(spectrum)[:len(onset)]
        tempi = np.arange(60, 171, 0.5)
        score = [sum(np.interp(60.0 / t * rate * k, line, same) / k ** 0.5
                     for k in (1, 2, 4, 8, 16))
                 * np.exp(-0.5 * (np.log2(t / 105) / 0.6) ** 2) for t in tempi]
        guess = float(tempi[int(np.argmax(score))])
        guess = max((guess + d for d in np.arange(-0.6, 0.61, 0.1)), key=lambda t: comb(t)[0])
        if abs(guess - round(guess)) < 0.35:        # studio tempi are whole numbers
            guess = float(round(guess))
    _strength, first = comb(guess)
    beat = 60.0 / guess
    return guess, first if first < beat * 0.75 else first - beat


_TRIADS = np.array([[1.0 if (n - root) % 12 in shape else 0.0 for n in range(12)]
                    for shape in ((0, 3, 7), (0, 4, 7)) for root in range(12)])


def chroma(mono: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Pitch-class energy between the sample positions ``edges``."""
    size, hop = 8192, 2048
    spec = _spectra(mono, size, hop)
    freq = np.fft.rfftfreq(size, 1 / SR)
    used = (freq > 65) & (freq < 2100)
    pitch = np.round(12 * np.log2(freq[used] / 440.0) + 69).astype(int) % 12
    weight = spec[:, used] ** 0.8 / np.sqrt(freq[used])
    by_class = np.stack([weight[:, pitch == n].sum(1) for n in range(12)], 1)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        i, j = int(a // hop), max(int(a // hop) + 1, int(b // hop))
        out.append(by_class[i:j].mean(0) if i < len(by_class) else np.zeros(12))
    out = np.array(out) + 1e-9
    return out / out.sum(1, keepdims=True)


def harmony(color: np.ndarray) -> list[tuple[int, int, float]]:
    """``(root, minor 0 / major 1, certainty)`` per bar, without nervous jumps."""
    flat = color - color.mean(1, keepdims=True)
    fit = flat @ (_TRIADS - _TRIADS.mean(1, keepdims=True)).T
    fit += 0.35 * np.tile(flat, 2)                          # the root counts extra
    stay = 0.030
    score, back = fit[0].copy(), []
    for row in fit[1:]:
        best = int(np.argmax(score))
        jump = score[best] - stay
        keep = score >= jump
        back.append(np.where(keep, np.arange(24), best))
        score = np.where(keep, score, jump) + row
    path = [int(np.argmax(score))]
    for step in reversed(back):
        path.append(int(step[path[-1]]))
    path.reverse()
    return [(p % 12, p // 12, float(np.clip(fit[i][p] / 0.22, 0, 1)))
            for i, p in enumerate(path)]


# ----------------------------------------------------------------------
# Instruments
# ----------------------------------------------------------------------
TABLE = 4096


def _wave(freq: float, spectrum, seed: int = 0) -> np.ndarray:
    """One period with the given strength per partial frequency."""
    count = max(1, min(60, int(9000 / freq)))
    rng = np.random.default_rng(seed)
    t = np.arange(TABLE) / TABLE * 2 * np.pi
    table = np.zeros(TABLE)
    for k in range(1, count + 1):
        table += spectrum(k, k * freq) * np.sin(k * t + rng.uniform(0, 6.28))
    return (table / (np.abs(table).max() + 1e-9)).astype(np.float32)


def _strings(k, f):
    return 1.0 / k * np.exp(-f / 2600.0)


def _dark(k, f):
    return 1.0 / k * np.exp(-f / 420.0)


def _brass(k, f):
    return 1.0 / k ** 0.6 * np.exp(-f / 1500.0)


def _choir(k, f):
    """A dark sung "oh": energy only around the vowel's formants."""
    vowel = sum(gain * np.exp(-0.5 * ((f - centre) / width) ** 2) for centre, width, gain in
                ((430, 110, 1.0), (820, 130, 0.55), (2550, 260, 0.10), (3200, 300, 0.05)))
    return (vowel + 0.02) / k ** 0.35


def _bell(k, f):
    return {1: 1.0, 2: 0.55, 3: 0.28, 4: 0.16, 5: 0.07, 6: 0.05}.get(k, 0.0)


def note(freq: float, seconds: float, spectrum, voices: int = 3, detune: float = 7.0,
         vibrato: float = 0.0, seed: int = 0) -> np.ndarray:
    """Stereo tone of several slightly detuned players."""
    n = int(round(seconds * SR))
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(seed)
    table = _wave(freq, spectrum, seed % 7)
    out = np.zeros((n, 2), np.float32)
    for v in range(voices):
        cents = (v - (voices - 1) / 2) * detune + rng.uniform(-1.5, 1.5)
        turns = t * float(freq * 2 ** (cents / 1200))
        if vibrato:
            rate = 4.6 + rng.uniform(-0.5, 0.5)
            depth = freq * (2 ** (vibrato / 1200) - 1) / (2 * np.pi * rate)
            turns += depth * np.minimum(1, t / 0.8) * np.sin(2 * np.pi * rate * t
                                                             + rng.uniform(0, 6.28))
        tone = table[((turns + rng.random()) % 1.0 * TABLE).astype(np.int32) % TABLE]
        pan = 0.5 if voices == 1 else 0.15 + 0.7 * v / (voices - 1)
        out[:, 0] += tone * np.sqrt(1 - pan)
        out[:, 1] += tone * np.sqrt(pan)
    return out / voices


def swell(n: int, attack: float, release: float) -> np.ndarray:
    a, r = min(n // 2, int(attack * SR)), min(n // 2, int(release * SR))
    env = np.ones(n, np.float32)
    if a:
        env[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if r:
        env[-r:] *= np.cos(np.linspace(0, np.pi / 2, r)) ** 2
    return env[:, None]


def pluck(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / SR
    return (np.minimum(1, t / attack) * np.exp(-t / decay))[:, None]


@lru_cache(maxsize=None)
def drum(kind: str, seed: int) -> np.ndarray:
    """Struck skins: ``deep`` war drum, ``tom``, ``rim``, ``gong``, ``rise``."""
    rng = np.random.default_rng(seed)
    if kind == "rise":                          # breath that swells into a bar line
        n = int(2.6 * SR)
        air = np.cumsum(rng.standard_normal((n, 2)), 0)
        air = np.diff(air, axis=0, prepend=0)
        air = np.stack([np.convolve(air[:, c], np.hanning(24) / 12, "same") for c in (0, 1)], 1)
        return (air / np.abs(air).max() * np.linspace(0, 1, n)[:, None] ** 3).astype(np.float32)
    low, high, length, body, skin = {
        "deep": (43, 105, 1.9, 0.62, 0.35), "tom": (78, 150, 0.8, 0.24, 0.30),
        "rim": (190, 260, 0.25, 0.05, 0.8), "gong": (58, 60, 6.0, 2.4, 0.5)}[kind]
    n = int(length * SR)
    t = np.arange(n) / SR
    sweep = low + (high - low) * np.exp(-t / 0.035)
    tone = np.sin(2 * np.pi * np.cumsum(sweep) / SR + rng.uniform(0, 0.4)) * np.exp(-t / body)
    if kind == "gong":
        tone = sum(np.sin(2 * np.pi * 61 * r * t + rng.uniform(0, 6)) * g
                   * np.exp(-t / (body / r ** 0.5))
                   for r, g in ((1, 1), (1.48, .7), (2.13, .6), (2.91, .45), (3.77, .3), (5.1, .2)))
    noise = np.convolve(rng.standard_normal(n), np.hanning(18 if kind != "rim" else 5), "same")
    tone = tone + noise / np.abs(noise).max() * skin * np.exp(-t / (0.03 if kind != "gong" else .5))
    pan = rng.uniform(-0.15, 0.15)
    out = np.stack([tone * (1 - pan), tone * (1 + pan)], 1)
    return (out / np.abs(out).max()).astype(np.float32)


# ----------------------------------------------------------------------
# Circular time line
# ----------------------------------------------------------------------
class Track:
    """A stem whose end is joined to its start."""

    def __init__(self, length: int) -> None:
        self.data = np.zeros((length, 2), np.float32)

    def add(self, at: float, sound: np.ndarray, gain: float = 1.0) -> None:
        length = len(self.data)
        start, done = int(round(at * SR)) % length, 0
        while done < len(sound):
            part = min(len(sound) - done, length - start)
            self.data[start:start + part] += sound[done:done + part] * gain
            done += part
            start = 0

    def filtered(self, low: float = 0.0, high: float = 0.0) -> np.ndarray:
        """Smooth low cut / high cut; circular, so the seam stays invisible."""
        spec = rfft(self.data, axis=0)
        freq = np.fft.rfftfreq(len(self.data), 1 / SR)[:, None] + 1e-6
        if high:
            spec *= 1.0 / np.sqrt(1 + (freq / high) ** 4)
        if low:
            spec *= 1.0 / np.sqrt(1 + (low / freq) ** 4)
        return irfft(spec, len(self.data), axis=0).astype(np.float32)


def hall(sound: np.ndarray, seconds: float, bright: float = 3200.0, seed: int = 3) -> np.ndarray:
    """Large stone hall: decaying, darkening noise, convolved circularly."""
    n = min(len(sound), int(seconds * 1.4 * SR))
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    air = rng.standard_normal((n, 2))
    spec = rfft(air, axis=0)
    freq = np.fft.rfftfreq(n, 1 / SR)[:, None]
    soft = irfft(spec / np.sqrt(1 + (freq / (bright * 0.35)) ** 4), n, axis=0)
    crisp = irfft(spec / np.sqrt(1 + (freq / bright) ** 4), n, axis=0)
    fade = np.exp(-6.9 * t / seconds)[:, None]
    early = np.exp(-6.9 * t / (seconds * 0.35))[:, None]
    impulse = (crisp * early + soft * fade) * np.minimum(1, t / 0.012)[:, None]
    impulse = np.roll(impulse, int(0.028 * SR), axis=0)
    impulse /= np.sqrt((impulse ** 2).sum(0, keepdims=True))
    size = len(sound)
    wet = irfft(rfft(sound, axis=0)
                       * rfft(impulse, size, axis=0), size, axis=0)
    return wet.astype(np.float32)


def level(sound: np.ndarray) -> float:
    """Loudness of the parts that actually sound (RMS)."""
    blocks = sound[:len(sound) // 4410 * 4410].reshape(-1, 4410, 2)
    power = np.sort((blocks ** 2).mean((1, 2)))[::-1]
    return float(np.sqrt(power[:max(1, len(power) // 2)].mean()) + 1e-9)


# ----------------------------------------------------------------------
# Styles
# ----------------------------------------------------------------------
@dataclass
class Style:
    """``mix`` holds loudness against the recording, in decibels."""

    tempo: float
    tune: float
    seconds: float                  # at least this long
    mix: dict[str, float]
    hall: float = 4.0
    wet: float = 0.5
    cut: float = 7000.0             # softens the synthetic top of the recording
    drums: str = ""
    title: str = ""


STYLES: dict[str, dict[str, Style]] = {
    # exploring: slow, wide, a lonely harp over low strings
    "ambient": {
        "a": Style(0.78, -3, 230, dict(strings=-7, drone=-8, harp=-13, choir=-17),
                   5.0, 0.62, 6500, "", "Mélység"),
        "b": Style(0.70, -4, 230, dict(choir=-6, drone=-6, harp=-17, strings=-14, drums=-15),
                   6.5, 0.75, 4500, "heart", "Katakomba"),
    },
    # danger near: pulsing strings, distant drums
    "tense": {
        "a": Style(0.90, -2, 220, dict(ostinato=-9, strings=-10, drone=-9, drums=-9, brass=-15),
                   3.4, 0.42, 10000, "march", "Üldözés"),
        "b": Style(0.80, -4, 220, dict(choir=-8, drone=-7, brass=-11, drums=-8, ostinato=-14),
                   4.8, 0.55, 7000, "slow", "Közelgő vész"),
    },
    # boss: everything, but the recording leads
    "boss": {
        "a": Style(1.00, -2, 200, dict(drums=-5, brass=-9, ostinato=-9, choir=-11, strings=-12,
                                       drone=-11), 2.8, 0.36, 15000, "war", "Csata"),
        "b": Style(0.88, -4, 200, dict(drums=-4, choir=-6, brass=-7, drone=-8, ostinato=-12,
                                       strings=-12), 4.2, 0.48, 10000, "doom", "Végítélet"),
    },
    # main menu: stay close to the original
    "menu": {
        "a": Style(0.94, 0, 200, dict(strings=-9, harp=-15, drone=-12, choir=-17),
                   4.0, 0.42, 14000, "", "Emlék"),
        "b": Style(0.82, -3, 200, dict(choir=-8, drone=-8, strings=-11, brass=-16, drums=-13),
                   5.5, 0.58, 8000, "heart", "Végzet"),
    },
}

#: Which layers play in which part of a pass, 0..1.
SHAPES = {
    "thin": dict(source=0.75, strings=0.5, choir=0.4, drone=1.0, harp=0.6, ostinato=0.0,
                 brass=0.0, drums=0.35),
    "build": dict(source=1.0, strings=0.9, choir=0.6, drone=1.0, harp=0.9, ostinato=0.8,
                  brass=0.5, drums=0.75),
    "full": dict(source=1.0, strings=1.0, choir=1.0, drone=1.0, harp=0.8, ostinato=1.0,
                 brass=1.0, drums=1.0),
    "break": dict(source=0.45, strings=0.8, choir=1.0, drone=1.0, harp=1.0, ostinato=0.35,
                  brass=0.0, drums=0.2),
}
#: 1 = hit, on a bar of sixteen steps.
BEATS = {
    "heart": dict(deep="1.....1.........", tom="................"),
    "slow": dict(deep="1.......1.......", tom="..........1...1.", rim="................"),
    "march": dict(deep="1.....1...1.....", tom="....1.......1.1.", rim="..1...1...1...1."),
    "war": dict(deep="1..1..1.1..1..1.", tom="....1..1....1.11", rim="..1...1...1...1."),
    "doom": dict(deep="1.......1..1....", tom="......1.......11", rim="....1.......1..."),
}


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _near(pitch_class: int, around: int) -> int:
    return around + (pitch_class - around + 6) % 12 - 6


def _plan(bars: int) -> list[str]:
    """A part name per bar: thin, build, full, break, full, thin again."""
    names = ("thin", "build", "full", "build", "break", "build", "full", "full", "break", "thin")
    count = max(4, min(len(names), round(bars / 8)))
    picked = [names[round(i * (len(names) - 1) / (count - 1))] for i in range(count)]
    if "full" not in picked:
        picked[count // 2] = "full"
    return [picked[min(count - 1, bar * count // bars)] for bar in range(bars)]


def _curve(plan: list[str], layer: str, starts: np.ndarray, length: int) -> np.ndarray:
    """Smooth gain of a layer over the whole circular piece."""
    rate = 50
    ticks = max(1, int(length / SR * rate))
    which = np.searchsorted(starts, np.arange(ticks) / ticks * starts[-1], "right") - 1
    values = np.array([SHAPES[name][layer] for name in plan])[np.clip(which, 0, len(plan) - 1)]
    window = np.hanning(int(1.6 * rate) | 1)
    half = len(window) // 2
    ring = np.concatenate([values[-half:], values, values[:half]])
    soft = np.convolve(ring, window / window.sum(), "valid")
    return np.interp(np.arange(length) / length * ticks, np.arange(ticks + 1),
                     np.append(soft, soft[0])).astype(np.float32)[:, None]


def _quick_size(near: int, reach: int = 220) -> int:
    """A length within 5 ms of ``near`` that the transforms handle quickly."""
    def largest_prime(n: int) -> int:
        factor = 2
        while factor * factor <= n and factor < 200:
            if n % factor:
                factor += 1
            else:
                n //= factor
        return max(n, factor if n == 1 else n)
    return min(range(near - reach, near + reach + 1), key=lambda n: (largest_prime(n),
                                                                   abs(n - near)))


def _beats(audio: np.ndarray, start: float, beat: float) -> int:
    """Length in beats; a faint tail after the last full bar may overlap."""
    exact = (len(audio) / SR - start) / beat
    full = int((exact + 0.3) // 4) * 4
    tail = audio[int((start + full * beat) * SR):]
    if full >= 4 and (exact - full < 0.3
                      or np.sqrt((tail ** 2).mean()) < 0.35 * level(audio)):
        return full
    return max(1, round(exact))


def _bars(beats: int) -> list[int]:
    """Bars of four beats; the rest lengthens the last bar or gets its own."""
    full, rest = divmod(beats, 4)
    if rest == 1 and full:
        return [4] * (full - 1) + [5]
    return [4] * full + ([rest] if rest else [])


def remix(sources: list[Path], style: Style, bpm: float | None = None,
          seed: int = 1, log=print) -> np.ndarray:
    """One finished stereo loop made from one or more recordings of a tempo."""
    first = load(sources[0])
    if bpm is None:
        bpm, _ = find_tempo(first)
    pieces = []
    for path in sources:
        audio = load(path, style.tempo, style.tune)
        _bpm, start = find_tempo(audio, bpm * style.tempo)
        pieces.append((audio, start))
    beat = 60.0 / (bpm * style.tempo)
    bar = beat * 4
    beats = [_beats(audio, start, beat) for audio, start in pieces]
    passes = 1
    while sum(beats) * passes * beat < style.seconds:
        passes += 1
    order = list(range(len(pieces))) * passes
    # Bars restart with every recording, so an odd beat at its end stays its own.
    sizes = [size for i in order for size in _bars(beats[i])]
    bars, total = len(sizes), sum(sizes)
    length = _quick_size(int(round(total * beat * SR)))
    beat = length / SR / total                  # exact, so the grid closes
    bar = beat * 4
    starts = np.concatenate([[0], np.cumsum(sizes)]) * beat
    log(f"  {bpm:.0f} BPM -> {60 / beat:.1f}, {bars} bars, {length / SR:.0f} s, "
        f"{passes}x {len(pieces)} part(s)")

    plan = _plan(bars)
    stems = {name: Track(length) for name in
             ("source", "strings", "choir", "drone", "harp", "ostinato", "brass", "drums")}
    at = 0
    for index in order:
        audio, start = pieces[index]
        stems["source"].add(at * beat - start, audio)
        at += beats[index]

    source = stems["source"].data
    color = chroma(source.mean(1), starts * SR)
    chords = harmony(color)
    rng = np.random.default_rng(seed)
    wanted = style.mix

    # Hold a chord as long as it stays the same.
    held, i = [], 0
    while i < bars:
        j = i + 1
        while j < bars and j - i < 4 and chords[j][:2] == chords[i][:2]:
            j += 1
        held.append((i, j - i, *chords[i]))
        i = j

    for number, (i, count, root, major, sure) in enumerate(held):
        t, dur = starts[i], starts[i + count] - starts[i]
        third = root + (4 if major else 3)
        clear = sure > 0.35                     # unsure harmony: open fifths only
        tones = [root, root + 7] + ([third] if clear else [root])
        overlap = min(1.6, bar * 0.6)
        n = int((dur + overlap) * SR)
        env = swell(n, overlap, overlap)
        if "drone" in wanted:
            low = _near(root, 34)
            stems["drone"].add(t, note(_hz(low), n / SR, _dark, 3, 5, seed=number) * env)
            stems["drone"].add(t, note(_hz(low + 12), n / SR, _dark, 2, 6, seed=number + 1) * env,
                               0.35)
        if "strings" in wanted:
            for voice, (tone, around) in enumerate(zip(tones + [root], (50, 57, 62, 69))):
                stems["strings"].add(t, note(_hz(_near(tone, around)), n / SR, _strings, 4, 9,
                                             9, number * 5 + voice) * env, 0.8 ** voice)
        if "choir" in wanted:
            for voice, (tone, around) in enumerate(zip(tones, (53, 60, 64))):
                stems["choir"].add(t, note(_hz(_near(tone, around)), n / SR, _choir, 5, 13,
                                           16, number * 7 + voice) * env)
    for i in range(bars):
        root, major, sure = chords[i]
        third = (4 if major else 3) if sure > 0.35 else 7
        t, size = starts[i], sizes[i]
        part = plan[i]
        if "harp" in wanted and i % 2 == 0:
            # A few notes the recording itself emphasises, high and far apart.
            strong = [int(p) for p in np.argsort(color[i])[::-1][:4]]
            scale = [root, (root + third) % 12, (root + 7) % 12] + strong[:2]
            for step in sorted(rng.choice(8, size=int(rng.integers(2, 5)), replace=False)):
                tone = scale[int(rng.integers(len(scale)))]
                freq = _hz(_near(tone, 74))
                stems["harp"].add(t + step * bar / 8 * 2, note(freq, 3.2, _bell, 2, 3,
                                                               seed=i * 9 + int(step))
                                  * pluck(int(round(3.2 * SR)), 0.004, 0.9), rng.uniform(0.5, 1.0))
        if "ostinato" in wanted:
            for place in range(size * 2):
                step = place % 8
                tone = root + (0, 0, 7, 0, third, 0, 7, 12)[step]
                freq = _hz(_near(root, 45) + (tone - root))
                n = int(round(0.42 * SR))
                stems["ostinato"].add(t + place * beat / 2, note(freq, 0.42, _strings, 3, 8,
                                                               seed=step) * pluck(n, 0.012, 0.11),
                                      (1.0, 0.55, 0.7, 0.55, 0.85, 0.55, 0.7, 0.6)[step])
        if "brass" in wanted and SHAPES[part]["brass"] and i % 2 == 0:
            n = int(bar * 1.7 * SR)
            env = pluck(n, 0.09, bar * 0.8) * swell(n, 0.05, 0.6)
            for tone, around, gain in ((root, 38, 1.0), (root + 7, 45, 0.7), (root, 50, 0.5)):
                stems["brass"].add(t, note(_hz(_near(tone, around)), n / SR, _brass, 3, 8,
                                           seed=i) * env, gain)
        if "drums" in wanted and style.drums:
            pattern = BEATS[style.drums]
            for kind, steps in pattern.items():
                for place in range(size * 4):
                    step = place % 16
                    mark = steps[step]
                    last = i % 8 == 7 and step >= 12 and kind == "tom" \
                        and style.drums in ("war", "march", "doom")
                    if mark != "1" and not last:
                        continue
                    if part in ("thin", "break") and kind != "deep":
                        continue
                    gain = dict(deep=1.0, tom=0.6, rim=0.16)[kind] * rng.uniform(0.82, 1.0)
                    stems["drums"].add(t + place * beat / 4 + rng.uniform(0, 0.006),
                                       drum(kind, int(rng.integers(6))), gain)
            if part != plan[i - 1] and part == "full":
                stems["drums"].add(t, drum("gong", 1), 0.55)
                stems["drums"].add(t - 2.6, drum("rise", 2), 0.30)

    # --- mix ------------------------------------------------------------------
    tame = {"source": (28, style.cut), "strings": (90, 5200), "choir": (120, 4800),
            "drone": (26, 420), "harp": (200, 6500), "ostinato": (70, 3600),
            "brass": (45, 2600), "drums": (28, 5200)}
    send = {"source": 0.55, "strings": 0.9, "choir": 1.2, "drone": 0.25, "harp": 1.3,
            "ostinato": 0.6, "brass": 0.9, "drums": 0.55}
    dry = np.zeros((length, 2), np.float32)
    wet = np.zeros((length, 2), np.float32)
    base = level(source)
    for name, stem in stems.items():
        if name != "source" and name not in wanted:
            continue
        sound = stem.filtered(*tame[name])
        gain = base / level(sound) * 10 ** (wanted.get(name, 0.0) / 20)
        sound = sound * gain * _curve(plan, name, starts, length)
        dry += sound
        wet += sound * send[name]
    out = dry + hall(wet, style.hall) * style.wet
    return master(out)


def _less_boom(audio: np.ndarray, most: float = 0.34) -> np.ndarray:
    """Turn the sub-bass down when it holds more than ``most`` of the power."""
    spec = rfft(audio, axis=0)
    freq = np.fft.rfftfreq(len(audio), 1 / SR)[:, None]
    power = np.abs(spec) ** 2
    low, rest = float(power[freq[:, 0] < 80].sum()), float(power[freq[:, 0] >= 80].sum())
    if low <= most * (low + rest):
        return audio
    gain = np.sqrt(most / (1 - most) * rest / low)
    shelf = 1 / (1 + (freq / 95.0) ** 4)
    return irfft(spec * (1 + (gain - 1) * shelf), len(audio), axis=0).astype(np.float32)


def master(audio: np.ndarray, target: float = 0.135) -> np.ndarray:
    """Even loudness and rounded peaks.  Works sample by sample: loop-safe."""
    audio = _less_boom(audio - audio.mean(0))
    audio = audio * (target / level(audio))
    return (np.tanh(audio * 1.05) / 1.05 * 0.97).astype(np.float32)


# ----------------------------------------------------------------------
# Loop repair for finished tracks (for example from ACE-Step)
# ----------------------------------------------------------------------
def make_loop(audio: np.ndarray, bpm: float | None = None, fade_bars: int = 2) -> np.ndarray:
    """Cut to whole bars and blend the end into the start, on the beat."""
    if bpm is None:
        bpm, start = find_tempo(audio)
    else:
        bpm, start = find_tempo(audio, bpm)
    loud = np.sqrt((audio ** 2).mean(1))
    block = np.convolve(loud, np.ones(SR // 2) / (SR // 2), "same")
    alive = np.nonzero(block > block.max() * 0.06)[0]
    bar = 240.0 / bpm
    begin = max(0, int(round((start + max(0, np.ceil((alive[0] / SR - start) / bar)) * bar) * SR)))
    count = int((alive[-1] - begin) / SR // bar)
    fade = min(fade_bars, max(1, count // 4))
    if count - fade < 2:
        return audio
    size = int(round((count - fade) * bar * SR))
    blend = int(round(fade * bar * SR))
    # Among nearby cut points take the one where both ends agree best.
    head = audio[begin:begin + blend].mean(1)[::8]
    best, shift = -np.inf, 0
    for offset in range(-1200, 1201, 8):
        tail = audio[begin + size + offset:begin + size + offset + blend].mean(1)[::8]
        if len(tail) == len(head):
            fit = float(head @ tail)
            if fit > best:
                best, shift = fit, offset
    size += shift
    out = audio[begin:begin + size].copy()
    tail = audio[begin + size:begin + size + blend]
    ramp = np.linspace(0, np.pi / 2, len(tail))[:, None]
    out[:len(tail)] = out[:len(tail)] * np.sin(ramp) + tail * np.cos(ramp)
    return out.astype(np.float32)


# ----------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------
def style_for(name: str) -> str:
    """Guess the mood from a file name."""
    text = name.lower()
    if re.search(r"boss|goo|tengu|dm.?300|king|yog|finale", text) and "theme" not in text:
        return "boss"
    if re.search(r"tense|danger|alarm", text):
        return "tense"
    if re.search(r"theme|menu|title", text):
        return "menu"
    return "ambient"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--src", type=Path, help="zenefájl vagy mappa")
    parser.add_argument("--plan", type=Path, help="JSON: [{name, style, bpm, files}]")
    parser.add_argument("--out", type=Path, default=Path("zene_kimenet"))
    parser.add_argument("--style", choices=tuple(STYLES), help="alapból a fájlnév dönti el")
    parser.add_argument("--variant", choices=("a", "b"), help="alapból mindkettő")
    parser.add_argument("--only", help="csak az ilyen nevű számok (regex)")
    parser.add_argument("--loop", type=Path, help="kész fájl(ok) hurokba vágása")
    parser.add_argument("--bpm", type=float)
    parser.add_argument("--format", default="ogg", choices=("ogg", "mp3", "flac", "wav"))
    parser.add_argument("--quality", type=float, default=3.0, help="vorbis minőség 0-10")
    args = parser.parse_args(argv)
    if args.loop:
        files = sorted(p for p in args.loop.rglob("*") if p.suffix.lower() in AUDIO) \
            if args.loop.is_dir() else [args.loop]
        for path in files:
            looped = make_loop(load(path), args.bpm)
            save(args.out / f"{path.stem}.{args.format}", looped, args.quality)
            print(f"{path.name}: {len(looped) / SR:.1f} s")
        return 0
    if args.src is None:
        parser.error("--src vagy --loop kell")
    if args.plan:
        jobs = json.loads(args.plan.read_text(encoding="utf-8"))
        jobs = [dict(job, files=[args.src / f for f in job["files"]]) for job in jobs]
    else:
        files = sorted(p for p in args.src.rglob("*") if p.suffix.lower() in AUDIO) \
            if args.src.is_dir() else [args.src]
        jobs = [dict(name=p.stem, style=style_for(p.stem), files=[p]) for p in files]
    for job in jobs:
        if args.only and not re.search(args.only, job["name"]):
            continue
        missing = [str(p) for p in job["files"] if not Path(p).exists()]
        if missing:
            print(f"{job['name']}: hiányzik {', '.join(missing)}", file=sys.stderr)
            continue
        for key, style in STYLES[args.style or job["style"]].items():
            if args.variant and key != args.variant:
                continue
            print(f"{job['name']} / {key} ({style.title})", flush=True)
            seed = zlib.crc32(f"{job['name']}{key}".encode())
            audio = remix([Path(p) for p in job["files"]], style, args.bpm or job.get("bpm"),
                          seed)
            save(args.out / f"{job['name']}_{key}.{args.format}", audio, args.quality)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
