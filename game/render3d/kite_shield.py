"""The kite shield: one bowed board with a dragon on it.

``board`` builds it around its own middle, facing -Y; the item on the ground,
the icon and the one on the hero's arm are all this mesh.  The levels 1 to 3
are the looks of its upgrades.
"""

from __future__ import annotations

import math
from functools import lru_cache

from game.render3d.detail_kit import ball, glowing, slab, spike, tube
from game.render3d.geometry import Face, Mesh, shade

#: level -> two halves of the field, rim, dragon, stone.
_PAINT = {
    0: ((112, 84, 164), (84, 60, 130), (150, 148, 160), (206, 164, 66), None),
    1: ((158, 40, 46), (118, 28, 36), (208, 216, 232), (232, 234, 242), (244, 52, 58)),
    2: ((34, 124, 92), (22, 90, 68), (250, 204, 84), (255, 216, 104), (60, 232, 122)),
    3: ((66, 72, 178), (44, 44, 130), (220, 230, 250), (236, 242, 255), (192, 96, 255)),
}
_RUNE = (112, 238, 255)
_WOOD, _LEATHER = (112, 80, 50), (82, 54, 34)
#: Right half of the outline from the top middle down to the point.
_SIDE = ((0.000, 0.300), (0.070, 0.292), (0.130, 0.266), (0.172, 0.222), (0.190, 0.160), (0.187, 0.090),
         (0.172, 0.010), (0.146, -0.080), (0.108, -0.172), (0.060, -0.262), (0.000, -0.350))
_BOW, _THICK = 0.085, 0.022
LOW = -0.372                                # the tip of the rim


def _front(u: float, v: float, out: float = 0.0):
    """A point on the bowed face, ``out`` in front of it."""
    return u, _BOW * ((u / 0.19) ** 2 - 1.0) + 0.10 * v * v - out, v


def _half(v: float) -> float:
    """Half the width of the board at one height."""
    for (u0, v0), (u1, v1) in zip(_SIDE, _SIDE[1:]):
        if v1 <= v <= v0:
            return u0 + (u1 - u0) * (v0 - v) / (v0 - v1)
    return 0.0


def _face_of(mesh: Mesh, points, color, glow: float = 0.0) -> None:
    start = len(mesh.vertices)
    mesh.vertices.extend(points)
    mesh.faces.append(Face(tuple(range(start, start + len(points))), color, glow))


def _boards(mesh: Mesh, light, dark) -> None:
    # Fine in front, so that the ornaments never sort behind it; coarse behind.
    fine = [0.292, 0.268] + [0.268 - 0.0387 * i for i in range(1, 16)] + [-0.350]
    coarse = (0.292, 0.240, 0.140, 0.010, -0.120, -0.240, -0.350)
    for heights, shares, behind in ((fine, (-0.95, -0.72, -0.48, -0.24, 0.0, 0.24, 0.48, 0.72, 0.95), False),
                                    (coarse, (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0), True)):
        for top, low in zip(heights, heights[1:]):
            for index, (left, right) in enumerate(zip(shares, shares[1:])):
                corners = [(left * _half(low), low), (right * _half(low), low),
                           (right * _half(top), top), (left * _half(top), top)]
                if _half(low) <= 0.0:
                    corners = corners[1:]
                middle = (left + right) / 2
                if behind:
                    _face_of(mesh, [_front(u, v, -_THICK) for u, v in reversed(corners)],
                             shade(_WOOD, 0.95 if index % 2 else 0.80))
                else:
                    _face_of(mesh, [_front(u, v) for u, v in corners],
                             shade(light if middle < 0 else dark, 1.10 - 0.22 * abs(middle)))
    crown = [(-0.070, 0.292), (0.070, 0.292), (0.0, 0.300)]
    _face_of(mesh, [_front(u, v) for u, v in crown], light)
    _face_of(mesh, [_front(u, v, -_THICK) for u, v in reversed(crown)], _WOOD)


def _normals(spots, closed: bool = False) -> list:
    """The direction to the left of a drawn line, at each of its points."""
    out, count = [], len(spots)
    for i in range(count):
        a = spots[(i - 1) % count] if closed or i else spots[0]
        b = spots[(i + 1) % count] if closed or i < count - 1 else spots[-1]
        du, dv = b[0] - a[0], b[1] - a[1]
        size = math.hypot(du, dv) or 1.0
        out.append((-dv / size, du / size))
    return out


def _rim(mesh: Mesh, color, level: int) -> None:
    line = [(-u, v) for u, v in reversed(_SIDE[1:])] + list(_SIDE[:-1])
    sides = _normals(line, True)            # clockwise from the point: left is outwards
    section = ((-0.016, 0.006), (-0.007, 0.019), (0.012, 0.014), (0.017, -0.012), (0.008, -0.030), (-0.012, -0.028))
    tones = (0.96, 1.16, 0.92, 0.80, 0.70, 0.62)
    rings = []
    for (u, v), (nu, nv) in zip(line, sides):
        x, y, z = _front(u, v)
        rings.append([(x + nu * w, y - out, z + nv * w) for w, out in section])
    for i, ring in enumerate(rings):
        after = rings[(i + 1) % len(rings)]
        for k in range(6):
            n = (k + 1) % 6
            _face_of(mesh, [ring[n], ring[k], after[k], after[n]], shade(color, tones[k]))
    x, y, z = _front(0.0, -0.350, -_THICK * 0.4)            # an iron shoe on the point
    mesh.add(spike((x, y, z + 0.030), (x, y, LOW), 0.026, shade(color, 0.92), sides=6))
    for index, (u, v) in enumerate(_SIDE[1:-1]):            # rivets, later thorns
        for side in (-1, 1):
            if index % 2:
                mesh.add(ball(_front(side * u, v, 0.020), 0.0085, shade(color, 1.22), segments=5, rings=3))
            elif level == 3 and v > -0.1:
                root = _front(side * u, v, 0.0)
                length = 0.052 if v > 0.1 else 0.034
                mesh.add(spike(root, (root[0] + side * length, root[1] - 0.004, root[2] + length * 0.75),
                               0.013, color, sides=5))


def _line(mesh: Mesh, spots, widths, color, lift: float = 0.0, glow: float = 0.0) -> None:
    """A ridge along a line drawn on the board: two slopes, pointed or cut off."""
    rows = []
    for (u, v), (nu, nv), w in zip(spots, _normals(spots), widths):
        rows.append((_front(u + nu * w, v + nv * w, lift + 0.007), _front(u, v, lift + 0.009 + w * 0.7),
                     _front(u - nu * w, v - nv * w, lift + 0.007)))
    for (l0, m0, r0), (l1, m1, r1) in zip(rows, rows[1:]):
        _face_of(mesh, [l0, m0, m1, l1], shade(color, 1.12), glow)
        _face_of(mesh, [m0, r0, r1, m1], shade(color, 0.86), glow)


def _dragon(mesh: Mesh, color, stone) -> None:
    dark = shade(color, 0.74)
    for side in (-1, 1):
        wrist = (side * 0.060, 0.128)
        web = [(0.138, 0.150), (0.104, 0.096), (0.142, 0.066), (0.096, 0.034), (0.112, -0.010), (0.066, 0.004),
               (0.022, 0.020)]
        for (u0, v0), (u1, v1) in zip(web, web[1:]):        # the skin between the fingers
            corners = [wrist, (side * u0, v0), (side * u1, v1)]
            _face_of(mesh, [_front(u, v, 0.0095) for u, v in (corners if side < 0 else reversed(corners))], dark)
        corners = [wrist, (side * 0.022, 0.020), (side * 0.016, 0.075)]
        _face_of(mesh, [_front(u, v, 0.0095) for u, v in (corners if side < 0 else reversed(corners))], dark)
        _line(mesh, [(side * 0.014, 0.066), wrist], (0.011, 0.008), color, 0.008)
        for u, v in web[:5:2]:
            middle = ((wrist[0] + side * u) / 2, (wrist[1] + v) / 2 + 0.006)
            _line(mesh, [wrist, middle, (side * u, v)], (0.007, 0.0055, 0.0015), color, 0.009)
        _line(mesh, [wrist, (side * 0.056, 0.152)], (0.007, 0.001), color, 0.009)
        _line(mesh, [(side * 0.014, -0.040), (side * 0.054, -0.052), (side * 0.040, -0.092)],
              (0.012, 0.009, 0.006), color, 0.006)          # leg and claws
        for u in (0.026, 0.042, 0.056):
            _line(mesh, [(side * 0.040, -0.090), (side * u, -0.112)], (0.005, 0.001), color, 0.007)
    _line(mesh, [(0.0, 0.080), (0.0, 0.040), (0.0, -0.010), (0.0, -0.055), (0.016, -0.110), (-0.014, -0.160),
                 (0.010, -0.208), (-0.004, -0.244)],
          (0.015, 0.022, 0.024, 0.018, 0.012, 0.009, 0.0065, 0.004), color, 0.004)
    tip = [(-0.004, -0.276), (0.014, -0.240), (-0.004, -0.248), (-0.022, -0.240)]
    _face_of(mesh, [_front(u, v, 0.010) for u, v in tip], color)
    _line(mesh, [(0.0, 0.070), (0.018, 0.118), (0.014, 0.160), (-0.008, 0.184)], (0.015, 0.012, 0.011, 0.014), color, 0.006)
    _line(mesh, [(-0.004, 0.188), (-0.034, 0.182), (-0.062, 0.170)], (0.015, 0.011, 0.005), color, 0.008)
    _line(mesh, [(-0.008, 0.176), (-0.032, 0.160), (-0.050, 0.148)], (0.009, 0.006, 0.002), color, 0.007)
    for v in (0.214, 0.200):
        _line(mesh, [(0.000, 0.192), (0.024, v), (0.050, v + 0.018)], (0.008, 0.006, 0.001), color, 0.009)
    mesh.add(glowing(ball(_front(-0.020, 0.189, 0.018), 0.0052, stone or (255, 96, 60), segments=5, rings=3), 0.8))


def _stone(mesh: Mesh, color, metal, r: float) -> None:
    mesh.add(ball(_front(0.0, 0.022, 0.018), r * 1.45, metal, ry=r * 0.8, segments=8, rings=4))
    mesh.add(glowing(ball(_front(0.0, 0.022, 0.018 + r * 0.5), r, color, segments=8, rings=4), 0.7))
    mesh.add(glowing(ball(_front(-r * 0.3, 0.022 + r * 0.4, 0.018 + r * 1.3), r * 0.24, (255, 255, 255),
                          segments=5, rings=3), 1.0))


@lru_cache(maxsize=None)
def board(level: int = 0) -> Mesh:
    light, dark, rim, dragon, stone = _PAINT[level]
    mesh = Mesh()
    _boards(mesh, light, dark)
    _rim(mesh, rim, level)
    _dragon(mesh, dragon, stone)
    if stone:
        _stone(mesh, stone, rim, 0.013 + 0.003 * level)
    if level > 1:                           # a second, thin line inside the rim
        for side in (-1, 1):
            spots = [(side * u * 0.86, v * 0.86) for u, v in _SIDE[1:]]
            _line(mesh, spots, [0.0045] * len(spots), shade(rim, 0.92), 0.008)
    if level == 3:
        for v in (-0.020, -0.075, -0.130, -0.185):
            for side in (-1, 1):
                u, r = side * _half(v) * 0.62, 0.013
                shape = ((-.7, 1), (.5, 0), (-.7, -1)) if int(v * 1000) % 2 else ((-.6, 1), (0, 0), (.6, 1), (0, 0), (0, -1))
                _line(mesh, [(u + side * a * r, v + b * r) for a, b in shape], [0.0032] * len(shape), _RUNE, 0.003, 1.0)
    for v in (0.110, -0.050):               # where the arm goes through
        wide = _half(v) * 0.55
        points = [_front(-wide, v, -_THICK), (-wide * 0.6, 0.020, v), (wide * 0.6, 0.020, v), _front(wide, v, -_THICK)]
        mesh.add(tube(points, [0.012] * 4, _LEATHER, sides=4))
    mesh.add(slab((0.0, _front(0.0, 0.03, -_THICK)[1] + 0.008, 0.030), 0.110, 0.016, 0.110, shade(_LEATHER, 1.25)))
    return mesh


def on_the_ground(level: int = 0) -> Mesh:
    return board(level).translated((0.0, 0.0, 0.03 - LOW))


def on_the_arm(level: int = 0) -> Mesh:
    """Body space of the hero: the face looks away from the left side."""
    out = board(level).rotated_z(-math.pi / 2)
    return out.scaled(0.94).translated((-0.345, 0.0, 0.535))


__all__ = ["board", "on_the_arm", "on_the_ground"]
