"""Deterministic Stack3D staging -> runtime mesh importer/normalizer.

Reads ``assets_raw/3dstack/<category>/<asset_id>/manifest.json`` and its GLB
(or glTF/OBJ) mesh, normalizes orientation, scale, pivot and ground anchor,
applies polygon/texture gates and writes a cached, software-renderer-native
runtime asset under ``assets/models/`` plus ``assets/models/index.json``.

Guarantees
----------
* ``yaw = 0`` and ground pivot at the bottom of the mesh (game Z = 0,
  glTF Y = 0).  Water clearance stays in the renderer (Goo anchor).
* deterministic: same source + manifest + options -> identical bytes.
* polygon budget: deterministic vertex-cluster reduction above the cap.
* texture budget: oversized PNGs are downscaled to the preset limit.
* no silent overwrite: a differing runtime asset is only replaced with
  ``--force``; identical output is reported as unchanged.

Usage::

    python tools/import_3dstack.py normalize
    python tools/import_3dstack.py normalize --force
    python tools/import_3dstack.py validate assets/models/creature/bog_ooze.json
    python tools/import_3dstack.py inspect assets_raw/3dstack/weapon/iron_oathblade/model.glb
    python tools/import_3dstack.py list
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import os
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILES = ROOT / "assets_raw" / "3dstack" / "style_profiles.json"
DEFAULT_RAW = ROOT / "assets_raw" / "3dstack"
DEFAULT_RUNTIME = ROOT / "assets" / "models"
FORMAT = "sbd-mesh-v1"

COMPONENT = {
    5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2),
    5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4),
}
TYPE_COMPONENTS = {
    "SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9,
    "MAT4": 16,
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _clamp_byte(value: float) -> int:
    return max(0, min(255, int(round(value))))


# ---------------------------------------------------------------------------
# Binary/text mesh readers
# ---------------------------------------------------------------------------

def _identity():
    return [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]]


def _mat_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)]
            for r in range(4)]


def _mat_point(m, p):
    x, y, z = p
    return (m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
            m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
            m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3])


def _node_matrix(node):
    if "matrix" in node:
        m = node["matrix"]
        return [[float(m[c * 4 + r]) for c in range(4)] for r in range(4)]
    tx, ty, tz = node.get("translation", (0.0, 0.0, 0.0))
    qx, qy, qz, qw = node.get("rotation", (0.0, 0.0, 0.0, 1.0))
    sx, sy, sz = node.get("scale", (1.0, 1.0, 1.0))
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw) or 1.0
    qx, qy, qz, qw = qx / norm, qy / norm, qz / norm, qw / norm
    r00 = 1 - 2 * (qy * qy + qz * qz)
    r01 = 2 * (qx * qy - qz * qw)
    r02 = 2 * (qx * qz + qy * qw)
    r10 = 2 * (qx * qy + qz * qw)
    r11 = 1 - 2 * (qx * qx + qz * qz)
    r12 = 2 * (qy * qz - qx * qw)
    r20 = 2 * (qx * qz - qy * qw)
    r21 = 2 * (qy * qz + qx * qw)
    r22 = 1 - 2 * (qx * qx + qy * qy)
    return [[r00 * sx, r01 * sy, r02 * sz, float(tx)],
            [r10 * sx, r11 * sy, r12 * sz, float(ty)],
            [r20 * sx, r21 * sy, r22 * sz, float(tz)],
            [0.0, 0.0, 0.0, 1.0]]


def _decode_accessor(doc, buffers, index):
    acc = doc["accessors"][index]
    if "sparse" in acc:
        raise ValueError("Sparse glTF accessors are not supported by the importer")
    if "bufferView" not in acc:
        return [tuple([0.0] * TYPE_COMPONENTS[acc["type"]]) for _ in range(acc["count"])], acc
    view = doc["bufferViews"][acc["bufferView"]]
    buffer = buffers[view["buffer"]]
    fmt, size = COMPONENT[acc["componentType"]]
    comps = TYPE_COMPONENTS[acc["type"]]
    stride = int(view.get("byteStride") or comps * size)
    start = int(view.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    count = int(acc["count"])
    values = []
    unpack_fmt = "<" + fmt * comps
    for i in range(count):
        item = struct.unpack_from(unpack_fmt, buffer, start + i * stride)
        if acc.get("normalized") and fmt in ("b", "B", "h", "H"):
            if fmt in ("b", "h"):
                lim = 127.0 if fmt == "b" else 32767.0
                item = tuple(max(-1.0, v / lim) for v in item)
            elif fmt == "B":
                item = tuple(v / 255.0 for v in item)
            else:
                item = tuple(v / 65535.0 for v in item)
        values.append(item)
    return values, acc


def _flat(values):
    return [v[0] if isinstance(v, (tuple, list)) and len(v) == 1 else v
            for v in values]


def _read_image_bytes(doc, buffers, base_path: Path, image: dict):
    if "bufferView" in image:
        view = doc["bufferViews"][image["bufferView"]]
        start = int(view.get("byteOffset", 0))
        return buffers[view["buffer"]][start:start + int(view["byteLength"])]
    uri = image.get("uri", "")
    if uri.startswith("data:"):
        return base64.b64decode(uri.split(",", 1)[1])
    path = (base_path / uri).resolve()
    if path.is_file():
        return path.read_bytes()
    return None


def _texture_mean(doc, buffers, base_path: Path, texture_index: int):
    try:
        from PIL import Image
    except Exception:
        return None
    textures = doc.get("textures", [])
    images = doc.get("images", [])
    if not (0 <= texture_index < len(textures)):
        return None
    source = textures[texture_index].get("source")
    if source is None or not (0 <= source < len(images)):
        return None
    data = _read_image_bytes(doc, buffers, base_path, images[source])
    if not data:
        return None
    try:
        with Image.open(io.BytesIO(data)) as image:
            rgb = image.convert("RGB").resize((8, 8))
            pixels = list(rgb.getdata())
    except Exception:
        return None
    if not pixels:
        return None
    return tuple(sum(p[i] for p in pixels) / len(pixels) for i in range(3))


def _material_color(doc, buffers, base_path: Path, mat_index, cache):
    if mat_index in cache:
        return cache[mat_index]
    materials = doc.get("materials", [])
    mat = materials[mat_index] if mat_index is not None and 0 <= mat_index < len(materials) else {}
    pbr = mat.get("pbrMetallicRoughness", {})
    factor = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
    rgb = [linear_to_srgb(c) * 255.0 for c in factor[:3]]
    tex_info = pbr.get("baseColorTexture")
    if tex_info is not None:
        mean = _texture_mean(doc, buffers, base_path, int(tex_info.get("index", 0)))
        if mean is not None:
            # Texture is sRGB; baseColorFactor is linear and multiplies it.
            weight = [linear_to_srgb(c) for c in factor[:3]]
            if all(w > 0.98 for w in weight):
                rgb = list(mean)
            else:
                rgb = [mean[i] * weight[i] for i in range(3)]
    color = tuple(_clamp_byte(v) for v in rgb)
    cache[mat_index] = color
    return color


def _tri_mode(indices, mode: int):
    if mode == 4:
        return [(indices[i], indices[i + 1], indices[i + 2])
                for i in range(0, len(indices) - 2, 3)]
    if mode == 5:
        out = []
        for i in range(len(indices) - 2):
            a, b, c = indices[i], indices[i + 1], indices[i + 2]
            out.append((a, b, c) if i % 2 == 0 else (b, a, c))
        return out
    if mode == 6:
        return [(indices[0], indices[i], indices[i + 1])
                for i in range(1, len(indices) - 1)]
    raise ValueError(f"Unsupported glTF primitive mode: {mode}")


def _load_gltf_doc(doc, buffers, base_path: Path):
    triangles = []
    color_cache = {}
    nodes = doc.get("nodes", [])
    scenes = doc.get("scenes", [])
    if scenes:
        roots = scenes[int(doc.get("scene", 0))].get("nodes", [])
    else:
        children = {c for node in nodes for c in node.get("children", [])}
        roots = [i for i in range(len(nodes)) if i not in children]
    if not nodes and doc.get("meshes"):
        roots = []
        # Mesh-only glTF without nodes: emit every mesh at identity.
        for mesh_idx, mesh in enumerate(doc["meshes"]):
            _append_mesh_primitives(doc, buffers, base_path, triangles,
                                    mesh, _identity(), color_cache)
        return triangles

    def visit(node_index, parent):
        node = nodes[node_index]
        world = _mat_mul(parent, _node_matrix(node))
        if "mesh" in node:
            _append_mesh_primitives(doc, buffers, base_path, triangles,
                                    doc["meshes"][node["mesh"]], world, color_cache)
        for child in node.get("children", []):
            visit(child, world)

    for root in roots:
        visit(root, _identity())
    return triangles


def _append_mesh_primitives(doc, buffers, base_path, triangles, mesh, world, cache):
    for prim in mesh.get("primitives", []):
        attrs = prim.get("attributes", {})
        if "POSITION" not in attrs:
            continue
        pos_values, _acc = _decode_accessor(doc, buffers, attrs["POSITION"])
        positions = [_mat_point(world, tuple(p[:3])) for p in pos_values]
        if "indices" in prim:
            idx_values, _ = _decode_accessor(doc, buffers, prim["indices"])
            indices = [int(v[0] if isinstance(v, (tuple, list)) else v)
                       for v in idx_values]
        else:
            indices = list(range(len(positions)))
        color = _material_color(doc, buffers, base_path,
                                prim.get("material"), cache)
        for i0, i1, i2 in _tri_mode(indices, int(prim.get("mode", 4))):
            if i0 >= len(positions) or i1 >= len(positions) or i2 >= len(positions):
                continue
            triangles.append((positions[i0], positions[i1], positions[i2], color))
    return triangles


def _read_glb(path: Path):
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError("GLB too small")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or length != len(data):
        raise ValueError("Invalid GLB v2 header or length")
    offset = 12
    doc = None
    binary = b""
    while offset + 8 <= len(data):
        size, kind = struct.unpack_from("<I4s", data, offset)
        offset += 8
        chunk = data[offset:offset + size]
        offset += size
        if kind == b"JSON":
            doc = json.loads(chunk.decode("utf-8").rstrip("\x00 "))
        elif kind == b"BIN\x00":
            binary = chunk
    if doc is None:
        raise ValueError("GLB has no JSON chunk")
    buffers = []
    for i, buf in enumerate(doc.get("buffers", [])):
        uri = buf.get("uri")
        if uri is None and i == 0:
            buffers.append(binary)
        elif uri and uri.startswith("data:"):
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        elif uri:
            buffers.append((path.parent / uri).read_bytes())
        else:
            buffers.append(b"")
    return _load_gltf_doc(doc, buffers, path.parent)


def _read_gltf(path: Path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    buffers = []
    for buf in doc.get("buffers", []):
        uri = buf.get("uri", "")
        if uri.startswith("data:"):
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        elif uri:
            buffers.append((path.parent / uri).read_bytes())
        else:
            buffers.append(b"")
    return _load_gltf_doc(doc, buffers, path.parent)


def _read_obj(path: Path):
    vertices = []
    triangles = []
    mtl_colors = {}
    default_color = (168, 154, 132)
    current_color = default_color
    mtllib = None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts[0] == "v" and len(parts) >= 4:
            vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif parts[0] == "mtllib" and len(parts) >= 2:
            mtllib = parts[1]
        elif parts[0] == "usemtl" and len(parts) >= 2:
            current_color = mtl_colors.get(parts[1], default_color)
        elif parts[0] == "f" and len(parts) >= 4:
            idx = []
            for token in parts[1:]:
                first = token.split("/")[0]
                i = int(first)
                idx.append(i - 1 if i > 0 else len(vertices) + i)
            for k in range(1, len(idx) - 1):
                if all(0 <= i < len(vertices) for i in (idx[0], idx[k], idx[k + 1])):
                    triangles.append((vertices[idx[0]], vertices[idx[k]],
                                      vertices[idx[k + 1]], current_color))
    if mtllib:
        mtl_path = path.parent / mtllib
        if mtl_path.is_file():
            mat_name = None
            for raw in mtl_path.read_text(encoding="utf-8", errors="replace").splitlines():
                parts = raw.strip().split()
                if not parts:
                    continue
                if parts[0] == "newmtl":
                    mat_name = " ".join(parts[1:])
                    mtl_colors.setdefault(mat_name, default_color)
                elif parts[0] == "Kd" and mat_name and len(parts) >= 4:
                    mtl_colors[mat_name] = tuple(
                        _clamp_byte(float(v) * 255.0) for v in parts[1:4])
    # Re-apply mtl colors now that mtl was parsed (faces were read before mtl).
    if mtl_colors:
        triangles = _recolor_obj(path, triangles, mtl_colors)
    return triangles


def _recolor_obj(path: Path, triangles, mtl_colors):
    vertices = []
    tris = []
    current = (168, 154, 132)
    mtllib = None
    mtl_loaded = False
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts[0] == "v" and len(parts) >= 4:
            vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif parts[0] == "usemtl" and len(parts) >= 2:
            current = mtl_colors.get(parts[1], (168, 154, 132))
        elif parts[0] == "f" and len(parts) >= 4:
            idx = []
            for token in parts[1:]:
                i = int(token.split("/")[0])
                idx.append(i - 1 if i > 0 else len(vertices) + i)
            for k in range(1, len(idx) - 1):
                if all(0 <= i < len(vertices) for i in (idx[0], idx[k], idx[k + 1])):
                    tris.append((vertices[idx[0]], vertices[idx[k]],
                                 vertices[idx[k + 1]], current))
    return tris


def load_source(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".glb":
        triangles = _read_glb(path)
    elif suffix == ".gltf":
        triangles = _read_gltf(path)
    elif suffix == ".obj":
        triangles = _read_obj(path)
    elif suffix == ".fbx":
        raise ValueError("FBX is not supported; export GLB/glTF/OBJ first")
    else:
        raise ValueError(f"Unsupported mesh format: {suffix}")
    if not triangles:
        raise ValueError(f"No triangle geometry in {path}")
    return triangles


# ---------------------------------------------------------------------------
# Normalization and performance gates
# ---------------------------------------------------------------------------

def _round_point(p, digits=5):
    return tuple(round(float(v), digits) for v in p)


def _weld_triangles(triangles):
    """Return (vertices, faces) with sorted unique vertices; faces keep color."""
    unique = sorted({_round_point(p) for tri in triangles for p in tri[:3]})
    lookup = {p: i for i, p in enumerate(unique)}
    faces = []
    seen = set()
    for a, b, c, color in triangles:
        ia, ib, ic = lookup[_round_point(a)], lookup[_round_point(b)], lookup[_round_point(c)]
        if ia == ib or ib == ic or ia == ic:
            continue
        key = tuple(sorted((ia, ib, ic)))
        if key in seen:
            continue
        seen.add(key)
        faces.append(((ia, ib, ic), tuple(int(x) for x in color)))
    return unique, faces


def _tri_area(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    return 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz)


def _decimate(triangles, max_faces):
    """Deterministic vertex clustering until the triangle budget is met."""
    if len(triangles) <= max_faces:
        return triangles, []
    warnings = []
    points = [p for tri in triangles for p in tri[:3]]
    mins = [min(p[i] for p in points) for i in range(3)]
    maxs = [max(p[i] for p in points) for i in range(3)]
    diagonal = math.sqrt(sum((maxs[i] - mins[i]) ** 2 for i in range(3))) or 1.0
    for factor in (0.025, 0.04, 0.06, 0.085, 0.12, 0.17, 0.24, 0.34, 0.48):
        cell = diagonal * factor
        groups = {}
        for tri in triangles:
            for p in tri[:3]:
                key = tuple(int(math.floor((p[i] - mins[i]) / cell)) for i in range(3))
                groups.setdefault(key, []).append(p)
        centroids = {key: tuple(sum(p[i] for p in vals) / len(vals)
                                for i in range(3))
                     for key, vals in groups.items()}
        remapped = []
        for a, b, c, color in triangles:
            def snap(p):
                key = tuple(int(math.floor((p[i] - mins[i]) / cell)) for i in range(3))
                return centroids[key]
            remapped.append((snap(a), snap(b), snap(c), color))
        unique, faces = _weld_triangles(remapped)
        if len(faces) <= max_faces:
            warnings.append(
                f"polygon gate: reduced {len(triangles)} -> {len(faces)} faces "
                f"(vertex cluster cell {factor:.3f})")
            out = [(unique[i], unique[j], unique[k], color)
                   for (i, j, k), color in faces]
            return out, warnings
    # Last resort: deterministically drop the smallest faces.
    ranked = sorted(triangles, key=lambda tri: (
        _tri_area(tri[0], tri[1], tri[2]), tri[0], tri[1], tri[2]))
    kept = ranked[:max_faces]
    warnings.append(
        f"polygon gate: vertex clustering insufficient; kept {len(kept)} of "
        f"{len(triangles)} faces (smallest-area drop)")
    return kept, warnings


def _normalize_triangles(triangles, target_height, max_faces):
    # glTF Y-up -> game Z-up: (x, y, z) -> (x, -z, y); this preserves winding.
    converted = [((x, -z, y), (x2, -z2, y2), (x3, -z3, y3), color)
                 for ((x, y, z), (x2, y2, z2), (x3, y3, z3), color) in triangles]
    warnings = []
    # Uniform scale to the category target height and centre on X/Y.
    all_pts = [p for tri in converted for p in tri[:3]]
    min_x = min(p[0] for p in all_pts)
    max_x = max(p[0] for p in all_pts)
    min_y = min(p[1] for p in all_pts)
    max_y = max(p[1] for p in all_pts)
    min_z = min(p[2] for p in all_pts)
    max_z = max(p[2] for p in all_pts)
    raw_height = max_z - min_z
    if raw_height <= 1e-9:
        raise ValueError("Degenerate mesh: zero height")
    scale = float(target_height) / raw_height
    cx, cy = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5
    scaled = []
    for a, b, c, color in converted:
        def norm(p):
            return ((p[0] - cx) * scale, (p[1] - cy) * scale,
                    (p[2] - min_z) * scale)
        scaled.append((norm(a), norm(b), norm(c), color))
    if len(scaled) > max_faces:
        scaled, gate_warnings = _decimate(scaled, max_faces)
        warnings.extend(gate_warnings)
        # Clustering can move the extreme vertices: rescale and centre again
        # so the normalized asset keeps the category height and pivot.
        pts = [p for tri in scaled for p in tri[:3]]
        smin = [min(p[i] for p in pts) for i in range(3)]
        smax = [max(p[i] for p in pts) for i in range(3)]
        sheight = smax[2] - smin[2]
        if sheight > 1e-9:
            factor = target_height / sheight
            scx, scy = (smin[0] + smax[0]) * 0.5, (smin[1] + smax[1]) * 0.5

            def _rescale(p):
                return ((p[0] - scx) * factor, (p[1] - scy) * factor,
                        (p[2] - smin[2]) * factor)

            scaled = [(_rescale(a), _rescale(b), _rescale(c), color)
                      for a, b, c, color in scaled]
    # Final weld, ground snap (z min = 0), centre snap, rounding.
    unique, faces = _weld_triangles(scaled)
    if not faces:
        raise ValueError("All faces became degenerate after normalization")
    min_x = min(p[0] for p in unique)
    max_x = max(p[0] for p in unique)
    min_y = min(p[1] for p in unique)
    max_y = max(p[1] for p in unique)
    min_z = min(p[2] for p in unique)
    dx, dy, dz = -(min_x + max_x) * 0.5, -(min_y + max_y) * 0.5, -min_z
    final_verts = [tuple(round(v, 5) for v in (p[0] + dx, p[1] + dy, p[2] + dz))
                   for p in unique]
    # Remove duplicate vertices after rounding (rare boundary case).
    lookup = {}
    remap = []
    for i, p in enumerate(final_verts):
        if p not in lookup:
            lookup[p] = len(lookup)
        remap.append(lookup[p])
    verts = [None] * len(lookup)
    for p, idx in lookup.items():
        verts[idx] = p
    final_faces = []
    seen = set()
    for (ia, ib, ic), color in faces:
        a, b, c = remap[ia], remap[ib], remap[ic]
        if a == b or b == c or a == c:
            continue
        key = tuple(sorted((a, b, c)))
        if key in seen:
            continue
        seen.add(key)
        final_faces.append({"indices": [a, b, c], "color": list(color), "glow": 0.0})
    if not final_faces:
        raise ValueError("No valid faces remain after normalization")
    return verts, final_faces, warnings


def _process_texture(manifest, manifest_dir: Path, runtime_root: Path,
                     category: str, asset_id: str, max_texture: int):
    texture_info = manifest.get("texture") or {}
    rel = texture_info.get("file") or (manifest.get("files") or {}).get("texture")
    warnings = []
    if not rel:
        return None
    src = manifest_dir / rel
    if not src.is_file():
        return None
    runtime_rel = f"{category}/{asset_id}.png"
    runtime_path = runtime_root / runtime_rel
    raw = src.read_bytes()
    out_bytes = raw
    width = height = None
    downscaled = False
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as image:
            img = image.convert("RGB")
            width, height = img.size
            if max(width, height) > max_texture:
                ratio = max_texture / float(max(width, height))
                new_size = (max(1, int(round(width * ratio))),
                            max(1, int(round(height * ratio))))
                img = img.resize(new_size, Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="PNG", optimize=True)
                out_bytes = buf.getvalue()
                width, height = new_size
                downscaled = True
                warnings.append(
                    f"texture gate: downscaled {image.size[0]}x{image.size[1]} "
                    f"-> {width}x{height} (limit {max_texture})")
            elif image.size != (width, height):
                width, height = image.size
    except ImportError:
        if texture_info.get("width", 0) > max_texture or texture_info.get("height", 0) > max_texture:
            warnings.append("texture gate: Pillow missing, could not downscale texture")
    except Exception as exc:
        warnings.append(f"texture gate: unreadable texture ({exc})")
    return {
        "runtime_rel": runtime_rel,
        "runtime_path": runtime_path,
        "bytes": out_bytes,
        "width": width, "height": height,
        "downscaled": downscaled,
        "warnings": warnings,
        "source": rel,
    }


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def normalize_asset(manifest_path: Path, runtime_root: Path = DEFAULT_RUNTIME,
                    profiles_path: Path = DEFAULT_PROFILES, *, force: bool = False,
                    max_faces_override: int | None = None,
                    max_texture_override: int | None = None) -> dict:
    manifest_path = Path(manifest_path).resolve()
    manifest_dir = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for field in ("seed", "prompt", "preset", "stack_commit", "timestamp",
                  "category", "asset_id"):
        if field not in manifest:
            raise ValueError(f"Manifest missing required field: {field}")
    category, asset_id = manifest["category"], manifest["asset_id"]
    if not re.fullmatch(r"[a-z0-9_]+", category) or not re.fullmatch(r"[a-z0-9_]+", asset_id):
        raise ValueError("category and asset_id must be lowercase snake_case")
    profiles = json.loads(Path(profiles_path).read_text(encoding="utf-8"))
    if manifest["preset"] != profiles.get("style_id"):
        raise ValueError("Manifest preset is not registered in style profiles")
    if manifest["stack_commit"] != profiles.get("stack_commit"):
        raise ValueError("Manifest stack_commit differs from style profile")
    cat = (profiles.get("categories") or {}).get(category)
    if cat is None:
        raise ValueError(f"Unknown style category: {category}")
    max_faces = int(max_faces_override if max_faces_override is not None
                    else manifest.get("max_faces", cat.get("max_faces",
                          profiles["limits"]["max_faces_default"])))
    max_texture = int(max_texture_override if max_texture_override is not None
                      else manifest.get("max_texture", profiles["limits"]["max_texture"]))
    target_height = float(manifest.get("target_height", cat["target_height"]))
    files = manifest.get("files") or {}
    model_rel = files.get("model", "model.glb")
    model_path = manifest_dir / model_rel
    if not model_path.is_file():
        raise FileNotFoundError(f"Model missing: {model_path}")
    triangles = load_source(model_path)
    source_face_count = len(triangles)
    vertices, faces, warnings = _normalize_triangles(triangles, target_height, max_faces)
    texture = _process_texture(manifest, manifest_dir, runtime_root, category,
                               asset_id, max_texture)
    if texture:
        warnings.extend(texture["warnings"])
    zs = [v[2] for v in vertices]
    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    source_ys = [p[1] for tri in triangles for p in tri[:3]]
    source_height = max(source_ys) - min(source_ys)
    if abs(min(zs)) > 1e-5:
        raise ValueError("Ground anchor validation failed: z min is not 0")
    runtime = {
        "format": FORMAT,
        "asset_id": asset_id,
        "category": category,
        "target_sprite": manifest.get("target_sprite"),
        "source": {
            "manifest": str(manifest_path.relative_to(ROOT)).replace("\\", "/")
                        if manifest_path.is_relative_to(ROOT) else str(manifest_path),
            "manifest_sha256": sha256_file(manifest_path),
            "model_sha256": sha256_file(model_path),
            "seed": manifest["seed"],
            "preset": manifest["preset"],
            "stack_commit": manifest["stack_commit"],
            "timestamp": manifest["timestamp"],
        },
        "normalization": {
            "yaw_deg": 0.0,
            "front_view": "yaw 0 faces -Y (game front)",
            "scale": round(float(target_height / max(1e-9, source_height)), 6),
            "target_height": round(target_height, 5),
            "ground_anchor": {
                "game_axis": "z", "game_value": 0.0,
                "gltf_axis": "y", "gltf_value": 0.0,
                "water_clearance": "renderer surface_y + entity.base_clearance",
            },
            "warnings": warnings,
        },
        "metrics": {
            "vertices": len(vertices),
            "faces": len(faces),
            "source_faces": source_face_count,
            "max_faces": max_faces,
            "max_texture": max_texture,
            "bounds": {
                "x": [round(min(xs), 5), round(max(xs), 5)],
                "y": [round(min(ys), 5), round(max(ys), 5)],
                "z": [round(min(zs), 5), round(max(zs), 5)],
            },
        },
        "texture": None if texture is None else {
            "file": texture["runtime_rel"],
            "source": texture["source"],
            "width": texture["width"], "height": texture["height"],
            "downscaled": texture["downscaled"],
        },
        "vertices": [list(v) for v in vertices],
        "faces": faces,
    }
    runtime_bytes = (json.dumps(runtime, separators=(",", ":"), sort_keys=True,
                                ensure_ascii=False) + "\n").encode("utf-8")
    json_rel = f"{category}/{asset_id}.json"
    json_path = runtime_root / json_rel
    conflicts = []
    if json_path.is_file() and json_path.read_bytes() != runtime_bytes:
        conflicts.append(json_path)
    tex_path = texture["runtime_path"] if texture else None
    if tex_path is not None and tex_path.is_file() and tex_path.read_bytes() != texture["bytes"]:
        conflicts.append(tex_path)
    if conflicts and not force:
        raise FileExistsError(
            "Runtime asset already exists with different content: "
            + ", ".join(str(p) for p in conflicts) + " (use --force to overwrite)")
    changed = []
    if not json_path.is_file() or json_path.read_bytes() != runtime_bytes:
        _atomic_write(json_path, runtime_bytes)
        changed.append(json_rel)
    if tex_path is not None and (not tex_path.is_file()
                                 or tex_path.read_bytes() != texture["bytes"]):
        _atomic_write(tex_path, texture["bytes"])
        changed.append(texture["runtime_rel"])
    index_path = runtime_root / "index.json"
    if index_path.is_file():
        index = json.loads(index_path.read_text(encoding="utf-8"))
    else:
        index = {"version": 1, "format": FORMAT, "assets": {}}
    index.setdefault("assets", {})[asset_id] = {
        "category": category,
        "file": json_rel,
        "texture": None if texture is None else texture["runtime_rel"],
        "target_sprite": manifest.get("target_sprite"),
        "preset": manifest["preset"],
        "stack_commit": manifest["stack_commit"],
        "seed": manifest["seed"],
        "faces": len(faces),
        "sha256": sha256_bytes(runtime_bytes),
        "source_model_sha256": runtime["source"]["model_sha256"],
        "manifest_sha256": runtime["source"]["manifest_sha256"],
    }
    index_bytes = (json.dumps(index, indent=2, sort_keys=True,
                              ensure_ascii=False) + "\n").encode("utf-8")
    if not index_path.is_file() or index_path.read_bytes() != index_bytes:
        _atomic_write(index_path, index_bytes)
        changed.append("index.json")
    return {
        "asset_id": asset_id,
        "category": category,
        "runtime": str(json_path.relative_to(ROOT)).replace("\\", "/")
                   if json_path.is_relative_to(ROOT) else str(json_path),
        "faces": len(faces),
        "vertices": len(vertices),
        "yaw_deg": 0.0,
        "ground_z": round(min(zs), 5),
        "bounds_z": runtime["metrics"]["bounds"]["z"],
        "warnings": warnings,
        "changed": changed,
        "up_to_date": not changed,
    }


def discover_manifests(path: Path):
    path = Path(path)
    if path.is_file():
        return [path]
    if (path / "manifest.json").is_file():
        return [path / "manifest.json"]
    return sorted(path.rglob("manifest.json"))


def validate_runtime(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format") != FORMAT:
        raise ValueError("Unknown runtime format")
    verts = data.get("vertices") or []
    faces = data.get("faces") or []
    if not verts or not faces:
        raise ValueError("Empty runtime mesh")
    for v in verts:
        if len(v) != 3 or not all(isinstance(c, (int, float)) and math.isfinite(c) for c in v):
            raise ValueError("Non-finite or malformed vertex")
    for face in faces:
        idx = face.get("indices") or []
        if len(idx) < 3 or any(not (0 <= int(i) < len(verts)) for i in idx):
            raise ValueError("Face index out of range")
        color = face.get("color") or []
        if len(color) != 3 or any(not (0 <= int(c) <= 255) for c in color):
            raise ValueError("Malformed face color")
    norm = data.get("normalization") or {}
    if abs(float(norm.get("yaw_deg", 1.0))) > 1e-9:
        raise ValueError("Normalization yaw is not 0")
    min_z = min(v[2] for v in verts)
    if abs(min_z) > 1e-5:
        raise ValueError(f"Ground anchor is not zero (min z {min_z})")
    return {"ok": True, "asset_id": data.get("asset_id"),
            "category": data.get("category"), "faces": len(faces),
            "vertices": len(verts), "yaw_deg": norm.get("yaw_deg"),
            "ground_z": round(min_z, 5),
            "warnings": norm.get("warnings", [])}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", default=str(DEFAULT_RUNTIME))
    parser.add_argument("--profiles", default=str(DEFAULT_PROFILES))
    sub = parser.add_subparsers(dest="command", required=True)

    norm = sub.add_parser("normalize", help="import staging manifests into runtime assets")
    norm.add_argument("path", nargs="?", default=str(DEFAULT_RAW))
    norm.add_argument("--force", action="store_true")
    norm.add_argument("--max-faces", type=int, default=None)
    norm.add_argument("--max-texture", type=int, default=None)

    val = sub.add_parser("validate", help="validate one or more runtime JSON files")
    val.add_argument("paths", nargs="+")

    ins = sub.add_parser("inspect", help="read and summarize a GLB/glTF/OBJ source")
    ins.add_argument("path")

    sub.add_parser("list", help="list runtime assets in index.json")

    args = parser.parse_args(argv)
    runtime_root = Path(args.runtime_root).resolve()
    if args.command == "normalize":
        manifests = discover_manifests(Path(args.path))
        if not manifests:
            print("No manifest.json found", file=sys.stderr)
            return 2
        results = []
        for manifest in manifests:
            try:
                results.append(normalize_asset(
                    manifest, runtime_root, Path(args.profiles),
                    force=args.force,
                    max_faces_override=args.max_faces,
                    max_texture_override=args.max_texture))
            except Exception as exc:
                print(f"ERROR {manifest}: {exc}", file=sys.stderr)
                return 2
        print(json.dumps({"imported": results}, indent=2, ensure_ascii=False))
        return 0
    if args.command == "validate":
        ok = True
        results = []
        for raw in args.paths:
            try:
                results.append({"path": raw, **validate_runtime(Path(raw))})
            except Exception as exc:
                ok = False
                results.append({"path": raw, "ok": False, "error": str(exc)})
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0 if ok else 2
    if args.command == "inspect":
        triangles = load_source(Path(args.path))
        verts = [p for tri in triangles for p in tri[:3]]
        colors = sorted({tuple(tri[3]) for tri in triangles})
        print(json.dumps({
            "path": args.path,
            "triangles": len(triangles),
            "vertices_referenced": len(verts),
            "colors": [list(c) for c in colors],
            "bounds": [[round(min(p[i] for p in verts), 5),
                        round(max(p[i] for p in verts), 5)] for i in range(3)],
        }, indent=2))
        return 0
    if args.command == "list":
        index = runtime_root / "index.json"
        if not index.is_file():
            print("No runtime index.json; run normalize first", file=sys.stderr)
            return 2
        print(index.read_text(encoding="utf-8"))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
