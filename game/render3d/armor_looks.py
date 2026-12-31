"""How common armour, helmets and shields change with their first upgrades.

The same idea as for weapons (``upgrade_looks``): +1 brings finer steel, dark
trims and a ruby, +2 gold and an emerald, +3 blue steel, silver spikes and
glowing runes.  Ornaments are laid on the surface that is really there, so one
piece of code dresses the item on the ground and the one on the hero.
"""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, glowing, spike, tube
from game.render3d.geometry import Face, Mesh, mix, shade
from game.render3d.upgrade_looks import RUNE, material

#: level -> steel, dark parts, leather and cloth, fittings; stone.
TONES = {
    1: ((206, 218, 238), (104, 36, 40), (128, 54, 42), (84, 86, 104), (238, 44, 52)),
    2: ((238, 232, 212), (30, 78, 66), (50, 92, 70), (250, 204, 84), (52, 222, 112)),
    3: ((140, 168, 248), (58, 34, 96), (70, 52, 122), (226, 234, 250), (186, 92, 255)),
}
#: Lines float this much over the surface, so they never sink into it.
LIFT = 0.010
#: Helmets whose top is free for a ridge; the others carry a plume or a crest.
_RIDGED = frozenset(("steel_cap", "great_helm", "horned_helmet", "winged_helm", "bat_helm", "dwarven_helm"))


#: Pale brass there is really wood or fur.
_SOFT = frozenset(("medium_shield", "round_shield", "hide"))
_PLUME = {1: (206, 40, 46), 2: (36, 170, 104), 3: (134, 74, 226)}
_USUAL = (160.0, 48.0, 78.0, 128.0)


def _repaint(mesh: Mesh, stem: str, slot: str, level: int) -> Mesh:
    tones, faces = TONES[level], []
    for face in mesh.faces:
        color, kind = face.color, material(face.color)
        r, g, b = color
        if face.glow > 0.35:                                   # it shines by itself
            pass
        elif slot == "helm" and r > 100 and g < 0.45 * r:
            color = shade(_PLUME[level], max(0.6, min(1.3, r / 184.0)))
        elif slot == "helm" and kind == 2:
            color = mix(color, tones[3], 0.12 * level)          # horns stay horns
        elif kind is not None:
            kind = 2 if kind == 3 and stem in _SOFT else kind
            color = shade(tones[kind], max(0.55, min(1.35, sum(color) / 3.0 / _USUAL[kind])))
        faces.append(Face(face.indices, color, face.glow))
    out = Mesh(list(mesh.vertices), faces, list(mesh.uvs))
    out.face_parts, out.parts, out.rig = list(mesh.face_parts), list(mesh.parts), mesh.rig
    return out


def _split(mesh: Mesh, axis: int, size: float, chest: float | None = None) -> Mesh:
    """Cut the big faces that carry ornaments: faces are drawn back to front,
    and only small ones sort properly behind what lies on them.  With ``chest``
    only the middle above that height is cut."""
    faces = []
    for face in mesh.faces:
        p = [mesh.vertices[i] for i in face.indices]
        middle = [sum(q[k] for q in p) / len(p) for k in range(3)]
        if len(p) > 4 or max(q[axis] for q in p) > 0.02 or (
                chest is not None and (middle[2] < chest or abs(middle[0]) > 0.24)):
            faces.append(face)
            continue
        a, b, c, d = p if len(p) == 4 else (p[0], p[1], p[2], p[2])
        along = min(6, math.ceil(max(math.dist(a, b), math.dist(c, d)) / size))
        aside = min(6, math.ceil(max(math.dist(b, c), math.dist(d, a)) / size))
        if along * aside < 2:
            faces.append(face)
            continue
        start = len(mesh.vertices)
        for i in range(along + 1):
            for j in range(aside + 1):
                s, t = i / along, j / aside
                mesh.vertices.append(tuple((a[k] * (1 - s) + b[k] * s) * (1 - t) + (d[k] * (1 - s) + c[k] * s) * t
                                           for k in range(3)))
        row = aside + 1
        for i in range(along):
            for j in range(aside):
                n = start + i * row + j
                faces.append(Face((n, n + row, n + row + 1, n + 1), face.color, face.glow))
    out = Mesh(mesh.vertices, faces)
    out.rig = mesh.rig
    return out


class _Skin:
    """Finds the outer surface of a mesh, looking along one axis.

    ``across`` and ``up`` are the other two coordinates; a spot is returned as
    a point in space, lifted ``out`` from the surface towards the viewer.
    """

    def __init__(self, mesh: Mesh, axis: int, sign: int = -1) -> None:
        self.axis, self.sign = axis, sign
        self.across, self.up = [a for a in range(3) if a != axis]
        self.triangles = []
        for face in mesh.faces:
            points = [mesh.vertices[i] for i in face.indices]
            self.triangles += [(points[0], points[i], points[i + 1]) for i in range(1, len(points) - 1)]

    def spot(self, u: float, v: float, out: float = 0.0):
        best = None
        for a, b, c in self.triangles:
            ax, ay, bx, by, cx, cy = (a[self.across], a[self.up], b[self.across], b[self.up],
                                      c[self.across], c[self.up])
            area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            if abs(area) < 1e-12:
                continue
            s = ((u - ax) * (cy - ay) - (cx - ax) * (v - ay)) / area
            t = ((bx - ax) * (v - ay) - (u - ax) * (by - ay)) / area
            if s < -1e-6 or t < -1e-6 or s + t > 1.000001:
                continue
            depth = (a[self.axis] + (b[self.axis] - a[self.axis]) * s + (c[self.axis] - a[self.axis]) * t) * self.sign
            best = depth if best is None else max(best, depth)
        if best is None:
            return None
        point = [0.0, 0.0, 0.0]
        point[self.across], point[self.up], point[self.axis] = u, v, (best + out) * self.sign
        return tuple(point)


def _stone(mesh: Mesh, skin: _Skin, u, v, r, color, metal) -> None:
    spot, light = skin.spot(u, v, 0.0), skin.spot(u, v, r * 0.45)
    if spot is None:
        return
    size = [r * 1.4, r * 1.4, r * 1.4]
    size[skin.axis] = r * 0.7
    mesh.add(ball(spot, size[0], metal, ry=size[1], rz=size[2], segments=8, rings=4))
    size = [r, r, r]
    size[skin.axis] = r * 0.8
    mesh.add(glowing(ball(light, size[0], color, ry=size[1], rz=size[2], segments=8, rings=4), 0.7))
    shine = list(skin.spot(u, v, r * 1.15) or light)
    shine[skin.across] -= r * 0.3
    shine[skin.up] += r * 0.35
    mesh.add(glowing(ball(tuple(shine), r * 0.24, (255, 255, 255), segments=5, rings=3), 1.0))


def _trace(mesh: Mesh, skin: _Skin, spots, width: float, color, glow: float = 0.0, fade: float = 1.0) -> None:
    """A raised line that follows the surface."""
    spots = [spot for spot in spots if skin.spot(*spot)]
    rows, last = [], len(spots) - 1
    for i, (u, v) in enumerate(spots):
        (au, av), (bu, bv) = spots[max(0, i - 1)], spots[min(last, i + 1)]
        size = math.hypot(bu - au, bv - av) or 1.0
        wide = width * (1.0 + (fade - 1.0) * i / max(1, last))
        du, dv = -(bv - av) / size * wide, (bu - au) / size * wide
        middle = skin.spot(u, v, LIFT + wide * 0.7)
        rows.append((skin.spot(u + du, v + dv, LIFT) or middle, middle, skin.spot(u - du, v - dv, LIFT) or middle))
    # Looking from +Y or down -X the two axes swap hands.
    flip = (skin.axis == 1) != (skin.sign < 0)
    for (l0, m0, r0), (l1, m1, r1) in zip(rows, rows[1:]):
        for points, tone in (((l0, m0, m1, l1), 1.12), ((m0, r0, r1, m1), 0.86)):
            start = len(mesh.vertices)
            mesh.vertices.extend(reversed(points) if flip else points)
            mesh.faces.append(Face(tuple(range(start, start + 4)), shade(color, tone), glow))


def _rune(mesh: Mesh, skin: _Skin, u, v, r, index: int) -> None:
    shapes = (((-.6, -1), (.6, 0), (-.6, 1)), ((0, -1), (0, 1)), ((-.6, 1), (0, 0), (.6, 1)), ((.6, -1), (-.6, 0), (.6, 1)))
    _trace(mesh, skin, [(u + a * r, v + b * r) for a, b in shapes[index % 4]], r * 0.22, RUNE, 1.0)


def _suit(mesh: Mesh, base: Mesh, stem: str, level: int) -> None:
    metal, stone = TONES[level][3], TONES[level][4]
    skin = _Skin(base, 1)
    points = base.vertices
    high = max(p[2] for p in points)
    low = min(p[2] for p in points)
    tall = high - low
    chest = high - (0.26 if stem != "robes" else 0.24) * min(tall, 0.62)
    if stem == "hide":
        chest -= 0.06
    _stone(mesh, skin, 0.0, chest, 0.021 + 0.004 * level, stone, metal)
    for side in (-1, 1):                    # a clasp under each collarbone
        _trace(mesh, skin, [(side * (0.045 + 0.022 * i), chest + 0.010 * i) for i in range(6)], 0.0085, metal, fade=0.6)
    if level > 1:
        for side in (-1, 1):                # wings spread over the chest
            for lift, reach in ((0.012, 5), (-0.030, 4), (-0.066, 3)):
                _trace(mesh, skin, [(side * (0.030 + 0.024 * i), chest + lift * (1 + 0.55 * i) - 0.016) for i in range(reach)],
                       0.0075, metal, fade=0.35)
        _trace(mesh, skin, [(0.0, chest - 0.035 - 0.022 * i) for i in range(7)], 0.0080, metal, fade=0.4)
    for side in (-1, 1):                    # the shoulders
        top = [p for p in points if p[0] * side > 0.235]
        if not top or level == 1:
            continue
        crown = max(p[2] for p in top)
        near = [p for p in top if p[2] > crown - 0.03]
        x, y = sum(p[0] for p in near) / len(near), sum(p[1] for p in near) / len(near)
        reach = 0.050 if level == 2 else 0.115
        for shift, size in ((0.0, 1.0), (-0.055, 0.72), (0.055, 0.72)):
            mesh.add(spike((x, y + shift, crown - 0.012), (x + side * reach * 0.55, y + shift * 1.3, crown + reach * size),
                           0.020 if level == 3 else 0.016, metal, sides=5))
    if level == 3:
        for index, (u, v) in enumerate(((0.10, -0.085), (0.075, -0.150), (0.125, -0.150), (0.10, -0.215))):
            for side in (-1, 1):
                _rune(mesh, skin, side * u, chest + v, 0.016, index)


def _helm(mesh: Mesh, base: Mesh, stem: str, level: int) -> None:
    metal, stone = TONES[level][3], TONES[level][4]
    front, above = _Skin(base, 1), _Skin(base, 2, 1)
    ring = [p for p in base.vertices if 0.10 < abs(p[0]) < 0.19]        # no plume, no horns
    high, low = max(p[2] for p in ring), min(p[2] for p in ring)
    # The brow: just over the eyes, where the shell starts to curve back.
    shell = [z for z in (low + (high - low) * i / 40 for i in range(20, 38))
             if (s := front.spot(0.0, z)) and s[1] < -0.09]
    brow = shell[len(shell) // 2] if shell else low + (high - low) * 0.62
    _stone(mesh, front, 0.0, brow, 0.016 + 0.004 * level, stone, metal)
    for side in (-1, 1):
        _trace(mesh, front, [(side * (0.030 + 0.018 * i), brow - 0.002 * i) for i in range(6)], 0.0075, metal, fade=0.6)
    if level == 1:
        return
    if stem in _RIDGED:                     # a ridge from the brow to the neck
        _trace(mesh, above, [(0.0, y) for y in (-0.10, -0.06, -0.02, 0.02, 0.06, 0.10)], 0.0105, metal)
    for side in (-1, 1):
        flank = _Skin(base, 0, side)
        temple = flank.spot(0.01, brow - 0.03)
        if temple is None:
            continue
        x, y, z = temple
        mesh.add(ball((x, y, z), 0.012, metal, ry=0.026, rz=0.026, segments=8, rings=4))
        mesh.add(glowing(ball((x + side * 0.008, y, z), 0.010, stone, ry=0.013, rz=0.013, segments=6, rings=4), 0.6))
        reach = 0.055 if level == 2 else 0.120
        mesh.add(tube([(x, y, z + 0.012), (x + side * reach * 0.45, y + 0.01, z + reach * 0.45),
                       (x + side * reach * 0.50, y - 0.005, z + reach * 1.15)], (0.013, 0.010, 0.0015), metal, sides=5))
        if level == 3:
            for index, (v, w) in enumerate(((0.075, -0.02), (0.075, -0.07))):
                _rune(mesh, flank, v, brow + w, 0.014, index + 2)
    if level == 3:                          # three points like a crown
        for u, tall in ((-0.055, 0.045), (0.0, 0.070), (0.055, 0.045)):
            foot = front.spot(u, brow + 0.016)
            if foot:
                mesh.add(spike((foot[0], foot[1] + 0.004, foot[2]), (foot[0] * 1.1, foot[1] - 0.012, foot[2] + tall),
                               0.011, metal, sides=5))


def _shield(mesh: Mesh, base: Mesh, stem: str, level: int) -> None:
    metal, stone = TONES[level][3], TONES[level][4]
    points = base.vertices
    spans = [max(p[a] for p in points) - min(p[a] for p in points) for a in range(3)]
    axis = 0 if spans[0] < spans[1] else 1          # the board is thin where it faces us
    skin = _Skin(base, axis)
    middle = [(max(p[a] for p in points) + min(p[a] for p in points)) / 2 for a in range(3)]
    u0, wide = middle[skin.across], spans[skin.across] / 2
    v0, tall = middle[2] + (0.0 if "round" in stem or stem == "buckler" else spans[2] * 0.10), spans[2] / 2
    r = min(wide, tall) * 0.13 * (0.85 + 0.15 * level)
    if level > 1:                                   # rays from the boss to the rim
        for i in range(8 if level == 3 else 4):
            a = math.tau * i / (8 if level == 3 else 4) + math.pi / 4
            _trace(mesh, skin, [(u0 + math.cos(a) * wide * s, v0 + math.sin(a) * tall * 0.80 * s)
                                for s in (0.20, 0.36, 0.52, 0.68)], r * 0.30, metal, fade=0.4)
    studs = {1: 4, 2: 8, 3: 8}[level]
    for i in range(studs):
        a = math.tau * i / studs + (0.0 if level > 1 else math.pi / 4)
        spot = skin.spot(u0 + math.cos(a) * wide * 0.80, v0 + math.sin(a) * tall * 0.72)
        if spot:
            mesh.add(ball(spot, r * 0.42, metal, segments=6, rings=4))
            if level == 3 and i % 2 == 0:           # every other stud is a thorn
                tip = list(spot)
                tip[axis] -= r * 1.5
                mesh.add(spike(spot, tuple(tip), r * 0.36, metal, sides=5))
    if level == 3:
        for i in range(8):
            a = math.tau * (i + 0.5) / 8
            _rune(mesh, skin, u0 + math.cos(a) * wide * 0.50, v0 + math.sin(a) * tall * 0.46, r * 0.62, i)
    _stone(mesh, skin, u0, v0, r, stone, metal)


def dress_gear(mesh: Mesh, stem: str, slot: str, level: int) -> Mesh:
    """``slot`` is armor, helm or shield; the level is already 1 to 3."""
    out = _repaint(mesh, stem, slot, level)
    if slot != "helm":
        axis = 1
        if slot == "shield":
            wide = [max(p[a] for p in mesh.vertices) - min(p[a] for p in mesh.vertices) for a in (0, 1)]
            axis = 0 if wide[0] < wide[1] else 1
            middle = sum(p[axis] for p in mesh.vertices) / len(mesh.vertices)
            shift = [0.0, 0.0, 0.0]
            shift[axis] = -middle
            back = [0.0, 0.0, 0.0]
            back[axis] = middle
            out = _split(out.translated(tuple(shift)), axis, 0.09).translated(tuple(back))
        else:
            out = _split(out, axis, 0.085, max(p[2] for p in mesh.vertices) - 0.42)
    {"armor": _suit, "helm": _helm, "shield": _shield}[slot](out, mesh, stem, level)
    return out


__all__ = ["dress_gear"]
