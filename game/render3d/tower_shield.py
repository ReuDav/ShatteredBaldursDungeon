"""The large shield: a tall, square-cornered board bowed around its bearer.

Built like the kite shield (see ``kite_shield``): ``board`` stands around its
own middle, facing -Y, and serves the ground, the icon and the hero's arm.
Plain it is planks and steel bands around an oval boss, the first upgrade nails
a pale cross with five bosses on it, the last carries a golden griffin on purple.
"""

from __future__ import annotations

import math
from functools import lru_cache

from game.render3d.detail_kit import ball, glowing, spike, tube
from game.render3d.geometry import Mesh, shade
from game.render3d.kite_shield import _face_of, _normals

#: level -> field, frame, fittings, stone.
_PAINT = {
    0: ((132, 98, 58), (146, 148, 156), (108, 110, 118), None),
    1: ((126, 74, 40), (92, 84, 76), (208, 202, 188), None),
    2: ((30, 112, 84), (236, 186, 72), (255, 218, 110), (60, 232, 122)),
    3: ((104, 48, 168), (236, 184, 66), (255, 220, 112), (196, 96, 255)),
}
_LIGHT, _GOLD, _DEEP, _COPPER = (255, 226, 128), (238, 186, 66), (182, 126, 38), (236, 140, 54)
_WOOD, _LEATHER = (112, 80, 50), (82, 54, 34)
_WIDE, _TALL = 0.190, 0.320                 # half the width and the height
_BAR = 0.182                                # where the two cross bars lie
_BOW, _THICK = 0.070, 0.024


def _front(u: float, v: float, out: float = 0.0):
    """A point on the bowed face, ``out`` in front of it."""
    return u, _BOW * ((u / _WIDE) ** 2 - 1.0) - out, v


def _patch(mesh: Mesh, spots, color, lift: float = 0.010, high: float = 0.004) -> None:
    """A flat piece of the emblem, a little higher in its middle."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(spots, [*spots[1:], spots[0]]))
    spots = list(spots) if area > 0 else list(reversed(spots))
    middle = _front(sum(p[0] for p in spots) / len(spots), sum(p[1] for p in spots) / len(spots), lift + high)
    for a, b in zip(spots, [*spots[1:], spots[0]]):
        slope = 1.0 + 0.9 * (b[0] - a[0] + a[1] - b[1])     # lit from the upper left
        _face_of(mesh, [_front(*a, lift), _front(*b, lift), middle], shade(color, max(0.82, min(1.16, slope))))


def _bar(mesh: Mesh, spots, half: float, high: float, color) -> None:
    """A raised, bevelled strip along a line on the board."""
    rows = []
    for (u, v), (nu, nv) in zip(spots, _normals(spots)):
        rows.append([_front(u + nu * w, v + nv * w, out)
                     for w, out in ((half, 0.007), (half * 0.62, high), (-half * 0.62, high), (-half, 0.007))])
    for one, two in zip(rows, rows[1:]):
        for k, tone in enumerate((1.12, 1.0, 0.80)):
            _face_of(mesh, [one[k], one[k + 1], two[k + 1], two[k]], shade(color, tone))


def _stroke(mesh: Mesh, spots, widths, color, lift: float = 0.014, glow: float = 0.0) -> None:
    """A fine ridge drawn on the emblem."""
    rows = [(_front(u + nu * w, v + nv * w, lift), _front(u, v, lift + w * 0.8), _front(u - nu * w, v - nv * w, lift))
            for (u, v), (nu, nv), w in zip(spots, _normals(spots), widths)]
    for (l0, m0, r0), (l1, m1, r1) in zip(rows, rows[1:]):
        _face_of(mesh, [l0, m0, m1, l1], shade(color, 1.10), glow)
        _face_of(mesh, [m0, r0, r1, m1], shade(color, 0.84), glow)


def _across(v: float, steps: int = 8) -> list:
    return [(_WIDE * (1 - 2 * i / steps), v) for i in range(steps + 1)]


def _body(mesh: Mesh, field, frame, wooden: bool) -> None:
    wide, tall = _WIDE - 0.016, _TALL - 0.016            # the frame covers the rest
    for columns, rows, behind in ((12, 16, False), (6, 4, True)):
        for i in range(columns):
            for j in range(rows):
                w, t = (_WIDE, _TALL) if behind else (wide, tall)
                u0, u1 = (w * (2 * (i + k) / columns - 1) for k in (0, 1))
                v0, v1 = (t * (2 * (j + k) / rows - 1) for k in (0, 1))
                corners = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                if behind:
                    _face_of(mesh, [_front(u, v, -_THICK) for u, v in reversed(corners)],
                             shade(_WOOD, 0.95 if i % 2 else 0.80))
                else:
                    tone = 1.04 - 0.16 * (u0 + u1) / 2 / _WIDE
                    if wooden:                              # the grain runs up and down
                        tone *= (1.0, 0.86, 1.08, 0.94, 0.82, 1.03, 0.90)[(i * 3 + j // 4 * 2) % 7]
                    _face_of(mesh, [_front(u, v) for u, v in corners], shade(field, tone))
    edge = _across(_TALL) + [(-_WIDE, _TALL * (1 - i / 3)) for i in range(1, 7)]
    edge += [(-u, -v) for u, v in edge[1:-1]]
    for a, b in zip(edge, [*edge[1:], edge[0]]):        # the narrow side all around
        _face_of(mesh, [_front(*a, 0.007), _front(*a, -_THICK), _front(*b, -_THICK), _front(*b, 0.007)],
                 shade(frame, 0.72))


def _rivets(mesh: Mesh, spots, color, r: float = 0.0062, lift: float = 0.019) -> None:
    for u, v in spots:
        mesh.add(ball(_front(u, v, lift), r, color, segments=5, rings=3))


def _boss(mesh: Mesh, u: float, v: float, r: float, color, metal, tall: float = 1.0) -> None:
    """A round or oval dome on its ring."""
    for size, deep, paint, lift in ((r * 1.45, 0.014, metal, 0.010), (r, r * 0.85, color, 0.016)):
        mesh.add(ball(_front(u, v, lift), size, paint, ry=deep, rz=size * tall, segments=8, rings=5))


def _upright(u: float, low: float = -_TALL, high: float = _TALL, steps: int = 16) -> list:
    return [(u, low + (high - low) * i / steps) for i in range(steps + 1)]


def _frame(mesh: Mesh, color, fittings, half: float = 0.015) -> None:
    inset = 0.013
    for sign in (-1, 1):
        _bar(mesh, _upright(sign * (_WIDE - inset)), half, 0.018, color)
        _bar(mesh, _across(sign * (_TALL - inset), 12), half, 0.019, color)
        for su in (-1, 1):                              # iron corners
            mesh.add(ball(_front(su * (_WIDE - inset), sign * (_TALL - inset), 0.014), 0.021, fittings, ry=0.012,
                          segments=6, rings=4))


def _plain(mesh: Mesh, steel, dark) -> None:
    _frame(mesh, steel, dark, 0.013)
    for v in (-0.160, 0.0, 0.160):
        _bar(mesh, _across(v, 12), 0.0095, 0.015, steel)
        _rivets(mesh, [(u, v) for u in (-0.085, 0.085)], dark)
    _rivets(mesh, [(side * (_WIDE - 0.013), v) for side in (-1, 1) for v in (-0.240, -0.080, 0.080, 0.240)], dark)
    _rivets(mesh, [(u, side * (_TALL - 0.013)) for side in (-1, 1) for u in (-0.095, 0.0, 0.095)], dark, lift=0.021)
    _boss(mesh, 0.0, 0.0, 0.040, (214, 132, 62), steel, 1.55)
    _stroke(mesh, [(0.038, 0.0), (0.0, 0.0), (-0.038, 0.0)], (0.004, 0.005, 0.004), (74, 44, 28), 0.050)


def _cross(mesh: Mesh, iron, pale) -> None:
    _frame(mesh, iron, shade(iron, 0.8), 0.013)
    dark, brass = shade(iron, 0.7), (190, 134, 62)
    for v in (-0.160, 0.160):
        _bar(mesh, _across(v, 12), 0.0065, 0.013, pale)
    _bar(mesh, _across(0.0, 12), 0.0140, 0.016, pale)
    _bar(mesh, _upright(0.0, -0.296, 0.296), 0.0200, 0.018, pale)
    _rivets(mesh, [(0.0, side * v) for side in (-1, 1) for v in (0.090, 0.115, 0.210, 0.240, 0.270)], dark, 0.0055, 0.020)
    _rivets(mesh, [(side * u, 0.0) for side in (-1, 1) for u in (0.075, 0.155)], dark, 0.0055, 0.018)
    _rivets(mesh, [(su * 0.100, v) for su in (-1, 1) for v in (-0.235, -0.080, 0.080, 0.235)], dark, 0.0065, 0.005)
    for u, v in ((0.0, 0.160), (0.0, -0.160), (0.115, 0.0), (-0.115, 0.0)):
        _boss(mesh, u, v, 0.0215, brass, pale)
    _boss(mesh, 0.0, 0.0, 0.040, (168, 172, 160), pale)


def _fields(mesh: Mesh, color, fittings, last: bool) -> None:
    """Three fields in a golden frame, studs in the upper and the lower one."""
    _frame(mesh, color, fittings)
    iron = shade(color, 0.60)
    for sign in (-1, 1):
        _bar(mesh, _across(sign * _BAR, 12), 0.013, 0.017, color)
        _rivets(mesh, [(u, sign * _BAR) for u in (-0.120, -0.060, 0.0, 0.060, 0.120)], iron)
        _rivets(mesh, [(sign * (_WIDE - 0.013), v) for v in (-0.245, -0.105, 0.0, 0.105, 0.245)], iron)
        for u in (-0.092, 0.0, 0.092):
            mesh.add(ball(_front(u, sign * 0.250, 0.006), 0.0140, fittings, segments=6, rings=4))
            if last:
                mesh.add(glowing(ball(_front(u, sign * 0.250, 0.018), 0.0062, (112, 238, 255), segments=5, rings=3), 0.9))
        if last:                                        # the corners end in short horns
            for su in (-1, 1):
                u, v = su * (_WIDE - 0.013), sign * (_TALL - 0.013)
                mesh.add(spike(_front(u, v, 0.004), _front(u + su * 0.030, v + sign * 0.040, 0.008), 0.013, fittings, sides=5))


def _stone(mesh: Mesh, u: float, v: float, r: float, color, metal) -> None:
    mesh.add(ball(_front(u, v, 0.012), r * 1.4, metal, ry=r * 0.8, segments=8, rings=4))
    mesh.add(glowing(ball(_front(u, v, 0.012 + r * 0.5), r, color, segments=8, rings=4), 0.7))
    mesh.add(glowing(ball(_front(u - r * 0.3, v + r * 0.4, 0.012 + r * 1.3), r * 0.24, (255, 255, 255),
                          segments=5, rings=3), 1.0))


def _star(mesh: Mesh, color, points: int, reach: float) -> None:
    for i in range(points):
        a = math.tau * i / points + math.pi / 2
        length = reach if i % 2 == 0 else reach * 0.62
        c, s = math.cos(a), math.sin(a)
        for side, tone in ((-1, 1.10), (1, 0.78)):      # each ray has a light and a dark slope
            _patch(mesh, [(0.0, 0.0), (c * reach * 0.24 - side * s * 0.020, s * reach * 0.24 + side * c * 0.020),
                          (c * length, s * length)], shade(color, tone), 0.010, 0.002)


def _griffin(mesh: Mesh) -> None:
    """A griffin's head looking to the left, in four shades of gold."""
    for tip, a, b, paint in (
            ((0.118, 0.020), (0.074, 0.052), (0.080, 0.000), _COPPER), ((0.126, -0.032), (0.078, 0.010), (0.088, -0.040), _DEEP),
            ((0.130, -0.082), (0.084, -0.030), (0.094, -0.086), _COPPER), ((0.138, -0.140), (0.092, -0.076), (0.082, -0.120), _DEEP),
            ((0.100, -0.158), (0.096, -0.112), (0.056, -0.116), _COPPER), ((0.062, -0.150), (0.074, -0.112), (0.030, -0.114), _DEEP),
            ((0.026, -0.162), (0.046, -0.112), (0.000, -0.114), _COPPER), ((-0.016, -0.152), (0.014, -0.112), (-0.032, -0.112), _DEEP),
            ((-0.062, -0.160), (-0.016, -0.112), (-0.056, -0.108), _COPPER), ((-0.108, -0.146), (-0.044, -0.116), (-0.056, -0.080), _DEEP),
            ((-0.090, -0.100), (-0.050, -0.092), (-0.042, -0.050), _COPPER), ((-0.070, -0.060), (-0.040, -0.062), (-0.026, -0.022), _DEEP)):
        _patch(mesh, [a, tip, b], paint, 0.011, 0.003)          # the feathers around the neck
    _patch(mesh, [(-0.022, -0.006), (0.072, 0.040), (0.086, -0.030), (0.000, -0.050), (-0.044, -0.056)], _GOLD, 0.014, 0.010)
    _patch(mesh, [(-0.044, -0.054), (0.000, -0.048), (0.086, -0.030), (0.098, -0.100), (0.080, -0.122), (-0.050, -0.118),
                  (-0.058, -0.096)], _GOLD, 0.014, 0.010)
    _patch(mesh, [(0.006, 0.106), (0.044, 0.104), (0.044, 0.146)], _DEEP, 0.012, 0.003)
    _patch(mesh, [(0.036, 0.088), (0.052, 0.054), (0.082, 0.070), (0.112, 0.162), (0.058, 0.126)], _GOLD, 0.015, 0.004)
    _patch(mesh, [(0.050, 0.088), (0.062, 0.070), (0.080, 0.084), (0.100, 0.142), (0.064, 0.116)], _COPPER, 0.022, 0.001)
    _patch(mesh, [(-0.070, 0.092), (-0.030, 0.114), (0.020, 0.112), (0.050, 0.088), (0.074, 0.044), (0.040, 0.006),
                  (0.000, -0.004), (-0.022, 0.034), (-0.060, 0.050)], _GOLD, 0.016, 0.012)
    _patch(mesh, [(-0.016, 0.030), (-0.040, 0.032), (-0.082, 0.022), (-0.114, 0.026), (-0.090, 0.006), (-0.040, -0.004),
                  (0.004, 0.000)], _DEEP, 0.014, 0.006)          # the lower half of the beak
    _patch(mesh, [(-0.034, 0.030), (-0.072, 0.030), (-0.098, 0.040), (-0.066, 0.044)], (214, 70, 60), 0.021, 0.001)
    _patch(mesh, [(-0.064, 0.096), (-0.050, 0.046), (-0.086, 0.054), (-0.104, 0.076)], _LIGHT, 0.018, 0.008)
    _patch(mesh, [(-0.104, 0.076), (-0.086, 0.054), (-0.108, 0.032), (-0.126, 0.052)], _LIGHT, 0.017, 0.004)
    _stroke(mesh, [(0.034, 0.094), (-0.004, 0.096), (-0.040, 0.078), (-0.060, 0.080)], (0.004, 0.008, 0.007, 0.002), _LIGHT, 0.028)
    _stroke(mesh, [(-0.058, 0.044), (-0.020, 0.042), (0.012, 0.020), (0.018, 0.000)], (0.003, 0.005, 0.005, 0.001), _DEEP, 0.026)
    for u, v, long in ((0.060, 0.014, 0.05), (0.034, -0.012, 0.05), (0.004, -0.026, 0.05), (0.072, -0.044, 0.05), (0.046, -0.062, 0.05),
                       (0.018, -0.072, 0.04), (-0.014, -0.068, 0.04), (-0.036, -0.078, 0.03)):
        _stroke(mesh, [(u, v), (u - 0.004, v - long / 2), (u + 0.006, v - long)], (0.002, 0.0055, 0.001), _LIGHT, 0.025)
    mesh.add(ball(_front(-0.018, 0.070, 0.027), 0.0120, _DEEP, ry=0.006, segments=7, rings=4))
    mesh.add(glowing(ball(_front(-0.019, 0.070, 0.033), 0.0078, (210, 110, 255), segments=6, rings=4), 0.9))


@lru_cache(maxsize=None)
def board(level: int = 0) -> Mesh:
    field, frame, fittings, stone = _PAINT[level]
    mesh = Mesh()
    _body(mesh, field, frame, level < 2)
    if level == 0:
        _plain(mesh, frame, fittings)
    elif level == 1:
        _cross(mesh, frame, fittings)
    else:
        _fields(mesh, frame, fittings, level == 3)
        if level == 3:
            _griffin(mesh)
        else:
            _star(mesh, fittings, 8, 0.140)
            _stone(mesh, 0.0, 0.0, 0.021, stone, frame)
    for v in (0.110, -0.090):                           # where the arm goes through
        points = [_front(-0.110, v, -_THICK), (-0.070, 0.022, v), (0.070, 0.022, v), _front(0.110, v, -_THICK)]
        mesh.add(tube(points, [0.013] * 4, _LEATHER, sides=4))
    pad = [(-0.060, -0.050), (0.060, -0.050), (0.060, 0.070), (-0.060, 0.070)]
    _face_of(mesh, [_front(u, v, -_THICK - 0.012) for u, v in reversed(pad)], shade(_LEATHER, 1.25))
    return mesh


def on_the_ground(level: int = 0) -> Mesh:
    return board(level).translated((0.0, 0.0, 0.05 + _TALL))


def on_the_arm(level: int = 0) -> Mesh:
    """Body space of the hero: the face looks away from the left side."""
    return board(level).rotated_z(-math.pi / 2).scaled(0.94).translated((-0.345, 0.0, 0.535))


__all__ = ["board", "on_the_arm", "on_the_ground"]
