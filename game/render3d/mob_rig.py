"""Jointed creatures: a mesh whose parts hang on named bones.

A :class:`Puppet` collects parts in the rest pose (feet on z = 0, looking down
+Y, so the creature's right hand is at +X) and gives back an ordinary ``Mesh``
with a :class:`Rig` on it.  The model editor, the icons and the previews see a
normal mesh; the renderer bends it with :func:`posed`.

A pose is ``{bone: (rx, ry, rz, dx, dy, dz)}`` in degrees and model units,
relative to the rest pose and to the parent bone:

* +rx swings what hangs down forward and tips what stands up backward,
* +ry tips what stands up to the right (+X), +rz turns to the left,
* ``dx, dy, dz`` move the bone; a seventh number scales it around its joint.

``pose[FREE]`` holds bones that have come off: they take the same numbers, but
relative to the rest pose alone, whatever their parent does.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

import numpy as np

from game.render3d.geometry import Mesh

Pose = dict[str, tuple]
FREE = "free"
REST = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0)


class Rig:
    """The joints of one finished mesh."""

    def __init__(self, family: str, attacks: tuple[str, ...], ranged: tuple[str, ...],
                 death: str, joints: dict[str, tuple], owner: list[str],
                 options: dict) -> None:
        self.family = family
        self.attacks = attacks
        self.ranged = ranged or attacks
        self.death = death
        self.names = list(joints)
        self.index = {name: i for i, name in enumerate(self.names)}
        self.parent = [self.index[joints[n][0]] if joints[n][0] else -1 for n in self.names]
        self.pivot = np.array([joints[n][1] for n in self.names], float)
        self.pivots = [tuple(map(float, joints[n][1])) for n in self.names]
        self._basis = None
        self.soft: dict[int, dict[str, float]] = {}     # cloth: vertex -> share of every bone
        self.shared = np.zeros(0, np.int64)     # the faces of that cloth
        self.owner = np.array([self.index[name] for name in owner], np.int32)
        self.options = options
        self.height = 1.0

    def basis(self, verts, normals, centers, corners) -> np.ndarray:
        """Every point spread over its bone's four columns, once per mesh.

        A pose is then one product of this table with the stacked bone
        matrices, whatever the number of bones.
        """
        if self._basis is None or self._basis[0] is not verts:
            faces = self.owner[corners[:, 0]]
            owner = np.concatenate((self.owner, faces, faces))
            points = np.concatenate((verts, centers, normals))
            table = np.zeros((len(points), 4 * len(self.names)))
            rows = np.arange(len(points))
            for axis in range(3):
                table[rows, owner * 4 + axis] = points[:, axis]
            solid = len(verts) + len(centers)       # normals only turn
            table[rows[:solid], owner[:solid] * 4 + 3] = 1.0
            for vertex, shares in self.soft.items():
                table[vertex] = 0.0
                for name, share in shares.items():
                    column = self.index[name] * 4
                    table[vertex, column:column + 4] = (*(verts[vertex] * share), share)
            self.shared = np.flatnonzero(np.isin(corners, list(self.soft)).any(axis=1))
            self._basis = (verts, table)
        return self._basis[1]


class Puppet:
    """Builds a jointed mesh part by part."""

    def __init__(self, family: str, attacks: Iterable[str], death: str,
                 ranged: Iterable[str] = (), quality: float = 1.0, **options) -> None:
        self.family, self.attacks, self.ranged = family, tuple(attacks), tuple(ranged)
        self.death, self.options = death, options
        self.q = quality
        self.joints: dict[str, tuple] = {"root": (None, (0.0, 0.0, 0.0))}
        self.owner: list[str] = []
        self.soft: dict[int, dict[str, float]] = {}
        self.out = Mesh()

    def bone(self, name: str, parent: str, pivot) -> "Puppet":
        """Parents come first."""
        assert parent in self.joints, parent
        self.joints[name] = (parent, tuple(pivot))
        return self

    def sides(self, count: int, least: int = 3) -> int:
        """Fewer sides on the copy that is drawn from afar."""
        return max(least, round(count * self.q))

    @property
    def fine(self) -> bool:
        """Small details only belong on the near copy."""
        return self.q > 0.8

    def put(self, bone: str, *meshes: Mesh) -> "Puppet":
        for mesh in meshes:
            assert bone in self.joints, bone
            self.out.add(mesh)
            self.owner += [bone] * len(mesh.vertices)
        return self

    def drape(self, bone: str, cloth: Mesh, shares) -> "Puppet":
        """Cloth on ``bone`` that other bones pull along: ``shares(x, y, z)`` is ``{bone: 0..1}``."""
        self.put(bone, cloth)
        for i, place in enumerate(cloth.vertices, len(self.owner) - len(cloth.vertices)):
            pull = {name: share for name, share in shares(*place).items() if share > 0.0}
            if pull:
                self.soft[i] = {bone: 1.0 - sum(pull.values()), **pull}
        return self

    def mesh(self) -> Mesh:
        rig = Rig(self.family, self.attacks, self.ranged, self.death, self.joints,
                  self.owner, self.options)
        rig.soft = self.soft
        rig.height = max(v[2] for v in self.out.vertices)
        self.out.rig = rig
        return self.out


# ---------------------------------------------------------------------------
# Posing
# ---------------------------------------------------------------------------

def blend(a: Pose, b: Pose, t: float) -> Pose:
    """``a`` turned into ``b``; a missing bone is at rest."""
    if t <= 0.0:
        return a
    if t >= 1.0:
        return b
    out = {}
    for name in (a.keys() | b.keys()) - {FREE}:
        p, q = a.get(name, REST), b.get(name, REST)
        if len(p) < 7:
            p = (*p, *REST[len(p):])
        if len(q) < 7:
            q = (*q, *REST[len(q):])
        out[name] = tuple(x + (y - x) * t for x, y in zip(p, q))
    return out


def added(a: Pose, b: Pose) -> Pose:
    """Two poses on top of each other (breathing over a stance)."""
    out = dict(a)
    for name, extra in b.items():
        base = out.get(name)
        if base is None:
            out[name] = extra
            continue
        base, extra = (*base, *REST[len(base):]), (*extra, *REST[len(extra):])
        out[name] = (*(x + y for x, y in zip(base[:6], extra[:6])), base[6] * extra[6])
    return out


def mirrored(pose: Pose) -> Pose:
    """The same pose with left and right exchanged."""
    out = {}
    for name, value in pose.items():
        if name.endswith("L"):
            name = name[:-1] + "R"
        elif name.endswith("R"):
            name = name[:-1] + "L"
        rx, ry, rz, dx, dy, dz, size = (*value, *REST[len(value):])
        out[name] = (rx, -ry, -rz, -dx, dy, dz, size)
    return out


def _turn(rx: float, ry: float, rz: float) -> tuple:
    """Rotation about x, then y, then z (degrees), row by row."""
    rx, ry, rz = math.radians(rx), math.radians(ry), math.radians(rz)
    cx, sx, cy, sy, cz, sz = (math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry),
                              math.cos(rz), math.sin(rz))
    return (cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx,
            sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx,
            -sy, cy * sx, cy * cx)


_WHOLE = ((1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0))


def transforms(rig: Rig, pose: Pose) -> tuple[np.ndarray, np.ndarray]:
    """World rotation (with scale) and offset of every bone.

    Plain floats: for a dozen 3x3 matrices they are far quicker than arrays.
    """
    free = pose.get(FREE) or {}
    done = []
    for i, name in enumerate(rig.names):
        loose = free.get(name)
        value = loose or pose.get(name)
        up = _WHOLE if loose or rig.parent[i] < 0 else done[rig.parent[i]]
        if value is None:
            done.append(up)
            continue
        value = (*value, *REST[len(value):])        # short poses only turn
        k = value[6]
        a, b, c, d, e, f, g, h, m = (part * k for part in _turn(value[0], value[1], value[2]))
        x, y, z = rig.pivots[i]
        u = x + value[3] - a * x - b * y - c * z
        v = y + value[4] - d * x - e * y - f * z
        w = z + value[5] - g * x - h * y - m * z
        if up is not _WHOLE:
            (A, B, C, D, E, F, G, H, M), (U, V, W) = up
            a, b, c, d, e, f, g, h, m, u, v, w = (
                A * a + B * d + C * g, A * b + B * e + C * h, A * c + B * f + C * m,
                D * a + E * d + F * g, D * b + E * e + F * h, D * c + E * f + F * m,
                G * a + H * d + M * g, G * b + H * e + M * h, G * c + H * f + M * m,
                A * u + B * v + C * w + U, D * u + E * v + F * w + V, G * u + H * v + M * w + W)
        done.append(((a, b, c, d, e, f, g, h, m), (u, v, w)))
    return (np.array([turn for turn, _move in done]).reshape(-1, 3, 3),
            np.array([move for _turn_, move in done]))


def posed(rig: Rig, pose: Pose, verts, normals, centers, corners):
    """The mesh arrays bent into ``pose``: vertices, normals, centres."""
    turns, moves = transforms(rig, pose)
    bones = np.concatenate((turns.transpose(0, 2, 1), moves[:, None, :]), axis=1).reshape(-1, 3)
    out = rig.basis(verts, normals, centers, corners) @ bones
    first, second = len(verts), len(verts) + len(centers)
    bent, turned, middles = out[:first], out[second:], out[first:second]
    shared = rig.shared
    if len(shared):         # no single bone knows how a face of bent cloth lies
        ring = bent[corners[shared]]
        middles[shared] = ring.mean(axis=1)
        normal = np.cross(ring[:, 1] - ring[:, 0], ring[:, 2] - ring[:, 0])
        normal += np.cross(ring[:, 2] - ring[:, 0], ring[:, -1] - ring[:, 0])
        turned[shared] = normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-9)[:, None]
    return bent, turned, middles


__all__ = ["Rig", "Puppet", "Pose", "REST", "blend", "added", "mirrored", "transforms", "posed"]
