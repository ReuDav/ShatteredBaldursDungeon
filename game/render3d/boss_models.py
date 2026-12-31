"""Tengu, Yog-Dzewa and the six fists after their SPD sprites, and their props.

All of them are hollow shells made with :class:`Kit`: no undersides, no faces
between touching parts and nothing stuck into anything else.  Everything looks
at -Y.  Each piece comes in three variants; a creature carries its variant in
its accent colour (``VARIANTS``), so saves and registries need no extra names.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

from game.bosses.yog_dzewa import LOOKS
from game.core.tengu_fight import OUTFITS
from game.render3d.geometry import Mesh, shade
from game.render3d.scenery_kit import Kit

TAU = math.tau

#: Accent colours that pick the variant of a creature.
VARIANTS = {"tengu": OUTFITS, "yog": LOOKS["yog"],
            **{f"fist_{kind}": looks for kind, looks in LOOKS.items() if kind != "yog"}}


def variant_of(kind: str, accent) -> int:
    table = VARIANTS[kind]
    return table.index(tuple(accent)) if accent and tuple(accent) in table else 0


def _block(kit: Kit, x0, x1, y0, y1, z0, z1, color, cut=0.05, sides="tnwes", top=None,
           foot=0.0, tint=None) -> None:
    """A box with chamfered upright edges and a sloped rim round its top.

    ``sides`` names what is visible; the corners go with their two sides.
    """
    def ring(inset, z):
        a, b, c, d = x0 + inset, x1 - inset, y0 + inset, y1 - inset
        k = max(0.0, cut - inset * 0.4)
        return ((a + k, c, z), (b - k, c, z), (b, c + k, z), (b, d - k, z),
                (b - k, d, z), (a + k, d, z), (a, d - k, z), (a, c + k, z))
    rings = [ring(-foot, z0), ring(0.0, z1 - cut), ring(cut * 0.8, z1)]
    names = ("n", "ne", "e", "es", "s", "sw", "w", "wn")
    tones = (1.0, 0.92, 0.84, 0.80, 0.78, 0.85, 0.92, 0.97)
    for level in range(2):
        for i in range(8):
            if not all(char in sides for char in names[i]):
                continue
            j = (i + 1) % 8
            tone = tones[i] * (1.0 if level == 0 else 1.10)
            paint = tint(i, level) if tint else color
            kit.face((rings[level][i], rings[level][j],
                      rings[level + 1][j], rings[level + 1][i]), shade(paint, tone))
    if "t" in sides:
        kit.face(rings[2], top or shade(color, 1.14))


def _limb(kit: Kit, points, radii, colors, sides: int = 6, end=None, glow: float = 0.0) -> None:
    """Bent tube through ``points``; every segment has its own colour."""
    from game.render3d.detail_kit import tube
    mesh = tube(points, radii, (100, 100, 100), sides=sides, caps=False)
    for number, face in enumerate(mesh.faces):
        color = colors[min(len(colors) - 1, number // sides)]
        corners = [mesh.vertices[i] for i in face.indices]
        kit.face(corners, shade(color, 0.86 + 0.14 * math.cos(TAU * (number % sides) / sides)),
                 glow)
    if end is not None:
        kit.face([mesh.vertices[i] for i in range(len(mesh.vertices) - sides,
                                                  len(mesh.vertices))], end, glow)


# ---------------------------------------------------------------------------
# Tengu
# ---------------------------------------------------------------------------
MASK = (
    ".wwwwwww.",
    "wwwwwwwww",
    "wTTTTTTTw",
    "wTTTTTTTw",
    "wwwwTwwww",
    "gwwwTwwwg",
    "gwwwTwwwg",
    ".gwwTwwg.",
    "..ggwgg..",
)


@lru_cache(maxsize=8)
def tengu(variant: int = 0) -> Mesh:
    """Black hood, bone mask with the black T, grey gi, white shin guards."""
    sash = VARIANTS["tengu"][variant]
    gi = ((104, 104, 108), (92, 98, 108), (112, 106, 98))[variant]
    black, soot, skin = (30, 28, 32), (46, 43, 48), (206, 160, 126)
    white = ((222, 232, 232), (232, 226, 208), (206, 214, 226))[variant]
    kit = Kit()
    for side in (-1, 1):                # a wide, springy stance
        x = side * 0.17
        kit.box(x - 0.065, x + 0.065, -0.15, 0.08, 0.0, 0.07, black, "tnwes",
                top=shade(black, 1.5))
        kit.part()
        kit.loft([(0.07, 0.052, 0.052, x, 0.0), (0.16, 0.066, 0.066, x, 0.0),
                  (0.25, 0.060, 0.060, x * 0.97, -0.01)],
                 [white, shade(white, 0.88)], 6)
        kit.part()
        kit.loft([(0.25, 0.082, 0.084, x * 0.97, -0.01), (0.36, 0.094, 0.098, x * 0.82, -0.02),
                  (0.48, 0.078, 0.092, x * 0.50, 0.0)], [soot, black], 6)
        kit.part()
    # Tunic with crossed lapels, sash and its hanging ends.
    kit.loft([(0.48, 0.175, 0.125), (0.56, 0.165, 0.118)], [sash], 8)
    kit.part()
    kit.loft([(0.56, 0.170, 0.122), (0.70, 0.205, 0.138), (0.82, 0.200, 0.126),
              (0.90, 0.110, 0.090)],
             lambda ring, side: shade(gi, 0.72) if ring < 2 and side in (5, 6) and
             (side == 5) == (ring == 0) else shade(gi, 0.94 + 0.08 * ring), 8)
    kit.part()
    cloth = shade(gi, 1.18)
    kit.plate(("aba", "aba", "abb", "bab", "aba"), {"a": cloth, "b": shade(cloth, 0.86)},
              (-0.085, -0.150, 0.20), (0.17, 0, 0), (0, 0.022, 0.29))
    kit.part()
    kit.plate(("aba", "bba", "aba"), {"a": cloth, "b": shade(cloth, 0.86)},
              (0.085, 0.160, 0.24), (-0.17, 0, 0), (0, -0.022, 0.25))
    kit.part()
    for side, length in ((-1, 0.18), (1, 0.13)):     # sash ends at his back
        kit.plate(("a", "b", "a"), {"a": sash, "b": shade(sash, 0.78)},
                  (side * 0.10 + 0.03, 0.185, 0.50 - length), (-0.06, 0, 0),
                  (0, -0.04, length))
        kit.part()
    # Sleeves hang a little forward; the wrists are bound.
    for side in (-1, 1):
        points = [(side * 0.225, 0.0, 0.845), (side * 0.275, -0.02, 0.70),
                  (side * 0.262, -0.10, 0.575)]
        _limb(kit, points, (0.060, 0.062, 0.050), [soot, black])
        kit.loft([(0.845, 0.060, 0.060, side * 0.225, 0.0),
                  (0.885, 0.030, 0.034, side * 0.215, 0.0)], [shade(soot, 1.2)], 6,
                 top=shade(soot, 1.3), spin=0.0)
        kit.part()
        _limb(kit, [(side * 0.262, -0.104, 0.570), (side * 0.254, -0.148, 0.525)],
              (0.044, 0.040), [white])
        kit.part()
        _limb(kit, [(side * 0.253, -0.152, 0.520), (side * 0.249, -0.200, 0.488)],
              (0.043, 0.034), [skin], end=shade(skin, 1.05))
        kit.part()
    # The star he is about to throw: flat, four blades, in the right hand.
    hx, hy, hz = 0.249, -0.262, 0.488
    metal = (196, 204, 214)
    for turn in range(4):
        a = turn * TAU / 4 + 0.4
        tip = (hx, hy + math.cos(a) * 0.115, hz + math.sin(a) * 0.115)
        left, right = ((hx, hy + math.cos(a + o) * 0.045, hz + math.sin(a + o) * 0.045)
                       for o in (TAU / 8, -TAU / 8))
        for shift, order in ((0.006, 1), (-0.006, -1)):
            corners = [(x + shift, y, z) for x, y, z in (right, tip, left, (hx, hy, hz))]
            kit.face(corners[::order], shade(metal, 1.0 if turn % 2 else 0.82))
    kit.part()
    # Hood: open in front, where the mask closes it.
    kit.loft([(0.905, 0.100, 0.095, 0.0, 0.01), (0.96, 0.158, 0.150, 0.0, 0.015),
              (1.10, 0.180, 0.172, 0.0, 0.02), (1.22, 0.150, 0.146, 0.0, 0.03),
              (1.29, 0.060, 0.062, 0.0, 0.05)],
             lambda ring, side: None if side in (6, 7, 8) and 0 < ring < 3
             else (soot if (ring + side) % 3 else black), 10, top=shade(soot, 1.15), spin=0.0)
    kit.part()
    colors = {"w": white, "T": (14, 13, 16), "g": shade(white, 0.74)}
    rows = MASK
    if variant == 1:                    # a crack runs down from the brow
        rows = (".wwwwgww.", "wwwwwgwww", *MASK[2:4], "wwwwTwgww", "gwwwTwgwg", *MASK[6:])
    elif variant == 2:                  # tear marks of a veteran
        rows = (*MASK[:4], "wgwwTwwgw", "ggwwTwwgg", "ggwwTwwgg", *MASK[7:])
    # The mask bends: a flat middle and two cheeks that meet it edge to edge.
    left, middle, right = ([row[a:b] for row in rows] for a, b in ((0, 2), (2, 7), (7, 9)))
    z0, tall = 0.925, 0.31
    kit.plate(middle, colors, (-0.095, -0.182, z0), (0.19, 0, 0), (0, 0, tall))
    kit.plate(left, colors, (-0.150, -0.118, z0), (0.055, -0.064, 0), (0, 0, tall))
    kit.plate(right, colors, (0.095, -0.182, z0), (0.055, 0.064, 0), (0, 0, tall))
    kit.part()
    if variant != 1:                    # knot and ribbons of the mask
        for side in (-1, 1):
            kit.plate(("a", "b"), {"a": sash, "b": shade(sash, 0.75)},
                      (side * 0.05 + 0.02, 0.255, 0.90), (-0.04, 0, 0),
                      (side * -0.02, -0.045, 0.16))
        kit.part()
    if variant == 1:                    # a sheathed blade across the back
        for shift, color in ((0.0, (58, 40, 34)), (0.62, sash)):
            a = (0.20 - shift * 0.55, 0.205, 0.44 + shift * 0.80)
            length = 0.60 if shift == 0.0 else 0.16
            b = (a[0] - 0.55 * length, 0.205, a[2] + 0.80 * length)
            _limb(kit, (a, b), (0.022, 0.022), [color], sides=4, end=shade(color, 1.2))
            kit.part()
    return kit.done()


@lru_cache(maxsize=1)
def mask_item() -> Mesh:
    """The mask he wears, larger: a hollow bent shell with its two ribbons."""
    white, sash = (222, 232, 232), VARIANTS["tengu"][0]
    colors = {"w": white, "T": (14, 13, 16), "g": shade(white, 0.74)}
    inside = {"w": (92, 82, 76), "T": (14, 13, 16), "g": (78, 70, 66)}
    kit, z0, tall, thick = Kit(), 0.03, 0.50, 0.028
    rows = MASK
    # Front corners from left to right; the back is the same line, set inward.
    front = ((-0.225, 0.045), (-0.135, -0.060), (0.135, -0.060), (0.225, 0.045))
    back = tuple((x * 0.93, y + thick) for x, y in front)
    for (a, b), (c, d), (first, last) in zip(zip(front, front[1:]), zip(back, back[1:]),
                                              ((0, 2), (2, 7), (7, 9))):
        cut = [row[first:last] for row in rows]
        kit.plate(cut, colors, (*a, z0), (b[0] - a[0], b[1] - a[1], 0), (0, 0, tall))
        kit.plate([row[::-1] for row in cut], inside, (*d, z0),
                  (c[0] - d[0], c[1] - d[1], 0), (0, 0, tall))
    rim = shade(white, 0.62)
    row = tall / len(rows)
    low, high = z0 + row, z0 + tall - row       # the four corners are cut away
    for (x, y), (u, v), side in ((front[0], back[0], 1), (front[3], back[3], -1)):
        corners = [(x, y, low), (x, y, high), (u, v, high), (u, v, low)]
        kit.face(corners[::side], rim)
    top = z0 + tall
    kit.face([(*front[1], top), (*front[2], top), (*back[2], top), (*back[1], top)],
             shade(white, 1.08))
    kit.part()
    for side in (-1, 1):                        # ribbons lie beside it
        for turn in (1, -1):
            x = side * 0.205
            start = (x - turn * 0.022, 0.085 - turn * 0.003, 0.30)
            kit.plate(("a", "b", "a"), {"a": sash, "b": shade(sash, 0.75)}, start,
                      (turn * 0.044, 0, 0), (side * 0.07, 0.03, -0.27))
        kit.part()
    return kit.done()


# ---------------------------------------------------------------------------
# Yog-Dzewa: the white eye in its red roots
# ---------------------------------------------------------------------------
@lru_cache(maxsize=8)
def yog(variant: int = 0) -> Mesh:
    """One eye in four colours: only the iris differs, so it can change in a fight."""
    iris = VARIANTS["yog"][variant]
    white, blood, flesh = (238, 236, 236), (206, 18, 18), (128, 14, 18)
    rng = random.Random(41)
    kit = Kit()
    sides, radius, cz = 16, 0.74, 0.86
    # Rings run from the pupil (-Y) to the back of the ball.
    marks = (0.0, 9.0, 17.0, 26.0, 33.0, 48.0, 66.0, 86.0, 108.0, 132.0, 156.0, 180.0)
    rings = []
    for mark in marks:
        phi = math.radians(mark)
        flat = 0.985 if mark < 26 else 1.0          # the cornea bulges a little less
        rings.append([(math.sin(phi) * radius * math.cos(TAU * i / sides),
                       -math.cos(phi) * radius * flat,
                       cz + math.sin(phi) * radius * math.sin(TAU * i / sides))
                      for i in range(sides)])
    tones = ((10, 8, 14), (10, 8, 14), shade(iris, 1.35), iris, shade(iris, 0.62))
    for ring in range(len(rings) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            glow = 0.0
            if ring < len(tones):
                color = tones[ring]
                if ring in (2, 3) and i % 2:
                    color = shade(color, 0.82)
                glow = (0.7 if variant == 3 else 0.35) if ring in (2, 3) else 0.0
            else:
                height = math.sin(TAU * (i + 0.5) / sides)
                color = shade(white, 0.92 + 0.08 * height)
                if height < -0.55 or ring > 8:
                    color = (228, 196, 196)
            quad = (rings[ring][j], rings[ring][i], rings[ring + 1][i], rings[ring + 1][j])
            kit.face(quad if ring else quad[1:], color, glow)
    kit.part()

    def on_ball(phi, a, lift=1.012):
        return (math.sin(phi) * radius * lift * math.cos(a), -math.cos(phi) * radius * lift,
                cz + math.sin(phi) * radius * lift * math.sin(a))
    # Thin veins creep from the back towards the iris and fork.
    for index in range(13):
        a = TAU * (index + rng.uniform(-0.25, 0.25)) / 13
        phi, stop = math.radians(150), math.radians(rng.uniform(46, 84))
        wide = 0.05
        while phi > stop:
            nphi, na = phi - math.radians(17), a + rng.uniform(-0.16, 0.16)
            thin = wide * 0.72
            kit.face((on_ball(phi, a + wide), on_ball(phi, a - wide),
                      on_ball(nphi, na - thin), on_ball(nphi, na + thin)),
                     (208, 44, 48) if wide > 0.03 else (222, 110, 112))
            phi, a, wide = nphi, na, thin
    # A spark on the cornea, just in front of it.
    kit.part()
    kit.plate(("aa.", "aaa", ".a."), {"a": (255, 255, 255)}, (-0.24, -0.742, 1.02),
              (0.13, 0, 0), (0, 0.035, 0.12), glow=("a",))
    kit.part()
    # Socket: a torn collar of flesh the ball lies in.
    kit.loft([(0.0, 0.80), (0.16, 0.74), (0.33, 0.585)],
             lambda ring, side: shade(flesh, 0.82 + 0.16 * ((side * 7 + ring * 3) % 4)), 14)
    kit.part()
    # Roots crawl out over the floor and fork.
    count = 11
    for index in range(count):
        a = TAU * (index + rng.uniform(-0.2, 0.2)) / count
        reach = 1.25 if index == 0 else rng.uniform(1.02, 1.24)
        bend = rng.uniform(-0.22, 0.22)
        spots = []
        for t, high in ((0.0, 0.13), (0.4, 0.10), (0.75, 0.05), (1.0, 0.012)):
            r = 0.79 + (reach - 0.79) * t
            spots.append((math.cos(a + bend * t) * r, math.sin(a + bend * t) * r, high))
        spots[-1] = tuple(min(1.0, 1.25 / max(1e-6, math.hypot(*spots[-1][:2]))) * v
                          for v in spots[-1][:2]) + (0.012,)
        _limb(kit, spots, (0.075, 0.056, 0.036, 0.003),
              [blood, shade(blood, 0.86), shade(blood, 0.7)], sides=5)
        kit.part()
    # Feelers rise behind the ball and bend over it.
    for index in range(4):
        a = TAU * (0.06 + 0.38 * (index + 0.5) / 4)
        x, y = math.cos(a) * 0.98, math.sin(a) * 0.98
        tall = rng.uniform(0.85, 1.35)
        _limb(kit, [(x, y, 0.02), (x * 1.08, y * 1.08, tall * 0.55),
                    (x * 0.98, y * 0.98, tall), (x * 0.86, y * 0.86, tall + 0.12)],
              (0.060, 0.042, 0.024, 0.002), [flesh, shade(blood, 0.8), blood], sides=5)
        kit.part()
    return kit.done()


# ---------------------------------------------------------------------------
# The six fists
# ---------------------------------------------------------------------------
FIST_SKIN = {
    "fist_burning": ((248, 176, 36), (214, 92, 26), (150, 40, 18)),
    "fist_soiled": ((128, 84, 34), (92, 56, 22), (52, 30, 16)),
    "fist_rotting": ((164, 176, 128), (124, 150, 74), (62, 78, 32)),
    "fist_rusted": ((132, 130, 132), (98, 96, 100), (42, 40, 44)),
    "fist_bright": ((214, 211, 198), (184, 178, 160), (138, 130, 112)),
    "fist_dark": ((84, 54, 98), (56, 32, 72), (18, 12, 24)),
}
# Back of the hand: folds, cracks or seams of each kind ("x" may shine).
_BACK = {
    "fist_burning": ("aabaaab", "abxaaxa", "aaxxaxa", "abaxxab", "aabxaaa", "bbbabbb"),
    "fist_soiled": ("abaabaa", "aabbaab", "baabaaa", "aabaabb", "abbaaba", "bbbbbbb"),
    "fist_rotting": ("aababba", "axxabaa", "axxbaab", "abaaxab", "baaxxba", "bbabbbb"),
    "fist_rusted": ("aaaxaaa", "abbxbba", "aaaxaaa", "xxxxxxx", "abbxbba", "aaaxaaa"),
    "fist_bright": ("aaaxaaa", "aaxaxaa", "axaaaxa", "aaxaxaa", "aaaxaaa", "bbbbbbb"),
    "fist_dark": ("abaaaba", "aabxbaa", "baxxxab", "aabxbaa", "abaaaba", "bbbbbbb"),
}


@lru_cache(maxsize=32)
def fist(kind: str, variant: int = 0) -> Mesh:
    """A clenched fist on its wrist; knuckles in front, the thumb across them."""
    light, dark, deep = FIST_SKIN[kind]
    mark = VARIANTS[kind][variant]
    hot = kind in ("fist_burning", "fist_bright", "fist_dark")
    rng = random.Random(len(kind) * 31 + variant)
    flip = -1 if variant == 1 else 1        # the second one is the other hand
    kit = Kit()

    def worn(i, level):
        return light if (i * 5 + level * 3 + variant) % 4 else shade(light, 0.90)
    # Palm and the back of the hand, flaring into the stump it slides on.
    _block(kit, -0.44, 0.44, -0.06, 0.42, 0.20, 0.96, light, 0.10, tint=worn)
    kit.plate(_BACK[kind], {"a": light, "b": shade(light, 0.82), "x": mark if hot else deep},
              (0.33, 0.424, 0.24), (-0.66, 0, 0), (0, 0, 0.58), glow=("x",) if hot else ())
    kit.part()
    kit.loft([(0.0, 0.52, 0.42, 0.0, 0.10), (0.08, 0.46, 0.35, 0.0, 0.12),
              (0.20, 0.42, 0.30, 0.0, 0.15)], [deep, dark], 10)
    kit.part()
    # Four fingers folded in front of the palm, a gap of shadow between them.
    for number in range(4):
        x0 = -0.44 + number * 0.222
        x1 = x0 + 0.205
        lift = (0.0, 0.035, 0.02, -0.045)[number if flip > 0 else 3 - number]
        short = variant == 2 and number == 3
        _block(kit, x0, x1, -0.38, -0.062, 0.56, 0.90 + lift, light, 0.055,
               sides="tnwe", tint=worn)
        kit.part()
        if short:                           # this one lost a finger joint
            _block(kit, x0 + 0.02, x1 - 0.02, -0.22, -0.062, 0.34, 0.55, dark, 0.04,
                   sides="nwe", tint=lambda i, level: shade(mark, 0.8) if level else dark)
            kit.face(((x0 + 0.03, -0.215, 0.345), (x0 + 0.03, -0.07, 0.345),
                      (x1 - 0.03, -0.07, 0.345), (x1 - 0.03, -0.215, 0.345)), deep)
        else:
            _block(kit, x0 + 0.01, x1 - 0.01, -0.35, -0.062, 0.24, 0.553, dark, 0.05,
                   sides="nwe", tint=lambda i, level: dark if level == 0 else shade(dark, 0.8))
        kit.part()
    # The thumb lies across the lower joints.
    a, b = (-0.47, 0.16) if flip > 0 else (-0.16, 0.47)
    _block(kit, a, b, -0.50, -0.352, 0.25, 0.44, shade(light, 1.04), 0.05, sides="tnwes")
    kit.part()
    nail = (0.02, 0.12) if flip > 0 else (-0.12, -0.02)
    kit.front(("n",), {"n": mark if hot else shade(light, 1.25)}, nail[0], nail[1],
              -0.503, 0.29, 0.37, glow=("n",) if hot else ())
    kit.part()
    _ORNAMENT[kind](kit, variant, rng, light, dark, mark)
    return kit.done()


def _on_top(variant):
    """Free places on the flat top of the palm, never two in one spot."""
    return ((-0.26, 0.26), (0.0, 0.12), (0.26, 0.28), (-0.10, 0.31), (0.17, 0.06))[
        :4 + (variant == 1)]


def _burning(kit, variant, rng, light, dark, mark):
    for index, (x, y) in enumerate(_on_top(variant)):
        kit.flame(x, y, 0.965, 0.075 + 0.02 * (index % 2),
                  0.30 + 0.12 * ((index + variant) % 3), sides=5)
        kit.part()
    for number in range(4):             # embers glow between the knuckles
        x = -0.34 + number * 0.222
        kit.front(("e",), {"e": mark}, x - 0.05, x + 0.05, -0.384, 0.62, 0.68, glow=("e",))
    kit.part()


def _soiled(kit, variant, rng, light, dark, mark):
    for index, (x, y) in enumerate(_on_top(variant)):
        if (index + variant) % 3 == 2:      # a mushroom among the grass
            kit.loft([(0.965, 0.022, 0.022, x, y), (1.05, 0.018, 0.018, x, y)],
                     [(212, 200, 170)], 5)
            kit.loft([(1.05, 0.065, 0.065, x, y), (1.10, 0.045, 0.045, x, y),
                      (1.125, 0.0, 0.0, x, y)], [(176, 60, 48), (200, 90, 66)], 6)
        else:
            for blade in range(4):
                a = TAU * blade / 4 + index
                bx, by = x + math.cos(a) * 0.028, y + math.sin(a) * 0.028
                tall = rng.uniform(0.16, 0.30)
                tip = (bx + math.cos(a) * 0.07, by + math.sin(a) * 0.07, 0.965 + tall)
                foot = [(bx + math.cos(a + k * TAU / 3) * 0.016,
                         by + math.sin(a + k * TAU / 3) * 0.016, 0.965) for k in range(3)]
                for k in range(3):
                    kit.face((foot[k], foot[(k + 1) % 3], tip),
                             shade((104, 158, 58), 0.8 + 0.15 * k))
        kit.part()
    for side in (-1, 1):                # roots creep out from under it
        for index in range(2):
            y = 0.02 + index * 0.24
            _limb(kit, [(side * 0.53, y, 0.03), (side * 0.63, y + 0.05, 0.05),
                        (side * 0.74, y - 0.02 + 0.10 * index, 0.008)],
                  (0.030, 0.024, 0.002), [dark, shade(dark, 0.8)], sides=4)
            kit.part()


def _rotting(kit, variant, rng, light, dark, mark):
    for index, (x, y) in enumerate(_on_top(variant)):
        size = 0.05 + 0.022 * ((index + variant) % 3)
        kit.loft([(0.965, size, size, x, y), (0.965 + size * 0.8, size * 0.72, size * 0.72, x, y)],
                 [shade(mark, 0.9)], 6, top=(222, 226, 132))
        kit.part()
    bone = (222, 214, 186)              # bare bone on two knuckles
    for number in ((0, 2), (1, 3), (1, 2))[variant]:
        x = -0.34 + number * 0.222
        kit.front(("bbb", "bdb"), {"b": bone, "d": shade(bone, 0.7)}, x - 0.055, x + 0.055,
                  -0.384, 0.60, 0.78)
    kit.part()
    for side in (-1, 1):                # slime drips down the sides
        kit.plate(("aaa", "a.a", "a.."), {"a": (150, 190, 70)},
                  (side * 0.444, 0.28 if side < 0 else 0.10, 0.52),
                  (0, side * 0.18, 0), (0, 0, 0.26))
    kit.part()


def _rusted(kit, variant, rng, light, dark, mark):
    # Iron plates over the knuckles, bolted down; the top carries spikes.
    for number in range(4):
        x = -0.34 + number * 0.222
        kit.front(("pppp", "pbbp", "pppp"), {"p": mark, "b": shade(light, 1.3)},
                  x - 0.075, x + 0.075, -0.386, 0.60, 0.80)
    kit.part()
    for index, (x, y) in enumerate(_on_top(variant)[:3 + (variant == 1)]):
        if variant == 2:
            kit.box(x - 0.055, x + 0.055, y - 0.055, y + 0.055, 0.965, 1.02, mark,
                    top=shade(light, 1.2))
        else:
            kit.loft([(0.965, 0.055, 0.055, x, y), (1.17 + 0.04 * (index % 2), 0.0, 0.0, x, y)],
                     [shade(light, 1.15) if variant else mark], 4)
        kit.part()
    # A riveted band round the wrist, a finger's width off the skin.
    kit.loft([(0.085, 0.478, 0.366, 0.0, 0.12), (0.165, 0.446, 0.330, 0.0, 0.14)],
             lambda ring, side: mark if side % 2 else shade(mark, 0.78), 10)
    kit.part()


def _bright(kit, variant, rng, light, dark, mark):
    # A halo of light floats over it.
    points, z, r0, r1 = 12, 1.16, 0.30, 0.38
    for i in range(points):
        a, b = TAU * i / points, TAU * (i + 1) / points
        inner = (math.cos(a) * r0, 0.18 + math.sin(a) * r0, z), \
            (math.cos(b) * r0, 0.18 + math.sin(b) * r0, z)
        outer = (math.cos(a) * r1, 0.18 + math.sin(a) * r1, z), \
            (math.cos(b) * r1, 0.18 + math.sin(b) * r1, z)
        kit.face((inner[0], outer[0], outer[1], inner[1]), mark, 1.0)
        kit.face((inner[1], outer[1], outer[0], inner[0]), mark, 1.0)
    kit.part()
    for index, (x, y) in enumerate(_on_top(variant)[:3]):
        kit.gem(x, y, 0.968, 0.04, 0.13 if variant != 1 else 0.10, mark, glow=1.0)
        kit.part()


def _dark(kit, variant, rng, light, dark, mark):
    for index, (x, y) in enumerate(_on_top(variant)):      # tongues of shadow
        lean = 0.05 * (1 if index % 2 else -1)
        kit.loft([(0.965, 0.070, 0.070, x, y), (1.08, 0.055, 0.055, x + lean, y),
                  (1.26 + 0.06 * (index % 3), 0.0, 0.0, x - lean, y + 0.05)],
                 [shade(dark, 0.8), shade(light, 0.9)], 5)
        kit.part()
    for number in ((0, 1, 2, 3), (1, 2), (0, 3))[variant]:  # eyes on the knuckles
        x = -0.34 + number * 0.222
        kit.front((".ee.", "eppe", ".ee."), {"e": mark, "p": (10, 6, 14)},
                  x - 0.06, x + 0.06, -0.385, 0.65, 0.77, glow=("e",))
    kit.part()


_ORNAMENT = {"fist_burning": _burning, "fist_soiled": _soiled, "fist_rotting": _rotting,
             "fist_rusted": _rusted, "fist_bright": _bright, "fist_dark": _dark}


# ---------------------------------------------------------------------------
# Tengu's tools
# ---------------------------------------------------------------------------
IRON, WOOD, ROPE = (92, 94, 102), (112, 78, 46), (176, 150, 104)


@lru_cache(maxsize=8)
def bomb(variant: int = 0) -> Mesh:
    """Iron ball, bamboo tube or clay pot, each with a fuse (never lit here)."""
    kit = Kit()
    if variant == 0:
        body = (46, 46, 54)
        kit.loft([(0.0, 0.07), (0.05, 0.135), (0.14, 0.16), (0.22, 0.13), (0.27, 0.05)],
                 [shade(body, 0.8), body, shade(body, 1.25), shade(body, 1.6)], 8,
                 top=(120, 96, 60))
    elif variant == 1:
        green = (124, 140, 74)
        kit.loft([(0.0, 0.10), (0.07, 0.115), (0.08, 0.10), (0.17, 0.10), (0.18, 0.115),
                  (0.27, 0.10)], [green, shade(green, 0.7), shade(green, 1.1),
                                  shade(green, 0.7), green], 7, top=ROPE)
    else:
        clay = (170, 92, 58)
        kit.loft([(0.0, 0.08), (0.10, 0.155), (0.19, 0.125), (0.23, 0.07), (0.27, 0.085)],
                 [clay, shade(clay, 1.12), (222, 206, 172), shade(clay, 0.8)], 8,
                 top=(54, 40, 34))
    kit.part()
    _limb(kit, [(0.0, 0.0, 0.272), (0.02, 0.0, 0.33), (0.055, 0.0, 0.37)],
          (0.012, 0.011, 0.009), [ROPE], sides=4, end=(255, 196, 84))
    return kit.done()


@lru_cache(maxsize=8)
def dart_trap(variant: int = 0) -> Mesh:
    """Tengu's poison trap: an eight-sided iron plate with needle slits around a
    vial of venom.  Two dozen lie at once, so it stays lighter than the forged
    traps of the other floors."""
    kit, iron, well = Kit(), (84, 90, 94), (30, 36, 36)
    venom, bright = (62, 186, 78), (176, 255, 150)
    kit.loft([(0.0, 0.380), (0.050, 0.335), (0.036, 0.270)],
             lambda ring, side: shade(iron, (0.96, 0.70)[ring] + 0.07 * (side % 2)), 8, top=well)
    kit.part()
    count = (4, 3, 5)[variant]
    for index in range(count):
        a = TAU * index / count + (0.0, 0.5, 0.26)[variant]
        ca, sa = math.cos(a), math.sin(a)
        near, far, half = (0.105, 0.235, 0.024) if variant < 2 else (0.150, 0.225, 0.018)

        def at(r, side, z):
            return ca * r - sa * side, sa * r + ca * side, z
        # A slit with the needle's wet tip in it: two slopes that meet on top.
        tip, foot = at(far, 0.0, 0.040), at(near, 0.0, 0.054)
        kit.face((at(near, -half, 0.038), tip, foot), venom, 0.45)
        kit.face((foot, tip, at(near, half, 0.038)), shade(venom, 0.72), 0.35)
        kit.part()
    wide, high = (0.075, 0.062, 0.095)[variant], (0.085, 0.105, 0.070)[variant]
    kit.loft([(0.037, wide), (high * 0.72, wide * 0.80), (high, 0.0)],
             lambda ring, side: shade(bright if ring else venom, 0.86 + 0.14 * (side % 2)), 6 if variant != 1 else 5, glow=0.8)
    return kit.done()


@lru_cache(maxsize=8)
def crystal(variant: int = 0) -> Mesh:
    """Lightning crystal in an iron foot; a relative of DM-300's."""
    blue = ((150, 222, 255), (166, 230, 255), (140, 214, 255))[variant]
    kit = Kit()
    prongs = 3 + variant
    kit.loft([(0.0, 0.20), (0.05, 0.17)], [IRON], 8)
    kit.deck(-0.12, 0.12, -0.12, 0.12, 0.05, shade(IRON, 1.2))
    kit.part()
    for index in range(prongs):
        a = TAU * index / prongs + 0.3
        _limb(kit, [(math.cos(a) * 0.185, math.sin(a) * 0.185, 0.055),
                    (math.cos(a) * 0.21, math.sin(a) * 0.21, 0.17),
                    (math.cos(a) * 0.15, math.sin(a) * 0.15, 0.27)],
              (0.022, 0.018, 0.003), [shade(IRON, 0.9), shade(IRON, 1.2)], sides=4)
        kit.part()
    kit.loft([(0.055, 0.04), (0.24, 0.105), (0.40, 0.085), (0.60, 0.0)],
             lambda ring, side: shade(blue, (0.62, 0.86, 1.12)[ring] + 0.08 * (side % 2)),
             (6, 4, 5)[variant], glow=0.8)
    kit.part()
    return kit.done()


@lru_cache(maxsize=8)
def gate(variant: int = 0) -> Mesh:
    """What bolts Tengu's cell: a grate, planks and chains, or spear shafts."""
    kit = Kit()
    if variant == 0:
        for index in range(6):
            x = -0.40 + index * 0.16
            for z0, z1 in ((0.0, 0.34), (0.40, 0.80), (0.86, 1.20)):
                kit.box(x - 0.022, x + 0.022, -0.022, 0.022, z0, z1, IRON, "nwes")
        kit.part()
        for z in (0.34, 0.80):
            kit.box(-0.48, 0.48, -0.035, 0.035, z, z + 0.06, shade(IRON, 1.15), "tbnswe")
            kit.part()
    elif variant == 1:
        rows = ("aabaaab", "bbbbbbb", "abaaaba")
        for index, z in enumerate((0.06, 0.40, 0.74)):
            tilt = (0.05, -0.04, 0.03)[index]
            colors = {"a": WOOD, "b": shade(WOOD, 0.74)}
            for y, sign in ((-0.04, 1), (0.04, -1)):
                kit.plate(rows, colors, (-0.48 * sign, y, z - tilt * sign * 0.5),
                          (0.96 * sign, 0, tilt * sign), (0, 0, 0.26))
            kit.part()
        for x in (-0.25, 0.25):
            kit.plate(("i", ".") * 6, {"i": shade(IRON, 1.3)}, (x - 0.03, -0.055, 0.05),
                      (0.06, 0, 0), (0, 0, 1.0))
            kit.plate(("i", ".") * 6, {"i": shade(IRON, 1.1)}, (x + 0.03, 0.055, 0.05),
                      (-0.06, 0, 0), (0, 0, 1.0))
        kit.part()
    else:
        for index in range(5):
            x = -0.38 + index * 0.19
            kit.loft([(0.0, 0.028, 0.028, x, 0.0), (0.96, 0.024, 0.024, x, 0.0)],
                     [shade(WOOD, 0.9 + 0.1 * (index % 2))], 5)
            kit.loft([(0.96, 0.045, 0.02, x, 0.0), (1.18, 0.0, 0.0, x, 0.0)],
                     [(184, 190, 200)], 4)
            kit.part()
        for z in (0.30, 0.68):
            kit.box(-0.47, 0.47, -0.062, -0.032, z, z + 0.05, ROPE, "tnswe")
            kit.part()
    return kit.done()


# --- furniture of the broken prison and of his hall ---------------------------
@lru_cache(maxsize=8)
def torn_bars(variant: int = 0) -> Mesh:
    """Cell bars the blast tore out: bent, broken off, or a leaning panel."""
    kit = Kit()
    stone = (120, 112, 92)
    kit.box(-0.42, 0.42, -0.11, 0.11, 0.0, 0.12, stone, "nwes")
    spots = [(-0.32 + i * 0.16, 0.0) for i in range(5)]
    kit.deck(-0.42, 0.42, -0.11, 0.11, 0.12, shade(stone, 1.15),
             [(x - 0.024, x + 0.024, -0.024, 0.024) for x, _y in spots])
    kit.part()
    for index, (x, _y) in enumerate(spots):
        tall = ((0.95, 0.62, 0.28, 0.70, 1.02), (0.30, 0.85, 0.92, 0.46, 0.20),
                (1.05, 0.98, 0.52, 0.24, 0.36))[variant][index]
        out = ((0.0, -0.16, -0.10, 0.14, 0.0), (-0.08, 0.0, 0.12, -0.18, 0.06),
               (0.04, 0.0, -0.20, 0.10, -0.14))[variant][index]
        _limb(kit, [(x, 0.0, 0.12), (x, out * 0.25, 0.12 + (tall - 0.12) * 0.6),
                    (x + out * 0.2, out, tall)], (0.024, 0.024, 0.021),
              [IRON, shade(IRON, 1.15)], sides=4, end=(196, 130, 82))
        kit.part()
    return kit.done()


@lru_cache(maxsize=8)
def rack(variant: int = 0) -> Mesh:
    """Weapon stand, straw target or training post."""
    kit = Kit()
    if variant == 0:
        for x in (-0.38, 0.38):
            kit.box(x - 0.04, x + 0.04, -0.14, 0.14, 0.0, 0.06, WOOD, "tnwes")
            kit.box(x - 0.035, x + 0.035, 0.03, 0.10, 0.06, 0.92, WOOD, "tnwes")
            kit.part()
        for z in (0.34, 0.72):
            kit.box(-0.345, 0.345, 0.045, 0.085, z, z + 0.05, shade(WOOD, 1.15), "tbns")
            kit.part()
        for index, x in enumerate((-0.24, -0.08, 0.08, 0.24)):
            steel = shade((186, 194, 204), 1.0 - 0.08 * (index % 2))
            kit.loft([(0.10, 0.020, 0.020, x, 0.018), (0.28, 0.020, 0.020, x, 0.018)],
                     [(70, 34, 34)], 5, bottom=(50, 26, 26))
            kit.loft([(0.28, 0.026, 0.012, x, 0.018), (0.90, 0.020, 0.010, x, 0.018),
                      (1.00, 0.0, 0.0, x, 0.018)], [steel, shade(steel, 1.15)], 4)
            kit.part()
    elif variant == 1:
        straw = (206, 172, 96)
        for x in (-0.24, 0.24):
            kit.box(x - 0.035, x + 0.035, 0.06, 0.13, 0.0, 0.40, WOOD, "nwes")
        kit.part()
        rows = ("..aaaa..", ".arrrra.", "arwwwwra", "arwrrwra", "arwrrwra", "arwwwwra",
                ".arrrra.", "..aaaa..")
        colors = {"a": straw, "r": (176, 44, 40), "w": (228, 220, 200)}
        kit.front(rows, colors, -0.36, 0.36, -0.03, 0.40, 1.12)
        kit.plate([row.replace("r", "a").replace("w", "b") for row in rows],
                  {"a": straw, "b": shade(straw, 0.8)}, (0.36, 0.055, 0.40), (-0.72, 0, 0),
                  (0, 0, 0.72))
        kit.part()
        for x, z in ((-0.06, 0.80), (0.12, 0.62)):       # two stars stuck in it
            kit.front(("s.s", ".s.", "s.s"), {"s": (190, 198, 208)}, x - 0.05, x + 0.05,
                      -0.036, z, z + 0.10)
        kit.part()
    else:
        kit.box(-0.22, 0.22, -0.22, 0.22, 0.0, 0.08, (120, 112, 92), "nwes")
        kit.deck(-0.22, 0.22, -0.22, 0.22, 0.08, (142, 132, 108), [(-0.07, 0.07, -0.07, 0.07)])
        kit.part()
        for z0, z1, color in ((0.08, 0.42, WOOD), (0.42, 0.62, ROPE), (0.62, 0.92, WOOD),
                              (0.92, 1.04, ROPE), (1.04, 1.16, WOOD)):
            kit.loft([(z0, 0.085), (z1, 0.085)], [color], 7,
                     top=shade(WOOD, 1.3) if z1 > 1.1 else None)
        kit.part()
        for angle, z in ((0.0, 0.70), (2.2, 0.98), (4.2, 0.50)):
            ca, sa = math.cos(angle - math.pi / 2), math.sin(angle - math.pi / 2)
            _limb(kit, [(ca * 0.088, sa * 0.088, z), (ca * 0.36, sa * 0.36, z + 0.02)],
                  (0.028, 0.022), [shade(WOOD, 1.2)], sides=5, end=shade(WOOD, 1.5))
            kit.part()
    return kit.done()


@lru_cache(maxsize=8)
def junk(variant: int = 0) -> Mesh:
    """Broken crate, splintered bunk or a heap of shackles and bones."""
    kit = Kit()
    if variant == 0:
        rows = ("bbbbbb", "baabab", "baab.b", "ba.b..", "bbb...")
        colors = {"a": WOOD, "b": shade(WOOD, 0.72)}
        kit.front(rows, colors, -0.30, 0.30, -0.26, 0.0, 0.50)
        kit.plate(rows, colors, (0.30, 0.30, 0.0), (-0.60, 0, 0), (0, 0, 0.50))
        kit.plate(rows, colors, (0.30, -0.26, 0.0), (0, 0.56, 0), (0, 0, 0.50))
        kit.plate([row[::-1] for row in rows], colors, (-0.30, 0.30, 0.0), (0, -0.56, 0),
                  (0, 0, 0.50))
        kit.deck(-0.29, 0.29, -0.25, 0.29, 0.03, shade(ROPE, 0.8))
        kit.part()
    elif variant == 1:
        for x, y in ((-0.40, -0.18), (-0.40, 0.18), (0.36, 0.18)):
            kit.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.0, 0.26, WOOD, "nwes")
        kit.part()
        rows = ("aabaaaab", "bbbbbb.b", "aaabaa..", "bbbbb...")
        kit.plate(rows, {"a": WOOD, "b": shade(WOOD, 0.76)}, (-0.46, -0.24, 0.26),
                  (0.92, 0, -0.10), (0, 0.48, 0))
        kit.plate(rows, {"a": shade(WOOD, 0.5), "b": shade(WOOD, 0.4)}, (-0.46, 0.24, 0.255),
                  (0.92, 0, -0.10), (0, -0.48, 0))
        kit.part()
        kit.plate(("cc", "cd", "cc"), {"c": (132, 124, 108), "d": (110, 60, 50)},
                  (-0.44, -0.20, 0.285), (0.40, 0, -0.043), (0, 0.40, 0))
        kit.part()
    else:
        kit.loft([(0.0, 0.36, 0.30), (0.07, 0.26, 0.20), (0.11, 0.12, 0.10)],
                 lambda ring, side: shade((124, 112, 90), 0.85 + 0.1 * (side % 3)), 9,
                 top=(136, 124, 100))
        kit.part()
        kit.at(0.02, 0.0, 0.5)
        kit.skull(0.0, 0.0, 0.112, 0.17, back=True)
        kit.at()
        kit.part()
        for x, y, turn in ((-0.38, -0.14, 0.4), (0.40, 0.10, -0.6), (0.32, -0.30, 1.4)):
            kit.at(x, y, turn)
            kit.box(-0.09, 0.09, -0.014, 0.014, 0.0, 0.028, (212, 202, 172), "tnswe")
            kit.at()
        kit.part()
        for index in range(4):
            kit.box(-0.30 + index * 0.075, -0.26 + index * 0.075, -0.37, -0.34, 0.0, 0.03,
                    shade(IRON, 1.0 + 0.2 * (index % 2)), "tnswe")
        kit.part()
    return kit.done()


# --- halls of Yog-Dzewa -------------------------------------------------------
@lru_cache(maxsize=8)
def halls_spire(variant: int = 0) -> Mesh:
    """Growths of the last hall: ribs, a stalk with an eye, a flesh pillar."""
    kit = Kit()
    rock, red, bone = (92, 58, 56), (168, 32, 34), (206, 192, 162)
    if variant == 0:
        kit.loft([(0.0, 0.40), (0.10, 0.30)], [rock], 8, top=shade(rock, 1.2))
        kit.part()
        for index in range(5):
            a = TAU * index / 5 + 0.3
            ca, sa = math.cos(a), math.sin(a)
            _limb(kit, [(ca * 0.22, sa * 0.22, 0.102), (ca * 0.36, sa * 0.36, 0.55),
                        (ca * 0.28, sa * 0.28, 1.0), (ca * 0.08, sa * 0.08, 1.26)],
                  (0.045, 0.040, 0.030, 0.003), [shade(bone, 0.8), bone, shade(bone, 1.1)],
                  sides=5)
            kit.part()
        kit.gem(0.0, 0.0, 0.102, 0.10, 0.34, (226, 60, 44), sides=5, glow=0.8)
    elif variant == 1:
        kit.loft([(0.0, 0.34), (0.08, 0.20), (0.50, 0.10, 0.10, 0.05, 0.0),
                  (0.86, 0.12, 0.12, 0.0, 0.0)],
                 lambda ring, side: shade(red, 0.62 + 0.10 * ((side + ring) % 3)), 8)
        kit.part()
        sides, r, cz = 10, 0.23, 1.05
        rings = [[(math.sin(p) * r * math.cos(TAU * i / sides), -math.cos(p) * r,
                   cz + math.sin(p) * r * math.sin(TAU * i / sides)) for i in range(sides)]
                 for p in (math.radians(v) for v in (0, 22, 44, 80, 118, 180))]
        paints = ((12, 8, 14), (150, 74, 30), (236, 230, 228), (228, 204, 202), (206, 120, 118))
        for ring in range(5):
            for i in range(sides):
                j = (i + 1) % sides
                kit.face((rings[ring][j], rings[ring][i], rings[ring + 1][i],
                          rings[ring + 1][j])[0 if ring else 1:], paints[ring],
                         0.4 if ring == 1 else 0.0)
        kit.part()
    else:
        kit.loft([(0.0, 0.36), (0.22, 0.24), (0.55, 0.28), (0.95, 0.20), (1.30, 0.27)],
                 lambda ring, side: shade(rock if (side + ring) % 3 else red,
                                          0.85 + 0.12 * (side % 2)), 9, top=shade(red, 0.8))
        kit.part()
        for a, z, out in ((-1.57, 0.60, 0.272), (0.6, 0.40, 0.268), (2.6, 0.78, 0.245)):
            kit.at(0.0, 0.0, a + math.pi / 2)
            kit.front((".ww.", "wbbw", ".ww."), {"w": (232, 214, 190), "b": (190, 40, 30)},
                      -0.08, 0.08, -out, z, z + 0.12, glow=("b",))
            kit.at()
        kit.part()
    return kit.done()


PROPS = {f"{name}_{variant + 1}": (make, variant)
         for name, make in (("tengu_bars", torn_bars), ("tengu_rack", rack),
                            ("tengu_junk", junk), ("halls_spire", halls_spire))
         for variant in range(3)}


def prop(key: str) -> Mesh:
    make, variant = PROPS[key]
    return make(variant)


# --- registry entries: ``(colour, accent) -> Mesh`` -------------------------
def build_tengu(_color, accent=None) -> Mesh:
    # The creature animations expect a man who looks at +Y.
    return tengu(variant_of("tengu", accent)).rotated_z(math.pi)


def build_yog(_color, accent=None) -> Mesh:
    return yog(variant_of("yog", accent))


def fist_builder(kind: str):
    return lambda _color, accent=None: fist(kind, variant_of(kind, accent))
