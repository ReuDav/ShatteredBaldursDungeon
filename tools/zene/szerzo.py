"""Plays the original scores of ``darabok.py`` on recorded instruments.

    python tools/zene/szerzo.py --hangok <folder with vsco/ and vcsl/> --out zene

Nothing here reads any existing music.  A piece is written out by hand in
``darabok.py`` (chords, melodies, picking patterns, drum patterns, form); this
module only does what players and a sound engineer do: it leads the inner
voices, adds small human differences, balances, pans and puts everything into
one hall.  The time line is a ring, so every piece loops without a seam.
"""

from __future__ import annotations

import argparse
import re
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hangszerek import HITS, SR, VOICES, Orchestra, midi  # noqa: E402
from remix import Track, _less_boom, _quick_size, hall, level, save  # noqa: E402

_CHORD = re.compile(r"^([A-G][b#]?)(m|dim|5|sus|7|m7|maj7)?(?:/([A-G][b#]?))?$")
_SHAPE = {"": (0, 4, 7), "m": (0, 3, 7), "dim": (0, 3, 6), "5": (0, 7), "sus": (0, 5, 7),
          "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11)}


def chord(name: str) -> tuple[int, tuple[int, ...]]:
    """``"Dm/F"`` -> (bass pitch class, chord pitch classes, root first)."""
    hit = _CHORD.match(name)
    if hit is None:
        raise ValueError(f"ismeretlen akkord: {name}")
    root = midi(hit[1] + "4") % 12
    notes = tuple((root + step) % 12 for step in _SHAPE[hit[2] or ""])
    return (midi(hit[3] + "4") % 12 if hit[3] else root), notes


def melody(text: str, beats: float) -> list[tuple[float, float, int]]:
    """``"d4:1.5 e4:.5 | r:2"`` -> (start, length, pitch); bars must add up."""
    out, at = [], 0.0
    for bar, part in enumerate(text.split("|")):
        inside = 0.0
        for token in part.split():
            name, length = token.split(":")
            if name != "r":
                out.append((at, float(length), midi(name)))
            at += float(length)
            inside += float(length)
        if abs(inside % beats) > 1e-6 or inside == 0:
            raise ValueError(f"a(z) {bar + 1}. ütem {inside} hosszú {beats} helyett: {part}")
    return out


@dataclass
class Part:
    """One section: some bars of harmony and who plays in them."""

    chords: str                                 # one or two chords a bar: "Dm C,G | ..."
    layers: list                                # (kind, options) in playing order
    power: float = 0.6                          # 0 whisper .. 1 full orchestra
    end: float | None = None                    # power at its end, for swells
    up: int = 0                                 # semitones above the written key


@dataclass
class Piece:
    title: str
    bpm: float                                  # beats per minute
    beats: int                                  # beats in a bar
    form: list[Part]
    hall: float = 3.6
    wet: float = 0.55
    swing: float = 0.0
    loud: float = 0.12
    extra: dict = field(default_factory=dict)


def _bars(part: Part, beats: int) -> list[tuple[float, float, str]]:
    """(start beat, length, chord) of a section."""
    out, at = [], 0.0
    for bar in part.chords.split():
        names = bar.split(",")
        for name in names:
            out.append((at, beats / len(names), name))
            at += beats / len(names)
    return out


def _near(pitch_class: int, around: float) -> int:
    base = round(around)
    return base + (pitch_class - base + 6) % 12 - 6


class Player:
    """Turns one piece into sound."""

    def __init__(self, piece: Piece, band: Orchestra, seed: int) -> None:
        self.piece, self.band = piece, band
        self.dice = np.random.default_rng(seed)
        self.beat = 60.0 / piece.bpm
        self.total = sum(piece.beats * len(part.chords.split()) for part in piece.form)
        self.size = _quick_size(int(round(self.total * self.beat * SR)))
        self.beat = self.size / SR / self.total
        self.stems: dict[str, Track] = {}
        self.turn = 0
        self.gains: dict[str, list[float]] = {}
        self.up = 0
        self.score: list[tuple[float, float, float, str]] = []      # for checks

    # --- playing ---------------------------------------------------------------
    def note(self, voice: str, at: float, length: float, pitch: float, power: float,
             gain: float = 1.0, loose: float = 0.010) -> None:
        tool = self.band[voice]
        pitch += self.up
        # Out of reach: the player takes the nearest octave.
        while pitch > tool.high + 3:
            pitch -= 12
        while pitch < tool.low - 3:
            pitch += 12
        self.turn += 1
        power = float(np.clip(power * self.dice.normal(1, .045), .12, 1))
        sound = tool.play(pitch, length * self.beat, power, self.turn)
        late = float(np.clip(self.dice.normal(0, loose), -2.2 * loose, 2.2 * loose))
        lead = 0.0 if tool.voice.pluck else tool.voice.attack * .55
        self.stems.setdefault(voice, Track(self.size)).add(at * self.beat + late - lead, sound,
                                                           gain)
        self.score.append((at, length, pitch, voice))

    def hit(self, drum: str, at: float, power: float, gain: float = 1.0) -> None:
        takes = self.band.hits(drum)
        self.turn += 1
        take = takes[int(self.dice.integers(len(takes)))]
        self.stems.setdefault("!" + drum, Track(self.size)).add(
            at * self.beat + float(self.dice.normal(0, .005)), take,
            gain * float(power) ** 1.4 * float(self.dice.normal(1, .05)))

    # --- layers ----------------------------------------------------------------
    def layer(self, kind: str, start: float, bars, beats: int, force, **opt) -> None:
        getattr(self, "_" + kind)(start, bars, beats, force, **opt)

    def _dallam(self, start, bars, beats, force, *, ki, szoveg, gain=1.0, fel=0, terc=None,
                kesik=0.0, ero=1.0, laza=.012) -> None:
        """A melody; ``terc`` adds a second player a third or sixth below."""
        notes = melody(szoveg, beats)
        span = bars[-1][0] + bars[-1][1]
        top = max(n[2] for n in notes)
        for index, (at, length, pitch) in enumerate(notes):
            at += kesik
            if at >= span:
                continue
            # Lines breathe: louder to the top and on the first beat.
            shape = .84 + .16 * (1 - (top - pitch) / 12) + (.05 if at % beats < .01 else 0)
            power = force(at) * ero * shape
            last = index + 1 == len(notes) or notes[index + 1][0] > at - kesik + length + .01
            sung = length * (.92 if last else 1.03)
            self.note(ki, start + at, sung, pitch + fel, power, gain, laza)
            if terc:
                _bass, tones = chord(self._at(bars, at))
                under = [p for p in range(pitch + fel - 10, pitch + fel - 2) if p % 12 in tones]
                if under and length >= .5:
                    best = min(under, key=lambda p: abs(p - (pitch + fel - 5)))
                    self.note(terc, start + at, sung, best, power * .8, gain * .7, laza)

    @staticmethod
    def _at(bars, at: float) -> str:
        return next((name for s, n, name in bars if s <= at < s + n), bars[-1][2])

    def _szonyeg(self, start, bars, beats, force, *, kik, gain=1.0, ero=.8) -> None:
        """Sustained voices; each moves to the nearest free tone of the chord.

        ``kik``: ((instrument, middle pitch), ...) from low to high.
        """
        before = [float(midi(where) if isinstance(where, str) else where) for _k, where in kik]
        homes = list(before)
        merged = []
        for s, n, name in bars:
            if merged and merged[-1][2] == name and merged[-1][1] < 2 * beats:
                merged[-1][1] += n
            else:
                merged.append([s, n, name])
        for s, n, name in merged:
            bass, tones = chord(name)
            used: list[int] = []
            for index, (who, _where) in enumerate(kik):
                if index == 0:
                    pitch = _near(bass, homes[0])
                else:
                    around = before[index] * .65 + homes[index] * .35
                    choice = sorted((_near(tone, around) for tone in tones),
                                    key=lambda p: abs(p - around))
                    free = [p for p in choice if p not in used
                            and all(p % 12 != u % 12 for u in used[1:])]
                    pitch = (free or choice)[0]
                used.append(pitch)
                before[index] = pitch
                self.note(who, start + s, n * 1.04, pitch, force(s) * ero, gain, .02)

    def _pengetes(self, start, bars, beats, force, *, ki, mintak, kozep="d3", gain=1.0,
                  ero=.8, dupla=None) -> None:
        """Broken chords after written patterns: ``"0.0 1.5 2@1.5 ..."``.

        A token is ``step@beat``: step 0 bass, 1.. chord tones upward from the
        bass.  Several patterns take turns, the last one closes each phrase.
        """
        patterns = [[(int(t.split("@")[0]), float(t.split("@")[1])) for t in text.split()]
                    for text in mintak]
        low = midi(kozep)
        count = 0
        for s, n, name in bars:
            bass, tones = chord(name)
            first = _near(bass, low)
            ladder = [first] + [p for p in range(first + 3, first + 38) if p % 12 in tones]
            number = int(s // beats)
            pattern = patterns[-1] if number % 4 == 3 else patterns[
                (number + count) % max(1, len(patterns) - 1)]
            for step, at in pattern:
                if s % beats and at >= n or at >= n:
                    continue
                accent = 1.0 if at == 0 else .80 if at % 1 == 0 else .68
                pitch = ladder[min(step, len(ladder) - 1)]
                self.note(ki, start + s + at, 0, pitch, force(s + at) * ero * accent, gain, .011)
                if dupla:
                    self.note(dupla, start + s + at, 0, pitch, force(s + at) * ero * accent * .7,
                              gain * .5, .016)

    def _hajtas(self, start, bars, beats, force, *, ki, minta, kozep="d2", gain=1.0,
                ero=.85) -> None:
        """Driving short strokes.  ``minta``: a mark per half beat.

        ``1`` root, ``5`` fifth, ``8`` octave, ``3`` third, ``2`` the tone above
        the root of a darker scale, ``.`` rest; capital ``X`` accented root.
        """
        low = midi(kozep)
        steps = len(minta) / (len(minta) / (beats * 2))
        for s, n, name in bars:
            bass, tones = chord(name)
            root = _near(bass, low)
            third = root + ((tones[1] - tones[0]) % 12 if len(tones) > 2 else 12)
            shift = int(s * 2) % len(minta)
            for i in range(int(round(n * 2))):
                mark = minta[(shift + i) % len(minta)]
                if mark == ".":
                    continue
                pitch = {"1": root, "X": root, "5": root + 7, "8": root + 12, "3": third,
                         "2": root + 1, "7": root + 10}[mark]
                if name.endswith("dim") and mark == "5":
                    pitch -= 1
                accent = 1.0 if mark == "X" or i % int(steps) == 0 else .78 if i % 2 == 0 else .66
                self.note(ki, start + s + i / 2, 0, pitch, force(s + i / 2) * ero * accent, gain,
                          .007)

    def _basszus(self, start, bars, beats, force, *, ki, minta=((0, None),), kozep="d2",
                 gain=1.0, ero=.85) -> None:
        """Bass notes: ``minta`` is ((beat, length or None for the rest), ...)."""
        low = midi(kozep)
        for s, n, name in bars:
            bass, _tones = chord(name)
            for at, length in minta:
                if at < n:
                    self.note(ki, start + s + at, (length or n - at) * .98, _near(bass, low),
                              force(s + at) * ero, gain, .012)

    def _alap(self, start, bars, beats, force, *, ki, hang, gain=1.0, ero=.6) -> None:
        """A drone under everything, re-bowed every four bars."""
        span = bars[-1][0] + bars[-1][1]
        at = 0.0
        while at < span:
            length = min(span - at, 4 * beats)
            for name in hang.split():
                self.note(ki, start + at, length * 1.03, midi(name), force(at) * ero, gain, .03)
            at += length

    def _dob(self, start, bars, beats, force, *, gain=1.0, ero=1.0, **rows) -> None:
        """Drum rows: 1-9 strength per half beat, ``.`` rest; long rows go on."""
        span = bars[-1][0] + bars[-1][1]
        for drum, row in rows.items():
            row = row.replace(" ", "").replace("|", "")
            for i in range(int(span * 2)):
                mark = row[i % len(row)]
                if mark != ".":
                    self.hit(drum, start + i / 2, int(mark) / 9 * (.45 + .55 * force(i / 2)) * ero,
                             gain)

    def _jel(self, start, bars, beats, force, *, mi, hol=(0,), hang=None, gain=1.0,
             ero=.8) -> None:
        """Single events at given beats: a bell, a gong, a cymbal swell."""
        for at in hol:
            if mi in HITS:
                self.hit(mi, start + at, ero * (.5 + .5 * force(max(0, at))), gain)
            else:
                names = hang.split() if hang else None
                for name in names or [None]:
                    pitch = midi(name) if name else _near(chord(self._at(bars, at))[0], 62)
                    self.note(mi, start + at, 0, pitch, ero * (.5 + .5 * force(at)), gain, .01)

    # --- everything -------------------------------------------------------------
    def render(self) -> np.ndarray:
        at = 0.0
        for part in self.piece.form:
            bars = _bars(part, self.piece.beats)
            span = bars[-1][0] + bars[-1][1]
            last = part.power if part.end is None else part.end

            def force(x, a=part.power, b=last, n=span):
                return a + (b - a) * min(1.0, max(0.0, x / n))

            self.up = part.up
            for kind, options in part.layers:
                self.layer(kind, at, bars, self.piece.beats, force, **options)
            at += span
        return self.mix()

    def mix(self) -> np.ndarray:
        dry = np.zeros((self.size, 2), np.float32)
        wet = np.zeros((self.size, 2), np.float32)
        for name in list(self.stems):
            stem = self.stems.pop(name)             # one at a time: they are large
            if name.startswith("!"):
                _folder, _pattern, pan, room = HITS[name[1:]]
                low = 30.0
            else:
                voice = VOICES[name]
                pan, room, low = voice.pan, voice.room, voice.low
            sound = stem.filtered(low)
            left, right = np.cos(pan * np.pi / 2) * 1.414, np.sin(pan * np.pi / 2) * 1.414
            # Keep some of the recording's own width, then put it in its seat.
            middle = sound.mean(1, keepdims=True)
            sound = (middle + (sound - middle) * .7) * np.array((left, right), np.float32)
            dry += sound
            wet += sound * room
        out = dry + hall(wet, self.piece.hall, 4200.0) * self.piece.wet
        out = _less_boom(out - out.mean(0), .30)
        # A little air: +3 dB from the presence range upward.
        spec = np.fft.rfft(out, axis=0)
        freq = np.fft.rfftfreq(len(out), 1 / SR)[:, None]
        out = np.fft.irfft(spec * (1 + .41 / (1 + (2800 / (freq + 1)) ** 2)), len(out),
                           axis=0).astype(np.float32)
        return _finish(out, self.piece.loud)


def _finish(sound: np.ndarray, target: float) -> np.ndarray:
    """Gentle levelling on the ring and rounded peaks."""
    size = int(.05 * SR)
    blocks = int(np.ceil(len(sound) / size))
    power = np.array([np.sqrt((sound[i * size:(i + 1) * size] ** 2).mean() + 1e-12)
                      for i in range(blocks)])
    window = np.hanning(61)
    ring = np.concatenate([power[-30:], power, power[:30]])
    slow = np.convolve(ring, window / window.sum(), "valid")
    middle = np.median(slow)
    gain = (np.maximum(slow, middle * .25) / middle) ** -.28        # about 1.4 : 1
    at = (np.arange(len(sound)) / size - .5) % blocks
    curve = np.interp(at, np.arange(blocks + 1), np.append(gain, gain[0])).astype(np.float32)
    sound = sound * curve[:, None]
    sound *= target / level(sound)
    knee = .62
    over = np.abs(sound) > knee
    sound[over] = np.sign(sound[over]) * (knee + (1 - knee) * .92 * np.tanh(
        (np.abs(sound[over]) - knee) / (1 - knee)))
    return sound.astype(np.float32)


def play(name: str, band: Orchestra) -> tuple[np.ndarray, Player]:
    from darabok import PIECES
    player = Player(PIECES[name], band, zlib.crc32(name.encode()))
    return player.render(), player


def main(argv: list[str] | None = None) -> int:
    from darabok import PIECES
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--hangok", type=Path, required=True,
                        help="mappa, benne a vsco/ és a vcsl/ hangmintakönyvtár")
    parser.add_argument("--out", type=Path, default=Path("zene_kimenet"))
    parser.add_argument("--only", help="csak az ilyen nevű darabok (regex)")
    parser.add_argument("--format", default="ogg", choices=("ogg", "mp3", "flac", "wav"))
    parser.add_argument("--quality", type=float, default=4.0)
    args = parser.parse_args(argv)
    band = Orchestra(args.hangok)
    for name, piece in PIECES.items():
        if args.only and not re.search(args.only, name):
            continue
        sound, player = play(name, band)
        save(args.out / f"{name}.{args.format}", sound, args.quality)
        print(f"{name}: {piece.title}, {len(sound) / SR:.0f} mp, {len(player.score)} hang",
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
