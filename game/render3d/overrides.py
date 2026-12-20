"""Override layer for model geometry.

The game's model builders produce a Mesh whose ``parts`` list records every
primitive that was added.  An override file (JSON) stores per-model, per-part
transforms (offset / rotation / scale), colors and visibility, plus entirely
new parts.  ``apply_overrides`` rebuilds a mesh from those overrides so the
original builder code stays untouched.

Override file location (first existing wins, otherwise the dev path):
  * ``<project>/assets/model_overrides.json``
  * ``<exe dir>/model_overrides.json``
  * ``./model_overrides.json``
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Any

from game.render3d.geometry import (
    Color, Face, Mesh, Part, Vec3, box, sphere, cone, cylinder, wedge,
    octahedron, ring,
)

_PRIMITIVE_BUILDERS = {
    "box": lambda p: box(float(p.get("w", 0.2)), float(p.get("d", 0.2)),
                        float(p.get("h", 0.2)), _color(p.get("color", [180, 180, 180])),
                        z0=float(p.get("z0", 0.0))),
    "sphere": lambda p: sphere(float(p.get("rx", 0.1)), float(p.get("ry", 0.1)),
                             float(p.get("rz", 0.1)), _color(p.get("color", [180, 180, 180])),
                             segments=int(p.get("segments", 8)), rings=int(p.get("rings", 4)),
                             z0=float(p.get("z0", 0.0))),
    "cone": lambda p: cone(float(p.get("radius", 0.1)), float(p.get("h", 0.2)),
                          _color(p.get("color", [180, 180, 180])),
                          segments=int(p.get("segments", 8)), z0=float(p.get("z0", 0.0))),
    "cylinder": lambda p: cylinder(float(p.get("radius", 0.1)), float(p.get("h", 0.2)),
                                 _color(p.get("color", [180, 180, 180])),
                                 segments=int(p.get("segments", 8)), z0=float(p.get("z0", 0.0))),
    "wedge": lambda p: wedge(float(p.get("w", 0.2)), float(p.get("d", 0.2)),
                            float(p.get("h", 0.2)), _color(p.get("color", [180, 180, 180])),
                            z0=float(p.get("z0", 0.0))),
    "octahedron": lambda p: octahedron(float(p.get("radius", 0.1)),
                                      _color(p.get("color", [180, 180, 180])),
                                      z0=float(p.get("z0", 0.0))),
    "ring": lambda p: ring(float(p.get("radius", 0.2)), float(p.get("width", 0.05)),
                          _color(p.get("color", [180, 180, 180])),
                          segments=int(p.get("segments", 12)), z0=float(p.get("z0", 0.02))),
}


def _color(c) -> Color:
    if c is None:
        return (180, 180, 180)
    if isinstance(c, str):
        c = c.lstrip("#")
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    return tuple(int(x) for x in c)  # type: ignore[return-value]


_DEV_PATH = Path(__file__).resolve().parents[2] / "assets" / "model_overrides.json"
_EXE_DIR = Path(sys.executable).resolve().parent


def overrides_path() -> Path:
    # Dev layout first.  The resolved roots are cached: Path.resolve() hits the
    # filesystem and this function runs on every rendered frame.
    if _DEV_PATH.parent.exists():
        return _DEV_PATH
    # Frozen / installed: next to the executable.
    if _EXE_DIR.exists():
        return _EXE_DIR / "model_overrides.json"
    return Path("model_overrides.json")


def load_overrides() -> dict[str, Any]:
    p = overrides_path()
    if not p.is_file():
        return {}
    try:
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_overrides(data: dict[str, Any]) -> None:
    p = overrides_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _rot_matrix(rx, ry, rz):
    # degrees -> (cos/sin) combined; returns function mapping (x,y,z)
    ax, ay, az = math.radians(rx), math.radians(ry), math.radians(rz)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)

    def transform(v):
        x, y, z = v
        # rotate X
        y1 = y * cx - z * sx
        z1 = y * sx + z * cx
        x1 = x
        # rotate Y
        x2 = x1 * cy + z1 * sy
        z2 = -x1 * sy + z1 * cy
        y2 = y1
        # rotate Z
        x3 = x2 * cz - y2 * sz
        y3 = x2 * sz + y2 * cz
        z3 = z2
        return (x3, y3, z3)

    return transform


def _apply_part_transform(part_mesh: Mesh, offset, scale, rotation, color) -> Mesh:
    """Apply offset/scale/rotation/color to a primitive mesh, returning new mesh."""
    rot = _rot_matrix(*rotation)
    sx, sy, sz = scale
    ox, oy, oz = offset
    new_verts = []
    for vx, vy, vz in part_mesh.vertices:
        rx, ry, rz = rot((vx, vy, vz))
        new_verts.append((ox + rx * sx, oy + ry * sy, oz + rz * sz))
    new_faces = []
    for face in part_mesh.faces:
        if color is not None:
            new_faces.append(Face(tuple(face.indices), color, face.glow))
        else:
            new_faces.append(Face(tuple(face.indices), face.color, face.glow))
    return Mesh(new_verts, new_faces)


def _append_part(out: Mesh, part_mesh: Mesh, part: Part) -> None:
    """Append a transformed mesh and record one part id per face.

    ``Mesh.add(_record=False)`` leaves empty ``face_parts`` entries and records
    no ``parts`` metadata.  Overrides need one valid id per face and a working
    part list, so this helper appends the geometry directly.
    """
    base = len(out.vertices)
    out.vertices.extend(part_mesh.vertices)
    n_before = len(out.faces)
    for face in part_mesh.faces:
        out.faces.append(Face(tuple(i + base for i in face.indices),
                              face.color, face.glow))
    n = len(out.faces) - n_before
    out.face_parts.extend([part.id] * n)
    out.parts.append(part)


def _part_list(mesh: Mesh) -> list[Part]:
    if mesh.parts:
        return list(mesh.parts)
    # Fallback: treat the whole mesh as one part.
    whole = Part(id="whole", mesh=mesh, offset=(0.0, 0.0, 0.0),
                 scale=(1.0, 1.0, 1.0), rotation=(0.0, 0.0, 0.0))
    return [whole]


def overrides_signature() -> tuple[str, int, int] | None:
    """Cheap change marker for the override file (path, mtime, size)."""
    p = overrides_path()
    try:
        st = p.stat()
    except OSError:
        return None
    return (str(p), st.st_mtime_ns, st.st_size)


def has_overrides(sprite: str) -> bool:
    """True when the saved override file has an entry for ``sprite``."""
    data = load_overrides()
    return bool(data.get(sprite))


def apply_overrides(sprite: str, mesh: Mesh) -> Mesh:
    """Return a new mesh with overrides for ``sprite`` applied."""
    data = load_overrides()
    entry = data.get(sprite)
    if not entry:
        return mesh
    parts_override = entry.get("parts", {}) or {}
    new_parts_specs = entry.get("new_parts", []) or []

    out = Mesh()
    for part in _part_list(mesh):
        po = parts_override.get(part.id, {}) if isinstance(parts_override, dict) else {}
        if po.get("hidden"):
            continue
        base_mesh = part.mesh if part.mesh is not None else mesh
        # If part.mesh is None (whole fallback), reconstruct from original mesh vertices
        if part.mesh is None:
            base_mesh = mesh
        off = po.get("offset", part.offset)
        scl = po.get("scale", part.scale)
        rot = po.get("rotation", part.rotation)
        col = po.get("color", part.color)
        if col is not None and not isinstance(col, tuple):
            col = _color(col)
        # For the whole-mesh fallback, base_mesh vertices are absolute; reset offset handling:
        if part.id == "whole" and part.mesh is None:
            # Apply transform relative to model center (origin) — approximate by
            # using vertices as-is with no offset base.
            base_mesh = Mesh(list(mesh.vertices), list(mesh.faces))
        transformed = _apply_part_transform(base_mesh, tuple(off), tuple(scl),
                                           tuple(rot), col)
        pid = part.id if part.id else "whole"
        new_part = Part(id=pid, mesh=part.mesh, offset=tuple(off),
                        scale=tuple(scl), rotation=tuple(rot), color=col)
        _append_part(out, transformed, new_part)

    # New parts
    for _i, spec in enumerate(new_parts_specs):
        prim = spec.get("primitive", "box")
        builder = _PRIMITIVE_BUILDERS.get(prim)
        if builder is None:
            continue
        try:
            prim_mesh = builder(spec.get("params", {}))
        except Exception:
            continue
        off = spec.get("offset", [0, 0, 0])
        scl = spec.get("scale", [1, 1, 1])
        rot = spec.get("rotation", [0, 0, 0])
        col = spec.get("color", None)
        if col is not None:
            col = _color(col)
        else:
            col = None
        if spec.get("hidden"):
            continue
        transformed = _apply_part_transform(prim_mesh, tuple(off), tuple(scl),
                                           tuple(rot), col)
        new_id = spec.get("id", f"new_{_i}")
        new_part = Part(id=new_id, mesh=prim_mesh, offset=tuple(off),
                        scale=tuple(scl), rotation=tuple(rot), color=col)
        _append_part(out, transformed, new_part)

    # An all-hidden override returns an empty mesh on purpose: callers must be
    # able to hide every part.  Do not fall back to the original full mesh.
    return out
