"""Glowing cracks and burnt-down fires on the floor, as smooth low-poly shapes.

Everything lies on the ordinary stones of the region: ``crack`` is one seamless
band (char, embers, hot core, embers, char), ``hearth`` a patch of soot and ash
with real coals and charred beams on it.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

from game.render3d.detail_kit import ball
from game.render3d.geometry import Face, Mesh, mix, shade

CHAR, SOOT, ASH = (34, 24, 24), (46, 38, 36), (104, 96, 90)
EMBER, HOT, WHITE = (214, 78, 32), (252, 158, 58), (255, 214, 124)
_LOW = 0.022                        # just above what counts as the ground

#: Middle line of each crack (x, y, half width) and where its branches leave.
_CRACKS = (
    (((-0.40, -0.30, 0.004), (-0.27, -0.18, 0.030), (-0.13, -0.13, 0.042), (0.02, 0.00, 0.050), (0.13, 0.05, 0.040),
      (0.24, 0.20, 0.030), (0.40, 0.29, 0.004)), ((2, (0.02, -0.27), (0.05, -0.38)), (4, (0.29, 0.00), (0.40, -0.02)))),
    (((-0.42, 0.24, 0.004), (-0.28, 0.21, 0.028), (-0.16, 0.10, 0.040), (0.00, 0.06, 0.046), (0.10, -0.07, 0.048),
      (0.25, -0.11, 0.032), (0.41, -0.24, 0.004)), ((3, (0.05, 0.22), (0.00, 0.36)), (4, (0.05, -0.22), (0.10, -0.36)))),
    (((-0.20, -0.42, 0.004), (-0.17, -0.26, 0.028), (-0.05, -0.14, 0.042), (-0.07, 0.02, 0.050), (0.06, 0.13, 0.042),
      (0.07, 0.27, 0.028), (0.18, 0.41, 0.004)), ((2, (0.12, -0.18), (0.27, -0.13)), (3, (-0.23, 0.08), (-0.36, 0.05)))),
)


def _sides(line) -> list[tuple[float, float]]:
    out = []
    for i in range(len(line)):
        a, b = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        size = math.hypot(dx, dy) or 1.0
        out.append((-dy / size, dx / size))
    return out


def _band(mesh: Mesh, line, edges, colors, glows, z: float) -> None:
    """Strips side by side along a line: ``edges`` are shares of its width."""
    start, count = len(mesh.vertices), len(edges)
    for (x, y, half), (nx, ny) in zip(line, _sides(line)):
        mesh.vertices += [(x + nx * half * e, y + ny * half * e, z) for e in edges]
    for i in range(len(line) - 1):
        heat = min(line[i][2], line[i + 1][2]) / 0.05
        for k in range(count - 1):
            a = start + i * count + k
            color = colors[k] if not glows[k] else mix(shade(colors[k], 0.62), colors[k], 0.25 + 0.75 * heat)
            mesh.faces.append(Face((a + 1, a, a + count, a + count + 1), color, glows[k] * (0.4 + 0.6 * heat)))


def crack(pattern: int) -> Mesh:
    """The stones have torn open and it glows from below."""
    line, branches = _CRACKS[pattern % len(_CRACKS)]
    mesh = Mesh()
    for start, middle, end in branches:
        x, y, half = line[start]
        _band(mesh, ((x, y, half * 0.7), (*middle, 0.024), (*end, 0.003)), (-1.9, -0.8, 0.8, 1.9),
              (CHAR, EMBER, CHAR), (0.0, 0.5, 0.0), _LOW)
    _band(mesh, line, (-1.75, -1.0, -0.38, 0.38, 1.0, 1.75), (CHAR, EMBER, HOT, shade(EMBER, 0.88), CHAR),
          (0.0, 0.5, 0.85, 0.45, 0.0), _LOW + 0.004)
    return mesh


def _patch(mesh: Mesh, rng, x: float, y: float, rx: float, ry: float, color, z: float, sides: int = 9) -> None:
    """An uneven flat stain."""
    start = len(mesh.vertices)
    for i in range(sides):
        a, r = math.tau * i / sides, rng.uniform(0.82, 1.12)
        mesh.vertices.append((x + math.cos(a) * rx * r, y + math.sin(a) * ry * r, z))
    mesh.faces.append(Face(tuple(range(start, start + sides)), color))


def _coal(mesh: Mesh, rng, x: float, y: float, size: float, heat: float) -> None:
    """One lump: black below, and as hot on top as ``heat`` (0 to 1) says."""
    turn, flat = rng.uniform(0, math.tau), rng.uniform(0.55, 0.8)
    lump = ball((0.0, 0.0, 0.0), size, CHAR, ry=size * rng.uniform(0.7, 0.95), rz=size * flat, segments=5, rings=3)
    out = []
    for i, face in enumerate(lump.faces):
        height = sum(lump.vertices[k][2] for k in face.indices) / len(face.indices) / (size * flat)
        if height < -0.5:
            continue                                    # it lies on that side
        warm = max(0.0, min(1.0, heat * (0.75 + 0.5 * height) + rng.uniform(-0.15, 0.15)))
        color = mix(CHAR, EMBER, min(1.0, warm * 1.6)) if warm < 0.6 else mix(EMBER, HOT, (warm - 0.6) * 2.4)
        out.append(Face(face.indices, shade(color, 0.92 + 0.08 * (i % 3)), 0.75 * warm if warm > 0.2 else 0.0))
    ca, sa = math.cos(turn), math.sin(turn)
    verts = [(x + vx * ca - vy * sa, y + vx * sa + vy * ca, _LOW + size * flat * 0.55 + vz) for vx, vy, vz in lump.vertices]
    mesh.add(Mesh(verts, out))


def _beam(mesh: Mesh, rng, a, b, half: float, heat: float) -> None:
    """A charred beam that still glows where it broke."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    size = math.hypot(dx, dy)
    nx, ny = -dy / size * half, dx / size * half
    rows = []
    for share, wide in ((0.0, 0.55), (0.14, 1.0), (0.5, 0.92), (0.86, 1.0), (1.0, 0.5)):
        x, y = a[0] + dx * share, a[1] + dy * share
        rows.append([(x - nx * wide, y - ny * wide, _LOW), (x - nx * wide * 0.7, y - ny * wide * 0.7, _LOW + half * 1.5 * wide),
                     (x + nx * wide * 0.7, y + ny * wide * 0.7, _LOW + half * 1.5 * wide), (x + nx * wide, y + ny * wide, _LOW)])
    start = len(mesh.vertices)
    mesh.vertices += [p for row in rows for p in row]
    for i in range(4):
        warm = heat if i in (0, 3) else heat * 0.35
        for k, tone in enumerate((0.85, 1.25, 1.0)):
            q = start + i * 4 + k
            color = mix(shade((44, 32, 28), tone), EMBER, warm * rng.uniform(0.5, 1.0))
            mesh.faces.append(Face((q, q + 4, q + 5, q + 1), color, warm * 0.6))
    mesh.faces.append(Face((start + 3, start + 2, start + 1, start), mix(EMBER, HOT, heat), heat * 0.8))
    q = start + 16
    mesh.faces.append(Face((q, q + 1, q + 2, q + 3), mix(EMBER, HOT, heat), heat * 0.8))


#: soot patches (x, y, rx, ry), coals (x, y, size, heat), beams (from, to, half, heat)
_HEARTHS = (
    ((( -0.22, 0.20, .13, .10), (0.20, 0.26, .12, .09), (0.02, -0.04, .15, .11), (0.24, -0.24, .11, .09)),
     ((-.24, .21, .055, .8), (-.16, .16, .035, .3), (.20, .27, .050, .6), (.00, -.03, .060, .9), (.08, -.08, .040, .4),
      (.25, -.23, .050, .7), (-.28, -.24, .035, .2)), ()),
    (((0.0, 0.02, .34, .27),), ((0, .03, .085, 1.0), (.11, .06, .065, .8), (-.10, .07, .060, .7), (.03, -.10, .065, .8),
                                (-.12, -.06, .050, .4), (.14, -.05, .050, .5), (.02, .15, .045, .3), (-.24, -.22, .030, .2)), ()),
    (((0.0, 0.0, .36, .31), ), tuple((math.cos(i * .79) * .26, math.sin(i * .79) * .22, .042 + .012 * (i % 2), (.8, .2, .5, .1)[i % 4])
                                     for i in range(8)), ()),
    (((0.0, 0.0, .33, .26),), ((.02, .02, .055, .9), (-.08, -.03, .040, .6), (.20, -.22, .032, .3)),
     (((-.36, .24), (.30, -.20), .040, .55), ((-.30, -.22), (.34, .20), .036, .40))),
    (((-0.04, 0.04, .37, .22), (.16, -.14, .16, .10)), ((-.05, .06, .045, .5), (.14, -.12, .035, .7), (.26, .16, .028, .2)),
     (((-.26, .02), (-.02, .16), .030, .15),)),
    (((-0.20, 0.20, .19, .16), (.18, -.18, .19, .16)), ((-.20, .21, .065, 1.), (-.12, .15, .045, .6), (-.27, .13, .040, .4),
                                                        (.18, -.17, .065, .9), (.26, -.12, .045, .5), (.10, -.24, .042, .4)), ()),
    (((-0.24, 0.24, .14, .09), (.10, .06, .19, .12), (-.20, -.24, .12, .08)), ((.10, .07, .050, .45), (-.23, .24, .030, .05),
                                                                              (-.20, -.23, .032, .1)), ()),
)


def hearth(pattern: int, stone) -> Mesh:
    """What is left of burnt furniture; ``stone`` is the colour of the floor."""
    pattern %= len(_HEARTHS)
    patches, coals, beams = _HEARTHS[pattern]
    rng, mesh = random.Random(f"hearth {pattern}"), Mesh()
    cold = pattern == len(_HEARTHS) - 1
    for x, y, rx, ry in patches:
        _patch(mesh, rng, x, y, rx, ry, mix(SOOT, stone, 0.35), _LOW - 0.001)
        _patch(mesh, rng, x, y, rx * 0.66, ry * 0.66, mix(ASH, stone, 0.25) if cold else CHAR, _LOW + 0.002, 7)
    for a, b, half, heat in beams:
        _beam(mesh, rng, a, b, half, heat)
    for x, y, size, heat in coals:
        _coal(mesh, rng, x, y, size, heat)
    for _ in range(6):                                  # flakes of ash around it
        a, r = rng.uniform(0, math.tau), rng.uniform(0.20, 0.42)
        _patch(mesh, rng, math.cos(a) * r, math.sin(a) * r * 0.9, 0.020, 0.014, mix(ASH, stone, 0.2), _LOW + 0.001, 4)
    return mesh


COUNT = len(_HEARTHS)


@lru_cache(maxsize=256)
def on_tile(kind: str, pattern: int, turn: int, stone) -> Mesh:
    """A fire place, mirrored and turned (0 to 7) so that few look alike."""
    mesh = crack(pattern) if kind == "crack" else hearth(pattern, stone)
    out = mesh.rotated_z(turn % 4 * math.pi / 2)
    if turn >= 4:                                       # a mirrored face runs the other way
        flipped = [Face(tuple(reversed(face.indices)), face.color, face.glow) for face in out.faces]
        out = Mesh([(-x, y, z) for x, y, z in out.vertices], flipped)
    return out


__all__ = ["COUNT", "crack", "hearth", "on_tile"]
