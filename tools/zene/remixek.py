"""Dark, drum-driven remixes of the Shattered Pixel Dungeon soundtrack.

    python tools/zene/remixek.py --zene <SPD music folder> --hangok <samples> --out zene

The composition is Lumine Thomas Haaristo's (part of Shattered Pixel Dungeon,
GPLv3).  No recording of it is used: ``lejegyzo`` writes its tune, bass and
harmony down, and muffled strings, plucked instruments, low winds and hand
drums play them anew: slower, lower, with the groove in front.  The tune is
held back at first and then comes in low, never on top as in the original.
"""

from __future__ import annotations

import argparse
import re
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hangszerek import SR, Orchestra  # noqa: E402
from lejegyzo import Sheet, transcribe  # noqa: E402
from remix import harmony, save  # noqa: E402
from szerzo import Part, Piece, Player  # noqa: E402

NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


@dataclass
class Plan:
    title: str
    bpm: float                      # of the recording
    files: tuple[str, ...]
    mood: str                       # ambient, tense, boss, finale
    pace: float = 0.82
    up: int = -3                    # semitones
    groove: int = 0
    pluck: str = "t_lant"
    voice: tuple[str, str] = ("t_fuvola", "t_csello")


PLANS: dict[str, Plan] = {
    "sewers_a": Plan("Csatorna", 100, ("sewers_1", "sewers_2", "sewers_3"), "ambient", .84, -3, 0,
                     "t_lant", ("t_fuvola", "t_csello")),
    "sewers_tense_a": Plan("Csatorna, feszült", 115, ("sewers_tense",), "tense", .90, -3, 0,
                           "t_koboz", ("t_csello", "t_harsona")),
    "sewers_boss_a": Plan("Goo", 140, ("sewers_boss",), "boss", .90, -2, 0,
                          "t_lant", ("t_harsona", "t_kurt")),
    "prison_a": Plan("Börtön", 110, ("prison_1", "prison_2", "prison_3"), "ambient", .80, -2, 1,
                     "t_harfa", ("t_csello", "t_fuvola")),
    "prison_tense_a": Plan("Börtön, feszült", 130, ("prison_tense",), "tense", .86, -3, 1,
                           "t_lant", ("t_harsona", "t_bracsa")),
    "prison_boss_a": Plan("Tengu", 120, ("prison_boss",), "boss", 1.0, -2, 1,
                          "t_koboz", ("t_kurt", "t_harsona")),
    "caves_a": Plan("Barlang", 135, ("caves_1", "caves_2", "caves_3"), "ambient", .76, -3, 2,
                    "t_koboz", ("t_okarina", "t_fuvola")),
    "caves_tense_a": Plan("Barlang, feszült", 140, ("caves_tense",), "tense", .84, -2, 2,
                          "t_koboz", ("t_csello", "t_kurt")),
    "caves_boss_a": Plan("DM-300", 150, ("caves_boss", "caves_boss_finale"), "boss", .84, -2, 2,
                         "t_lant", ("t_harsona", "t_kurt")),
    "city_a": Plan("Törp város", 130, ("city_1", "city_2", "city_3"), "ambient", .78, -4, 3,
                   "t_harfa", ("t_kurt", "t_bracsa")),
    "city_tense_a": Plan("Törp város, feszült", 130, ("city_tense",), "tense", .86, -3, 3,
                         "t_lant", ("t_csello", "t_harsona")),
    "city_boss_a": Plan("Törp Király", 120, ("city_boss", "city_boss_finale"), "boss", .92, -3, 3,
                        "t_koboz", ("t_harsona", "t_kurt")),
    "halls_a": Plan("Démoni csarnok", 130, ("halls_1", "halls_2", "halls_3"), "ambient", .74, -3,
                    4, "t_harfa", ("t_csello", "t_okarina")),
    "halls_tense_a": Plan("Démoni csarnok, feszült", 130, ("halls_tense",), "tense", .84, -3, 4,
                          "t_lant", ("t_bracsa", "t_harsona")),
    "halls_boss_a": Plan("Yog-Dzewa", 100, ("halls_boss",), "boss", 1.0, -3, 4,
                         "t_lant", ("t_harsona", "t_kurt")),
    "finale_a": Plan("Finálé", 77, ("theme_finale",), "finale", .92, -2, 3,
                     "t_harfa", ("t_csello", "t_fuvola")),
}

# ----------------------------------------------------------------------
# Hand drums, sixteen steps a bar, one set per region
# ----------------------------------------------------------------------
QUIET = (
    dict(melydob="7.....4...5.....", tenyer="....4..3....4.3.", kong_t="..2...2...2..2.."),
    dict(melydob="7.........6.4...", tenyer="....4.......4..3", keret="......4........."),
    dict(melydob="7..5......6.....", kong="....4..4......4.", kong_t="..2..2..2.2..2.2"),
    dict(melydob="7.......5...4...|7.......5.......".replace("|", ""),
         keret="....5.......5...", tenyer="..2...3...2...33"),
    dict(melydob="7......5........", tenyer="....3.....4...3.", kong_t="..2...2..2....2."),
)
DRIVE = (
    dict(melydob="8..5..6...7.5...", keret="....6.......6..4", tenyer="..3..4.3..3..4.4",
         kong_t="3.332.323.332.32"),
    dict(melydob="8.....6.8..5....", keret="....6..4....6...", tenyer="..4...3...4..3.4",
         kong_t="..3.3.3...3.3.33"),
    dict(melydob="8..6..8...6.5...", kong="....6..5....6.5.", tenyer="..3.3...3.3.3.33",
         kong_t="3..33..33..33.33"),
    dict(melydob="8...5.6.8...5...", keret="....7.......7.5.", kong="..4...4...4....4",
         tenyer="3.3...33..3.3..."),
    dict(melydob="8.....5..8..6...", keret="....6.....5...6.", tenyer="..34..3.4.3...43",
         kong_t="..2.3.2...2.3.23"),
)
WAR = (
    dict(nagydob="9.......8.....6.", melydob="8..6..7.8..6..75", ostob="....8.......8..5",
         kong="..5..5....5..5.5", kong_t="3.33.3333.33.333"),
    dict(nagydob="9.....7...8.....", melydob="8.6.7..68.6.7.66", ostob="....8..5....8...",
         kong="..4.5.4...4.5.45", kong_t="3333.3333333.333"),
    dict(nagydob="9.......9..6....", melydob="8..7..6.8..7..66", ostob="....8.......8.6.",
         ullo="......4.......5.", kong_t="3.333.333.333.33"),
    dict(nagydob="9.....6...8.6...", melydob="8..6..8...6.7...", ostob="....8.......8..6",
         tam_a="......6......6.7", kong_t="..33..33..33..33"),
    dict(nagydob="9.........7.....", melydob="8.7...6.8..7..5.", ostob="....7...6...8...",
         kong="..5...5..5....55", kong_t="3.3.33.33.3.33.3"),
)
for _rows in DRIVE + WAR:
    _rows["csorgo"] = "..3...2...3...2."
#: Every eighth bar the hands run ahead into the next phrase.
FILL = dict(melydob="8..6..6.7.6.7788", tam_a="....5...6...5.67", kong="..4..4..4.4.4545",
            nagydob="8...............")


# ----------------------------------------------------------------------
# From the sheets to one long score
# ----------------------------------------------------------------------
@dataclass
class Score:
    bars: int
    tune: list                      # (beat, beats, pitch, strength)
    bass: list
    chords: list[tuple[str, str]]   # two a bar


def _scale(chroma: np.ndarray) -> set[int]:
    """The pitch classes the piece really uses: seven, and strong extra ones."""
    total = chroma.sum(0)
    return {int(p) for p in np.argsort(total)[::-1][:7]} | {
        int(p) for p in np.flatnonzero(total > .33 * total.max())}


def _whole(sheet: Sheet) -> int:
    exact = sheet.steps / 16
    return max(1, int(exact + .45))


def score(sheets: list[Sheet], up: int) -> Score:
    tune, bass, chords, at = [], [], [], 0
    scale = _scale(np.concatenate([sheet.chroma for sheet in sheets]))
    for sheet in sheets:
        bars = _whole(sheet)
        end = bars * 16
        for start, length, pitch, power in sheet.tune:
            sure = pitch % 12 in scale
            if start < end and length >= 2 and power > .16 and sure:
                tune.append((at * 4 + start / 4, min(length, end - start) / 4, pitch + up, power))
        for start, length, pitch, power in sheet.bass:
            if start < end and length >= 2 and pitch % 12 in scale:
                bass.append((at * 4 + start / 4, min(length, end - start) / 4, pitch + up, power))
        color = np.zeros((bars * 2, 12))
        usable = sheet.chroma[:bars * 2]
        color[:len(usable)] = usable
        color[len(usable):] = usable[-1]
        for start, length, pitch, _power in sheet.bass:
            for half in range(start // 8, min(bars * 2, (start + length - 1) // 8 + 1)):
                color[half, pitch % 12] += .5 * usable.max()
        color /= color.sum(1, keepdims=True) + 1e-9
        found = harmony(color)
        for bar in range(bars):
            pair = []
            for half in (bar * 2, bar * 2 + 1):
                root, _major, _sure = found[half]
                here = color[max(0, half - 1):half + 2].mean(0) * .45 + color.mean(0) * .55
                small, great = here[(root + 3) % 12], here[(root + 4) % 12]
                # A low root rings with its own major third: believe only the scale.
                small *= (root + 3) % 12 in scale
                great *= (root + 4) % 12 in scale
                # Major or minor only when it can really be heard, else an open fifth.
                shape = "m" if small > 1.35 * great else "" if great > 1.35 * small else "5"
                pair.append(NAMES[(root + up) % 12] + shape)
            chords.append(tuple(pair))
        at += bars
    return Score(at, tune, bass, chords)


def _cut(notes: list, first: int, last: int) -> list:
    """Notes of the bars ``first`` to ``last``, counted from the first of them."""
    a, b = first * 4, last * 4
    return [(at - a, min(length, b - at), pitch, power) for at, length, pitch, power in notes
            if a <= at < b]


def _settle(notes: list, middle: float) -> list:
    """Bring a line into one octave register around ``middle``."""
    if not notes:
        return notes
    shift = 12 * round((middle - float(np.median([n[2] for n in notes]))) / 12)
    out, near = [], middle
    for at, length, pitch, power in notes:
        pitch += shift
        while pitch - near > 8:
            pitch -= 12
        while near - pitch > 8:
            pitch += 12
        near = .8 * near + .1 * pitch + .1 * middle
        out.append((at, length, pitch, power))
    return out


CENTRE = {"t_fuvola": 62, "t_okarina": 72, "t_csello": 52, "t_bracsa": 57, "t_harsona": 51,
          "t_kurt": 53, "hegedu": 64}
ROLL = ("0@0 3@.5 2@1 3@1.5 1@2 3@2.5 2@3 3@3.5", "0@0 2@.5 3@1 1@1.5 2@2 3@2.5 4@3 2@3.5",
        "0@0 3@.5 2@1.5 3@2 1@2.5 3@3.5", "0@0 3@.5 4@1 3@1.5 2@2 1@3")
DRIP = ("0@0 3@1.5 2@2.5", "0@0 2@1 4@2.5", "0@0 3@2 4@3.5", "0@0 2@1.5")


class Arranger:
    def __init__(self, plan: Plan, sheets: list[Sheet]) -> None:
        self.plan = plan
        self.score = score(sheets, plan.up)
        roots = [note[2] % 12 for note in self.score.bass for _ in range(int(note[1] * 4))]
        self.home = max(set(roots), key=roots.count) if roots else 0

    # -- building blocks --------------------------------------------------------
    def part(self, a: int, b: int, layers: list, power: float, end: float | None = None) -> Part:
        names = []
        for one, two in self.score.chords[a:b]:
            names.append(one if one == two else f"{one},{two}")
        return Part(" ".join(names), layers, power, end)

    def drone(self, gain=1.0, high=False):
        name = NAMES[self.home].lower()
        low = f"{name}{'1' if self.home >= 4 else '2'}"
        hang = f"{low} {name}{'2' if self.home >= 4 else '3'}"
        return [("alap", dict(ki="t_bogo", hang=low, gain=gain * .9, ero=.8)),
                ("alap", dict(ki="t_remego" if high else "t_csello", hang=hang.split()[1],
                              gain=gain * (.7 if high else .5), ero=.65))]

    def low(self, a: int, b: int, gain=1.0):
        line = _settle(_cut(self.score.bass, a, b), 36)
        return [("sor", dict(ki="t_bogo", hangok=line, gain=gain, ero=.95)),
                ("sor", dict(ki="t_pizz", hangok=line, gain=gain * .9, fel=12, ero=.9))]

    def sing(self, who: str, a: int, b: int, gain=1.0, fel=0, first=0.0, only=None):
        line = _settle(_cut(self.score.tune, a, b), CENTRE.get(who, 55) - fel)
        line = [note for note in line if note[0] >= first and (only is None or
                                                               int(note[0] // 8) % 2 == only)]
        return [("sor", dict(ki=who, hangok=line, gain=gain, fel=fel))]

    def pluck(self, who: str, patterns, gain=.8, centre="c3"):
        return [("pengetes", dict(ki=who, mintak=patterns, kozep=centre, gain=gain))]

    def pad(self, gain=.6, organ=False):
        kik = (("t_csello", 41), ("t_csello", 48), ("t_bracsa", 55), ("t_bracsa", 60))
        if organ:
            kik = tuple(("t_orgona", where) for _who, where in kik)
        return [("szonyeg", dict(kik=kik, gain=gain))]

    def drive(self, pattern: str, gain=.8, who="t_spic", centre="c2"):
        return [("hajtas", dict(ki=who, minta=pattern, kozep=centre, gain=gain))]

    @staticmethod
    def drums(rows: dict, gain=1.0, fill=True, ero=1.0):
        return [("ritmus", dict(gain=gain, ero=ero, tolt=FILL if fill else None, **rows))]

    @staticmethod
    def event(what: str, *beats, gain=.4):
        return [("jel", dict(mi=what, hol=beats, gain=gain))]

    # -- forms --------------------------------------------------------------------
    def build(self) -> Piece:
        plan, n = self.plan, self.score.bars
        form = getattr(self, "_" + plan.mood)(n)
        wide = {"ambient": (4.6, .55), "tense": (3.0, .40), "boss": (2.3, .32),
                "finale": (5.0, .6)}[plan.mood]
        return Piece(plan.title, plan.bpm * plan.pace, 4, form, *wide,
                     loud=.135 if plan.mood == "boss" else .12, dark=True)

    def _ambient(self, n: int) -> list[Part]:
        quiet, drive = QUIET[self.plan.groove], DRIVE[self.plan.groove]
        one, two = self.plan.voice
        light = {key: quiet[key] for key in list(quiet)[:2]}
        a, b = max(4, n // 3 // 4 * 4), max(8, n * 2 // 3 // 4 * 4)
        intro = min(8, n)
        return [
            self.part(0, intro, self.drone() + self.drums(light, .8, False)
                      + self.event("kaparas", 0, gain=.25), .42, .55),
            self.part(0, a, self.drone(.6) + self.low(0, a, .9) + self.drums(quiet, .9)
                      + self.pluck(self.plan.pluck, ROLL, .75), .55, .62),
            self.part(a, b, self.low(a, b, .9) + self.drums(quiet, 1.0)
                      + self.pluck(self.plan.pluck, ROLL, .7) + self.pad(.4)
                      + self.sing(one, a, b, 1.0), .60, .68),
            self.part(b, n, self.low(b, n) + self.drums(drive, .85) + self.pad(.55)
                      + self.pluck(self.plan.pluck, ROLL, .6)
                      + self.sing(two, b, n, 1.05), .68, .76),
            self.part(0, intro, self.drone(1.0, True) + self.event("kaparas", 0, 16, gain=.3)
                      + self.drums({"melydob": "6.......3......."}, .9, False)
                      + self.pluck("t_harfa", DRIP, .7), .55, .45),
            self.part(a, b, self.low(a, b) + self.drums(drive, .9) + self.pad(.55)
                      + self.pluck("t_koboz", ROLL, .55) + self.pluck("t_harfa", DRIP, .5)
                      + self.sing(two, a, b, .95) + self.sing(one, a, b, .55, only=1), .66, .78),
            self.part(b, n, self.low(b, n) + self.drums(quiet, .95) + self.pad(.4)
                      + self.pluck(self.plan.pluck, ROLL, .65)
                      + self.sing(one, b, n, .95), .68, .52),
        ]

    def _tense(self, n: int) -> list[Part]:
        drive = DRIVE[self.plan.groove]
        some = {key: drive[key] for key in list(drive)[:2]}
        one, two = self.plan.voice
        a, b = max(4, n // 3 // 4 * 4), max(8, n * 2 // 3 // 4 * 4)
        intro = min(8, n)
        pulse = "X.1.X.11X.1.X.31"
        return [
            self.part(0, intro, self.drone(1.0, True) + self.drums(some, .9, False)
                      + self.event("kaparas", 0, gain=.3), .48, .6),
            self.part(0, a, self.low(0, a) + self.drums(drive, .95) + self.drive(pulse, .55)
                      + self.sing(one, 0, a, .9, first=16), .6, .68),
            self.part(a, b, self.low(a, b) + self.drums(drive, 1.0) + self.drive(pulse, .6)
                      + self.pad(.45) + self.sing(two, a, b, 1.0)
                      + self.pluck(self.plan.pluck, ROLL, .45), .68, .78),
            self.part(b, n, self.low(b, n) + self.drums(drive, 1.05) + self.drive(pulse, .65)
                      + self.pad(.55) + self.sing(one, b, n, 1.0)
                      + self.sing(two, b, n, .6, only=1), .76, .84),
            self.part(0, intro, self.drone(1.1, True) + self.event("kaparas", 0, 16, gain=.35)
                      + self.drums({"melydob": "7..4....5......."}, 1.0, False)
                      + self.sing("t_okarina", 0, intro, .5, only=1), .55, .55),
            self.part(a, n, self.low(a, n) + self.drums(drive, 1.05) + self.drive(pulse, .65)
                      + self.pad(.5) + self.sing(two, a, n, 1.0)
                      + self.pluck(self.plan.pluck, DRIP, .5), .74, .62),
        ]

    def _boss(self, n: int) -> list[Part]:
        war, drive = WAR[self.plan.groove], DRIVE[self.plan.groove]
        some = {key: war[key] for key in list(war)[:2]}
        one, two = self.plan.voice
        half = max(4, n // 2 // 4 * 4)
        intro = min(8, n)
        pulse, wild = "X.11X.11X.11X.51", "X111X115X111X831"
        return [
            self.part(0, intro, self.drone(.9, True) + self.low(0, intro)
                      + self.drums(some, 1.0, False) + self.event("gong", 0, gain=.35), .66, .78),
            self.part(0, half, self.low(0, half) + self.drums(war, .95)
                      + self.drive(pulse, .8, "csello_spic") + self.sing(one, 0, half, 1.1,
                                                                         first=16)
                      + self.pad(.35), .78, .86),
            self.part(half, n, self.low(half, n) + self.drums(war, 1.0)
                      + self.drive(wild, .8, "csello_spic") + self.sing(one, half, n, 1.05)
                      + self.sing(two, half, n, .8) + self.pad(.5), .84, .94),
            self.part(0, intro, self.drone(1.1, True) + self.low(0, intro, .8)
                      + self.drums({"melydob": "8..5..6...7....."}, 1.0)
                      + self.sing("t_bracsa", 0, intro, .8)
                      + self.event("kaparas", 0, 16, gain=.35), .60, .72),
            self.part(0, n, self.low(0, n) + self.drums(war, 1.05)
                      + self.drive(wild, .75, "csello_spic")
                      + self.drive("8.5.8.3.", .35, "bracsa_spic", "c3")
                      + self.sing(two, 0, n, 1.05) + self.sing("t_csello", 0, n, .7, only=1)
                      + self.pad(.5) + self.event("gong", 0, gain=.35), .92, .92),
            self.part(half, min(n, half + 8), self.low(half, min(n, half + 8))
                      + self.drums(drive, 1.0) + self.drive(pulse, .7, "csello_spic"), .8, .68),
        ]

    def _finale(self, n: int) -> list[Part]:
        quiet, drive = QUIET[self.plan.groove], DRIVE[self.plan.groove]
        one, two = self.plan.voice
        half = max(4, n // 2 // 4 * 4)
        return [
            self.part(0, half, self.drone(.6) + self.low(0, half, .9)
                      + self.pluck("t_harfa", ROLL, .85) + self.sing(two, 0, half, .95, first=16)
                      + self.drums({"melydob": quiet["melydob"]}, .8, False), .48, .62),
            self.part(half, n, self.low(half, n) + self.pad(.6) + self.drums(quiet, 1.0)
                      + self.pluck("t_harfa", ROLL, .7) + self.sing(one, half, n, 1.05), .64, .78),
            self.part(0, n, self.low(0, n) + self.pad(.65) + self.drums(drive, .9)
                      + self.pluck("t_lant", ROLL, .6) + self.sing("t_bracsa", 0, n, 1.0)
                      + self.sing("t_kurt", 0, n, .6, only=1), .76, .54),
        ]


def make(name: str, music: Path, band: Orchestra) -> tuple[np.ndarray, Player]:
    plan = PLANS[name]
    sheets = [transcribe(music / f"{part}.ogg", plan.bpm) for part in plan.files]
    player = Player(Arranger(plan, sheets).build(), band, zlib.crc32(name.encode()))
    return player.render(), player


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--zene", type=Path, required=True, help="az SPD music mappája")
    parser.add_argument("--hangok", type=Path, required=True,
                        help="mappa, benne a vsco/ és a vcsl/ hangmintakönyvtár")
    parser.add_argument("--out", type=Path, default=Path("zene_kimenet"))
    parser.add_argument("--only", help="csak az ilyen nevű számok (regex)")
    parser.add_argument("--quality", type=float, default=4.0)
    args = parser.parse_args(argv)
    band = Orchestra(args.hangok)
    for name, plan in PLANS.items():
        if args.only and not re.search(args.only, name):
            continue
        sound, player = make(name, args.zene, band)
        save(args.out / f"{name}.ogg", sound, args.quality)
        print(f"{name}: {plan.title}, {len(sound) / SR:.0f} mp, {len(player.score)} hang",
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
