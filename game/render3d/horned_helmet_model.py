"""BG1 Horned Helmet: a clean, articulated, 300+ face low-poly model.

Coordinates match the hero rig: the local origin sits at hero z = 0.90, so a
helmet placed at offset ``(0, 0, 0.90)`` wraps the head at z ~ 1.03.  The
ground/inventory model is the same mesh lifted just off the floor.  Every
piece is a separate named part, so the model editor and the live override
layer can select, hide, move, rotate and recolor it.

The face stays open: the dome shell is cut away in front below the brow line,
a narrow nasal bar guards the nose, and the cheek plates frame the face
without covering the eyes.
"""

from __future__ import annotations

import math

from game.render3d.geometry import (
    Color, Face, Mesh, Vec3, box, cylinder, octahedron, shade,
)

STEEL: Color = (176, 182, 194)
STEEL_LIGHT: Color = (220, 226, 236)
STEEL_MID: Color = (154, 162, 176)
STEEL_DARK: Color = (104, 112, 126)
ACCENT: Color = (208, 184, 124)

_GROUND_LIFT = 0.08


def _outward(indices: tuple[int, ...], vertices: list[Vec3],
             center: Vec3) -> tuple[int, ...]:
    """Return the face indices wound so the normal points away from center."""
    a, b, c = vertices[indices[0]], vertices[indices[1]], vertices[indices[2]]
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    cx = sum(vertices[i][0] for i in indices) / len(indices)
    cy = sum(vertices[i][1] for i in indices) / len(indices)
    cz = sum(vertices[i][2] for i in indices) / len(indices)
    if nx * (cx - center[0]) + ny * (cy - center[1]) + nz * (cz - center[2]) < 0.0:
        return tuple(reversed(indices))
    return indices


def _rename_last(mesh: Mesh, part_id: str) -> None:
    part = mesh.parts[-1]
    old = part.id
    part.id = part_id
    mesh.face_parts = [part_id if pid == old else pid for pid in mesh.face_parts]


def _add(mesh: Mesh, part_id: str, part: Mesh,
         offset: Vec3 = (0.0, 0.0, 0.0)) -> None:
    mesh.add(part, offset=offset)
    _rename_last(mesh, part_id)


def _dome_shell() -> Mesh:
    """Ellipsoid dome with a real front face cutout (no solid visor block)."""
    rx, ry, rz, cz = 0.178, 0.170, 0.150, 0.128
    n_phi = 16
    thetas_deg = (0.0, 18.0, 36.0, 54.0, 72.0, 90.0, 108.0)
    vertices: list[Vec3] = []
    rings: list[list[int]] = []
    vertices.append((0.0, 0.0, cz + rz))
    rings.append([0] * n_phi)
    for deg in thetas_deg[1:]:
        theta = math.radians(deg)
        ring: list[int] = []
        for j in range(n_phi):
            phi = -math.pi + math.tau * j / n_phi
            ring.append(len(vertices))
            vertices.append((
                rx * math.sin(theta) * math.sin(phi),
                -ry * math.sin(theta) * math.cos(phi),
                cz + rz * math.cos(theta),
            ))
        rings.append(ring)

    center: Vec3 = (0.0, 0.0, cz)
    faces: list[Face] = []
    for j in range(n_phi):
        idx = (rings[0][0], rings[1][j], rings[1][(j + 1) % n_phi])
        faces.append(Face(_outward(idx, vertices, center), shade(STEEL, 1.02)))
    for row in range(1, len(rings) - 1):
        theta_mid = math.radians((thetas_deg[row] + thetas_deg[row + 1]) * 0.5)
        for j in range(n_phi):
            phi_mid = -math.pi + math.tau * (j + 0.5) / n_phi
            # Open face: skip the two front rings inside +/- 50 degrees.
            if abs(phi_mid) < math.radians(50.0) and theta_mid > math.radians(72.0):
                continue
            idx = (
                rings[row][j],
                rings[row][(j + 1) % n_phi],
                rings[row + 1][(j + 1) % n_phi],
                rings[row + 1][j],
            )
            tone = 0.89 + 0.11 * (1.0 - row / (len(rings) - 2.0))
            tone += 0.025 * math.cos(phi_mid)
            faces.append(Face(_outward(idx, vertices, center),
                              shade(STEEL, tone)))
    return Mesh(vertices, faces)


def _frustum(radius_bottom: float, radius_top: float, height: float,
             color: Color, segments: int = 6) -> Mesh:
    """Tapered horn segment: closed sides plus a fan-capped tip."""
    vertices: list[Vec3] = []
    for i in range(segments):
        angle = math.tau * i / segments
        vertices.append((math.cos(angle) * radius_bottom,
                         math.sin(angle) * radius_bottom, 0.0))
    for i in range(segments):
        angle = math.tau * i / segments
        vertices.append((math.cos(angle) * radius_top,
                         math.sin(angle) * radius_top, height))
    tip = len(vertices)
    vertices.append((0.0, 0.0, height))
    center: Vec3 = (0.0, 0.0, height * 0.45)
    faces: list[Face] = []
    for i in range(segments):
        j = (i + 1) % segments
        tone = 0.86 + 0.16 * (0.5 + 0.5 * math.cos(math.tau * (i + 0.5) / segments))
        idx = (i, j, segments + j, segments + i)
        faces.append(Face(_outward(idx, vertices, center), shade(color, tone)))
        cap = (tip, segments + i, segments + j)
        faces.append(Face(_outward(cap, vertices, center), shade(color, 1.10)))
    return Mesh(vertices, faces)


def _shifted(mesh: Mesh, offset: Vec3) -> Mesh:
    """Move a mesh with its parts intact (overrides still rebuild exactly)."""
    ox, oy, oz = offset
    mesh.vertices = [(x + ox, y + oy, z + oz) for x, y, z in mesh.vertices]
    for part in mesh.parts:
        px, py, pz = part.offset
        part.offset = (px + ox, py + oy, pz + oz)
    return mesh


def build_horned_helmet(color: Color | None = None,
                        accent: Color | None = None) -> Mesh:
    """Return the head-space helmet mesh (origin = hero z 0.90).

    ``color``/``accent`` are accepted for the model-builder registry; the
    helmet keeps its own steel and bone palette.
    """
    mesh = Mesh()

    # Domed steel shell with the front face cut open.
    _add(mesh, "dome", _dome_shell())

    # Rolled brow arch following the dome curve above the eyes.
    theta = math.radians(72.0)
    for index, deg in enumerate((-48.0, -24.0, 0.0, 24.0, 48.0)):
        phi = math.radians(deg)
        x = 0.178 * math.sin(theta) * math.sin(phi)
        y = -0.170 * math.sin(theta) * math.cos(phi)
        tangent = math.atan2(0.170 * math.sin(theta) * math.sin(phi),
                             0.178 * math.sin(theta) * math.cos(phi))
        bar = box(0.062, 0.034, 0.040, STEEL_LIGHT, z0=-0.020)
        _add(mesh, f"brow_{index}", bar.rotated_z(tangent),
             offset=(x, y, 0.132 + 0.150 * math.cos(theta)))
    _add(mesh, "brow_stud", octahedron(0.023, ACCENT),
         offset=(0.0, -0.174, 0.164))

    # Crest ridge from the brow over the crown to the back.
    for index, deg in enumerate((-58.0, -29.0, 0.0, 29.0, 58.0)):
        alpha = math.radians(deg)
        y = 0.170 * math.sin(alpha)
        z = 0.128 + 0.150 * math.cos(alpha)
        beta = math.atan2(-0.150 * math.sin(alpha), 0.170 * math.cos(alpha))
        color = STEEL_LIGHT if index % 2 == 0 else STEEL
        ridge = box(0.028, 0.060, 0.024, color, z0=-0.012)
        _add(mesh, f"crest_{index}", ridge.rotated_x(beta),
             offset=(0.0, y, z + 0.008))

    # Narrow nasal guard: two slim bars, leaving both eyes and cheeks clear.
    _add(mesh, "nasal_upper", box(0.028, 0.028, 0.060, STEEL_LIGHT),
         offset=(0.0, -0.158, 0.122))
    _add(mesh, "nasal_lower", box(0.022, 0.024, 0.060, STEEL),
         offset=(0.0, -0.160, 0.064))

    # Old-style neck lames at the back, kept above the shoulder line.
    _add(mesh, "neck_lame_0", box(0.23, 0.036, 0.055, STEEL_DARK, z0=-0.0275),
         offset=(0.0, 0.150, 0.070))
    _add(mesh, "neck_lame_1", box(0.19, 0.032, 0.045, shade(STEEL_DARK, 0.9),
                                  z0=-0.0225), offset=(0.0, 0.146, 0.030))

    # Side plates, front rims and horn sockets (mirrored left/right).
    for sign, side in ((-1, "l"), (1, "r")):
        temple = box(0.052, 0.108, 0.100, STEEL, z0=-0.050)
        _add(mesh, f"cheek_{side}", temple.rotated_z(-sign * 0.22),
             offset=(sign * 0.132, -0.066, 0.085))
        rim = box(0.018, 0.026, 0.112, STEEL_LIGHT, z0=-0.056)
        _add(mesh, f"face_rim_{side}", rim.rotated_z(-sign * 0.15),
             offset=(sign * 0.112, -0.122, 0.085))
        jaw = box(0.042, 0.080, 0.070, shade(STEEL, 0.86), z0=-0.035)
        _add(mesh, f"jaw_{side}", jaw.rotated_z(-sign * 0.16),
             offset=(sign * 0.128, -0.052, 0.030))
        side_lame = box(0.12, 0.034, 0.050, STEEL_MID, z0=-0.025)
        _add(mesh, f"neck_side_{side}", side_lame.rotated_z(-sign * 0.65),
             offset=(sign * 0.105, 0.112, 0.052))
        socket = cylinder(0.052, 0.038, STEEL_DARK, segments=8, z0=-0.019)
        _add(mesh, f"horn_socket_{side}", socket.rotated_y(sign * 0.95),
             offset=(sign * 0.146, 0.004, 0.156))

        # Compact horns: four tapered round segments each, shorter and thinner
        # than before, curving out then up and a little back inward.
        horn_segments = (
            (0.95, 0.065, 0.044, 0.036, 0.146, 0.156, (190, 168, 122)),
            (0.60, 0.065, 0.035, 0.028, 0.194, 0.190, (206, 186, 138)),
            (0.18, 0.065, 0.027, 0.019, 0.226, 0.240, (220, 202, 156)),
            (-0.25, 0.060, 0.018, 0.009, 0.234, 0.299, (236, 222, 182)),
        )
        for index, (angle, height, r0, r1, bx, bz, color) in enumerate(horn_segments):
            horn = _frustum(r0, r1, height, color, segments=6)
            _add(mesh, f"horn_{side}_{index}",
                 horn.rotated_y(sign * angle),
                 offset=(sign * bx, 0.004 - index * 0.001, bz))
    return mesh


def build_ground_horned_helmet(color: Color | None = None,
                               accent: Color | None = None) -> Mesh:
    """Ground/inventory model: the same parts lifted just off the floor."""
    return _shifted(build_horned_helmet(), (0.0, 0.0, _GROUND_LIFT))
