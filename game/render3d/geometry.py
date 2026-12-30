"""Tiny dependency-free low-poly mesh toolkit.

Coordinates are in tiles: x/y are horizontal, z points up.  A tile is exactly
one unit, so a dungeon wall is about 1.35 units high and a humanoid is roughly
1.2 units tall.

Everything is plain Python tuples/lists.  The software renderer projects the
faces itself, which keeps the game independent from OpenGL drivers and makes
the 3D view testable in a headless SDL session.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

Color = tuple[int, int, int]
Vec3 = tuple[float, float, float]


@dataclass
class Part:
    """One editable primitive inside a Mesh (for the model editor / overrides)."""
    id: str = ""
    mesh: Optional["Mesh"] = None   # relative primitive geometry
    offset: Vec3 = (0.0, 0.0, 0.0)
    scale: Vec3 = (1.0, 1.0, 1.0)
    rotation: Vec3 = (0.0, 0.0, 0.0)  # degrees rx, ry, rz
    color: Optional[Color] = None      # None keeps the primitive's own color
    hidden: bool = False


def shade(color: Color, factor: float) -> Color:
    return tuple(max(0, min(255, int(c * factor))) for c in color)  # type: ignore[return-value]


def mix(a: Color, b: Color, t: float) -> Color:
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


@dataclass(frozen=True)
class Face:
    indices: tuple[int, ...]
    color: Color
    glow: float = 0.0


class Mesh:
    __slots__ = ("vertices", "faces", "parts", "_next_part", "face_parts", "uvs", "rig")

    def __init__(self, vertices: list[Vec3] | None = None,
                 faces: list[Face] | None = None,
                 uvs: list[tuple[float, float]] | None = None) -> None:
        self.vertices: list[Vec3] = list(vertices or [])
        self.faces: list[Face] = list(faces or [])
        self.parts: list[Part] = []
        self._next_part: int = 0
        self.face_parts: list[str] = []
        # Optional per-vertex UV coordinates (parallel to ``vertices``).
        self.uvs: list[tuple[float, float]] = list(uvs or [])
        self.rig = None         # joints of a creature, see ``mob_rig``

    def add(self, other: "Mesh", offset: Vec3 = (0.0, 0.0, 0.0),
            scale: Vec3 = (1.0, 1.0, 1.0), *, _record: bool = True) -> "Mesh":
        base = len(self.vertices)
        ox, oy, oz = offset
        sx, sy, sz = scale
        n_faces = len(other.faces)
        for vx, vy, vz in other.vertices:
            self.vertices.append((ox + vx * sx, oy + vy * sy, oz + vz * sz))
        if len(other.uvs) == len(other.vertices):
            self.uvs.extend(other.uvs)
        else:
            self.uvs.extend([(0.0, 0.0)] * len(other.vertices))
        for face in other.faces:
            self.faces.append(Face(tuple(i + base for i in face.indices),
                                   face.color, face.glow))
        if _record:
            part_id = f"part_{self._next_part}"
            part = Part(id=part_id, mesh=other,
                        offset=tuple(offset), scale=tuple(scale))
            self.parts.append(part)
            self._next_part += 1
            self.face_parts.extend([part_id] * n_faces)
        else:
            self.face_parts.extend([""] * n_faces)
        return self

    def translated(self, offset: Vec3) -> "Mesh":
        mesh = Mesh()
        mesh.add(self, offset=offset, _record=False)
        mesh.face_parts = list(self.face_parts)
        mesh.uvs = list(self.uvs)
        return mesh

    def rotated_z(self, angle: float) -> "Mesh":
        ca, sa = math.cos(angle), math.sin(angle)
        vertices = [(x * ca - y * sa, x * sa + y * ca, z) for x, y, z in self.vertices]
        m = Mesh(vertices, list(self.faces), list(self.uvs))
        m.face_parts = list(self.face_parts)
        return m

    def rotated_y(self, angle: float) -> "Mesh":
        """Rotate around the vertical axis, for XZ-plane parts (bow limbs)."""
        ca, sa = math.cos(angle), math.sin(angle)
        vertices = [(x * ca + z * sa, y, -x * sa + z * ca)
                    for x, y, z in self.vertices]
        m = Mesh(vertices, list(self.faces), list(self.uvs))
        m.face_parts = list(self.face_parts)
        return m

    def rotated_x(self, angle: float) -> "Mesh":
        """Rotate around the depth axis (used to tilt a held weapon)."""
        ca, sa = math.cos(angle), math.sin(angle)
        vertices = [(x, y * ca - z * sa, y * sa + z * ca) for x, y, z in self.vertices]
        m = Mesh(vertices, list(self.faces), list(self.uvs))
        m.face_parts = list(self.face_parts)
        return m

    def scaled(self, sx: float, sy: float | None = None, sz: float | None = None) -> "Mesh":
        sy = sx if sy is None else sy
        sz = sx if sz is None else sz
        m = Mesh([(x * sx, y * sy, z * sz) for x, y, z in self.vertices],
                 list(self.faces), list(self.uvs))
        m.face_parts = list(self.face_parts)
        return m

    def bounds(self) -> tuple[float, float, float]:
        if not self.vertices:
            return 0.0, 0.0, 0.0
        return (max(abs(v[0]) for v in self.vertices),
                max(abs(v[1]) for v in self.vertices),
                max(v[2] for v in self.vertices))


# ---------------------------------------------------------------------------
# Primitive builders
# ---------------------------------------------------------------------------

def box(w: float, d: float, h: float, color: Color, z0: float = 0.0,
        top: Color | None = None) -> Mesh:
    x, y = w / 2.0, d / 2.0
    vertices = [
        (-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0),
        (-x, -y, z0 + h), (x, -y, z0 + h), (x, y, z0 + h), (-x, y, z0 + h),
    ]
    top_color = top or shade(color, 1.18)
    side = color
    faces = [
        Face((4, 5, 6, 7), top_color),
        Face((0, 1, 5, 4), shade(side, 0.92)),
        Face((1, 2, 6, 5), shade(side, 1.02)),
        Face((2, 3, 7, 6), shade(side, 0.82)),
        Face((3, 0, 4, 7), shade(side, 0.74)),
    ]
    return Mesh(vertices, faces)


def wedge(w: float, d: float, h: float, color: Color, z0: float = 0.0) -> Mesh:
    """A triangular prism, useful for wings and fins."""
    x, y = w / 2.0, d / 2.0
    verts = [(-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0),
             (0.0, -y, z0 + h), (0.0, y, z0 + h)]
    faces = [
        Face((0, 1, 4), shade(color, 0.85)),
        Face((3, 5, 2), shade(color, 0.85)),
        Face((0, 4, 5, 3), shade(color, 1.02)),
        Face((1, 2, 5, 4), shade(color, 1.02)),
    ]
    return Mesh(verts, faces)


def cylinder(radius: float, h: float, color: Color, segments: int = 10,
             z0: float = 0.0) -> Mesh:
    verts: list[Vec3] = []
    for z in (z0, z0 + h):
        for i in range(segments):
            angle = math.tau * i / segments
            verts.append((math.cos(angle) * radius, math.sin(angle) * radius, z))
    top_center = len(verts)
    verts.append((0.0, 0.0, z0 + h))
    faces: list[Face] = []
    for i in range(segments):
        j = (i + 1) % segments
        tone = 0.82 + 0.22 * (0.5 + 0.5 * math.cos(math.tau * i / segments))
        faces.append(Face((i, j, segments + j, segments + i), shade(color, tone)))
        faces.append(Face((segments + i, segments + j, top_center), shade(color, 1.12)))
    return Mesh(verts, faces)


def cone(radius: float, h: float, color: Color, segments: int = 10,
         z0: float = 0.0) -> Mesh:
    verts: list[Vec3] = []
    for i in range(segments):
        angle = math.tau * i / segments
        verts.append((math.cos(angle) * radius, math.sin(angle) * radius, z0))
    apex = len(verts)
    verts.append((0.0, 0.0, z0 + h))
    center = len(verts)
    verts.append((0.0, 0.0, z0))
    faces: list[Face] = []
    for i in range(segments):
        j = (i + 1) % segments
        tone = 0.80 + 0.20 * (0.5 + 0.5 * math.cos(math.tau * i / segments))
        faces.append(Face((i, j, apex), shade(color, tone)))
        faces.append(Face((j, i, center), shade(color, 0.55)))
    return Mesh(verts, faces)


def sphere(rx: float, ry: float, rz: float, color: Color, segments: int = 10,
           rings: int = 6, z0: float = 0.0) -> Mesh:
    verts: list[Vec3] = []
    for ring in range(1, rings):
        phi = math.pi * ring / rings
        sz = math.cos(phi)
        rr = math.sin(phi)
        for seg in range(segments):
            angle = math.tau * seg / segments
            verts.append((math.cos(angle) * rr * rx,
                          math.sin(angle) * rr * ry,
                          z0 + rz + sz * rz))
    top = len(verts)
    verts.append((0.0, 0.0, z0 + 2 * rz))
    bottom = len(verts)
    verts.append((0.0, 0.0, z0))
    faces: list[Face] = []
    for seg in range(segments):
        nxt = (seg + 1) % segments
        faces.append(Face((top, nxt, seg), shade(color, 1.08)))
        last = (rings - 2) * segments
        faces.append(Face((bottom, last + seg, last + nxt), shade(color, 0.62)))
    for ring in range(rings - 2):
        row = ring * segments
        nrow = (ring + 1) * segments
        tone = 0.82 + 0.18 * (1.0 - ring / max(1, rings - 2))
        for seg in range(segments):
            nxt = (seg + 1) % segments
            faces.append(Face((row + seg, row + nxt, nrow + nxt, nrow + seg),
                              shade(color, tone)))
    # Sphere winding is generated inward; reverse it so face normals point
    # outward (back-face culling and diffuse lighting depend on that).
    return Mesh(verts, [Face(tuple(reversed(face.indices)), face.color, face.glow)
                        for face in faces])


def octahedron(radius: float, color: Color, z0: float = 0.0) -> Mesh:
    h = radius * 1.55
    verts: list[Vec3] = [
        (radius, 0, z0 + h), (0, radius, z0 + h), (-radius, 0, z0 + h), (0, -radius, z0 + h),
        (0, 0, z0), (0, 0, z0 + 2 * h),
    ]
    faces = [
        Face((4, 0, 1), shade(color, 0.8)), Face((4, 1, 2), shade(color, 0.9)),
        Face((4, 2, 3), shade(color, 0.8)), Face((4, 3, 0), shade(color, 0.7)),
        Face((5, 1, 0), shade(color, 1.2)), Face((5, 2, 1), shade(color, 1.1)),
        Face((5, 3, 2), shade(color, 1.2)), Face((5, 0, 3), shade(color, 1.3)),
    ]
    # Same handedness fix as sphere().
    return Mesh(verts, [Face(tuple(reversed(face.indices)), face.color, face.glow)
                        for face in faces])


def ground_quad(x0: float, y0: float, x1: float, y1: float, z: float,
                color: Color) -> Mesh:
    verts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return Mesh(verts, [Face((0, 1, 2, 3), color)])


def closed_revolve(profile: list[tuple[float, float]], color: Color,
                   segments: int = 14, z0: float = 0.0,
                   glow: float = 0.0) -> Mesh:
    """Revolve a closed (radius, z) profile loop around the Z axis.

    The profile must be ordered counter-clockwise in the (r, z) plane when
    seen from +y: bottom centre -> bottom rim -> outer wall upwards -> top
    rim -> top centre.  The result is a watertight solid with outward
    winding (no open edges, no flipped faces).
    """
    verts: list[Vec3] = []
    ring_start: list[int] = []
    for r, z in profile:
        ring_start.append(len(verts))
        if r <= 1e-6:
            verts.append((0.0, 0.0, z0 + z))
        else:
            for i in range(segments):
                angle = math.tau * i / segments
                verts.append((math.cos(angle) * r, math.sin(angle) * r, z0 + z))
    faces: list[Face] = []
    count = len(profile)
    for k in range(count):
        k2 = (k + 1) % count
        ra, za = profile[k]
        rb, zb = profile[k2]
        if ra <= 1e-6 and rb <= 1e-6:
            continue
        sa, sb = ring_start[k], ring_start[k2]
        for i in range(segments):
            j = (i + 1) % segments
            tone = 0.84 + 0.20 * (0.5 + 0.5 * math.cos(math.tau * i / segments))
            # Vertical shading: darker at the foot, brighter higher up.
            tone *= 0.86 + 0.20 * max(0.0, min(1.0, (za + zb) * 1.6))
            face_color = shade(color, tone)
            if ra <= 1e-6:
                faces.append(Face((sa, sb + j, sb + i), face_color, glow))
            elif rb <= 1e-6:
                faces.append(Face((sa + i, sa + j, sb), face_color, glow))
            else:
                faces.append(Face((sa + i, sa + j, sb + j, sb + i),
                                  face_color, glow))
    return Mesh(verts, faces)


def closed_torus(radius: float, thickness: float, color: Color,
                 segments: int = 14, tube: float | None = None,
                 z0: float = 0.0, glow: float = 0.0) -> Mesh:
    """A watertight square-section ring (trim, lip or halo)."""
    half_h = max(0.004, thickness * 0.5)
    half_w = max(0.004, (tube if tube is not None else thickness) * 0.5)
    outer = radius + half_w
    inner = max(0.001, radius - half_w)
    zc = z0 + half_h
    profile = [(outer, zc - half_h), (outer, zc + half_h),
               (inner, zc + half_h), (inner, zc - half_h)]
    return closed_revolve(profile, color, segments=segments, glow=glow)


def assign_uv(mesh: "Mesh") -> "Mesh":
    """Fill cylindrical UV coordinates for every vertex of ``mesh``.

    U wraps once around the vertical axis; V runs from the lowest to the
    highest vertex.  Values stay inside [0, 1] so the mesh is UV-mapped for
    textured export while the software renderer keeps using vertex colours.
    """
    if not mesh.vertices:
        mesh.uvs = []
        return mesh
    zs = [v[2] for v in mesh.vertices]
    lo, hi = min(zs), max(zs)
    span = max(1e-6, hi - lo)
    uvs: list[tuple[float, float]] = []
    for x, y, z in mesh.vertices:
        u = (math.atan2(y, x) / math.tau) + 0.5
        v = (z - lo) / span
        uvs.append((max(0.0, min(1.0, u)), max(0.0, min(1.0, v))))
    mesh.uvs = uvs
    return mesh


def ring(radius: float, width: float, color: Color, segments: int = 20,
         z0: float = 0.02) -> Mesh:
    verts: list[Vec3] = []
    for r in (radius - width, radius):
        for i in range(segments):
            angle = math.tau * i / segments
            verts.append((math.cos(angle) * r, math.sin(angle) * r, z0))
    faces: list[Face] = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append(Face((i, j, segments + j, segments + i), color, glow=0.3))
    return Mesh(verts, faces)
