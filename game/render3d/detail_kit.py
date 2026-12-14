"""Shared building blocks for the detailed creature and prop models.

Everything here returns plain :class:`Mesh` objects built from flat-coloured
polygons, so the painter renderer, the model editor and the override layer
treat them exactly like the older primitives.  Faces are wound counter-
clockwise seen from outside (the same convention as ``geometry.box``), which
keeps back-face culling and diffuse lighting correct.

Creatures built with this kit look down local +Y, which is the direction the
renderer turns towards ``entity.facing``.
"""

from __future__ import annotations

import math

from game.render3d.geometry import Color, Face, Mesh, shade

Vec3 = tuple[float, float, float]


# ---------------------------------------------------------------------------
# Small vector helpers
# ---------------------------------------------------------------------------

def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a: Vec3, k: float) -> Vec3:
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _norm(a: Vec3) -> Vec3:
    length = math.sqrt(_dot(a, a)) or 1.0
    return (a[0] / length, a[1] / length, a[2] / length)


def _frame(direction: Vec3, ref: Vec3 | None = None) -> tuple[Vec3, Vec3]:
    """Two unit vectors perpendicular to ``direction`` (right-handed)."""
    w = _norm(direction)
    if ref is None:
        ref = (0.0, 0.0, 1.0) if abs(w[2]) < 0.9 else (0.0, 1.0, 0.0)
    u = _sub(ref, _mul(w, _dot(ref, w)))
    if _dot(u, u) < 1e-9:
        u = (1.0, 0.0, 0.0) if abs(w[0]) < 0.9 else (0.0, 1.0, 0.0)
        u = _sub(u, _mul(w, _dot(u, w)))
    u = _norm(u)
    v = _cross(w, u)
    return u, v


# ---------------------------------------------------------------------------
# Surfaces
# ---------------------------------------------------------------------------

def loft(sections, color: Color, sides: int = 8, cap_bottom: bool = True,
         cap_top: bool = True, phase: float = 0.0, tones=None,
         jag: float = 0.0) -> Mesh:
    """Stack of horizontal elliptical rings joined into one closed surface.

    ``sections`` holds ``(z, rx, ry)`` or ``(z, rx, ry, cx, cy)`` from the
    bottom up.  ``tones`` optionally gives one colour factor per band so a
    single part can carry folds or stripes.  ``jag`` scallops the lowest ring
    (torn hems, roots, flames).
    """
    verts: list[Vec3] = []
    rows = []
    for index, section in enumerate(sections):
        z, rx, ry = section[0], section[1], section[2]
        cx = section[3] if len(section) > 3 else 0.0
        cy = section[4] if len(section) > 4 else 0.0
        row = []
        for seg in range(sides):
            angle = phase + math.tau * seg / sides
            dz = 0.0
            if jag and index == 0:
                dz = jag if seg % 2 else 0.0
            row.append(len(verts))
            verts.append((cx + math.cos(angle) * rx, cy + math.sin(angle) * ry,
                          z + dz))
        rows.append(row)
    faces: list[Face] = []
    for band in range(len(rows) - 1):
        tone = tones[band] if tones else 1.0
        lower, upper = rows[band], rows[band + 1]
        for seg in range(sides):
            nxt = (seg + 1) % sides
            faces.append(Face((lower[seg], lower[nxt], upper[nxt], upper[seg]),
                              shade(color, tone)))
    if cap_top:
        faces.append(Face(tuple(rows[-1]), shade(color, 1.1)))
    if cap_bottom:
        faces.append(Face(tuple(reversed(rows[0])), shade(color, 0.6)))
    return Mesh(verts, faces)


def shell(sections, color: Color, opening: float = 1.2, sides: int = 8,
          tones=None, inner: Color | None = None) -> Mesh:
    """An open, two-sided loft (hoods, cowls, capes, collars).

    The gap of ``opening`` radians faces +Y; the inside uses ``inner`` (a
    darker tone by default) so the hollow reads as depth.
    """
    inner = inner or shade(color, 0.45)
    start = math.pi / 2 + opening / 2
    span = math.tau - opening
    verts: list[Vec3] = []
    rows = []
    for section in sections:
        z, rx, ry = section[0], section[1], section[2]
        cx = section[3] if len(section) > 3 else 0.0
        cy = section[4] if len(section) > 4 else 0.0
        row = []
        for seg in range(sides + 1):
            angle = start + span * seg / sides
            row.append(len(verts))
            verts.append((cx + math.cos(angle) * rx, cy + math.sin(angle) * ry, z))
        rows.append(row)
    faces: list[Face] = []
    for band in range(len(rows) - 1):
        tone = tones[band] if tones else 1.0
        lower, upper = rows[band], rows[band + 1]
        for seg in range(sides):
            quad = (lower[seg], lower[seg + 1], upper[seg + 1], upper[seg])
            faces.append(Face(quad, shade(color, tone)))
            faces.append(Face(tuple(reversed(quad)), inner))
    return Mesh(verts, faces)


def tube(points, radii, color: Color, sides: int = 6, caps: bool = True,
         tones=None, flat: float = 1.0) -> Mesh:
    """A tapered tube through ``points`` (limbs, tails, tentacles, cords).

    Rings are oriented by the bisector of neighbouring segments so bends stay
    closed; ``flat`` squashes the cross-section along the second axis.
    """
    points = [tuple(p) for p in points]
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * len(points)
    count = len(points)
    dirs = []
    for i in range(count):
        if i == 0:
            d = _sub(points[1], points[0])
        elif i == count - 1:
            d = _sub(points[-1], points[-2])
        else:
            d = _add(_norm(_sub(points[i], points[i - 1])),
                     _norm(_sub(points[i + 1], points[i])))
        dirs.append(_norm(d))
    main = _norm(_sub(points[-1], points[0]))
    ref = (0.0, 0.0, 1.0) if abs(main[2]) < 0.9 else (0.0, 1.0, 0.0)
    verts: list[Vec3] = []
    rows = []
    for point, d, radius in zip(points, dirs, radii):
        u, v = _frame(d, ref)
        row = []
        for seg in range(sides):
            angle = math.tau * seg / sides
            off = _add(_mul(u, math.cos(angle) * radius),
                       _mul(v, math.sin(angle) * radius * flat))
            row.append(len(verts))
            verts.append(_add(point, off))
        rows.append(row)
    faces: list[Face] = []
    for band in range(count - 1):
        tone = tones[band] if tones else 1.0
        a, b = rows[band], rows[band + 1]
        for seg in range(sides):
            nxt = (seg + 1) % sides
            faces.append(Face((a[seg], a[nxt], b[nxt], b[seg]), shade(color, tone)))
    if caps:
        faces.append(Face(tuple(rows[-1]), shade(color, 1.05)))
        faces.append(Face(tuple(reversed(rows[0])), shade(color, 0.7)))
    # The (u, v, d) frame is right-handed, so rings run counter-clockwise
    # around the travel direction and these quads already face outward.
    return Mesh(verts, faces)


def ball(center: Vec3, rx: float, color: Color, ry: float | None = None,
         rz: float | None = None, segments: int = 6, rings: int = 4) -> Mesh:
    """A low-poly ellipsoid centred on a point."""
    ry = rx if ry is None else ry
    rz = rx if rz is None else rz
    sections = []
    for ring in range(1, rings):
        phi = math.pi * ring / rings
        sections.append((center[2] - math.cos(phi) * rz, math.sin(phi) * rx,
                         math.sin(phi) * ry, center[0], center[1]))
    mesh = loft(sections, color, sides=segments, cap_bottom=False, cap_top=False,
                phase=math.pi / segments)
    top = len(mesh.vertices)
    mesh.vertices.append((center[0], center[1], center[2] + rz))
    bottom = len(mesh.vertices)
    mesh.vertices.append((center[0], center[1], center[2] - rz))
    last = (rings - 2) * segments
    for seg in range(segments):
        nxt = (seg + 1) % segments
        mesh.faces.append(Face((last + seg, last + nxt, top), shade(color, 1.08)))
        mesh.faces.append(Face((nxt, seg, bottom), shade(color, 0.65)))
    return mesh


def spike(base: Vec3, tip: Vec3, radius: float, color: Color,
          sides: int = 4) -> Mesh:
    """A pointed cone between two points (horns, claws, teeth, thorns)."""
    u, v = _frame(_sub(tip, base))
    verts: list[Vec3] = []
    for seg in range(sides):
        angle = math.tau * seg / sides
        verts.append(_add(base, _add(_mul(u, math.cos(angle) * radius),
                                     _mul(v, math.sin(angle) * radius))))
    apex = len(verts)
    verts.append(tuple(tip))
    faces = [Face((seg, (seg + 1) % sides, apex),
                  shade(color, 0.9 + 0.2 * (seg % 2))) for seg in range(sides)]
    faces.append(Face(tuple(reversed(range(sides))), shade(color, 0.6)))
    return Mesh(verts, faces)


def slab(center: Vec3, w: float, d: float, h: float, color: Color,
         yaw: float = 0.0, pitch: float = 0.0, bevel: float = 0.0) -> Mesh:
    """An oriented box (optionally chamfered on its vertical edges)."""
    x, y, z = w / 2.0, d / 2.0, h / 2.0
    if bevel > 0.0:
        b = min(bevel, x * 0.45, y * 0.45)
        ring = [(-x + b, -y), (x - b, -y), (x, -y + b), (x, y - b),
                (x - b, y), (-x + b, y), (-x, y - b), (-x, -y + b)]
    else:
        ring = [(-x, -y), (x, -y), (x, y), (-x, y)]
    n = len(ring)
    local = [(px, py, -z) for px, py in ring] + [(px, py, z) for px, py in ring]
    faces = [Face(tuple(range(n, 2 * n)), shade(color, 1.15)),
             Face(tuple(reversed(range(n))), shade(color, 0.62))]
    for i in range(n):
        j = (i + 1) % n
        mx = (ring[i][0] + ring[j][0]) * 0.5
        my = (ring[i][1] + ring[j][1]) * 0.5
        tone = 0.84 + 0.16 * (my / max(y, 1e-6) * 0.5 + 0.5 * mx / max(x, 1e-6) * 0.3)
        faces.append(Face((i, j, n + j, n + i), shade(color, max(0.7, tone))))
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy_, sy_ = math.cos(yaw), math.sin(yaw)
    verts = []
    for px, py, pz in local:
        # pitch about X, then yaw about Z
        py, pz = py * cp - pz * sp, py * sp + pz * cp
        px, py = px * cy_ - py * sy_, px * sy_ + py * cy_
        verts.append((center[0] + px, center[1] + py, center[2] + pz))
    return Mesh(verts, faces)


def panel(points, color: Color, thickness: float = 0.0) -> Mesh:
    """A flat polygon (or a thin plate when ``thickness`` > 0).

    ``points`` are listed counter-clockwise seen from the visible side.
    """
    points = [tuple(p) for p in points]
    if thickness <= 0.0:
        verts = list(points)
        back = tuple(reversed(range(len(points))))
        return Mesh(verts, [Face(tuple(range(len(points))), color),
                            Face(back, shade(color, 0.75))])
    a, b, c = points[0], points[1], points[2]
    normal = _norm(_cross(_sub(b, a), _sub(c, b)))
    off = _mul(normal, -thickness)
    verts = list(points) + [_add(p, off) for p in points]
    n = len(points)
    faces = [Face(tuple(range(n)), color),
             Face(tuple(reversed(range(n, 2 * n))), shade(color, 0.7))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(Face((j, i, n + i, n + j), shade(color, 0.85)))
    return Mesh(verts, faces)


def combine(*meshes: Mesh) -> Mesh:
    """Merge meshes into one editor part (no sub-part bookkeeping)."""
    out = Mesh()
    for mesh in meshes:
        out.add(mesh, _record=False)
    out.face_parts = [""] * len(out.faces)
    return out


# ---------------------------------------------------------------------------
# Anatomy
# ---------------------------------------------------------------------------

def hand(wrist: Vec3, direction: Vec3, color: Color, size: float = 1.0,
         claws: Color | None = None, fingers: int = 3, spread: float = 0.5) -> Mesh:
    """A palm with jointed fingers and a thumb pointing along ``direction``."""
    d = _norm(direction)
    u, v = _frame(d)
    palm_len = 0.055 * size
    palm_end = _add(wrist, _mul(d, palm_len))
    parts = [tube([wrist, palm_end], [0.030 * size, 0.034 * size], color,
                  sides=4, flat=0.6)]
    for index in range(fingers):
        t = (index / max(1, fingers - 1) - 0.5) * spread if fingers > 1 else 0.0
        base = _add(palm_end, _mul(u, t * 0.05 * size))
        bend = _add(_mul(d, 0.85), _mul(v, -0.35))
        mid = _add(base, _mul(_norm(_add(d, _mul(u, t * 0.4))), 0.035 * size))
        tip = _add(mid, _mul(_norm(bend), 0.030 * size))
        parts.append(tube([base, mid, tip], [0.011 * size, 0.010 * size,
                                             0.007 * size], color, sides=3,
                          caps=False))
        if claws is not None:
            parts.append(spike(tip, _add(tip, _mul(_norm(bend), 0.035 * size)),
                               0.008 * size, claws, sides=3))
    thumb_base = _add(wrist, _add(_mul(d, 0.02 * size), _mul(u, -0.028 * size)))
    thumb_tip = _add(thumb_base, _add(_mul(d, 0.03 * size), _mul(u, -0.02 * size)))
    parts.append(tube([thumb_base, thumb_tip], [0.012 * size, 0.008 * size], color,
                      sides=3, caps=False))
    return combine(*parts)


def boot(ankle: Vec3, color: Color, size: float = 1.0, toe: float = 0.0,
         sole: Color | None = None) -> Mesh:
    """A shoe/boot or bare foot planted under ``ankle`` and pointing +Y."""
    sole = sole or shade(color, 0.6)
    x, y = ankle[0], ankle[1]
    l = 0.16 * size
    w = 0.085 * size
    parts = [
        loft([(0.012, w * 0.55, l * 0.45, x, y + l * 0.15),
              (ankle[2] * 0.55 + 0.02, w * 0.52, l * 0.40, x, y + l * 0.12),
              (ankle[2] + 0.02, w * 0.48, w * 0.50, x, y)], color, sides=7),
        slab((x, y + l * 0.15, 0.007), w * 1.12, l * 1.02, 0.014, sole),
    ]
    if toe:
        parts.append(spike((x, y + l * 0.5, 0.03 * size),
                           (x, y + l * 0.5 + toe, 0.04 * size + toe * 0.4),
                           0.025 * size, color, sides=4))
    return combine(*parts)


def eye_pair(center: Vec3, spacing: float, radius: float, white: Color,
             pupil: Color | None = (24, 20, 18), glow: bool = False) -> Mesh:
    """Two eyes on the +Y side of a head (optionally a glowing single colour)."""
    parts = []
    for sign in (-1, 1):
        c = (center[0] + sign * spacing, center[1], center[2])
        eye = ball(c, radius, white, ry=radius * 0.6, rz=radius * 0.85,
                   segments=4, rings=2)
        if glow:
            eye = Mesh(eye.vertices, [Face(f.indices, f.color, 0.8) for f in eye.faces])
        parts.append(eye)
        if pupil is not None:
            parts.append(ball((c[0], c[1] + radius * 0.55, c[2]), radius * 0.45,
                              pupil, ry=radius * 0.25, segments=3, rings=2))
    return combine(*parts)


def glowing(mesh: Mesh, amount: float = 0.8) -> Mesh:
    out = Mesh(mesh.vertices, [Face(f.indices, f.color, amount) for f in mesh.faces])
    out.face_parts = list(mesh.face_parts) or [""] * len(out.faces)
    return out


def head(center: Vec3, r: float, skin: Color, style: str = "human",
         eyes: Color = (236, 230, 214), pupil: Color | None = (30, 24, 20),
         glow_eyes: bool = False, brow: Color | None = None,
         jaw_drop: float = 0.0, nose: float = 1.0, ears: str = "round") -> Mesh:
    """A sculpted head looking down +Y: skull, cheeks, jaw, nose, brow, eyes.

    ``style`` tweaks proportions: ``human``, ``goblin`` (big nose, long
    ears), ``gaunt`` (sunken cheeks), ``dwarf`` (broad, low brow).
    """
    cx, cy, cz = center
    wide = {"dwarf": 1.12, "goblin": 0.95, "gaunt": 0.88}.get(style, 1.0)
    deep = {"goblin": 1.05, "gaunt": 1.04}.get(style, 1.0)
    brow = brow or shade(skin, 0.82)
    skull = loft([
        (cz - r * 0.95, r * 0.42 * wide, r * 0.45, cx, cy + r * 0.10),
        (cz - r * 0.70, r * 0.70 * wide, r * 0.72 * deep, cx, cy + r * 0.10),
        (cz - r * 0.25, r * 0.90 * wide, r * 0.88 * deep, cx, cy + r * 0.02),
        (cz + r * 0.25, r * 0.95 * wide, r * 0.98 * deep, cx, cy - r * 0.04),
        (cz + r * 0.68, r * 0.78 * wide, r * 0.84 * deep, cx, cy - r * 0.08),
        (cz + r * 0.95, r * 0.40 * wide, r * 0.46 * deep, cx, cy - r * 0.10),
    ], skin, sides=8, tones=(0.86, 0.94, 1.0, 1.02, 1.06))
    front = cy + r * 0.88 * deep
    parts = [skull]
    # Brow ridge and cheekbones carve the face into planes.
    parts.append(slab((cx, front - r * 0.10, cz + r * 0.30), r * 1.15 * wide,
                      r * 0.26, r * 0.16, brow))
    for sign in (-1, 1):
        parts.append(ball((cx + sign * r * 0.50 * wide, front - r * 0.22,
                           cz - r * 0.12), r * 0.24, shade(skin, 1.04),
                          ry=r * 0.18, rz=r * 0.18, segments=4, rings=2))
    # Jaw and chin.
    jaw = loft([(cz - r * 0.98 - jaw_drop, r * 0.36 * wide, r * 0.22, cx,
                 front - r * 0.32),
                (cz - r * 0.62 - jaw_drop * 0.5, r * 0.62 * wide, r * 0.34, cx,
                 front - r * 0.40),
                (cz - r * 0.30, r * 0.68 * wide, r * 0.36, cx, front - r * 0.46)],
               shade(skin, 0.95), sides=6)
    parts.append(jaw)
    mouth_z = cz - r * 0.50 - jaw_drop * 0.6
    parts.append(slab((cx, front - r * 0.10, mouth_z), r * 0.48 * wide,
                      r * 0.10, r * (0.06 + jaw_drop * 1.6), (44, 22, 24)))
    # Nose.
    nlen = r * 0.34 * nose
    if style == "goblin":
        parts.append(tube([(cx, front - r * 0.08, cz + r * 0.10),
                           (cx, front + nlen * 0.9, cz - r * 0.05),
                           (cx, front + nlen * 1.25, cz - r * 0.28)],
                          [r * 0.16, r * 0.12, r * 0.05], shade(skin, 1.06), sides=5))
    else:
        parts.append(spike((cx, front - r * 0.14, cz - r * 0.06),
                           (cx, front + nlen, cz - r * 0.30), r * 0.15,
                           shade(skin, 1.02), sides=4))
    # Eyes sit in sockets under the brow.
    parts.append(eye_pair((cx, front - r * 0.14, cz + r * 0.08), r * 0.34 * wide,
                          r * 0.15, eyes, pupil, glow=glow_eyes))
    # Ears.
    for sign in (-1, 1):
        ex = cx + sign * r * 0.92 * wide
        if ears == "long":
            parts.append(panel([(ex, cy - r * 0.15, cz + r * 0.20),
                                (ex, cy + r * 0.25, cz + r * 0.05),
                                (ex + sign * r * 1.05, cy - r * 0.30, cz + r * 0.55)]
                               if sign > 0 else
                               [(ex, cy + r * 0.25, cz + r * 0.05),
                                (ex, cy - r * 0.15, cz + r * 0.20),
                                (ex + sign * r * 1.05, cy - r * 0.30, cz + r * 0.55)],
                               shade(skin, 0.98), thickness=r * 0.05))
        elif ears == "round":
            parts.append(ball((ex, cy + r * 0.05, cz), r * 0.10, shade(skin, 0.9),
                              ry=r * 0.18, rz=r * 0.24, segments=4, rings=2))
    return combine(*parts)


def ribcage(center: Vec3, w: float, h: float, bone: Color, count: int = 4,
            depth: float = 0.6) -> Mesh:
    """Curved ribs wrapping forward (+Y) from a spine at ``center``."""
    parts = []
    cx, cy, cz = center
    for index in range(count):
        z = cz + h * 0.5 - index * h / max(1, count - 1) * 0.9
        width = w * (1.0 - 0.10 * index)
        for sign in (-1, 1):
            pts = [(cx, cy - w * 0.15 * depth, z + 0.01),
                   (cx + sign * width * 0.48, cy + w * 0.08 * depth, z - 0.01),
                   (cx + sign * width * 0.40, cy + w * 0.38 * depth, z - 0.03),
                   (cx + sign * width * 0.10, cy + w * 0.48 * depth, z - 0.04)]
            parts.append(tube(pts, [0.016, 0.016, 0.014, 0.012], bone, sides=3,
                              caps=False))
    return combine(*parts)


def fringe(z: float, rx: float, ry: float, length: float, color: Color,
           count: int = 10, cx: float = 0.0, cy: float = 0.0,
           seed: int = 1) -> Mesh:
    """Ragged strips hanging from an ellipse (torn hems, fur, moss, flames)."""
    parts = []
    for index in range(count):
        a0 = math.tau * index / count
        a1 = math.tau * (index + 0.85) / count
        jitter = 0.55 + 0.45 * ((index * 7 + seed * 3) % 5) / 4.0
        p0 = (cx + math.cos(a0) * rx, cy + math.sin(a0) * ry, z)
        p1 = (cx + math.cos(a1) * rx, cy + math.sin(a1) * ry, z)
        mid = (a0 + a1) * 0.5
        tip = (cx + math.cos(mid) * rx * 1.08, cy + math.sin(mid) * ry * 1.08,
               z - length * jitter)
        tone = 0.86 + 0.14 * (index % 2)
        parts.append(panel([p0, p1, tip], shade(color, tone)))
    return combine(*parts)


def hloft(sections, color: Color, sides: int = 8, tones=None,
          cap_front: bool = True, cap_back: bool = True) -> Mesh:
    """A horizontal loft along +Y (bodies of beasts, fish and snakes).

    ``sections`` are ``(y, rx, rz, cx, cz)`` listed from front (+Y) to back;
    ``tones`` follow the same front-to-back order.
    """
    ordered = sorted(sections, key=lambda s: -s[0])
    rings = [(-s[0], s[1], s[2], s[3] if len(s) > 3 else 0.0,
              s[4] if len(s) > 4 else 0.0) for s in ordered]
    mesh = loft(rings, color, sides=sides, tones=tones, cap_bottom=cap_front,
                cap_top=cap_back, phase=math.pi / 2)
    # A +90 degree turn about X (det +1): loft axis +Z -> -Y, ring Y -> up.
    return Mesh([(x, -z, y) for x, y, z in mesh.vertices], mesh.faces)
