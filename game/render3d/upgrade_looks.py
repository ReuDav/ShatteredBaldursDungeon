"""How a common weapon changes with its first three upgrades.

The plain model stays underneath, so grips, lengths and swings keep fitting:

* +1: finer steel, blackened fittings, red leather and a small ruby;
* +2: gilded fittings, a winged guard or lugs, a gold inlay and an emerald;
* +3 and above: blue steel, silver fittings, horns and glowing runes.

Everything is measured on the mesh itself, so the same code dresses the model
on the ground and the smaller one in the hero's hand.
"""

from __future__ import annotations

from functools import partial

from game.data.items import MAX_WEAPON_LOOK, UNIQUE_LOOKS
from game.render3d.detail_kit import ball, glowing, slab, spike, tube
from game.render3d.geometry import Face, Mesh, mix, shade


_BLADES = frozenset((
    "worn_shortsword", "dagger", "poisoned_dagger", "rapier", "shortsword", "dirk", "sword", "bastard_sword",
    "scimitar", "sai", "longsword", "katana", "broadsword", "greatsword", "wakizashi", "ninjato",
    "throwing_knife", "poisoned_throwing_knife", "kunai", "sickle"))
_HEADS = frozenset((
    "cudgel", "club", "hand_axe", "mace", "morning_star", "pickaxe", "battle_axe", "war_hammer", "light_hammer",
    "greataxe", "tomahawk", "throwing_club", "throwing_hammer", "mage_staff", "wand", "flail"))
_POLES = frozenset(("spear", "quarterstaff", "glaive", "javelin", "fishing_spear", "throwing_spear", "trident"))
_BOWS = frozenset(("bow", "shortbow", "longbow", "composite_longbow"))
_CROSSBOWS = frozenset(("crossbow", "light_crossbow", "heavy_crossbow"))
_FISTS = frozenset(("knuckleduster", "throwing_stone"))
_DARTS = frozenset(("dart", "incendiary_dart", "curare_dart", "tipped_dart"))

#: level -> new colour of steel, dark parts, wood and leather, fittings; stone.
_TONES = {
    1: ((204, 216, 236), (128, 40, 42), (120, 58, 40), (86, 88, 106), (238, 44, 52)),
    2: ((236, 232, 216), (28, 92, 76), (78, 48, 36), (250, 204, 84), (52, 222, 112)),
    3: ((142, 170, 250), (64, 36, 100), (58, 44, 92), (226, 234, 250), (186, 92, 255)),
}
_USUAL = (160.0, 48.0, 78.0, 128.0)         # how bright each material normally is
RUNE = (112, 238, 255)


def material(color) -> int | None:
    """0 steel, 1 dark, 2 wood or leather, 3 brass and gold, None anything else."""
    r, g, b = color
    top, low = max(color), min(color)
    share = (top - low) / max(1, top)
    if share < 0.24:
        return 0 if top >= 96 else 1
    if r >= g >= b:
        brass = g > 0.765 * r and share > 0.42 and top > 92
        return 3 if brass or (share > 0.70 and top > 140) else 2
    return None


def _repaint(mesh: Mesh, level: int) -> Mesh:
    tones, faces = _TONES[level], []
    for face in mesh.faces:
        color, kind = face.color, material(face.color)
        if face.glow <= 0.0 and kind is not None:
            light = sum(color) / 3.0 / _USUAL[kind]
            color = shade(tones[kind], max(0.55, min(1.35, light)))
        elif kind is None and level > 1:
            color = mix(color, (255, 255, 255), 0.10 * level)
        faces.append(Face(face.indices, color, face.glow))
    out = Mesh(list(mesh.vertices), faces, list(mesh.uvs))
    out.face_parts, out.parts, out.rig = list(mesh.face_parts), list(mesh.parts), mesh.rig
    return out


class _Shape:
    """Cross-sections of a mesh, for putting ornaments exactly on it."""

    def __init__(self, mesh: Mesh) -> None:
        self.points = mesh.vertices
        self.faces = [face.indices for face in mesh.faces]
        self.low, self.high = min(p[2] for p in self.points), max(p[2] for p in self.points)
        self.size = self.high - self.low
        self.axis = 0.0
        grip = self.at(0.12)
        self.axis = (grip[0] + grip[1]) / 2 if grip else 0.0

    def at(self, share: float, axis: float | None = None):
        """(left, right, front, back) at a height given as a share of the length.

        Prongs, strings and hanging chains are separate pieces of a section:
        only the one nearest to the grip's axis counts.
        """
        z, pieces = self.low + self.size * share, []
        for indices in self.faces:
            cut = []
            for i in range(len(indices)):
                p, q = self.points[indices[i - 1]], self.points[indices[i]]
                if (p[2] - z) * (q[2] - z) <= 0.0 and p[2] != q[2]:
                    t = (z - p[2]) / (q[2] - p[2])
                    cut.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            if cut:
                pieces.append([min(c[0] for c in cut), max(c[0] for c in cut),
                               min(c[1] for c in cut), max(c[1] for c in cut)])
        if not pieces:
            return None
        merged = []
        for piece in sorted(pieces):
            if merged and piece[0] <= merged[-1][1] + self.size * 0.004:
                last = merged[-1]
                last[1], last[2], last[3] = max(last[1], piece[1]), min(last[2], piece[2]), max(last[3], piece[3])
            else:
                merged.append(piece)
        axis = self.axis if axis is None else axis
        return tuple(min(merged, key=lambda m: max(m[0] - axis, axis - m[1], 0.0)))

    def z(self, share: float) -> float:
        return self.low + self.size * share

    def width(self, share: float) -> float:
        cut = self.at(share)
        return cut[1] - cut[0] if cut else 0.0


def _stone(mesh: Mesh, x, y0, y1, z, r: float, color, metal) -> None:
    """A set stone on the front and on the back."""
    for y, side in ((y0, -1), (y1, 1)):
        mesh.add(ball((x, y, z), r * 1.35, metal, ry=r * 0.55, segments=8, rings=4))
        mesh.add(glowing(ball((x, y + side * r * 0.45, z), r, color, ry=r * 0.7, segments=8, rings=4), 0.7))
        mesh.add(glowing(ball((x - r * 0.3, y + side * r * 1.0, z + r * 0.35), r * 0.24, (255, 255, 255),
                              segments=5, rings=3), 1.0))


def _band(mesh: Mesh, shape: _Shape, share: float, tall: float, color, grow: float = 1.35) -> None:
    cut = shape.at(share)
    if cut:
        x, y = (cut[0] + cut[1]) / 2, (cut[2] + cut[3]) / 2
        mesh.add(slab((x, y, shape.z(share)), (cut[1] - cut[0]) * grow + 0.004, (cut[3] - cut[2]) * grow + 0.004,
                      tall, color, bevel=0.004))


def _runes(mesh: Mesh, shape: _Shape, shares, size: float, side: float = 0.5) -> None:
    """Glowing signs along the weapon, on both faces."""
    for index, share in enumerate(shares):
        cut = shape.at(share)
        if not cut:
            continue
        x, z, r = cut[0] + (cut[1] - cut[0]) * side, shape.z(share), size
        for y, out in ((cut[2], -1), (cut[3], 1)):
            y += out * 0.0035
            shapes = ([(-.5, -1), (.5, 0), (-.5, 1)], [(0, -1), (0, 1)], [(-.5, 1), (0, 0), (.5, 1), (0, 0), (0, -1)])
            path = [(x + dx * r, y, z + dz * r) for dx, dz in shapes[index % 3]]
            mesh.add(glowing(tube(path, (r * 0.20,) * len(path), RUNE, sides=4), 1.0))


def _guard(shape: _Shape) -> float:
    """Height of the crossguard: the widest place of the lower half."""
    return max((i / 100 for i in range(14, 48)), key=lambda s: (round(shape.width(s), 4), -s))


def _blade(mesh, shape, level, metal, stone) -> None:
    guard = _guard(shape)
    cut = shape.at(guard)
    half, x = (cut[1] - cut[0]) / 2, (cut[0] + cut[1]) / 2
    r = max(0.010, min(0.024, shape.size * 0.024)) * (0.85 + 0.15 * level)
    z = shape.z(guard)
    _stone(mesh, x, cut[2], cut[3], z, r, stone, metal)
    foot = shape.at(0.02)
    if foot:
        mesh.add(glowing(ball(((foot[0] + foot[1]) / 2, (foot[2] + foot[3]) / 2, shape.low), r * 0.8, stone,
                              segments=6, rings=4), 0.5))
    _band(mesh, shape, guard * 0.52, shape.size * 0.012, metal)
    if level == 1:
        return
    reach = shape.size * (0.055 if level == 2 else 0.095)
    for side in (-1, 1):                    # the guard grows wings, then horns
        tip = x + side * half
        mesh.add(tube([(tip - side * half * 0.35, 0, z), (tip + side * reach * 0.45, 0, z + reach * 0.25),
                       (tip + side * reach * 0.55, 0, z + reach)], (r * 0.62, r * 0.50, r * 0.10), metal, sides=5))
        if level == 3:
            mesh.add(spike((tip - side * half * 0.2, 0, z), (tip + side * reach * 0.25, 0, z - reach * 0.75),
                           r * 0.42, metal, sides=4))
    first, last = guard + 0.07, 0.84
    narrow = shape.width(first) * 2.2           # a curved blade that turns away ends the pattern
    while last > first + 0.1 and shape.width(last) > narrow:
        last -= 0.02
    if level == 2:                          # a gold inlay follows the blade
        path = [shape.at(first + (last - first) * i / 8) for i in range(9)]
        for face, out in ((2, -1), (3, 1)):
            line = [((c[0] + c[1]) / 2, c[face] + out * 0.002, shape.z(first + (last - first) * i / 8))
                    for i, c in enumerate(path) if c]
            wide = max(0.0022, shape.width(first + 0.1) * 0.10)
            mesh.add(tube(line, [wide * (1.0 - 0.7 * i / len(line)) for i in range(len(line))], _TONES[2][3],
                          sides=4, flat=0.5))
    else:
        steps = max(4, min(7, int(shape.size / max(0.01, shape.width(first + 0.1)) * 0.6)))
        _runes(mesh, shape, [first + (last - first) * (i + 0.5) / steps for i in range(steps)],
               max(0.007, shape.width(first + 0.1) * 0.26))


def _head(mesh, shape, level, metal, stone) -> None:
    shaft = max(0.012, sorted(shape.width(i / 50) for i in range(4, 24))[10])
    wide = [i / 100 for i in range(50, 98) if shape.width(i / 100) > shaft * 1.55]
    start, end = (wide[0], wide[-1]) if wide else (0.72, 0.95)
    middle = (start + end) / 2
    for share in (0.05, 0.30, start - 0.05)[:1 + level]:
        _band(mesh, shape, share, shape.size * 0.022, metal)
    grip = shape.at(0.34) or shape.at(0.5)
    axis, r = shape.axis, max(0.012, min(0.030, shaft * 0.42)) * (0.8 + 0.2 * level)
    cut = shape.at(middle)
    front = min(cut[2], grip[2])
    _stone(mesh, axis, front, max(cut[3], grip[3]), shape.z(middle), r, stone, metal)
    if level == 1:
        return
    reach = shape.size * (0.07 if level == 2 else 0.13)
    mesh.add(spike((axis, 0, shape.high - shape.size * 0.015), (axis, 0, shape.high + reach), max(0.012, shaft * 0.34),
                   metal, sides=6))
    for side in (-1, 1):
        x, foot = axis + side * shaft * 0.40, start - 0.05
        mesh.add(spike((x, 0, shape.z(foot)), (x + side * reach * 0.62, 0, shape.z(foot) - reach * 0.45),
                       max(0.008, shaft * 0.20), metal, sides=5))
    if level == 3:
        for side in (0.22, 0.78):
            _runes(mesh, shape, (middle,), max(0.012, min(0.034, (cut[1] - cut[0]) * 0.11)), side)
        _runes(mesh, shape, [s for s in (0.40, 0.48, 0.56) if s < start - 0.08], max(0.008, shaft * 0.34))


def _pole(mesh, shape, level, metal, stone) -> None:
    shaft = max(0.010, sorted(shape.width(i / 50) for i in range(4, 30))[13])
    wide = [i / 100 for i in range(55, 99) if shape.width(i / 100) > shaft * 1.5]
    neck = max(0.60, min(0.90, (wide[0] if wide else 0.86) - 0.02))
    for share in (0.04, neck - 0.03, 0.30, 0.62)[:1 + level]:
        _band(mesh, shape, share, shape.size * 0.020, metal, 1.6)
    cut = shape.at(neck)
    x, r = (cut[0] + cut[1]) / 2, max(0.010, shaft * 0.48) * (0.8 + 0.2 * level)
    _stone(mesh, x, cut[2], cut[3], shape.z(neck), r, stone, metal)
    if level == 1:
        return
    reach = shape.size * (0.06 if level == 2 else 0.10)
    for side in (-1, 1):
        mesh.add(tube([(x, 0, shape.z(neck)), (x + side * reach * 0.7, 0, shape.z(neck) + reach * 0.15),
                       (x + side * reach, 0, shape.z(neck) + reach * 0.85)], (r * 0.6, r * 0.5, r * 0.08), metal, sides=5))
    if level == 3:
        _runes(mesh, shape, [0.36 + 0.055 * i for i in range(5)], max(0.008, shaft * 0.40))
        mesh.add(spike((x, 0, shape.low + 0.005), (x, 0, shape.low - reach * 0.6), max(0.008, shaft * 0.5), metal, sides=5))


def _bow(mesh, shape, level, metal, stone) -> None:
    def limb(share):
        """The wood is on the left, the string on the right."""
        cut = shape.at(share, axis=-9.0)
        return ((cut[0] + min(cut[1], cut[0] + 0.05)) / 2, cut[2], cut[3]) if cut else (0.0, -0.01, 0.01)

    u = shape.size
    x, front, back = limb(0.5)
    _stone(mesh, x, front, back, shape.z(0.5), u * 0.013 * (0.8 + 0.2 * level), stone, metal)
    for share in (0.40, 0.60, 0.22, 0.78, 0.30, 0.70)[:2 * level]:
        x, front, back = limb(share)
        mesh.add(ball((x, (front + back) / 2, shape.z(share)), u * 0.015, metal, rz=u * 0.012, segments=7, rings=4))
    if level == 1:
        return
    reach = u * (0.035 if level == 2 else 0.060)
    for share, up in ((0.985, 1), (0.015, -1)):
        x, front, back = limb(share)
        mesh.add(tube([(x, 0, shape.z(share)), (x - reach * 0.3, 0, shape.z(share) + up * reach * 0.6),
                       (x - reach * 1.1, 0, shape.z(share) + up * reach)], (u * 0.009, u * 0.008, u * 0.001), metal, sides=5))
    for share, up in ((0.42, -1), (0.58, 1)):
        x, front, back = limb(share)
        mesh.add(spike((x, 0, shape.z(share)), (x - reach, 0, shape.z(share) + up * reach * 0.9), u * 0.007, metal, sides=4))
    if level == 3:
        for share in (0.14, 0.26, 0.34, 0.66, 0.74, 0.86):
            x, front, back = limb(share)
            mesh.add(glowing(ball((x - u * 0.010, 0, shape.z(share)), u * 0.008, RUNE, rz=u * 0.013, segments=6, rings=4), 1.0))


def _crossbow(mesh, shape, level, metal, stone) -> None:
    prod = max((i / 100 for i in range(50, 95)), key=lambda s: round(shape.width(s), 4))
    cut, u = shape.at(prod), shape.size
    _stone(mesh, 0.0, cut[2], cut[3], shape.z(prod - 0.10), u * 0.020 * (0.8 + 0.2 * level), stone, metal)
    for share in (0.22, 0.30, 0.08)[:level]:
        if shape.width(share) < u * 0.17:       # not over the crank
            _band(mesh, shape, share, u * 0.022, metal, 1.25)
    if level == 1:
        return
    reach = u * (0.06 if level == 2 else 0.11)
    for side, x in ((-1, cut[0]), (1, cut[1])):
        mesh.add(spike((x, 0, shape.z(prod)), (x + side * reach * 0.55, 0, shape.z(prod) - reach), u * 0.013, metal, sides=5))
        mesh.add(spike((side * u * 0.05, 0, shape.z(prod + 0.02)), (side * u * 0.09, 0, shape.z(prod + 0.02) + reach),
                       u * 0.012, metal, sides=5))
    if level == 3:
        _runes(mesh, shape, (0.18, 0.24, 0.38, 0.44), u * 0.016)


def _dart(mesh, shape, level, metal, stone) -> None:
    for share in (0.45, 0.58, 0.32)[:level]:
        _band(mesh, shape, share, shape.size * 0.030, metal, 1.7)
    cut, r = shape.at(0.66), shape.size * 0.026
    _stone(mesh, 0.0, cut[2], cut[3], shape.z(0.66), r, stone, metal)
    if level > 1:
        for side in (-1, 1):
            mesh.add(spike((0, 0, shape.z(0.70)), (side * shape.size * 0.05 * level, 0, shape.z(0.56)), r * 0.6, metal, sides=4))
    if level == 3:
        _runes(mesh, shape, (0.38, 0.51), shape.size * 0.022)


def _fist(mesh, shape, level, metal, stone) -> None:
    """Iron fists and hurled stones: a jewel on the front, then spikes and runes."""
    cut, u = shape.at(0.45), shape.size
    x = (cut[0] + cut[1]) / 2
    _stone(mesh, x, cut[2], cut[3], shape.z(0.45), u * 0.075 * (0.8 + 0.2 * level), stone, metal)
    top = shape.at(0.93)
    if level > 1 and top:
        for i in range(4):
            spot = top[0] + (top[1] - top[0]) * (i + 0.5) / 4
            mesh.add(spike((spot, (top[2] + top[3]) / 2, shape.z(0.95)),
                           (spot, (top[2] + top[3]) / 2, shape.z(0.98) + u * (0.05 if level == 2 else 0.12)),
                           u * 0.040, metal, sides=5))
    if level == 3:
        for side in (0.18, 0.82):
            _runes(mesh, shape, (0.30, 0.62), u * 0.075, side)


def _plain(mesh, shape, level, metal, stone, stem) -> None:
    """Stars, boomerangs and slings: jewels at the middle and the far points."""
    points = mesh.vertices
    spans = [max(p[a] for p in points) - min(p[a] for p in points) for a in range(3)]
    middle = [(max(p[a] for p in points) + min(p[a] for p in points)) / 2 for a in range(3)]
    far = sorted(points, key=lambda p: -sum((p[a] - middle[a]) ** 2 for a in range(3)))
    sharp = stem == "shuriken"
    r, chosen, inward = max(spans) * (0.030 if sharp else 0.046), [], 0.62 if sharp else 0.88
    for point in far:
        if all(sum((point[a] - other[a]) ** 2 for a in range(3)) > (max(spans) * 0.35) ** 2 for other in chosen):
            chosen.append(point)
    for point in chosen[:2 * level]:
        spot = [middle[a] + (point[a] - middle[a]) * inward for a in range(3)]
        if spans[2] == min(spans):              # it lies flat: the jewel sits on top
            spot[2] = max(p[2] for p in points if abs(p[0] - spot[0]) + abs(p[1] - spot[1]) < max(spans) * 0.2)
        mesh.add(ball(tuple(spot), r * 0.95, metal, segments=7, rings=4))
        mesh.add(glowing(ball(tuple(spot), r * 1.02, RUNE if level == 3 else stone, ry=r * 1.15, rz=r * 0.62,
                              segments=7, rings=4), 0.8))


def dress(mesh: Mesh, stem: str, level: int) -> Mesh:
    """The weapon ``stem`` with the look of its upgrade level."""
    level = max(0, min(MAX_WEAPON_LOOK, int(level)))
    if not level or stem in UNIQUE_LOOKS:
        return mesh
    shape, out = _Shape(mesh), _repaint(mesh, level)
    adorn = (_blade if stem in _BLADES else _head if stem in _HEADS else _pole if stem in _POLES else
             _bow if stem in _BOWS else _crossbow if stem in _CROSSBOWS else _dart if stem in _DARTS else
             _fist if stem in _FISTS else partial(_plain, stem=stem))
    adorn(out, shape, level, _TONES[level][3], _TONES[level][4])
    return out


__all__ = ["dress"]
