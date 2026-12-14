"""Private draft replacement for the game's procedural evil-eye builder.

Uses the game's tile-space, flat-colour Mesh API; no game files are modified.
The named IDs and each part's self-contained geometry make editor selections
stable and editable.  Coordinates are Z-up; the iris looks mostly upward.
"""
from __future__ import annotations

import math

from game.render3d.geometry import Color, Face, Mesh, shade, sphere
from game.render3d.detail_kit import ball, spike, tube


# The sclera is an ellipsoid; this frame points the pupil mostly up and a
# little toward +X, retaining the original high-angle-camera gaze.
_AXIS = (0.24, 0.0, math.sqrt(1.0 - 0.24 ** 2))
_U = (_AXIS[2], 0.0, -_AXIS[0])
_V = (0.0, 1.0, 0.0)
_CENTER_Z = 0.54
_RX, _RY, _RZ = 0.34, 0.34, 0.28


def _eye_direction(theta: float, angle: float) -> tuple[float, float, float]:
    c, s = math.cos(theta), math.sin(theta)
    ca, sa = math.cos(angle), math.sin(angle)
    return tuple(c * _AXIS[i] + s * (ca * _U[i] + sa * _V[i])
                 for i in range(3))


def _eye_point(direction, lift: float = 0.0):
    # A small scale-out keeps overlays visible over the faceted sclera.
    return (direction[0] * (_RX + lift),
            direction[1] * (_RY + lift),
            _CENTER_Z + direction[2] * (_RZ + lift))


def _polar_point(theta: float, angle: float, lift: float = 0.0):
    return _eye_point(_eye_direction(theta, angle), lift)


def _cap(bands, colors, segments=20, lift=0.012) -> Mesh:
    """Conforming ellipsoid cap, with one editable part per iris/pupil."""
    verts = [_polar_point(0.0, 0.0, lift)]
    for theta in bands:
        for i in range(segments):
            verts.append(_polar_point(theta, math.tau * i / segments, lift))
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append(Face((0, 1 + i, 1 + j), colors[0]))
    for ring in range(len(bands) - 1):
        row = 1 + ring * segments
        nxt = row + segments
        for i in range(segments):
            j = (i + 1) % segments
            # Subtle radial colour variation gives the magenta iris depth.
            tone = 0.91 + 0.12 * (0.5 + 0.5 * math.cos(i * 2.4))
            faces.append(Face((row + i, nxt + i, nxt + j, row + j),
                              shade(colors[ring + 1], tone)))
    return Mesh(verts, faces)


def _add_named(mesh: Mesh, part: Mesh, name: str) -> None:
    """Record a separately editable part and assign a deterministic ID."""
    mesh.add(part)
    mesh.parts[-1].id = name
    mesh.face_parts[-len(part.faces):] = [name] * len(part.faces)


def build_evil_eye(color: Color, accent: Color | None = None) -> Mesh:
    """Giant bloodshot, upward-looking eye on a fleshy tendrilled base."""
    accent = accent or shade(color, 0.66)
    mesh = Mesh()

    # Original proportions and colours: squat fleshy mass below a large white
    # globe, with a darker palette-colour base and reddish-purple detail.
    _add_named(mesh, sphere(0.44, 0.44, 0.20, shade(color, 0.80),
                            segments=16, rings=6, z0=0.02), "flesh_base")

    # Six sweeping, tapering feelers follow the footprint rather than the old
    # rectangular stumps.  Each can be selected/moved independently.
    for i in range(6):
        a = math.tau * i / 6 + 0.40
        sweep = 1 if i % 2 == 0 else -1
        points = []
        for radius, da, z in ((0.29, 0.0, 0.20), (0.37, 0.02 * sweep, 0.16),
                              (0.45, 0.12 * sweep, 0.11), (0.51, 0.23 * sweep, 0.08)):
            points.append((radius * math.cos(a + da), radius * math.sin(a + da), z))
        _add_named(mesh, tube(points, [0.078, 0.067, 0.042, 0.012],
                              shade(accent, 0.96 + 0.035 * i), sides=6,
                              tones=[1.0, 1.04, 1.12]), f"tendril_{i:02d}")

    _add_named(mesh, sphere(_RX, _RY, _RZ, (240, 234, 222),
                            segments=20, rings=10, z0=0.26), "sclera")

    # Raised living eyelid, hugging the globe near its equator. The closed
    # loop is built in a single editable part, with six fleshy lash spikes.
    lid = [(0.325 * math.cos(math.tau * i / 20),
            0.325 * math.sin(math.tau * i / 20),
            0.395 + 0.012 * math.sin(math.tau * i / 5)) for i in range(21)]
    _add_named(mesh, tube(lid, 0.045, shade(color, 1.04), sides=6, caps=False), "eyelid")
    for i in range(6):
        a = math.tau * (i + 0.18) / 6
        base = (0.325 * math.cos(a), 0.325 * math.sin(a), 0.405)
        tip = (0.385 * math.cos(a + 0.10), 0.385 * math.sin(a + 0.10), 0.55 + 0.02 * (i % 2))
        _add_named(mesh, spike(base, tip, 0.035, shade(color, 1.14), sides=5),
                   f"lash_{i:02d}")

    # Branching red vessels lie close to the globe surface rather than flat
    # bars across its top; the centre is reserved for the iris.
    for i in range(8):
        a = math.tau * i / 8 + 0.12
        wobble = 1 if i % 2 else -1
        coords = [(0.52, a), (0.74, a + 0.07 * wobble),
                  (0.98, a - 0.04 * wobble), (1.24, a + 0.08 * wobble)]
        points = [_polar_point(t, ang, 0.015) for t, ang in coords]
        _add_named(mesh, tube(points, [0.006, 0.008, 0.007, 0.004],
                              (198, 66, 66), sides=4, caps=False), f"vein_{i:02d}")
        branch = [_polar_point(0.83, a + 0.02 * wobble, 0.016),
                  _polar_point(0.99, a + 0.15 * wobble, 0.016),
                  _polar_point(1.12, a + 0.22 * wobble, 0.016)]
        _add_named(mesh, tube(branch, [0.005, 0.004, 0.0025], (185, 57, 61),
                              sides=4, caps=False), f"vein_branch_{i:02d}")

    # Real curved concentric caps replace the floating flat discs. The outer
    # dark limbal ring, rose-magenta iris and black pupil keep the old palette.
    _add_named(mesh, _cap([0.20, 0.36, 0.47],
                          [(143, 37, 121), (178, 58, 150), (117, 35, 104)],
                          segments=20, lift=0.018), "iris")
    _add_named(mesh, _cap([0.185], [(22, 8, 22)], segments=16, lift=0.023), "pupil")
    # Highlight offset across the iris/pupil; separate and editable.
    for i, (theta, a, radius) in enumerate(((0.095, 0.8, 0.018), (0.145, 3.8, 0.007))):
        p = _polar_point(theta, a, 0.027)
        _add_named(mesh, ball(p, radius, (250, 246, 250),
                              segments=6, rings=4), f"eye_glint_{i:02d}")

    # Keep the first 29 editor IDs associated with the same kinds of features
    # as the original eye. Additional branches follow after those IDs.
    named = {part.id: part.mesh for part in mesh.parts}
    out = Mesh()
    out.add(named.pop('flesh_base'))
    for i in range(5):
        out.add(named.pop(f'tendril_{i:02d}'))
        a = math.tau * i / 6 + .40 + .23 * (1 if i % 2 == 0 else -1)
        p = (.505 * math.cos(a), .505 * math.sin(a), .08)
        tip = (.535 * math.cos(a), .535 * math.sin(a), .072)
        out.add(spike(p, tip, .011, shade(accent,1.2), sides=4))
    for name in ['eyelid', 'sclera']:
        out.add(named.pop(name))
    for i in range(7):
        out.add(named.pop(f'vein_{i:02d}'))
    for name in ['iris', 'pupil', 'eye_glint_00']:
        out.add(named.pop(name))
    for i in range(6):
        out.add(named.pop(f'lash_{i:02d}'))
    for part in named.values():
        out.add(part)
    return out
