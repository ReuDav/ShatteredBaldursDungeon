"""Floors, walls, water and ground covers in Shattered Pixel Dungeon's manner.

A tile is a flat 16 x 16 pixel picture cut into rectangles, so stones, mortar
and moss lie side by side in one surface: nothing is stacked, nothing pokes
through and there is nothing underneath.  Light edges and dark joints are part
of the picture.  A wall side is 16 x 22 pixels and exists only where it faces
an open tile.

Every rectangle costs frame time on the software renderer, so the pictures are
built from long strips and few stones: a floor tile takes 11-25 faces, a wall
tile with one open side 24-36.  ``MIN_FACES`` can raise that again.
"""

from __future__ import annotations

import random
from functools import lru_cache

from game.render3d.geometry import Mesh, shade
from game.render3d.scenery_kit import Kit, rects

WALL_TOP = 1.368
SIDE_ROWS = 22
MIN_FACES = 0

# base stones (3 tones), light edge, joint, accent (light, dark)
_FLOOR = {
    "sewers": (((62, 63, 57), (56, 58, 53), (68, 68, 61)), (80, 82, 73),
               (39, 42, 39), ((70, 88, 46), (52, 68, 40))),
    "prison": (((84, 79, 70), (77, 73, 65), (90, 85, 75)), (108, 102, 89),
               (50, 48, 44), ((104, 98, 84), (62, 58, 52))),
    "caves": (((47, 43, 42), (42, 38, 38), (53, 48, 46)), (72, 66, 61),
              (31, 28, 29), ((88, 80, 72), (36, 33, 33))),
    "city": (((57, 62, 78), (52, 57, 72), (62, 68, 85)), (78, 85, 104),
             (39, 42, 54), ((150, 124, 72), (45, 49, 62))),
    "halls": (((52, 32, 32), (46, 29, 30), (60, 36, 35)), (80, 48, 44),
              (25, 16, 18), ((150, 48, 34), (36, 22, 24))),
}
_WALL = {
    "sewers": (((46, 50, 45), (41, 45, 41), (51, 55, 49)), (66, 71, 63),
               (28, 31, 29), ((54, 72, 40), (38, 54, 34))),
    "prison": (((150, 142, 122), (138, 131, 112), (162, 153, 131)), (186, 176, 150),
               (96, 91, 77), ((112, 105, 90), (82, 78, 68))),
    "caves": (((88, 81, 76), (78, 72, 68), (98, 90, 83)), (120, 110, 100),
              (54, 49, 48), ((110, 101, 90), (64, 58, 56))),
    "city": (((184, 158, 143), (174, 149, 135), (194, 168, 151)), (216, 191, 168),
             (136, 114, 106), ((206, 164, 82), (118, 98, 96))),
    "halls": (((94, 74, 71), (86, 67, 66), (102, 81, 76)), (166, 150, 126),
              (50, 37, 40), ((150, 134, 112), (64, 48, 50))),
}


def floor_light(region: str):
    """Light edge colour of a region's floor stones."""
    return _FLOOR[region][1]


class _Picture:
    """Small pixel canvas; colours are written directly into the cells."""

    def __init__(self, width: int, height: int, color) -> None:
        self.w, self.h = width, height
        self.cells = [[color] * width for _ in range(height)]

    def fill(self, x, y, w, h, color) -> None:
        for j in range(max(0, y), min(self.h, y + h)):
            for i in range(x, x + w):
                self.cells[j][i % self.w] = color

    def cut(self):
        return rects(self.cells)


def _stones(pic, rng, look, y, h, joints, edge=True) -> None:
    """One course of stones: joint on the left and below, light on top."""
    tones, light, joint, _accent = look
    pic.fill(0, y, pic.w, h, joint)
    joints = sorted(joints)
    for index, x in enumerate(joints):
        end = joints[(index + 1) % len(joints)]
        width = (end - x) % pic.w or pic.w
        tone = tones[rng.randrange(3)]
        pic.fill(x + 1, y, width - 1, h - 1, tone)
        if edge:
            pic.fill(x + 1, y, width - 1 - rng.randrange(2), 1, light)


def _floor_picture(region: str, variant: int, seed: int) -> _Picture:
    look = _FLOOR[region]
    tones, light, joint, (hi, lo) = look
    rng = random.Random(f"{region} floor {variant} {seed}")
    pic = _Picture(16, 16, tones[0])
    if region == "sewers":
        # Worn cobbles in a running bond, moss in one joint.
        for row, (y, h) in enumerate(((0, 5), (5, 5), (10, 6))):
            start = (variant * 3 + row * 5) % 16
            _stones(pic, rng, look, y, h, [start, (start + 8 + row % 2) % 16],
                    edge=(row + variant) % 3 == 0)
        pic.fill((variant * 5) % 14, (4, 9, 15)[variant - 1], 3, 1, hi)
    elif region == "prison":
        # Big square slabs, one of them chipped.
        for index, y in enumerate((0, 8)):
            shift = (0, 4, 0)[variant - 1] * index
            _stones(pic, rng, look, y, 8, [shift, 8 + shift], edge=index == 0)
        pic.fill(4 + variant * 2, 11, 1, 3, lo)
    elif region == "caves":
        # Trodden earth with a few half-buried stones.
        pic.fill((variant * 5) % 16, variant, 8, 5, tones[1])
        pic.fill((variant * 7 + 3) % 16, 9, 7, 5, tones[2])
        for x, y in (((3, 11), (12, 4)), ((6, 3), (13, 12)), ((2, 6), (9, 13)))[
                variant - 1]:
            pic.fill(x, y, 2, 1, light)
            pic.fill(x, y + 1, 2, 1, joint)
    elif region == "city":
        # Dressed blue slabs; a gold stud in every third tile.
        for index, y in enumerate((0, 8)):
            _stones(pic, rng, look, y, 8, [0, 8], edge=index == variant % 2)
        if variant == 2:
            pic.fill(7, 6, 3, 3, light)
            pic.fill(8, 7, 1, 1, hi)
    else:
        # Blood-dark flags; now and then an ember in the joint.
        for index, y in enumerate((0, 8)):
            shift = 4 * (index if variant != 3 else 0)
            _stones(pic, rng, look, y, 8, [shift, 8 + shift], edge=index == 1)
        if variant == 3:
            pic.fill(4, 7, 3, 1, hi)
    return pic


def _side_picture(region: str, variant: int, seed: int) -> _Picture:
    look = _WALL[region]
    tones, light, joint, (hi, lo) = look
    rng = random.Random(f"{region} wall {variant} {seed}")
    pic = _Picture(16, SIDE_ROWS, tones[0])
    pic.fill(0, 0, 16, 1, light)
    if region == "caves":
        # Layered rock: ledges with a light brow and a shadow below.
        for index, (y, h) in enumerate(((2, 5), (8, 5), (14, 5))):
            x = (variant * 5 + index * 7) % 16
            pic.fill(x, y, 9, h, tones[1 + (index + variant) % 2])
            pic.fill(x, y, 7, 1, light)
            pic.fill(x + 1, y + h, 8, 1, joint)
        pic.fill(0, SIDE_ROWS - 1, 16, 1, joint)
        return pic
    if region == "halls":
        # Dark panels between bone-pale ribs.
        pic.fill(0, 1, 16, 1, joint)
        for index, x in enumerate((0, 8)):
            pic.fill(x, 2, 2, 17, light)
            pic.fill(x + 2, 2, 1, 17, joint)
            pic.fill(x, (7, 12, 9)[variant - 1] + index * 2, 2, 1, lo)
            pic.fill(x + 4, 4 + rng.randrange(7), 3, 4 + rng.randrange(3),
                     tones[1 + (index + variant) % 2])
        pic.fill(0, 19, 16, 1, light)
        return pic
    pic.fill(0, 1, 16, 1, tones[2])
    pic.fill(0, 2, 16, 1, joint)
    if region == "city":
        # Ashlar with a carved gold band.
        _stones(pic, rng, look, 3, 6, [(variant * 4) % 16, (variant * 4 + 8) % 16],
                edge=False)
        pic.fill(0, 9, 16, 2, lo)
        for x in range(variant % 4, 16, 8):
            pic.fill(x, 9, 4, 1, hi)
        _stones(pic, rng, look, 11, 8, [(variant * 4 + 4) % 16, (variant * 4 + 12) % 16])
        pic.fill(0, 19, 16, 3, tones[1])
        return pic
    for row, (y, h) in enumerate(((3, 4), (7, 4), (11, 4), (15, 4))):
        start = (variant * 3 + row * 4) % 16
        _stones(pic, rng, look, y, h, [start, (start + 8) % 16], edge=False)
    if region == "sewers":
        # Damp footing with slime creeping up.
        pic.fill(0, 19, 16, 3, lo)
        pic.fill((variant * 5) % 16, 17, 2, 2, hi)
        pic.fill((variant * 5 + 9) % 16, 18, 3, 1, hi)
    else:
        pic.fill(0, 19, 16, 1, light)
        pic.fill(0, 20, 16, 2, hi)
        pic.fill(3 + variant * 2, 8, 1, 3, lo)
    return pic


def _speckled(pic: _Picture, rng, look, least: int) -> list:
    """Add single worn pixels until the picture has ``least`` rectangles."""
    cut = pic.cut()
    tones, light, joint, _accent = look
    while len(cut) < least:
        x, y = rng.randrange(1, pic.w - 1), rng.randrange(1, pic.h - 1)
        if pic.cells[y][x] in tones:
            pic.fill(x, y, 1, 1, rng.choice([tone for tone in tones
                                             if tone != pic.cells[y][x]]))
            cut = pic.cut()
    return cut


def _best(make, look, least: int) -> list:
    return _speckled(make(0), random.Random(0), look, least)


def _lay(kit: Kit, cut, z: float = 0.0, size: int = 16, glows=()) -> None:
    for x, y, w, h, color in cut:
        x0, x1 = x / size - 0.5, (x + w) / size - 0.5
        y0, y1 = 0.5 - (y + h) / size, 0.5 - y / size
        kit.face(((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)), color,
                 0.55 if color in glows else 0.0)


# --- decorated floors and ground covers ---------------------------------------

_MOTIF = {
    "sewers": ((104, 118, 40), (132, 146, 58), (
        "................", "................", "....aa..........", "...abba...a.....",
        "...abbba.aa.....", "....abbbaa......", ".....abbbba.....", "......abbba.....",
        "....a..aaa......", "...aba..........", "...aa.....aa....", ".........abba...",
        "..........aa....", "................", "................", "................")),
    "prison": ((104, 30, 26), (138, 40, 32), (
        "................", "................", ".........a......", "....aa..........",
        "...abba..a......", "...abbbaa.......", "....abbbba......", ".....abbba.a....",
        "......aaa.......", "..a......a......", "........aba.....", ".........a..a...",
        "...a............", "................", "................", "................")),
    "caves": ((112, 124, 132), (176, 190, 196), (
        "................", "................", "...ab...........", "...ab.....a.....",
        "....a....ab.....", ".........ab.....", "................", "......ab........",
        ".....aab........", ".....ab.....a...", "...........ab...", "............a...",
        "...a............", "..ab............", "................", "................")),
    "city": ((132, 108, 62), (188, 154, 84), (
        "................", "................", "......aaaa......", "....aabbbbaa....",
        "...ab......ba...", "...a...bb...a...", "..ab..b..b..ba..", "..ab.b....b.ba..",
        "..ab.b....b.ba..", "..ab..b..b..ba..", "...a...bb...a...", "...ab......ba...",
        "....aabbbbaa....", "......aaaa......", "................", "................")),
    "halls": ((130, 34, 26), (222, 84, 40), (
        "................", "................", "......aaaa......", "....aa....aa....",
        "...a........a...", "...a.b....b.a...", "..a...b..b...a..", "..a....bb....a..",
        "..a....bb....a..", "..a...b..b...a..", "...a.b....b.a...", "...a........a...",
        "....aa....aa....", "......aaaa......", "................", "................")),
}
_GRASS = {
    "sewers": ((58, 88, 42), (86, 122, 58)), "prison": ((72, 86, 46), (100, 114, 64)),
    "caves": ((62, 86, 48), (90, 114, 66)), "city": ((64, 92, 56), (94, 122, 74)),
    "halls": ((108, 66, 34), (150, 92, 40)),
}


def _painted(region: str, variant: int, marks) -> list:
    """Floor picture with ``marks`` drawn into it: (x, y, w, h, colour)."""
    look = _FLOOR[region]
    pic = _floor_picture(region, variant, 0)
    for x, y, w, h, color in marks:
        pic.fill(x, y, w, h, color)
    return _speckled(pic, random.Random(variant), look, MIN_FACES)


@lru_cache(maxsize=32)
def floor_tile(region: str, variant: int) -> Mesh:
    kit = Kit()
    cut = _best(lambda seed: _floor_picture(region, variant, seed),
                _FLOOR[region], MIN_FACES)
    _lay(kit, cut, glows=(_FLOOR["halls"][3][0],))
    return kit.done()


@lru_cache(maxsize=32)
def decorated_tile(region: str, variant: int) -> Mesh:
    """Ground under statues, altars and carpets: the regional emblem."""
    dark, bright, rows = _MOTIF[region]
    # A calm base keeps the emblem readable and the face count low.
    tones, light, joint, _accent = _FLOOR[region]
    pic = _Picture(16, 16, tones[variant - 1])
    pic.fill(0, 0, 16, 1, light)
    pic.fill(0, 15, 16, 1, joint)
    pic.fill(0, 1, 1, 14, joint)
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char != ".":
                x_, y_ = (x, y) if region in ("city", "halls") else (
                    (x, y), (15 - x, y), (y, x))[variant - 1]
                pic.fill(x_, y_, 1, 1, dark if char == "a" else bright)
    kit = Kit()
    _lay(kit, _speckled(pic, random.Random(variant), _FLOOR[region], MIN_FACES),
         glows=(_MOTIF["halls"][1],))
    return kit.done()


# Stains on ordinary stones: a rim, b body, c light.  Five of each, with their own
# outline, amount and spread.
_SLIME = (
    # one broad pool
    ("................", "................", "......aaaaa.....", "....aabbbbba....",
     "...abbcbbbbba...", "...abccbbbbba...", "..abbbbbbbbbba..", "..abbbbbbbcbba..",
     "...abbbbbbbba...", "...aabbbbbba....", ".....aabbaa.....", ".......aa.......",
     "................", "...........aa...", "...........aa...", "................"),
    # two puddles and drops between them
    ("................", "..aaa...........", ".abbba......a...", ".abcbba.........",
     ".abbbba.........", "..aaaa....a.....", "................", ".....aa.........",
     ".....aa...aaa...", ".........abbba..", ".........abcbba.", "..a......abbbba.",
     "..........aaaa..", ".....a..........", "................", "................"),
    # many small spots
    ("................", "...aa.......a...", "...aa...........", ".........aa.....",
     ".........bb.....", "..a.............", ".......a.....aa.", ".............aa.",
     "....bb..........", "....aa....a.....", "................", ".aa.......bb....",
     ".aa.......aa....", "......a.........", "......a......a..", "................"),
    # a run that drained along the joints
    ("................", ".aa.............", ".bba............", ".abba...........",
     "..abbaa.........", "...abbba........", "....aabba.......", "......abba......",
     ".......bcba.....", ".......abbbaa...", "........aabbba..", "..........abbba.",
     "...........abca.", "............aa..", "................", "................"),
    # a ring: dried in the middle
    ("................", "................", ".....aaaaaa.....", "....abbbbbba....",
     "...abba..abba...", "...aba....aba...", "...ab......ba...", "...ab......ba...",
     "...aba....abba..", "...abba...abba..", "....abbaaabba...", ".....abbbbba....",
     "......aaaaa.....", "................", "..aa............", "................"),
)
_BLOOD = (
    # a wide dried pool with run-out drops
    ("................", "......aaa.......", "....aabbbaa.....", "...abbbbbbba....",
     "..abbbbbbbbba...", "..abbbccbbbbba..", ".abbbbbbbbbbba..", ".abbbbbbbbbba...",
     "..abbbbbbbbba...", "...aabbbbbaa....", ".....aabba......", ".......ab.......",
     ".......aa.......", "................", ".........a......", "................"),
    # pool with a trail of drops
    ("................", "............aa..", "............aa..", "..........a.....",
     "................", "........bb......", "........aa......", "................",
     "...aaaa.........", "..abbbba........", ".abbbbbba.......", ".abbcbbba.......",
     ".abbbbbba.......", "..abbbba........", "...aaaa.........", "................"),
    # splatter: fine drops thrown outwards
    ("......a.........", "............a...", "..a.....a.......", "................",
     ".....ab...b.....", "......bbb.......", ".a...abbbba...a.", ".....bbbbb......",
     "......bbbbba....", "...a...bb.......", "..........a.....", ".....b.......a..",
     "................", "..a.....a.......", "...........a....", "................"),
    # dragged smear
    ("................", "................", "..aaaa..........", ".abbbbaa........",
     ".abbbbbbbaa.....", ".aabbbbbbbbba...", "..abbbbbbbbbbb..", "...aabbbb.bbb.a.",
     ".....abbbb.bbb..", ".......aabb..ba.", ".........aa.....", "................",
     "................", "...a............", "................", "................"),
    # three small pools
    ("................", "...........aa...", "..........abba..", "..aaa.....abba..",
     ".abbba.....aa...", ".abbbba.........", "..abba..........", "...aa...........",
     "................", ".........aaa....", "........abbba...", "...a...abbcbba..",
     ".......abbbbba..", "........aabba...", "..........a.....", "................"),
)
_STAINS = {
    # muted slime green / dried brownish red
    "sewers": (_SLIME, {"a": (52, 66, 38), "b": (72, 90, 44), "c": (100, 120, 60)}),
    "prison": (_BLOOD, {"a": (68, 38, 30), "b": (84, 36, 29), "c": (104, 50, 39)}),
    "city": (_BLOOD, {"a": (60, 36, 40), "b": (82, 34, 33), "c": (102, 48, 43)}),
}
STAIN_COUNT = 5


@lru_cache(maxsize=512)
def stained_tile(region: str, floor: int, pattern: int, turn: int) -> Mesh:
    """Ordinary floor ``floor`` (1..3) with stain ``pattern`` (0..4) in it.

    ``turn`` (0..7) mirrors and turns the outline.
    """
    patterns, colors = _STAINS[region]
    rows = patterns[pattern]
    if turn & 1:
        rows = [row[::-1] for row in rows]
    if turn & 2:
        rows = rows[::-1]
    if turn & 4:
        rows = ["".join(column) for column in zip(*rows)]
    pic = _floor_picture(region, floor, 0)
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char != ".":
                pic.fill(x, y, 1, 1, colors[char])
    kit = Kit()
    _lay(kit, pic.cut())
    return kit.done()


def stain_look(tx: int, ty: int) -> tuple[int, int]:
    """(pattern, turn) of a tile; side-by-side tiles never share a pattern."""
    return (tx + 2 * ty) % STAIN_COUNT, (tx * 7 + ty * 13 + tx * ty * 3) % 8


@lru_cache(maxsize=32)
def trampled_tile(region: str, variant: int) -> Mesh:
    """Floor with flattened stalks, one single surface."""
    dark, bright = _GRASS[region]
    rng = random.Random(f"{region} trampled {variant}")
    marks = []
    for cx, cy in ((3, 3), (11, 5), (6, 11)):
        cx, cy = cx + rng.randrange(-1, 2), cy + rng.randrange(-1, 2)
        marks += [(cx, cy, 3, 1, dark), (cx + 1, cy - 1, 1, 1, bright),
                  (cx - 1, cy + 1, 2, 1, bright)]
    kit = Kit()
    _lay(kit, _painted(region, variant, marks), 0.004)
    return kit.done()


@lru_cache(maxsize=32)
def ash_tile(region: str, variant: int) -> Mesh:
    """Scorched floor with cinders, one single surface."""
    ember = (196, 74, 34)
    rng = random.Random(f"{region} ash {variant}")
    soot, coal, grey = (40, 36, 34), (26, 23, 23), (92, 86, 80)
    marks = [(3, 4, 10, 9, soot), (5, 6, 6, 5, coal)]
    for _ in range(3):
        marks.append((3 + rng.randrange(10), 4 + rng.randrange(8),
                      1 + rng.randrange(2), 1, grey))
    for _ in range(2):
        marks.append((5 + rng.randrange(6), 5 + rng.randrange(6), 1, 1, ember))
    kit = Kit()
    _lay(kit, _painted(region, variant, marks), 0.004, glows=(ember,))
    return kit.done()


# Coals on ordinary stones: s soot, k charred, g grey ash, e ember, h hot core.
# The stones of the region stay visible between the marks.
_EMBERS = (
    # scattered coals, thrown wide
    ("................", "...k............", "..keh......s....", "...ks......ke...",
     "...........ks...", "......s.........", ".....khek.......", "......kks.......",
     ".............k..", "..s.........keh.", ".ke..........k..", ".kk.....s.......",
     ".......khe......", "........ks...g..", "...g............", "................"),
    # a burnt-down heap: ash rim, glowing middle
    ("................", "................", ".....sgsgs......", "...sgkkkkgs.....",
     "..sgkkekkkkg....", "..gkkehhekkks...", ".sgkehhehkekg...", "..gkkehehkkks...",
     "..skkkeekkkg....", "...gkkkkkkgs....", "....sgkkgss.....", "......sgs....k..",
     "............ke..", "..g..........s..", "................", "................"),
    # a ring: burnt out from the inside
    ("................", ".....sssss......", "...skkekkks.....", "..skeg..gkks....",
     "..kkg....gehk...", ".skg......gks...", ".seg.......ks...", ".khg.......ek...",
     ".skg.......kk...", "..kk......gks...", "..skeg..ggeks...", "...skkkhkkks....",
     ".....ssksss.....", "..............g.", "...g............", "................"),
    # charred beams lying crosswise
    ("................", "..kk............", "..kkek..........", "....kkks......k.",
     ".....skkek...ke.", ".......skkkkkk..", "........ghekks..", ".......kkkkkks..",
     ".....skkes.skkk.", "...skkks.....kek", "..kekk.........k", "..kks...........",
     "................", "......g.........", ".........s......", "................"),
    # soot smear with a last few sparks
    ("................", "................", "....ssss........", "..sskkkkss......",
     ".sskkgkkkkss....", ".skkkkkkekkkss..", "..skkgkkkkkkks..", "...sskkkkkgkks..",
     ".....sskkkkkss..", ".......sssss....", "................", "...........e....",
     "....s...........", "................", ".........s......", "................"),
    # two small fires side by side
    ("................", "...skks.........", "..skeeks........", "..kehhek........",
     "..skekks........", "...sgks.........", "................", "..........s.....",
     ".........skks...", "........skeeks..", "........kehhek..", "........skekks..",
     ".........skgs...", "...g............", "................", "................"),
    # nearly cold: ash drifts, one ember left
    ("................", "..ggg...........", ".ggsgg.....g....", "..gg............",
     "........gg......", ".......gskkg....", "......gskkekg...", ".......gkkkg....",
     "........ggg.....", "...g............", "..gsg........g..", ".ggkgg......gsg.",
     "..ggg........g..", "................", "................", "................"),
)
# The Halls' floor also tears open by itself.
_CRACKS = (
    ("................", "................", "................", "................",
     "..........kek...", ".........kehk...", ".......kkehek...", ".....kkehhk.....",
     "...kkehhekk.....", "..kehhekk.......", ".kehkkk.........", ".kek............",
     "..k.............", "................", "................", "................"),
    ("................", "..kk............", "..kek...........", "..kehk..........",
     "...kehk.........", "....kehk........", ".....kehekk.....", "......kehhek....",
     "........kkehk...", ".........kehk...", ".........kehhk..", "..........kkek..",
     "...........kk...", "................", "................", "................"),
    ("................", "................", "................", "...........kk...",
     "..........kehk..", "....kk...kehkk..", "...kehkkkehk....", "..kehhehhek.....",
     "..kekkkehkk.....", "..kk..kehk......", ".......kehk.....", "........kek.....",
     ".........k......", "................", "................", "................"),
)
_COALS = {"e": (206, 82, 36), "h": (246, 158, 62)}
EMBER_COUNT = len(_EMBERS)


@lru_cache(maxsize=512)
def ember_tile(region: str, floor: int, pattern: int, turn: int,
               cracked: bool = False) -> Mesh:
    """The region's own floor ``floor`` (1..3) with coals lying on it.

    ``pattern`` picks the fire place, ``turn`` (0..7) mirrors and turns it.
    """
    rows = _CRACKS[pattern % len(_CRACKS)] if cracked else _EMBERS[pattern % EMBER_COUNT]
    if turn & 1:
        rows = [row[::-1] for row in rows]
    if turn & 2:
        rows = rows[::-1]
    if turn & 4:
        rows = ["".join(column) for column in zip(*rows)]
    tones, light, joint, _accent = _FLOOR[region]
    colors = dict(_COALS)
    colors["s"] = tuple(round(c * 0.72) for c in tones[1])      # sooty stone
    colors["k"] = tuple(round(c * 0.55) for c in joint)         # char
    colors["g"] = tuple(round(l * 0.7 + 34) for l in light)     # ash
    pic = _floor_picture(region, floor, 0)
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char != ".":
                pic.fill(x, y, 1, 1, colors[char])
    kit = Kit()
    _lay(kit, pic.cut(), 0.004, glows=tuple(_COALS.values()))
    return kit.done()


def ember_look(tx: int, ty: int) -> tuple[int, int]:
    """(pattern, turn) of a tile; touching tiles never share a pattern."""
    return (tx * 2 + ty * 3) % EMBER_COUNT, (tx * 5 + ty * 11 + tx * ty) % 8


# --- walls --------------------------------------------------------------------

SIDES = ((1, 0.0), (8, 90.0), (2, 180.0), (4, 270.0))   # mask bit, turn


@lru_cache(maxsize=32)
def _side_cut(region: str, variant: int):
    return _best(lambda seed: _side_picture(region, variant, seed),
                 _WALL[region], MIN_FACES - 2)


@lru_cache(maxsize=256)
def wall_tile(region: str, variant: int, mask: int) -> Mesh:
    """Only the sides facing open ground, plus the cap with its lit rim."""
    tones, light, joint, _accent = _WALL[region]
    kit = Kit()
    cut = _side_cut(region, variant)
    corners = {1: ((-0.5, -0.5), (1, 0)), 8: ((0.5, -0.5), (0, 1)),
               2: ((0.5, 0.5), (-1, 0)), 4: ((-0.5, 0.5), (0, -1))}
    for bit, ((ox, oy), (dx, dy)) in corners.items():
        if not mask & bit:
            continue
        for x, y, w, h, color in cut:
            a, b = x / 16, (x + w) / 16
            z0 = WALL_TOP * (1 - (y + h) / SIDE_ROWS)
            z1 = WALL_TOP * (1 - y / SIDE_ROWS)
            kit.face(((ox + dx * a, oy + dy * a, z0), (ox + dx * b, oy + dy * b, z0),
                      (ox + dx * b, oy + dy * b, z1), (ox + dx * a, oy + dy * a, z1)),
                     color)
        kit.part()
    rim = 0.125
    x0 = -0.5 + (rim if mask & 4 else 0.0)
    x1 = 0.5 - (rim if mask & 8 else 0.0)
    y0 = -0.5 + (rim if mask & 1 else 0.0)
    y1 = 0.5 - (rim if mask & 2 else 0.0)
    z, edge = WALL_TOP, shade(tones[2], 1.02)

    def cap(ax, bx, ay, by, color):
        kit.face(((ax, ay, z), (bx, ay, z), (bx, by, z), (ax, by, z)), color)

    cap(x0, x1, y0, y1, shade(tones[1], 0.72))
    if mask & 1:
        cap(-0.5, 0.5, -0.5, y0, edge)
    if mask & 2:
        cap(-0.5, 0.5, y1, 0.5, edge)
    if mask & 4:
        cap(-0.5, x0, y0, y1, edge)
    if mask & 8:
        cap(x1, 0.5, y0, y1, edge)
    return kit.done()


# --- wall ornaments, cut into the masonry as shallow voxel relief ---------------

_IRON, _RUST = (92, 92, 98), (112, 78, 58)
_LEAF = ((58, 94, 48), (84, 126, 62), (44, 74, 40))
_STREAM = ((108, 160, 180), (146, 194, 208), (84, 134, 158))
_FOAM = (206, 230, 236)


def _ornament(kind: str, seed: int, region: str) -> dict:
    """Pixels of one ornament: (column, row) -> (colour, depth, glow).

    Depth is in pixels: positive stands out of the wall, negative is carved.
    """
    rng = random.Random(f"{kind} {seed}")
    out = {}

    def put(x, y, w, h, color, depth, glow=0.0):
        for j in range(y, y + h):
            for i in range(x, x + w):
                if 0 <= i < 16 and 0 <= j < SIDE_ROWS:
                    out[(i, j)] = (color, depth, glow)

    if kind == "vine":
        for x in (2 + rng.randrange(3), 9 + rng.randrange(4)):
            length = 8 + rng.randrange(6)
            put(x, 1, 1, length, _LEAF[0], 0.5)
            for y in range(3 + rng.randrange(2), length, 4):
                side = -1 if (y + seed) % 2 else 1
                put(x + side, y, 1, 2, _LEAF[1], 0.9)
    elif kind == "waterfall":
        x = 3 + rng.randrange(3)
        put(x, 5, 9, 15, _STREAM[0], 0.5)
        put(x + 2, 3, 2, 17, _STREAM[1], 0.5)
        put(x + 6, 4, 1, 16, _STREAM[2], 0.5)
        put(x, 20, 9, 2, _FOAM, 1.4)
    elif kind == "ore":
        gold = ((214, 166, 62), (246, 212, 116), (170, 124, 48))
        for _ in range(4):
            x, y = 2 + rng.randrange(9), 4 + rng.randrange(12)
            put(x, y, 2, 2, gold[0], 1.0, 0.25)
            put(x + 2, y + 1, 1, 1, gold[1], 0.6, 0.35)
            put(x, y + 2, 1, 1, gold[2], 0.6, 0.15)
    elif kind == "rune":
        gold, bright = (206, 164, 82), (255, 226, 142)
        put(3, 12, 10, 1, gold, 0.5)
        glyph = (("b.b", "bbb", ".b."), (".b.", "b.b", "bbb"), ("bb.", ".bb", "bb."))
        for index in range(3):
            for j, row in enumerate(glyph[(seed + index) % 3]):
                for i, char in enumerate(row):
                    if char == "b":
                        put(3 + index * 4 - (index > 1) + i, 8 + j, 1, 1, bright,
                            0.0, 0.45)
    elif kind == "grate":
        put(4, 6, 8, 1, (70, 66, 60), 0.6)
        put(4, 7, 8, 7, (16, 15, 18), -1.6)
        for x in (5, 7, 9):
            put(x + (x > 7), 7, 1, 7, _IRON, -0.4)
        put(4, 14, 8, 1, _RUST if seed % 2 else (70, 66, 60), 0.8)
    elif kind == "broken":
        dark, mid = (24, 21, 21), (44, 38, 35)
        if seed % 3 == 0:
            put(5, 9, 6, 6, mid, -0.7)
            put(6, 10, 4, 4, dark, -1.6)
        elif seed % 3 == 1:
            x = 5
            for y in range(4, 18, 2):
                put(x, y, 1, 2, dark, -0.8)
                x += rng.choice((-1, 1, 1))
        else:
            for x, y in ((3, 14), (7, 9), (11, 5)):
                put(x, y, 2, 2, dark, -1.0)
    return out


@lru_cache(maxsize=512)
def ornate_side(region: str, variant: int, ornaments: tuple) -> tuple:
    """One wall side with ornaments: ((points, colour, glow, kind), ...).

    The side is a single closed relief: where an ornament stands out or is
    carved in, the wall behind it does not exist.  Points are (along, out,
    height) with ``out`` pointing away from the wall.
    """
    look = _WALL[region]
    pic = _side_picture(region, variant, 0)
    marks = {}
    for kind, seed in ornaments:
        for cell, (color, depth, glow) in _ornament(kind, seed, region).items():
            marks[cell] = (color, depth / 16, glow, kind)
    rng = random.Random(variant)
    tones = look[0]
    while True:
        grid = [[marks.get((x, y), (pic.cells[y][x], 0.0, 0.0, "wall"))
                 for x in range(16)] for y in range(SIDE_ROWS)]
        cut = rects(grid)
        if sum(cell[4][3] == "wall" for cell in cut) >= MIN_FACES - 2:
            break
        x, y = rng.randrange(1, 15), rng.randrange(1, SIDE_ROWS - 1)
        if pic.cells[y][x] in tones and (x, y) not in marks:
            pic.fill(x, y, 1, 1, tones[rng.randrange(3)])

    def z_at(row):
        return WALL_TOP * (1 - row / SIDE_ROWS)

    out = []
    for x, y, w, h, (color, depth, glow, kind) in cut:
        a, b, z0, z1 = x / 16, (x + w) / 16, z_at(y + h), z_at(y)
        out.append((((a, depth, z0), (b, depth, z0), (b, depth, z1), (a, depth, z1)),
                    color, glow, kind))

    def level(x, y):
        return marks[(x, y)][1] if (x, y) in marks else 0.0

    def owner(first, second):
        """The ornament that causes the step between two cells."""
        for cell in ((first, second) if level(*first) > level(*second)
                     else (second, first)):
            if cell in marks:
                return marks[cell]
        return None

    # Steps between cells of different depth, merged along their run.
    for vertical in (True, False):
        lines, length = (17, SIDE_ROWS) if vertical else (SIDE_ROWS + 1, 16)
        for line in range(lines):
            run = None
            for step in range(length + 1):
                key = None
                if step < length:
                    one = (line - 1, step) if vertical else (step, line - 1)
                    two = (line, step) if vertical else (step, line)
                    da, db = level(*one), level(*two)
                    if da != db:
                        mark = owner(one, two)
                        key = (da, db, mark[0], mark[3])
                if run is not None and (key != run[1]):
                    start, (da, db, color, kind) = run
                    if vertical:
                        c, z0, z1 = line / 16, z_at(step), z_at(start)
                        quad = ((c, da, z0), (c, db, z0), (c, db, z1), (c, da, z1))
                        tone = 0.80 if da > db else 0.90
                    else:
                        z, a, b = z_at(line), start / 16, step / 16
                        quad = ((a, db, z), (b, db, z), (b, da, z), (a, da, z))
                        tone = 0.62 if da > db else 1.12
                    out.append((quad, shade(color, tone), 0.0, kind))
                    run = None
                if key is not None and run is None:
                    run = (step, key)
    return tuple(out)


# --- liquids and carpets --------------------------------------------------------

_WAVES = ("aaaabbbbaaaaaaaa", "bbbbccbbbbbbaaaa", "aaaabbbbccbbbbbb", "aaaaaaaabbbbaaaa")


@lru_cache(maxsize=64)
def liquid(kind: str, color, variant: int) -> tuple:
    """Quads of one liquid tile: (x0, y0, x1, y1, colour), never overlapping."""
    light = {"water": 1.16, "lava": 1.34, "sludge": 1.14}[kind]
    dark = {"water": 0.90, "lava": 0.72, "sludge": 0.86}[kind]
    a, b, c = color, shade(color, light), shade(color, dark)
    pictures = {
        "water": (("aaaa", "abba", "aaaa", "cccc"), ("cccc", "aaaa", "aabb", "aaaa"),
                  ("aaaa", "cccc", "aaaa", "bbaa")),
        "lava": (("aaca", "abba", "abba", "caaa"), ("caaa", "aabb", "aabb", "aaac"),
                 ("bbaa", "bbac", "aaaa", "caaa")),
        "sludge": (("aaaa", "abba", "abba", "accc"), ("caaa", "aabb", "aabb", "aaaa"),
                   ("aaac", "bbaa", "bbaa", "aaaa")),
    }[kind][variant % 3]
    tones = {"a": a, "b": b, "c": c}
    return tuple((x / 4, y / 4, (x + w) / 4, (y + h) / 4, tones[char])
                 for x, y, w, h, char in rects([list(row) for row in pictures]))


@lru_cache(maxsize=64)
def carpet(variant: str, edges: int) -> Mesh:
    """Carpet tile; the gold braid runs only along the carpet's own rim.

    ``edges`` uses the wall mask bits for the sides where the carpet ends.
    """
    field, weave = ((104, 32, 36), (132, 46, 44)) if variant == "hall" else (
        (88, 28, 32), (112, 38, 38))
    gold = (186, 146, 74)
    pic = _Picture(16, 16, field)
    if variant == "hall":
        for x, y, w, h in ((7, 4, 2, 8), (4, 7, 8, 2)):
            pic.fill(x, y, w, h, weave)
        pic.fill(7, 7, 2, 2, gold)
    else:
        pic.fill(6, 2, 4, 4, weave)
        pic.fill(6, 10, 4, 4, weave)
    # Picture row 0 is the +Y side.
    if edges & 2:
        pic.fill(0, 1, 16, 1, gold)
    if edges & 1:
        pic.fill(0, 14, 16, 1, gold)
    if edges & 4:
        pic.fill(1, 1 if edges & 2 else 0, 1,
                 16 - (edges & 2 > 0) - (edges & 1 > 0), gold)
    if edges & 8:
        pic.fill(14, 1 if edges & 2 else 0, 1,
                 16 - (edges & 2 > 0) - (edges & 1 > 0), gold)
    kit = Kit()
    _lay(kit, pic.cut(), 0.012)
    return kit.done()
