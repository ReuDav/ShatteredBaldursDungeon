"""Writes down the notes of a recording: tune, bass and chords on a beat grid.

The spectrum of every sixteenth is explained as a sum of harmonic tones
(non-negative least squares over a small dictionary).  From that the bass and
the leading tune are followed as smooth paths, so a stray overtone does not
become a note.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import nnls

from remix import SR, find_tempo, load

LOW, HIGH = 28, 96                      # MIDI range that is listened to
FINE = 3                                # bins per semitone


@dataclass
class Sheet:
    """``tune`` and ``bass``: (start step, steps, pitch, strength 0..1)."""

    bpm: float
    steps: int                          # sixteenths in the recording
    tune: list
    bass: list
    chroma: np.ndarray                  # one row per half bar
    loud: np.ndarray                    # loudness per step, 0..1
    grid: np.ndarray                    # strength[pitch - LOW, step]


def _bank(size: int) -> np.ndarray:
    freq = np.fft.rfftfreq(size, 1 / SR)
    centres = 440 * 2 ** ((np.arange((HIGH + 25 - LOW) * FINE) / FINE + LOW - 1 / 3 - 69) / 12)
    width = np.maximum(centres * (2 ** (.5 / FINE / 12 * 1.6) - 1), SR / size * 1.0)
    return np.exp(-.5 * ((freq[None, :] - centres[:, None]) / width[:, None]) ** 2).astype(
        np.float32), centres


def _spectrum(mono: np.ndarray, starts: np.ndarray, step: float) -> np.ndarray:
    """Log-frequency magnitudes per grid step; long windows for low notes."""
    rows = []
    for size, low, high in ((16384, 0, 200.0), (8192, 200.0, 600.0), (4096, 600.0, 9e9)):
        bank, centres = _bank(size)
        use = (centres >= low) & (centres < high)
        bank = bank[use]
        window = np.hanning(size).astype(np.float32)
        out = np.empty((use.sum(), len(starts)), np.float32)
        padded = np.pad(mono, (size, size * 2))
        for index, start in enumerate(starts):
            middle = int(start + step * SR * .55) + size
            frame = padded[middle - size // 2:middle + size // 2] * window
            out[:, index] = bank @ np.abs(np.fft.rfft(frame)) / window.sum()
        rows.append(out)
    return np.concatenate(rows)


def _atoms() -> np.ndarray:
    count = (HIGH + 25 - LOW) * FINE
    pitches = np.arange(LOW, HIGH + 1)
    atoms = []
    bins = np.arange(count)
    for fall in (.45, .75):
        for pitch in pitches:
            row = np.zeros(count)
            for k in range(1, 11):
                at = (pitch - LOW + 12 * np.log2(k)) * FINE + 1
                if at < count:
                    row += fall ** (k - 1) * np.exp(-.5 * ((bins - at) / .8) ** 2)
            atoms.append(row / np.linalg.norm(row))
    return np.array(atoms).T, len(pitches)


def _follow(strength: np.ndarray, first: int, jump: float, rest: float) -> np.ndarray:
    """Best path through pitch x step; -1 is silence."""
    pitches, steps = strength.shape
    peak = np.percentile(strength.max(0), 90) + 1e-9
    gain = np.log(strength / peak + .02)
    silence = np.log(rest)
    distance = np.abs(np.arange(pitches)[:, None] - np.arange(pitches)[None])
    cost = -jump * np.minimum(distance, 14) / 14 - jump * .9 * (distance > 0)
    score = np.append(gain[:, 0], silence)
    back = []
    for t in range(1, steps):
        table = score[:pitches, None] + cost
        best = table.argmax(0)
        value = table[best, np.arange(pitches)]
        from_rest = score[-1] - jump * .8
        came = np.where(from_rest > value, pitches, best)
        value = np.maximum(value, from_rest) + gain[:, t]
        stay = max(score[-1], score[:pitches].max() - jump * .8)
        origin = pitches if score[-1] >= score[:pitches].max() - jump * .8 \
            else int(score[:pitches].argmax())
        back.append(np.append(came, origin))
        score = np.append(value, stay + silence)
    path = [int(score.argmax())]
    for row in reversed(back):
        path.append(int(row[path[-1]]))
    path = np.array(path[::-1])
    return np.where(path == pitches, -1, path + first)


def _notes(path: np.ndarray, strength: np.ndarray, first: int, onset: np.ndarray) -> list:
    out, t, steps = [], 0, len(path)
    top = np.percentile(strength.max(0), 95) + 1e-9
    while t < steps:
        if path[t] < 0:
            t += 1
            continue
        end = t + 1
        row = strength[path[t] - first]
        while end < steps and path[end] == path[t]:
            # The same pitch struck again: a clear rise of its own strength.
            if end - t >= 2 and row[end] > 1.6 * row[end - 1] and onset[end]:
                break
            end += 1
        out.append((t, end - t, int(path[t]), float(min(1.0, row[t:end].max() / top))))
        t = end
    return [note for note in out if note[1] >= 1 and note[3] > .10]


def transcribe(path: Path, bpm: float) -> Sheet:
    audio = load(path)
    bpm, first = find_tempo(audio, bpm)
    step = 60 / bpm / 4
    steps = max(4, int(round((len(audio) / SR - max(first, 0)) / step)))
    starts = (first + np.arange(steps) * step) * SR
    middle = audio.mean(1)
    spectrum = _spectrum(middle, np.maximum(starts, 0), step)
    # Drums are broad: take away what is equally loud in all neighbours.
    kernel = 13
    padded = np.pad(spectrum, ((kernel // 2, kernel // 2), (0, 0)), "edge")
    floor = np.median(np.lib.stride_tricks.sliding_window_view(padded, kernel, 0), -1)
    clean = np.maximum(spectrum - 1.1 * floor, 0) ** .8
    atoms, pitches = _atoms()
    grid = np.zeros((pitches, steps))
    sparse = np.vstack([atoms, np.full((1, atoms.shape[1]), .12)])
    for t in range(steps):
        target = np.append(clean[:, t], 0)
        if target.max() > 0:
            weight, _ = nnls(sparse, target)
            grid[:, t] = weight.reshape(2, -1).sum(0)
    loud = np.array([np.sqrt((middle[int(max(0, s)):int(max(0, s)) + int(step * SR)] ** 2).mean()
                             + 1e-12) for s in starts])
    onset = np.append(False, np.diff(loud) > .06 * loud.max())
    smooth = grid.copy()
    smooth[:, 1:-1] = .25 * grid[:, :-2] + .5 * grid[:, 1:-1] + .25 * grid[:, 2:]
    bass_rows = smooth[:52 - LOW] * np.linspace(1.15, .85, 52 - LOW)[:, None]
    bass = _notes(_follow(bass_rows, LOW, 1.5, .10), bass_rows, LOW, onset)
    lead = 55 - LOW
    # The tune usually lies on top: higher notes count a little more.
    tune_rows = smooth[lead:88 - LOW] * np.linspace(.8, 1.25, 88 - 55)[:, None]
    tune = _notes(_follow(tune_rows, 55, 1.15, .16), tune_rows, 55, onset)
    half = 8
    count = int(np.ceil(steps / half))
    chroma = np.zeros((count, 12))
    for pitch in range(pitches):
        if pitch + LOW > 84:
            break
        for c in range(count):
            chroma[c, (pitch + LOW) % 12] += grid[pitch, c * half:(c + 1) * half].sum()
    return Sheet(bpm, steps, tune, bass, chroma, loud / loud.max(), grid)
