"""Doors, stairs, furniture and dressing as hollow, non-overlapping models.

Fronts face -Y.  Parts touch along shared edges and never run into each other;
the surface under a standing part is left out (``Kit.deck``), and so are all
undersides and back sides that lean on a wall.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

from game.render3d.geometry import Mesh, shade
from game.render3d.scenery_kit import Kit
from game.render3d.scenery_tiles import MIN_FACES, WALL_TOP

TAU = math.tau

# Per region: stone, light stone, wood, light wood, metal, accent.
REGION = {
    "sewers": ((88, 92, 84), (118, 122, 110), (104, 74, 42), (134, 98, 56),
               (92, 96, 98), (112, 138, 58)),
    "prison": ((134, 126, 104), (172, 162, 134), (112, 74, 46), (142, 98, 62),
               (88, 88, 92), (160, 60, 44)),
    "caves": ((86, 78, 73), (118, 107, 98), (100, 76, 58), (130, 101, 76),
              (110, 92, 74), (218, 168, 66)),
    "city": ((150, 126, 115), (194, 166, 150), (82, 66, 62), (108, 86, 78),
             (120, 104, 84), (214, 168, 78)),
    "halls": ((92, 70, 66), (128, 98, 90), (60, 46, 46), (84, 62, 60),
              (104, 92, 84), (74, 206, 92)),
}
BONE, BONE_DARK = (214, 204, 176), (164, 152, 124)
IRON, IRON_LIGHT, IRON_DARK = (84, 86, 94), (122, 126, 134), (48, 50, 58)
GOLD, GOLD_LIGHT = (196, 152, 66), (240, 204, 112)
STONE, STONE_LIGHT, STONE_DARK = (124, 116, 104), (156, 148, 132), (84, 78, 72)
WOOD, WOOD_LIGHT, WOOD_DARK = (112, 76, 44), (144, 102, 60), (74, 50, 32)


def _filled(rows, least: int, tones: str, seed: int):
    """Add worn pixels to a picture until it is cut into ``least`` faces."""
    from game.render3d.scenery_kit import rects
    grid = [list(row) for row in rows]
    rng, count = random.Random(seed), len(rects([list(row) for row in rows]))
    for _ in range(600):
        if count >= least:
            break
        y, x = rng.randrange(len(grid)), rng.randrange(len(grid[0]))
        old = grid[y][x]
        if old in tones:
            grid[y][x] = rng.choice(tones)
            new = len(rects(grid))
            if new < count:
                grid[y][x] = old
            count = max(count, new)
    return ["".join(row) for row in grid]


# --- doors ----------------------------------------------------------------------

_LEAF = (
    "adbdaadbda",
    "mmmmmmmmmm",
    "adbdaadbda",
    "adbdaadbda",
    "adbdakkbda",
    "adbdakkbda",
    "adbdaadbda",
    "adbdaadbda",
    "mmmmmmmmmm",
    "adbdaadbda",
)


def _door_leaf(kit: Kit, region: str, variant: int, wide: float, tall: float,
               z0: float) -> None:
    """Leaf from the hinge at x = 0 along +X; both faces are drawn planks."""
    _stone, _light, wood, wood_light, metal, accent = REGION[region]
    colors = {"a": wood, "b": wood_light, "d": shade(wood, 0.74), "m": metal,
              "k": accent if region in ("city", "halls") else shade(metal, 0.6)}
    rows = list(_LEAF)
    if variant == 2:        # barred window
        colors.update({"o": (18, 16, 18), "i": metal})
        rows[2] = rows[3] = "adboioioda"
    elif variant == 3:      # studded with the regional mark
        colors["s"] = accent
        rows[2], rows[3] = "adbdssdbda", "adbdssdbda"
    half = 0.035
    kit.front(rows, colors, 0.0, wide, -half, z0, z0 + tall)
    kit.plate(rows, colors, (wide, half, z0), (-wide, 0, 0), (0, 0, tall))


@lru_cache(maxsize=64)
def door(region: str, state: str, variant: int) -> Mesh:
    """Doorway one tile wide; the frame stays inside its own tile."""
    stone, light, wood, *_rest = REGION[region]
    kit = Kit()
    post, deep, lintel = 0.14, 0.13, 1.16
    inner = 0.5 - post
    block = {"a": stone, "b": light, "c": shade(stone, 0.80), "j": shade(stone, 0.55)}
    pillar = ("bb", "ca", "jj", "ab", "jj", "ca")
    for x0, x1, side in ((-0.5, -inner, "e"), (inner, 0.5, "w")):
        kit.front(pillar, block, x0, x1, -deep, 0.0, lintel)
        kit.plate(pillar, block, (x1, deep, 0.0), (x0 - x1, 0, 0), (0, 0, lintel))
        kit.box(x0, x1, -deep, deep, 0.0, lintel, stone, side)
        kit.part()
    beam = ("bbbbabbb", "acaajaca")
    kit.front(beam, block, -0.5, 0.5, -deep, lintel, WALL_TOP)
    kit.plate(beam, block, (0.5, deep, lintel), (-1.0, 0, 0), (0, 0, WALL_TOP - lintel))
    kit.box(-0.5, 0.5, -deep, deep, lintel, WALL_TOP, light, "t")
    kit.box(-inner, inner, -deep, deep, lintel, WALL_TOP, stone, "b")
    kit.part()
    wide = inner * 2
    if state == "open":
        # Swung a quarter turn on the right-hand jamb, clear of the post.
        kit.at(inner - 0.035, deep, math.pi / 2)
        _door_leaf(kit, region, variant, wide, lintel - 0.02, 0.0)
        kit.box(0.0, wide, -0.035, 0.035, 0.0, lintel - 0.02, wood, "twe")
    else:
        kit.at(-inner, 0.0)
        _door_leaf(kit, region, variant, wide, lintel, 0.0)
    kit.at()
    return kit.done()


# --- stairs ---------------------------------------------------------------------

def _tread(kit, x0, x1, y0, y1, z, tones, seed):
    """Three slabs across one step."""
    span = (x1 - x0) / 3
    for i in range(3):
        kit.face(((x0 + span * i, y0, z), (x0 + span * (i + 1), y0, z),
                  (x0 + span * (i + 1), y1, z), (x0 + span * i, y1, z)),
                 tones[(i + seed) % len(tones)])


def _riser(kit, x0, x1, y, z0, z1, tones, seed, count=2):
    span = (x1 - x0) / count
    for i in range(count):
        kit.face(((x0 + span * i, y, z0), (x0 + span * (i + 1), y, z0),
                  (x0 + span * (i + 1), y, z1), (x0 + span * i, y, z1)),
                 tones[(i + seed) % len(tones)])


@lru_cache(maxsize=64)
def stairs(region: str, direction: str, variant: int) -> Mesh:
    stone, light, wood, wood_light, _metal, accent = REGION[region]
    if region == "caves":
        stone, light = wood, wood_light
    treads = (light, shade(light, 0.90), shade(light, 1.06))
    fronts = (shade(stone, 0.86), shade(stone, 0.76))
    kit = Kit()
    if direction == "up":
        # Five steps between two stepped cheeks, a lit slab at the head.
        steps, rise, run = 5, 0.115, 0.17
        w = 0.36
        for i in range(steps):
            y0 = -0.43 + run * i
            _riser(kit, -w, w, y0, rise * i, rise * (i + 1), fronts, i + variant)
            _tread(kit, -w, w, y0, y0 + run, rise * (i + 1), treads, i + variant)
        kit.part()
        back = -0.43 + run * steps
        for x0, x1, outer, inner in ((-0.46, -w, "w", "e"), (w, 0.46, "e", "w")):
            for i in range(steps):
                y0, y1 = -0.43 + run * i, -0.43 + run * (i + 1)
                z0, z1 = rise * i, rise * (i + 1) + 0.09
                low = 0.0 if i == 0 else rise * i + 0.09
                kit.box(x0, x1, y0, y1, 0.0, z1, stone, outer + "t", top=light)
                kit.box(x0, x1, y0, y1, low, z1, stone, "n")
                kit.box(x0, x1, y0, y1, rise * (i + 1), z1, stone, inner)
            kit.part()
        kit.face(((0.46, back, 0.0), (-0.46, back, 0.0), (-0.46, back, rise * steps),
                  (0.46, back, rise * steps)), shade(stone, 0.66))
        return kit.done()
    # Down: a shaft in the floor, rimmed with slabs, steps sinking away.
    r, d = 0.40, 0.50
    rim = (light, stone, shade(stone, 1.10), shade(light, 0.92))
    for i in range(4):
        a, b = -0.5 + i * 0.25, -0.25 + i * 0.25
        kit.face(((a, -0.5, 0), (b, -0.5, 0), (min(b, r), -r, 0), (max(a, -r), -r, 0)),
                 rim[(i + variant) % 4])
        kit.face(((max(a, -r), r, 0), (min(b, r), r, 0), (b, 0.5, 0), (a, 0.5, 0)),
                 rim[(i + variant + 2) % 4])
        kit.face(((-0.5, a, 0), (-r, max(a, -r), 0), (-r, min(b, r), 0), (-0.5, b, 0)),
                 rim[(i + variant + 1) % 4])
        kit.face(((r, max(a, -r), 0), (0.5, a, 0), (0.5, b, 0), (r, min(b, r), 0)),
                 rim[(i + variant + 3) % 4])
    kit.part()
    steps, drop, run = 5, d / 5, 2 * r / 5
    dark = shade(stone, 0.62)
    for i in range(steps):
        fade = 1.0 - 0.17 * i
        y1 = r - run * i
        y0, z = y1 - run, -drop * (i + 1)
        # Riser under the step above, then the tread, darker with every step.
        kit.face(((-r, y1, z), (r, y1, z), (r, y1, z + drop), (-r, y1, z + drop)),
                 shade(stone, 0.70 * fade))
        for j, (x0, x1) in enumerate(((-r, 0.0), (0.0, r))):
            kit.face(((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)),
                     shade(treads[(i + j + variant) % 3], fade))
        for x, order in ((-r, (0, 1, 2, 3)), (r, (3, 2, 1, 0))):
            quad = ((x, y1, z), (x, y0, z), (x, y0, 0.0), (x, y1, 0.0))
            split = [(quad[0], quad[1], (x, y0, z / 2), (x, y1, z / 2), 0.55),
                     ((x, y1, z / 2), (x, y0, z / 2), quad[2], quad[3], 0.85)]
            for *points, tone in split:
                # Inner side of the shaft: it faces the middle of the tile.
                points = points[::-1] if x < 0 else points
                kit.face(points, shade(stone, tone * (0.72 + 0.28 * fade)))
    kit.face(((r, -r, -d), (-r, -r, -d), (-r, -r, 0), (r, -r, 0)), dark)
    return kit.done()


# --- barricades, signs, grass ------------------------------------------------------

@lru_cache(maxsize=32)
def barricade(region: str, variant: int) -> Mesh:
    """Three boards nailed across two posts."""
    _stone, _light, wood, light, metal, _accent = REGION[region]
    kit = Kit()
    tops = ((0.80, 0.70), (0.72, 0.84), (0.78, 0.76))[variant - 1]
    for x, tall in zip((-0.40, 0.40), tops):
        for z0, z1 in ((0.0, 0.27), (0.27, 0.48), (0.48, tall)):
            # Short lengths sort correctly against the boards.
            kit.box(x - 0.055, x + 0.055, -0.045, 0.045, z0, z1, shade(wood, 0.82),
                    "nswe" if z0 != 0.27 else "swe")
        kit.box(x - 0.055, x + 0.055, -0.045, 0.045, 0.0, tall, light, "t")
        kit.part()
    # Boards lie against the front of the posts.
    front, back = -0.095, -0.045
    planks = ((0.10, 0.24), (0.30, 0.45), (0.51, 0.64))
    for index, (z0, z1) in enumerate(planks):
        a = -0.47 + 0.03 * ((index + variant) % 3)
        b = 0.47 - 0.03 * ((index * 2 + variant) % 3)
        tone = (wood, light, shade(wood, 1.12))[(index + variant) % 3]
        pal = {"a": tone, "c": shade(tone, 0.80), "x": metal}
        pieces = (("aaa", "aaa", "aax"), ("aaaaaaa", "aaaaccc"),
                  ("xaa", "aaa", "aaa"))
        # Three lengths per board keep it sorted correctly around the posts.
        for rows, x0, x1 in zip(pieces, (a, -0.31, 0.31), (-0.31, 0.31, b)):
            kit.front(rows, pal, x0, x1, front, z0, z1)
            kit.box(x0, x1, front, back, z0, z1, tone, "t")
            kit.face(((x1, back, z0), (x0, back, z0), (x0, back, z1), (x1, back, z1)),
                     shade(tone, 0.7))
        kit.box(a, b, front, back, z0, z1, tone, "we")
        kit.part()
    return kit.done()


@lru_cache(maxsize=32)
def sign(region: str, variant: int) -> Mesh:
    """Board on a post, in the exact colours of the sign's reading panel."""
    from game.render3d.meshy_signs import PALETTES
    look = PALETTES[region]
    kit = Kit()
    w = (0.31, 0.33, 0.30)[variant - 1]
    z0, z1 = 0.31, (0.67, 0.65, 0.69)[variant - 1]
    pictures = (
        ("ffffffffffffff", "fsppppppppppsf", "fppmmmmmmpqqpf", "fqqqqpppppqqqf",
         "fppmmmmpmmpppf", "fsppppqqqqppsf", "ffffffffffffff"),
        ("ffffffffffffff", "fsqqppppppppsf", "fpppmmmpmmmppf", "fppppqqqqppppf",
         "fpqpmmmmmppppf", "fspppppppqqqsf", "ffffffffffffff"),
        ("ffffffffffffff", "fsppppppqqqqsf", "fppmmmpmmmpppf", "fqqqqqqppppppf",
         "fpppppmmmmpppf", "fspqqqppppppsf", "ffffffffffffff"))
    colors = {"f": look["frame"], "p": look["panel"], "q": shade(look["panel"], 0.90),
              "m": look["mark"], "s": look["stud"]}
    glow = ("m",) if region == "halls" else ()
    kit.front(_filled(pictures[variant - 1], 43, "pq", variant), colors,
              -w, w, -0.045, z0, z1, glow)
    kit.box(-w, w, -0.045, 0.035, z0, z1, look["frame"], "tswe")
    kit.part()
    kit.box(-0.045, 0.045, -0.03, 0.035, 0.0, z0, look["post"], "nwes")
    return kit.done()


def _stalk(kit, x, y, angle, height, width, lean, color) -> None:
    """Three-sided bent blade: six faces, open below."""
    kit.at(x, y, angle)
    kit.loft([(0.0, width, width * 0.6, 0.0, 0.0),
              (height * 0.55, width * 0.8, width * 0.5, lean * 0.35, 0.0),
              (height, 0.0, 0.0, lean, 0.0)],
             [shade(color, 0.80), color], 3)
    kit.at()


_BLADES = {"sewers": (66, 100, 48), "prison": (80, 98, 54), "caves": (68, 96, 54),
           "city": (72, 102, 60), "halls": (106, 92, 54)}


@lru_cache(maxsize=64)
def tall_grass(region: str, variant: int, height: float) -> Mesh:
    kit = Kit()
    rng = random.Random(f"grass {region} {variant}")
    base = _BLADES[region]
    for index in range(8):
        # A blade per cell of a 3 x 3 grid, so no two of them meet.
        cell = (4, 0, 2, 7, 3, 5, 6, 1)[index]
        x = (cell % 3 - 1) * 0.23 + rng.uniform(-0.035, 0.035)
        y = (cell // 3 - 1) * 0.20 + rng.uniform(-0.03, 0.03)
        tall = height * (1.0 if index == 0 else rng.uniform(0.62, 0.95))
        angle = rng.uniform(-0.4, 0.4) + (math.pi if x < 0 else 0.0)
        color = shade(base, rng.uniform(0.82, 1.22))
        if index < 3:
            _stalk(kit, x, y, angle, tall, 0.045, 0.06, color)
        else:
            # Straight blade: three faces.
            kit.at(x, y, angle)
            kit.loft([(0.0, 0.045, 0.028), (tall, 0.0, 0.0, 0.05, 0.0)], [color], 3)
            kit.at()
        kit.part()
    return kit.done()


@lru_cache(maxsize=16)
def tuft(color) -> Mesh:
    kit = Kit()
    for x, y, tall, angle in ((-0.17, 0.12, 0.26, 0.4), (0.15, -0.13, 0.21, 2.2)):
        kit.at(x, y, angle)
        kit.loft([(0.0, 0.06), (tall, 0.0, 0.0, 0.03, 0.0)], [color], 3)
    kit.at()
    return kit.done()


# --- single models -----------------------------------------------------------------

def torch(small: bool = False) -> Mesh:
    kit = Kit()
    r, foot = (0.030, 0.30) if small else (0.038, 0.50)
    kit.loft([(0.0, r), (foot, r * 1.25)], [WOOD], 4)
    kit.loft([(foot, r * 1.25), (foot + 0.08, r * 2.0)], [IRON], 4)
    kit.part()
    kit.flame(0.0, 0.0, foot + 0.08, r * 2.0 / 0.72, 0.20 if small else 0.26)
    return kit.done()


def pillar(color=STONE) -> Mesh:
    """Fluted column from floor to ceiling line."""
    kit = Kit()
    light, dark = shade(color, 1.22), shade(color, 0.78)
    s, r = 0.32, 0.23
    cut = r * 0.66
    kit.box(-s, s, -s, s, 0.0, 0.16, color, "nswe")
    kit.deck(-s, s, -s, s, 0.16, light, [(-cut, cut, -cut, cut)])
    kit.part()
    kit.loft([(0.16, r), (0.62, r * 0.94), (0.72, r * 0.94), (1.46, r * 0.88)],
             lambda ring, side: ((color, light, color)[ring] if side % 2
                                 else (dark, color, dark)[ring]), 8)
    kit.part()
    kit.box(-s, s, -s, s, 1.46, 1.62, color, "tnswe", top=light)
    kit.box(-s, s, -s, s, 1.46, 1.62, dark, "b")
    return kit.done()


def stone_column() -> Mesh:
    """Broken half column with its cap still on."""
    kit = Kit()
    s, r = 0.30, 0.20
    cut = r * 0.66
    kit.box(-s, s, -s, s, 0.0, 0.12, STONE, "nswe")
    kit.deck(-s, s, -s, s, 0.12, STONE_LIGHT, [(-cut, cut, -cut, cut)])
    kit.part()
    kit.loft([(0.12, r), (0.44, r * 0.95), (0.74, r * 0.92)],
             lambda ring, side: STONE if (ring + side) % 2 else shade(STONE, 0.86), 8)
    kit.part()
    kit.loft([(0.74, r * 0.92), (0.80, 0.29), (0.88, 0.29)],
             [STONE_DARK, STONE_LIGHT], 8, top=shade(STONE_LIGHT, 1.08))
    return kit.done()


def pedestal() -> Mesh:
    """Display stand; the ware rests 0.70 above the floor."""
    kit = Kit()
    kit.loft([(0.0, 0.27), (0.10, 0.27), (0.13, 0.17)], [STONE, STONE_LIGHT], 4)
    kit.loft([(0.13, 0.17), (0.56, 0.15)], [STONE], 4)
    kit.loft([(0.56, 0.15), (0.62, 0.27), (0.70, 0.27)], [STONE_DARK, STONE_LIGHT], 4)
    kit.part()
    s = 0.27 / math.sqrt(2)
    kit.plate(("gggggg", "gyyyyg", "gyyyyg", "gyyyyg", "gyyyyg", "gggggg"),
              {"g": GOLD, "y": GOLD_LIGHT}, (-s, -s, 0.70), (2 * s, 0, 0), (0, 2 * s, 0))
    return kit.done()


def pedestal_far() -> Mesh:
    """Nine-face silhouette of the stand for the far half of a shop."""
    kit = Kit()
    kit.loft([(0.0, 0.26), (0.62, 0.15)], [STONE], 4)
    kit.loft([(0.62, 0.27), (0.70, 0.27)], [STONE_LIGHT], 4, top=GOLD_LIGHT)
    return kit.done()


def pile_far(color) -> Mesh:
    kit = Kit()
    kit.loft([(0.0, 0.36, 0.30), (0.17, 0.24, 0.20), (0.27, 0.12, 0.10)],
             [color, shade(color, 1.12)], 4, top=shade(color, 1.25))
    return kit.done()


def well(water=(176, 44, 48), fill: float = 1.0) -> Mesh:
    """Round well (red heals, blue tells), ``fill`` full: ring wall, water, roof beam and bucket."""
    kit = Kit()
    stones = (STONE, STONE_LIGHT, shade(STONE, 0.88))
    outer, inner, top = 0.44, 0.33, 0.34
    kit.loft([(0.0, outer), (0.17, outer * 0.97), (top, outer)],
             lambda ring, side: stones[(ring + side) % 3], 8)
    kit.part()
    ring = [(math.cos(TAU * (i + 0.5) / 8), math.sin(TAU * (i + 0.5) / 8))
            for i in range(8)]
    # A sinking surface uncovers the shaft; dry, only its wet floor is left.
    level = 0.015 + 0.185 * fill
    low = 0.20 if fill >= 1.0 else 0.0
    for i in range(8):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 8]
        kit.face(((ax * inner, ay * inner, top), (ax * outer, ay * outer, top),
                  (bx * outer, by * outer, top), (bx * inner, by * inner, top)),
                 stones[(i + 1) % 3])
        kit.face(((bx * inner, by * inner, low), (ax * inner, ay * inner, low),
                  (ax * inner, ay * inner, top), (bx * inner, by * inner, top)),
                 shade(STONE_DARK, 0.8))
    kit.part()
    if fill > 0.0:
        kit.face([(x * inner, y * inner, level) for x, y in ring],
                 shade(water, 0.6 + 0.4 * fill), 0.25 * fill)
    else:
        kit.face([(x * inner, y * inner, 0.012) for x, y in ring], shade(STONE_DARK, 0.55))
    kit.part()
    # Posts stand on the ring wall, the beam rests on the posts.
    for x in (-0.385, 0.385):
        kit.box(x - 0.035, x + 0.035, -0.035, 0.035, top, 0.92, WOOD, "nswe")
    kit.box(-0.45, 0.45, -0.05, 0.05, 0.92, 1.00, WOOD_LIGHT, "tnswe")
    kit.part()
    kit.box(-0.012, 0.012, -0.012, 0.012, 0.62, 0.92, (150, 128, 92), "nswe")
    kit.loft([(0.48, 0.065), (0.62, 0.085)], [WOOD], 6, top=WOOD_DARK)
    return kit.done()


def statue(color=STONE) -> Mesh:
    """Dwarf warrior leaning on his hammer, on a carved plinth."""
    kit = Kit()
    base, light, dark = color, shade(color, 1.30), shade(color, 0.72)
    s = 0.33
    kit.front(("aaaaaaaa", "abbababa", "aaaaaaaa"), {"a": base, "b": light},
              -s, s, -s, 0.0, 0.20)
    kit.box(-s, s, -s, s, 0.0, 0.20, base, "swe")
    kit.deck(-s, s, -s, s, 0.20, light,
             [(-0.17, -0.03, -0.11, 0.09), (0.03, 0.17, -0.11, 0.09),
              (-0.05, 0.05, -0.27, -0.17)])
    kit.part()
    for x0, x1 in ((-0.17, -0.03), (0.03, 0.17)):
        kit.box(x0, x1, -0.11, 0.09, 0.20, 0.38, dark, "nswe")
    kit.part()
    # Coat, belt and chest in one shell, open where the head stands.
    r2 = math.sqrt(2)
    kit.loft([(0.38, 0.20 * r2, 0.13 * r2), (0.55, 0.19 * r2, 0.12 * r2),
              (0.60, 0.19 * r2, 0.12 * r2), (0.86, 0.21 * r2, 0.13 * r2)],
             [base, light, base], 4)
    kit.deck(-0.21, 0.21, -0.13, 0.13, 0.86, light, [(-0.14, 0.14, -0.13, 0.13)])
    kit.part()
    # Helmet, face and beard: one picture on the front of the head.
    kit.front(("llllllll", "lhhhhhhl", "hhehhehh", "hhhnnhhh", "bbbbbbbb", "bbbbbbbb",
               ".bbbbbb.", "..bbbb.."),
              {"l": light, "h": base, "e": shade(color, 0.30), "n": dark, "b": light},
              -0.14, 0.14, -0.17, 0.64, 1.10)
    kit.box(-0.14, 0.14, -0.17, 0.13, 0.86, 1.10, base, "wse")
    kit.loft([(1.10, 0.14 * r2, 0.15 * r2, 0.0, -0.02), (1.20, 0.05, 0.05, 0.0, -0.02)],
             [light], 4, top=light)
    kit.part()
    # Shoulders, forearms and gauntlets hold the hammer upright in front.
    for sign in (-1, 1):
        x0, x1 = sorted((sign * 0.215, sign * 0.33))
        kit.box(x0, x1, -0.10, 0.10, 0.66, 0.88, base, "tns" + ("w" if sign < 0 else "e"), top=light)
        kit.box(x0, x1, -0.26, -0.10, 0.50, 0.64, dark, "tnswe", top=base)
        kit.box(*sorted((sign * 0.055, sign * 0.215)), -0.26, -0.18, 0.50, 0.62, light,
                "tns")
    kit.part()
    kit.box(-0.05, 0.05, -0.27, -0.18, 0.40, 0.62, dark, "tnswe")
    kit.box(-0.16, 0.16, -0.31, -0.15, 0.22, 0.40, base, "tnswe", top=light)
    kit.box(-0.05, 0.05, -0.27, -0.17, 0.20, 0.22, dark, "nswe")
    return kit.done()


def bone_pile() -> Mesh:
    kit = Kit()
    kit.skull(-0.09, -0.07, 0.0, 0.20)
    kit.part()
    kit.at(0.17, 0.05, 0.5).skull(0.0, 0.0, 0.0, 0.17, BONE_DARK)
    kit.part()
    # Long bones laid around the skulls, clear of each other.
    for x, y, angle, length in ((-0.05, -0.27, 0.15, 0.17), (0.29, -0.17, 0.9, 0.12),
                                (-0.32, 0.06, 1.3, 0.15), (-0.02, 0.22, -0.2, 0.17)):
        kit.at(x, y, angle)
        kit.box(-length, length, -0.018, 0.018, 0.0, 0.035, BONE, "tnswe")
        for end in (-length - 0.03, length):
            kit.box(end, end + 0.03, -0.034, 0.034, 0.0, 0.05, BONE_DARK, "tnswe")
    kit.at()
    return kit.done()


def hanging_skeleton() -> Mesh:
    """Shackled bones on the wall; origin on the wall face, below the cap."""
    kit = Kit()
    # Pixel skeleton as a cut-out relief.
    rows = ("..i......i..", "..i......i..", "..b..bb..b..", "..b.bbbb.b..",
            "..b.eBBe.b..", "...bbbbbb...", "....b..b....", ".....bb.....",
            "...bbbbbb...", ".....bb.....", "...bbbbbb...", ".....bb.....",
            "....bbbb....", "....b..b....", "....b..b....", "....b..b....",
            "...bb..bb...")
    front, back = -0.13, -0.07
    colors = {"b": BONE, "B": BONE, "e": (40, 30, 30), "i": IRON}
    x0, x1, z0, z1 = -0.24, 0.24, -0.92, -0.04
    kit.front(rows, colors, x0, x1, front, z0, z1)
    # Edges of the relief, merged into runs.
    cols, count = len(rows[0]), len(rows)
    dx, dz = (x1 - x0) / cols, (z1 - z0) / count

    def solid(x, y):
        return 0 <= x < cols and 0 <= y < count and rows[y][x] != "."

    for y in range(count + 1):
        start = None
        for x in range(cols + 1):
            up = x < cols and solid(x, y) and not solid(x, y - 1)
            if up and start is None:
                start = x
            elif not up and start is not None:
                a, b, z = x0 + start * dx, x0 + x * dx, z1 - y * dz
                kit.face(((a, front, z), (b, front, z), (b, back, z), (a, back, z)),
                         shade(BONE, 1.10))
                start = None
    for x in range(cols + 1):
        for left in (True, False):
            start = None
            for y in range(count + 1):
                hit = y < count and (solid(x, y) and not solid(x - 1, y) if left
                                     else solid(x - 1, y) and not solid(x, y))
                if hit and start is None:
                    start = y
                elif not hit and start is not None:
                    a, lo, hi = x0 + x * dx, z1 - y * dz, z1 - start * dz
                    quad = ((a, back, lo), (a, front, lo), (a, front, hi), (a, back, hi))
                    kit.face(quad if left else quad[::-1], shade(BONE, 0.78))
                    start = None
    return kit.done()


def throne() -> Mesh:
    kit = Kit()
    stone, light, red = (92, 78, 70), (124, 106, 92), (134, 38, 40)
    kit.box(-0.48, 0.48, -0.48, 0.48, 0.0, 0.10, stone, "nswe")
    kit.deck(-0.48, 0.48, -0.48, 0.48, 0.10, light, [(-0.34, 0.34, -0.32, 0.36)])
    kit.part()
    kit.front(("ggyygg", "gsssss", "gsssss"), {"g": GOLD, "y": GOLD_LIGHT, "s": stone},
              -0.22, 0.22, -0.32, 0.10, 0.42)
    kit.box(-0.22, 0.22, -0.32, 0.22, 0.10, 0.42, red, "t", top=(156, 48, 48))
    for x0, x1, inner in ((-0.34, -0.22, "e"), (0.22, 0.34, "w")):
        kit.box(x0, x1, -0.32, 0.22, 0.10, 0.60, stone, "tn" + ("w" if x0 < 0 else "e"),
                top=GOLD)
        kit.box(x0, x1, -0.32, 0.22, 0.42, 0.60, stone, inner)
    kit.part()
    # High back with a crown cut from one outline.
    kit.front(("g..gg..g", "gg.yy.gg", "gsrrrrsg", "gsryyrsg", "gsrrrrsg", "gsrrrrsg"),
              {"g": GOLD, "y": GOLD_LIGHT, "r": red, "s": stone},
              -0.34, 0.34, 0.22, 0.60, 1.20)
    kit.box(-0.22, 0.22, 0.22, 0.36, 0.42, 0.60, red, "n")
    kit.box(-0.34, 0.34, 0.22, 0.36, 0.10, 1.00, stone, "swe")
    kit.deck(-0.34, 0.34, 0.22, 0.36, 1.00, GOLD, ())
    kit.plate(("g..gg..g", "gg.yy.gg"), {"g": shade(GOLD, 0.8), "y": GOLD},
              (0.34, 0.225, 1.00), (-0.68, 0, 0), (0, 0, 0.20))
    return kit.done()


def skull_pillar() -> Mesh:
    """Stacked skulls around a spike, warden of the last hall."""
    kit = Kit()
    s = 0.24
    kit.box(-s, s, -s, s, 0.0, 0.14, (84, 60, 58), "nswe")
    kit.deck(-s, s, -s, s, 0.14, (112, 82, 76), [(-0.17, 0.17, -0.153, 0.153)])
    kit.part()
    z, sizes = 0.14, (0.34, 0.32, 0.30, 0.28, 0.25)
    for index, size in enumerate(sizes):
        # Two skulls back to back would double the faces; turning each layer
        # shows a face to every side instead.
        kit.at(0.0, 0.0, index * math.pi / 2)
        kit.skull(0.0, 0.0, z, size, BONE if index % 2 else (198, 186, 158),
                  eyes=(206, 58, 34), glow=("o",))
        kit.part()
        z += size
    kit.at()
    kit.loft([(z, 0.075), (z + 0.36, 0.0)], [(120, 64, 58)], 4)
    return kit.done()


def pylon() -> Mesh:
    kit = Kit()
    kit.loft([(0.0, 0.44), (0.26, 0.40), (0.34, 0.24)], [(62, 76, 82), (92, 108, 112)], 4)
    kit.part()
    kit.loft([(0.34, 0.24), (0.42, 0.16)], [(196, 150, 76)], 4)
    kit.loft([(0.42, 0.10), (0.78, 0.30), (1.24, 0.0)],
             [(120, 190, 214), (190, 236, 246)], 6, glow=0.5)
    kit.deck(-0.113, 0.113, -0.113, 0.113, 0.42, (226, 184, 100), [(-0.06, 0.06, -0.06, 0.06)])
    return kit.done()


def rubble(color) -> Mesh:
    kit = Kit()
    for x, y, r, tall, spin, tone in ((-0.20, -0.12, 0.22, 0.26, 0.2, 0.88),
                                      (0.22, 0.14, 0.19, 0.19, 0.6, 1.06),
                                      (0.10, -0.25, 0.10, 0.11, 0.1, 1.20),
                                      (-0.14, 0.24, 0.11, 0.13, 0.4, 0.98)):
        kit.loft([(0.0, r, r * 0.9, x, y), (tall * 0.7, r * 0.86, r * 0.8, x, y),
                  (tall, r * 0.45, r * 0.4, x + r * 0.15, y)],
                 [shade(color, tone), shade(color, tone * 1.18)], 5,
                 top=shade(color, tone * 1.32), spin=spin)
        kit.part()
    return kit.done()


def mushroom() -> Mesh:
    """The one modelled mushroom of a clump."""
    kit = Kit()
    kit.loft([(0.0, 0.055), (0.20, 0.045)], [(206, 198, 170)], 5)
    kit.loft([(0.20, 0.145), (0.27, 0.12), (0.35, 0.04)],
             lambda ring, side: ((108, 170, 88) if (ring + side) % 3 else (222, 236, 184)),
             6, top=(150, 206, 116))
    return kit.done()


def mushroom_card() -> Mesh:
    """Flat outline for the rest of the clump, seen from both sides.

    One full outline and two halves that end on it: a cross in which no
    surface runs through another.
    """
    kit = Kit()
    half = ((0.055, 0.0), (0.052, 0.175), (0.145, 0.175))
    kit.face([(-0.055, 0.0, 0.0), *((x, 0.0, z) for x, z in half), (0.0, 0.0, 0.295),
              (-0.145, 0.0, 0.175), (-0.052, 0.0, 0.175)], (126, 178, 100))
    for sign, tone in ((1, (104, 152, 84)), (-1, (92, 136, 76))):
        kit.face([(0.0, 0.0, 0.0), *((0.0, sign * y, z) for y, z in half),
                  (0.0, 0.0, 0.295)], tone)
    return kit.done()


def stalactite() -> Mesh:
    """Limestone teeth; origin on the ceiling line."""
    kit = Kit()
    for x, y, tall, r, tone in ((-0.17, 0.05, 0.42, 0.075, 0.95),
                                (0.06, -0.10, 0.62, 0.095, 1.0),
                                (0.23, 0.10, 0.30, 0.055, 1.08)):
        kit.loft([(-tall, 0.0, 0.0, x, y), (-tall * 0.45, r * 0.55, r * 0.55, x, y),
                  (0.0, r, r, x, y)],
                 [shade((142, 130, 112), tone), shade((114, 104, 92), tone)], 4)
        kit.part()
    return kit.done()


def dais(tiles: dict, tx: int, ty: int, height: float, color) -> Mesh:
    """Step of a platform: top slab and only the risers that are exposed."""
    kit = Kit()
    light, dark = shade(color, 1.42), shade(color, 1.05)
    kit.plate(("aaaaaaab", "aaaaaaab", "aaaccaab", "aaaccaab", "aaaaaaab", "bbbbbbbb"),
              {"a": shade(color, 1.28), "b": dark, "c": light},
              (-0.5, -0.5, height), (1, 0, 0), (0, 1, 0))
    for side, ox, oy in (("n", 0, -1), ("s", 0, 1), ("w", -1, 0), ("e", 1, 0)):
        low = tiles.get((tx + ox, ty + oy), 0.0)
        if low < height - 1e-6:
            kit.box(-0.5, 0.5, -0.5, 0.5, low, height, shade(color, 1.15), side)
    return kit.done()


# --- bookshelves --------------------------------------------------------------------

@lru_cache(maxsize=80)
def bookshelf(variant: int, state: str, frame: int) -> Mesh:
    """Shelf full of books in one relief; flames lick up in front of it.

    The game puts the origin 0.08 behind the wall face, so the case starts
    exactly there.  Its back shows when the room is seen from outside.
    """
    charred = state != "normal"
    wood = (70, 48, 34) if charred else ((96, 66, 42), (104, 72, 46), (88, 62, 42))[variant - 1]
    light, dark = shade(wood, 1.28), shade(wood, 0.42)
    spines = ((150, 52, 46), (62, 92, 128), (102, 122, 62), (178, 136, 66),
              (104, 72, 124), (188, 170, 124))
    if charred:
        spines = tuple(shade(c, 0.45) for c in spines)
    rng = random.Random(variant * 7)
    kit = Kit()
    w, d, wall, tall = 0.48, 0.21, -0.08, 1.54
    kit.box(-w, w, -d, wall, 0.0, tall, wood, "tswe", top=light)
    kit.part()
    # Frame and shelf edges at the front, the row of books set back a little.
    bays = [(0.10, 0.43), (0.47, 0.80), (0.84, 1.15), (1.19, 1.46)]
    edge, deep = 0.06, 0.05
    for z0, z1 in ((0.0, 0.10), (0.43, 0.47), (0.80, 0.84), (1.15, 1.19), (1.46, tall)):
        kit.front(["a"], {"a": light if z1 - z0 < 0.05 else wood}, -w + edge, w - edge,
                  -d, z0, z1)
    for a, b in ((-w, -w + edge), (w - edge, w)):
        for z0, z1 in ((0.0, 0.45), (0.45, 0.82), (0.82, 1.17), (1.17, tall)):
            kit.front(["a"], {"a": light}, a, b, -d, z0, z1)
    kit.part()
    for z0, z1 in bays:
        columns = []
        while len(columns) < 14:
            color = "abcdef"[rng.randrange(6)]
            columns += [(color, rng.randrange(3))] * (1 + rng.randrange(2))
        rows = ["".join(c if y >= gap else "." for c, gap in columns[:14])
                for y in range(6)]
        rows = [row.replace(".", "o") for row in rows]
        colors = dict(zip("abcdef", spines))
        colors["o"] = dark
        back = -d + deep
        kit.front(rows, colors, -w + edge, w - edge, back, z0, z1)
        # Floor and side cheeks of the bay.
        kit.face(((-w + edge, -d, z0), (w - edge, -d, z0), (w - edge, back, z0),
                  (-w + edge, back, z0)), shade(wood, 1.1))
        kit.face(((-w + edge, -d, z0), (-w + edge, back, z0), (-w + edge, back, z1),
                  (-w + edge, -d, z1)), shade(wood, 0.7))
        kit.face(((w - edge, back, z0), (w - edge, -d, z0), (w - edge, -d, z1),
                  (w - edge, back, z1)), shade(wood, 0.6))
        kit.part()
    if state == "burning":
        phase = TAU * frame / 24.0
        for index in range(7):
            x = -0.39 + index * 0.13
            z = 0.12 + 0.42 * (index % 3)
            height = 0.40 + 0.10 * math.sin(phase + index * 1.7)
            kit.flame(x, -d - 0.075, z, 0.062, height, skip=(0,))   # no back
            kit.part()
    return kit.done()


# --- region dressing (one tile, solid) ---------------------------------------------

def barrel(broken: bool = False) -> Mesh:
    kit = Kit()
    hoop = IRON

    def stave(ring, side):
        if ring in (1, 3):
            return hoop
        return WOOD if side % 2 else WOOD_LIGHT

    if not broken:
        kit.loft([(0.0, 0.25), (0.14, 0.285), (0.20, 0.293), (0.56, 0.293),
                  (0.62, 0.285), (0.76, 0.25)], stave, 10)
        kit.part()
        # Rim and sunken lid.
        ring = [(math.cos(TAU * (i + 0.5) / 10), math.sin(TAU * (i + 0.5) / 10))
                for i in range(10)]
        for i in range(10):
            (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 10]
            kit.face(((ax * 0.215, ay * 0.215, 0.76), (ax * 0.25, ay * 0.25, 0.76),
                      (bx * 0.25, by * 0.25, 0.76), (bx * 0.215, by * 0.215, 0.76)),
                     WOOD_LIGHT)
        kit.face([(x * 0.215, y * 0.215, 0.76) for x, y in ring], WOOD_DARK)
        return kit.done()
    # Burst barrel: jagged staves, sewer water inside.
    tops = (0.62, 0.50, 0.70, 0.46, 0.57, 0.44, 0.60, 0.48, 0.66, 0.54)
    n = 10
    ring = [(math.cos(TAU * i / n), math.sin(TAU * i / n)) for i in range(n)]
    for z0, z1, r0, r1, kind in ((0.0, 0.12, 0.25, 0.28, 0), (0.12, 0.18, 0.28, 0.285, 1),
                                 (0.18, 0.30, 0.285, 0.29, 0)):
        for i in range(n):
            (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
            color = hoop if kind else (WOOD if i % 2 else WOOD_LIGHT)
            kit.face(((ax * r0, ay * r0, z0), (bx * r0, by * r0, z0),
                      (bx * r1, by * r1, z1), (ax * r1, ay * r1, z1)),
                     shade(color, 0.9 - 0.14 * ay))
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        color = WOOD if i % 2 else WOOD_LIGHT
        lip = [(ax * 0.29, ay * 0.29, 0.30), (bx * 0.29, by * 0.29, 0.30),
               (bx * 0.28, by * 0.28, tops[i]), (ax * 0.28, ay * 0.28, tops[i] - 0.10)]
        kit.face(lip, shade(color, 0.92 - 0.14 * ay))
        kit.face(lip[::-1], shade(WOOD_DARK, 0.9))
    kit.part()
    kit.face([(x * 0.283, y * 0.283, 0.302) for x, y in ring], (70, 128, 130))
    kit.part()
    # Fallen staves on the floor in front.
    for x, y, angle in ((-0.27, -0.40, 0.25), (0.30, -0.38, -0.3)):
        kit.at(x, y, angle).box(-0.15, 0.15, -0.035, 0.035, 0.0, 0.035, WOOD_LIGHT)
    kit.at()
    return kit.done()


def alchemy_pot() -> Mesh:
    kit = Kit()
    # Hearth stones around the embers.
    for i in range(6):
        kit.at(0.34 * math.cos(TAU * i / 6), 0.34 * math.sin(TAU * i / 6), TAU * i / 6)
        kit.box(-0.06, 0.06, -0.08, 0.08, 0.0, 0.11, STONE if i % 2 else STONE_DARK,
                "tnswe", top=STONE_LIGHT)
    kit.at().part()
    kit.loft([(0.03, 0.10), (0.16, 0.20), (0.36, 0.27), (0.54, 0.25), (0.62, 0.20),
              (0.68, 0.25)], [(196, 84, 40), IRON_DARK, IRON, IRON_LIGHT, IRON], 8)
    kit.part()
    ring = [(math.cos(TAU * (i + 0.5) / 8), math.sin(TAU * (i + 0.5) / 8))
            for i in range(8)]
    brew = (96, 196, 84)
    for i in range(8):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 8]
        kit.face(((ax * 0.20, ay * 0.20, 0.66), (ax * 0.25, ay * 0.25, 0.68),
                  (bx * 0.25, by * 0.25, 0.68), (bx * 0.20, by * 0.20, 0.66)),
                 IRON_LIGHT)
        kit.face(((ax * 0.12, ay * 0.12, 0.66), (ax * 0.20, ay * 0.20, 0.66),
                  (bx * 0.20, by * 0.20, 0.66), (bx * 0.12, by * 0.12, 0.66)),
                 shade(brew, 0.86 if i % 3 else 1.2), 0.45)
    kit.face([(x * 0.12, y * 0.12, 0.66) for x, y in ring], brew, 0.6)
    kit.part()
    for x, y, r in ((-0.05, 0.03, 0.045), (0.05, -0.04, 0.032)):
        kit.loft([(0.665, r, r, x, y), (0.665 + r, r * 0.8, r * 0.8, x, y)],
                 [(150, 230, 120)], 5, top=(204, 250, 170), glow=0.7)
    return kit.done()


def sewer_pipe() -> Mesh:
    """Outlet in a brick panel; the wall is on the +Y side."""
    kit = Kit()
    pal = {"a": (92, 96, 86), "b": (110, 114, 102), "j": (54, 58, 52),
           "m": (84, 108, 56), "t": (138, 140, 122), "k": (14, 16, 18),
           "r": IRON_LIGHT, "d": IRON}
    rows = ("tttttttttttttttt", "jjjjjjjjjjjjjjjj", "aaaajbbbbbjaaaaa", "aaaajrrrrrrjaaaa",
            "jjjjrkkkkkkrjjjj", "bbjarkkkkkkrbjbb", "bbjarkkkkkkrbjbb", "jjjjrkkkkkkrjjjj",
            "aaajbdddddddjaaa", "aaajbmmabmmbjaaa", "jjjjjjmjjjmjjjjj", "bbbjaaamaamajbbb",
            "mbbjaaaaamaajbbm", "mmjjjjjjjmjjjmmm")
    kit.front(rows, pal, -0.44, 0.44, 0.24, 0.0, 0.78)
    kit.box(-0.44, 0.44, 0.24, 0.385, 0.0, 0.78, pal["a"], "twe", top=pal["t"])
    kit.part()
    # Stream leaves the mouth, bends over the lip and falls into the basin.
    u = 0.88 / 16
    a, b = -0.44 + 6 * u, -0.44 + 10 * u
    top = 0.78 * (1 - 7 / 14)
    water, foam = (92, 158, 178), (190, 222, 226)
    kit.face(((a, 0.10, top - 0.03), (b, 0.10, top - 0.03), (b, 0.239, top), (a, 0.239, top)),
             shade(water, 1.12))
    for x0, x1, tone in ((a, a + u, 1.18), (a + u, b - u, 1.0), (b - u, b, 0.86)):
        kit.face(((x0, 0.06, 0.09), (x1, 0.06, 0.09), (x1, 0.10, top - 0.03),
                  (x0, 0.10, top - 0.03)), shade(water, tone))
    for x, order in ((a, 1), (b, -1)):
        kit.face(((x, 0.14, 0.09), (x, 0.06, 0.09), (x, 0.10, top - 0.03),
                  (x, 0.16, top - 0.03))[::order], shade(water, 0.8))
    kit.part()
    # Octagonal basin.
    cx, cy = (a + b) / 2, 0.0
    ring = [(cx + math.cos(TAU * (i + 0.5) / 8) * 0.27,
             cy + math.sin(TAU * (i + 0.5) / 8) * 0.235) for i in range(8)]
    inside = [(cx + (x - cx) * 0.78, cy + (y - cy) * 0.78) for x, y in ring]
    kit.loft([(0.0, 0.27, 0.235, cx, cy), (0.12, 0.27, 0.235, cx, cy)], [pal["a"]], 8)
    for i in range(8):
        j = (i + 1) % 8
        kit.face(((*inside[i], 0.12), (*ring[i], 0.12), (*ring[j], 0.12),
                  (*inside[j], 0.12)), pal["b"] if i % 2 else pal["t"])
        kit.face(((*inside[j], 0.085), (*inside[i], 0.085), (*inside[i], 0.12),
                  (*inside[j], 0.12)), pal["j"])
    kit.part()
    kit.face([(*point, 0.085) for point in inside], shade(water, 0.9))
    kit.part()
    kit.loft([(0.087, 0.10, 0.045, cx, -0.02), (0.105, 0.05, 0.02, cx, -0.02)], [foam], 6,
             top=foam)
    return kit.done()


def stalagmite() -> Mesh:
    kit = Kit()
    rock = (116, 106, 94)
    for x, y, r, tall, tone in ((0.02, 0.04, 0.17, 0.86, 1.0), (-0.25, -0.14, 0.11, 0.54, 0.9),
                                (0.27, -0.13, 0.10, 0.42, 1.08), (-0.24, 0.25, 0.09, 0.34, 0.95),
                                (0.26, 0.26, 0.10, 0.48, 0.88), (0.03, -0.29, 0.08, 0.24, 1.12)):
        color = shade(rock, tone)
        kit.loft([(0.0, r, r, x, y), (tall * 0.30, r * 0.62, r * 0.62, x, y),
                  (tall, 0.0, 0.0, x + r * 0.2, y)],
                 [shade(color, 0.86), shade(color, 1.10)], 5, spin=x * 3)
        kit.part()
    return kit.done()


def mine_boulder() -> Mesh:
    """Faceted boulder with gold in its seams."""
    kit = Kit()
    rock, gold = (108, 98, 88), (238, 196, 92)

    def tone(ring, side):
        if (ring, side) in ((0, 5), (1, 4), (1, 6), (2, 5), (1, 1), (2, 7)):
            return gold
        return shade(rock, (0.86, 1.0, 1.12, 1.2)[ring] * (1.0 if side % 2 else 0.93))

    kit.loft([(0.0, 0.38, 0.35), (0.16, 0.40, 0.37, 0.01, 0.0),
              (0.34, 0.33, 0.31, -0.01, 0.01), (0.52, 0.21, 0.20, 0.02, 0.0),
              (0.62, 0.09, 0.09, 0.03, 0.0)], tone, 8, top=shade(rock, 1.32))
    kit.part()
    for x, y, r in ((-0.40, -0.34, 0.07), (0.41, -0.32, 0.055), (0.38, 0.37, 0.065)):
        kit.loft([(0.0, r, r, x, y), (r * 1.3, r * 0.5, r * 0.5, x, y)],
                 [shade(rock, 0.95)], 5, top=shade(rock, 1.2))
    return kit.done()


def hanging_cage() -> Mesh:
    """Gibbet cage: real bars, a skull inside, chain up to the ceiling line."""
    kit = Kit()
    n, r = 8, 0.23
    for z0, z1 in ((0.10, 0.16), (0.80, 0.86)):
        kit.loft([(z0, r), (z1, r)], [IRON], n)
    # Floor plate, and its underside: the cage hangs above the ground.
    ring = [(r * math.cos(TAU * (i + 0.5) / n), r * math.sin(TAU * (i + 0.5) / n))
            for i in range(n)]
    kit.face([(x, y, 0.16) for x, y in ring], IRON_DARK)
    kit.face([(x, y, 0.10) for x, y in ring[::-1]], shade(IRON_DARK, 0.7))
    kit.part()
    for i in range(n):
        x, y = ring[i][0] * 0.95, ring[i][1] * 0.95
        b = 0.016
        kit.at(x, y, TAU * (i + 0.5) / n)
        kit.box(-b, b, -b, b, 0.16, 0.80, IRON_LIGHT, "nswe")
    kit.at().part()
    kit.loft([(0.86, r), (0.98, 0.05)], [IRON], n, top=IRON_LIGHT)
    kit.part()
    kit.box(-0.014, 0.014, -0.014, 0.014, 0.98, 1.36, IRON_LIGHT, "nswe")
    kit.part()
    kit.skull(0.0, 0.0, 0.165, 0.17)
    return kit.done()


def flaming_brazier() -> Mesh:
    kit = Kit()
    kit.loft([(0.0, 0.34), (0.12, 0.34), (0.16, 0.18)], [STONE, STONE_LIGHT], 4)
    kit.loft([(0.16, 0.18), (0.42, 0.13)], [STONE], 4)
    kit.part()
    kit.loft([(0.42, 0.13), (0.50, 0.26), (0.60, 0.29)], [GOLD, IRON], 8)
    ring = [(math.cos(TAU * (i + 0.5) / 8), math.sin(TAU * (i + 0.5) / 8))
            for i in range(8)]
    for i in range(8):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 8]
        kit.face(((ax * 0.23, ay * 0.23, 0.58), (ax * 0.29, ay * 0.29, 0.60),
                  (bx * 0.29, by * 0.29, 0.60), (bx * 0.23, by * 0.23, 0.58)), IRON_LIGHT)
    kit.part()
    kit.face([(x * 0.23, y * 0.23, 0.58) for x, y in ring], (176, 62, 30), 0.6)
    kit.part()
    for x, y, r, tall in ((0.0, 0.02, 0.085, 0.34), (-0.12, -0.05, 0.055, 0.22),
                          (0.12, -0.06, 0.055, 0.25), (0.03, -0.14, 0.045, 0.16)):
        kit.flame(x, y, 0.585, r, tall)
        kit.part()
    return kit.done()


def ritual_banner() -> Mesh:
    """Cloth on a gilded rod; drawn from both sides."""
    kit = Kit()
    rows = ("yggggggggy", "grrrrrrrrg", "grrwwwwrrg", "grwwwwwwrg", "grwkwwkwrg",
            "grwwwwwwrg", "grrwkkwrrg", "grrwwwwrrg", "grrrrrrrrg", "grdrrrrdrg",
            "grrdrrdrrg", "grrrddrrrg", "yggg..gggy", ".yy....yy.")
    pal = {"r": (138, 34, 38), "d": (100, 24, 30), "g": GOLD, "y": GOLD_LIGHT,
           "w": BONE, "k": (44, 18, 22)}
    x0, x1, z0, z1 = -0.29, 0.29, 0.20, 1.14
    kit.front(rows, pal, x0, x1, -0.012, z0, z1)
    back = ["".join("d" if c in "rwkd" else c for c in row[::-1]) for row in rows]
    kit.plate(back, pal, (x1, 0.012, z0), (x0 - x1, 0, 0), (0, 0, z1 - z0))
    kit.part()
    kit.box(-0.36, 0.36, -0.025, 0.025, 1.14, 1.19, GOLD, "tnswe")
    kit.part()
    # Two poles carry the rod.
    for x in (-0.40, 0.36):
        kit.box(x, x + 0.04, -0.025, 0.025, 0.0, 1.24, WOOD_DARK, "nswe")
        kit.loft([(1.24, 0.035, 0.035, x + 0.02, 0.0), (1.34, 0.0, 0.0, x + 0.02, 0.0)],
                 [GOLD_LIGHT], 4)
    return kit.done()


# --- boss rooms ---------------------------------------------------------------------

def goo_nest() -> Mesh:
    kit = Kit()
    goo, light = (74, 128, 52), (150, 204, 92)
    n = 12
    # Slime pool: rim ring and body share their vertices.
    kit.loft([(0.0, 0.44), (0.07, 0.40), (0.10, 0.30)], [shade(goo, 0.75), goo], n)
    ring = [(0.30 * math.cos(TAU * (i + 0.5) / n), 0.30 * math.sin(TAU * (i + 0.5) / n), 0.10)
            for i in range(n)]
    for i in range(0, n, 2):
        kit.face(((0.0, 0.0, 0.10), ring[i], ring[i + 1], ring[(i + 2) % n]),
                 shade(goo, 1.15 if i % 4 else 1.06), 0.2)
    kit.part()
    for x, y, r in ((0.0, 0.05, 0.10), (-0.15, -0.08, 0.075), (0.14, -0.09, 0.08),
                    (0.0, -0.20, 0.05), (-0.13, 0.17, 0.055), (0.17, 0.14, 0.06)):
        kit.loft([(0.102, r * 0.8, r * 0.8, x, y), (0.102 + r, r, r, x, y),
                  (0.102 + r * 1.9, r * 0.45, r * 0.45, x, y)],
                 [shade(light, 0.8), light], 6, top=(214, 244, 160), glow=0.35)
        kit.part()
    for i in range(8):
        a = TAU * (i + 0.25) / 8
        kit.at(0.485 * math.cos(a), 0.485 * math.sin(a), a)
        kit.box(-0.035, 0.035, -0.07, 0.07, 0.0, 0.10 + 0.05 * (i % 3), STONE_DARK,
                "tnswe", top=STONE)
    kit.at()
    return kit.done()


def _gate(stone, light, iron, picture, colors, glow=()) -> Kit:
    """Arch with a portcullis picture; free standing, drawn from both sides."""
    kit = Kit()
    front, back, z = -0.14, 0.10, 0.62
    for x0, x1, inner in ((-0.5, -0.32, "e"), (0.32, 0.5, "w")):
        rows = ("ab", "jj", "ba", "jj", "ab")
        pal = {"a": stone, "b": light, "j": shade(stone, 0.55)}
        kit.front(rows, pal, x0, x1, front, 0.0, z)
        kit.plate(rows, pal, (x1, back, 0.0), (x0 - x1, 0, 0), (0, 0, z))
        kit.box(x0, x1, front, back, 0.0, z, stone, "we")
        kit.part()
    kit.front(picture, colors, -0.32, 0.32, -0.02, 0.0, z, glow)
    kit.plate([row[::-1] for row in picture], colors, (0.32, 0.02, 0.0), (-0.64, 0, 0),
              (0, 0, z), glow)
    kit.part()
    kit.front(("bbbabbbb", "ajaajaaj"), {"a": stone, "b": light, "j": shade(stone, 0.6)},
              -0.5, 0.5, front, z, z + 0.16)
    kit.box(-0.5, 0.5, front, back, z, z + 0.16, stone, "swe")
    kit.deck(-0.5, 0.5, front, back, z + 0.16, light, [(-0.34, 0.34, front, back)])
    kit.box(-0.34, 0.34, front, back, z + 0.16, z + 0.26, stone, "tnswe", top=light)
    kit.part()
    return kit


def sewer_exit() -> Mesh:
    rows = ("i.i.i.i.i.i", "iiiiiiiiiii", "i.i.i.i.i.i", "i.i.yyy.i.i", "i.iyiyiyi.i",
            "i.i.yyy.i.i", "i.i.i.i.i.i", "iiiiiiiiiii", "i.i.i.i.i.i", "w.i.i.i.i.w")
    return _gate((104, 102, 88), (146, 142, 122), IRON, rows,
                 {"i": IRON_LIGHT, "y": GOLD_LIGHT, "w": (84, 108, 56)}).done()


def _plinth(kit, s, z, stone, light, holes) -> None:
    kit.box(-s, s, -s, s, 0.0, z, stone, "nswe")
    kit.deck(-s, s, -s, s, z, light, holes)
    kit.part()


def pylon_conduit() -> Mesh:
    kit = Kit()
    spots = ((-0.24, -0.24), (0.24, -0.24), (-0.24, 0.24), (0.24, 0.24))
    t = 0.045
    _plinth(kit, 0.36, 0.07, STONE_DARK, STONE,
            [(-0.11, 0.11, -0.11, 0.11)] + [(x - t, x + t, y - t, y + t) for x, y in spots])
    for x, y in spots:
        kit.box(x - t, x + t, y - t, y + t, 0.07, 0.24, IRON, "nswe")
        kit.gem(x, y, 0.24, t * 1.5, 0.15, (120, 206, 236))
        kit.part()
    kit.loft([(0.07, 0.17), (0.18, 0.17), (0.25, 0.11)], [GOLD, GOLD_LIGHT], 8)
    kit.part()
    kit.gem(0.0, 0.0, 0.25, 0.115, 0.28, (170, 232, 250), 6)
    return kit.done()


def summoning_pedestal() -> Mesh:
    kit = Kit()
    stone, light = (134, 122, 118), (170, 156, 146)
    corners = ((-0.28, -0.28), (0.28, -0.28), (-0.28, 0.28), (0.28, 0.28))
    t = 0.065
    _plinth(kit, 0.38, 0.12, stone, light,
            [(-0.17, 0.17, -0.17, 0.17)] + [(x - t, x + t, y - t, y + t) for x, y in corners])
    for x, y in corners:
        kit.box(x - t, x + t, y - t, y + t, 0.12, 0.30, shade(stone, 0.82), "tnswe",
                top=light)
        kit.part()
    # Column with a violet rune on each side.
    picture = (".rr.", "r..r", ".rr.", "..r.", ".rr.")
    rows = [row.replace(".", "s") for row in picture]
    pal = {"s": stone, "r": (190, 110, 236)}
    c = 0.17
    for angle in range(4):
        kit.at(0.0, 0.0, angle * math.pi / 2)
        kit.front(rows, pal, -c, c, -c, 0.12, 0.54, ("r",))
    kit.at().part()
    kit.loft([(0.54, c * math.sqrt(2)), (0.60, 0.40), (0.68, 0.40)], [shade(stone, 0.8), light], 4)
    s = 0.40 / math.sqrt(2)
    kit.deck(-s, s, -s, s, 0.68, shade(light, 1.08), [(-0.05, 0.05, -0.05, 0.05)])
    kit.part()
    kit.gem(0.0, 0.0, 0.68, 0.11, 0.30, (206, 130, 246), 6)
    return kit.done()


def yog_shrine() -> Mesh:
    kit = Kit()
    stone, light, red = (120, 100, 94), (158, 136, 124), (122, 42, 46)
    spots = ((-0.33, -0.33), (0.33, -0.33), (-0.33, 0.33), (0.33, 0.33))
    t = 0.055
    _plinth(kit, 0.44, 0.09, stone, light,
            [(-0.24, 0.24, -0.24, 0.24)] + [(x - t, x + t, y - t, y + t) for x, y in spots])
    for x, y in spots:
        kit.box(x - t, x + t, y - t, y + t, 0.09, 0.56, red, "nswe")
        kit.loft([(0.56, t * math.sqrt(2), t * math.sqrt(2), x, y),
                  (0.62, t * 1.9, t * 1.9, x, y), (0.80, 0.0, 0.0, x, y)],
                 [shade(red, 0.8), (168, 62, 58)], 4)
        kit.part()
    # Altar block: the god's eye on every side.
    rows = ("ssssssss", "sswwwwss", "swwkrwws", "sswwwwss", "ssssssss")
    pal = {"s": stone, "w": BONE, "k": (30, 10, 14), "r": (232, 70, 40)}
    a = 0.24
    for turn in range(4):
        kit.at(0.0, 0.0, turn * math.pi / 2)
        kit.front(rows, pal, -a, a, -a, 0.09, 0.36, ("r",))
    kit.at()
    kit.deck(-a, a, -a, a, 0.36, light, [(-0.13, 0.13, -0.117, 0.117)])
    kit.part()
    kit.skull(0.0, 0.0, 0.36, 0.26, eyes=(236, 74, 40), glow=("o",))
    return kit.done()


def candle_cluster() -> Mesh:
    kit = Kit()
    kit.loft([(0.0, 0.24), (0.06, 0.22), (0.11, 0.045), (0.46, 0.035)],
             [GOLD, GOLD_LIGHT, GOLD], 6)
    kit.part()
    # Cross arms: the second one leaves out the hub of the first.
    b = 0.028
    kit.box(-0.30, 0.30, -b, b, 0.46, 0.51, GOLD, "nwe")
    kit.box(-0.30, -b, -b, b, 0.46, 0.51, GOLD, "s")
    kit.box(b, 0.30, -b, b, 0.46, 0.51, GOLD, "s")
    kit.deck(-0.30, 0.30, -b, b, 0.51, GOLD_LIGHT,
             [(-0.30, -0.244, -b, b), (0.244, 0.30, -b, b), (-b, b, -b, b)])
    kit.box(-b, b, b, 0.24, 0.46, 0.51, GOLD, "tswe")
    kit.part()
    wax = (226, 214, 184)
    for x, y, z, tall in ((-0.272, 0.0, 0.51, 0.13), (0.272, 0.0, 0.51, 0.10),
                          (0.0, 0.0, 0.51, 0.18), (0.0, 0.212, 0.51, 0.12)):
        c = b
        kit.box(x - c, x + c, y - c, y + c, z, z + tall, wax, "nswet")
        kit.flame(x, y, z + tall + 0.002, 0.036, 0.13)
        kit.part()
    return kit.done()
