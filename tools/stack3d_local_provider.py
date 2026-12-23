"""Stack3D-compatible local deterministic low-poly provider.

This implements the documented Stack3D stage command contract:
``--brief <json> --output <glb>``.  It is a zero-cost, zero-network,
deterministic procedural fallback for the Pixel Dungeon + Baldur's Gate style
profile.  It does not run TRELLIS.2; when a GPU Stack3D runtime is installed,
the same brief can be sent to the ``trellis2`` adapter instead.

Brief schema (Stack3D adapter contract, schema 1)::

    {
      "schema": 1,
      "description": "...",
      "kind": "prop|character|environment|building",
      "stage": "generate",
      "references": [],
      "source": null,
      "notes": "",
      "inputs": {
        "preset": "pixel_dungeon_bg_earthy_v1",
        "category": "weapon",
        "asset_id": "iron_oathblade",
        "seed": 50001,
        "prompt": "...",
        "negative_prompt": "..."
      }
    }

Output: a self-contained binary glTF 2.0 (GLB) with one node, grouped
triangle primitives and simple semi-matte PBR materials.  Coordinates are
written in glTF Y-up; the game importer converts to its Z-up tile space.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ROOT / "assets_raw" / "3dstack" / "style_profiles.json"

# Game-space Z-up meshes are written as glTF Y-up: (x, y, z) -> (x, z, -y).
# This is a +90 degree rotation around X, so triangle winding is preserved.


def srgb_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


class Builder:
    def __init__(self) -> None:
        self.groups: dict[tuple[int, int, int], dict] = {}

    def _group(self, color: tuple[int, int, int]) -> dict:
        return self.groups.setdefault(tuple(int(x) for x in color),
                                     {"vertices": [], "indices": []})

    def tri(self, a, b, c, color) -> None:
        g = self._group(color)
        base = len(g["vertices"])
        g["vertices"].extend((a, b, c))
        g["indices"].extend((base, base + 1, base + 2))

    def quad(self, a, b, c, d, color) -> None:
        self.tri(a, b, c, color)
        self.tri(a, c, d, color)

    def box(self, center, size, color) -> None:
        cx, cy, cz = center
        sx, sy, sz = (s * 0.5 for s in size)
        p = [
            (cx - sx, cy - sy, cz - sz), (cx + sx, cy - sy, cz - sz),
            (cx + sx, cy + sy, cz - sz), (cx - sx, cy + sy, cz - sz),
            (cx - sx, cy - sy, cz + sz), (cx + sx, cy - sy, cz + sz),
            (cx + sx, cy + sy, cz + sz), (cx - sx, cy + sy, cz + sz),
        ]
        # Outward-facing winding in game Z-up space.
        self.quad(p[4], p[5], p[6], p[7], color)
        self.quad(p[0], p[1], p[5], p[4], color)
        self.quad(p[1], p[2], p[6], p[5], color)
        self.quad(p[2], p[3], p[7], p[6], color)
        self.quad(p[3], p[0], p[4], p[7], color)
        self.quad(p[0], p[3], p[2], p[1], shade(color, 0.78))

    def tapered_box(self, z0, z1, w0, d0, w1, d1, color, center=(0.0, 0.0)) -> None:
        cx, cy = center
        a = [(cx - w0 / 2, cy - d0 / 2, z0), (cx + w0 / 2, cy - d0 / 2, z0),
             (cx + w0 / 2, cy + d0 / 2, z0), (cx - w0 / 2, cy + d0 / 2, z0)]
        b = [(cx - w1 / 2, cy - d1 / 2, z1), (cx + w1 / 2, cy - d1 / 2, z1),
             (cx + w1 / 2, cy + d1 / 2, z1), (cx - w1 / 2, cy + d1 / 2, z1)]
        self.quad(b[0], b[1], b[2], b[3], color)
        self.quad(a[0], a[1], b[1], b[0], color)
        self.quad(a[1], a[2], b[2], b[1], color)
        self.quad(a[2], a[3], b[3], b[2], color)
        self.quad(a[3], a[0], b[0], b[3], color)
        self.quad(a[0], a[3], a[2], a[1], shade(color, 0.78))

    def sphere(self, center, radii, color, segments=8, rings=4, z0_only=None) -> None:
        cx, cy, cz = center
        rx, ry, rz = radii
        rows = []
        for j in range(rings + 1):
            phi = -math.pi / 2 + math.pi * j / rings
            if z0_only is not None and phi < 0:
                phi = 0.0
            row = []
            for i in range(segments):
                theta = math.tau * i / segments
                row.append((cx + rx * math.cos(phi) * math.cos(theta),
                            cy + ry * math.cos(phi) * math.sin(theta),
                            cz + rz * math.sin(phi)))
            rows.append(row)
        for j in range(rings):
            for i in range(segments):
                k = (i + 1) % segments
                a, b = rows[j][i], rows[j][k]
                c, d = rows[j + 1][k], rows[j + 1][i]
                if j == 0:
                    self.tri(a, c, d, color)
                elif j == rings - 1:
                    self.tri(a, b, d, color)
                else:
                    self.quad(a, b, c, d, color)

    def cone(self, base_center, radius, height, color, segments=8, radius_top=0.0) -> None:
        cx, cy, cz = base_center
        ring = [(cx + radius * math.cos(math.tau * i / segments),
                 cy + radius * math.sin(math.tau * i / segments), cz)
                for i in range(segments)]
        for i in range(segments):
            k = (i + 1) % segments
            if radius_top <= 0.0:
                self.tri(ring[i], ring[k], (cx, cy, cz + height), color)
            else:
                top = [(cx + radius_top * math.cos(math.tau * i / segments),
                        cy + radius_top * math.sin(math.tau * i / segments),
                        cz + height) for i in range(segments)]
                self.quad(ring[i], ring[k], top[k], top[i], color)
        # Bottom cap.
        for i in range(1, segments - 1):
            self.tri(ring[0], ring[i + 1], ring[i], shade(color, 0.78))


def shade(color, factor):
    return tuple(max(0, min(255, int(round(c * factor)))) for c in color)


def material_palette(profile):
    mats = profile.get("materials", {})
    return {key: tuple(entry["color"]) for key, entry in mats.items()}


def build_weapon(builder: Builder, pal, rng: random.Random):
    steel, dark, gold, leather = pal["steel"], pal["dark_steel"], pal["aged_gold"], pal["leather"]
    jitter = rng.uniform(-0.025, 0.025)
    # Pommel, leather grip, crossguard, broad tapered blade.
    builder.sphere((0.0, 0.0, 0.036), (0.052, 0.042, 0.036), gold, 8, 4)
    builder.box((0.0, 0.0, 0.100), (0.058, 0.048, 0.132), leather)
    for z in (0.070, 0.105, 0.140):
        builder.box((0.0, -0.026, z), (0.060, 0.010, 0.014), dark)
    builder.box((0.0, 0.0, 0.176), (0.25, 0.070, 0.042), gold)
    builder.box((0.0, 0.0, 0.176), (0.10, 0.082, 0.052), dark)
    builder.tapered_box(0.198, 0.70 + jitter, 0.108, 0.042, 0.086, 0.036, steel)
    builder.tapered_box(0.198, 0.30, 0.034, 0.050, 0.026, 0.042, dark, center=(0.0, 0.0))
    builder.tapered_box(0.70 + jitter, 0.78, 0.086, 0.036, 0.012, 0.012, steel)
    # Small fuller ridge.
    builder.box((0.0, -0.024, 0.47), (0.016, 0.010, 0.36), dark)


def build_helm(builder: Builder, pal, rng: random.Random):
    steel, dark, leather, bone = pal["steel"], pal["dark_steel"], pal["leather"], pal["bone"]
    gold = pal.get("aged_gold", steel)
    # Dome and rim.
    builder.sphere((0.0, 0.0, 0.23), (0.205, 0.185, 0.17), steel, 10, 4)
    builder.box((0.0, 0.0, 0.195), (0.43, 0.36, 0.055), dark)
    builder.box((0.0, -0.168, 0.13), (0.27, 0.045, 0.055), leather)
    # Nasal bar, brow ridge, cheek guards.
    builder.box((0.0, -0.188, 0.205), (0.048, 0.040, 0.175), steel)
    builder.box((0.0, -0.180, 0.285), (0.33, 0.038, 0.044), dark)
    for sign in (-1, 1):
        builder.box((sign * 0.155, -0.095, 0.145), (0.075, 0.19, 0.16),
                    shade(steel, 0.88))
        builder.box((sign * 0.135, -0.165, 0.315), (0.055, 0.055, 0.038), gold)
    # Short symmetric bone antlers: three tapered segments each.
    for sign in (-1, 1):
        x0 = sign * 0.165
        builder.tapered_box(0.335, 0.40, 0.070, 0.070, 0.055, 0.055, bone,
                            center=(x0, 0.0))
        builder.tapered_box(0.40, 0.455, 0.055, 0.055, 0.040, 0.040, bone,
                            center=(x0 + sign * 0.035, 0.0))
        builder.tapered_box(0.455, 0.505, 0.040, 0.040, 0.022, 0.022, bone,
                            center=(x0 + sign * 0.085, 0.0))
        builder.cone((x0 + sign * 0.135, 0.0, 0.505), 0.020, 0.035, bone, 6)
    # Top crest ridge.
    builder.box((0.0, 0.045, 0.405), (0.045, 0.26, 0.045), dark)


def build_ooze(builder: Builder, pal, rng: random.Random):
    body, ridge, eye, dark = pal["ooze_dark"], pal["ooze_ridge"], pal["eye_amber"], pal["charcoal"]
    # Squat dark mound with an uneven upper ridge; no green anywhere.
    for i in range(6):
        angle = math.tau * i / 6
        rad = 0.32 + (i % 2) * 0.035
        builder.sphere((math.cos(angle) * 0.20, math.sin(angle) * 0.16, 0.14),
                       (rad, rad * 0.82, 0.22 + 0.03 * (i % 3)), body, 6, 2)
    builder.sphere((0.0, 0.0, 0.27), (0.34, 0.30, 0.27), ridge, 8, 3)
    builder.sphere((-0.05, 0.04, 0.43), (0.21, 0.19, 0.16), body, 6, 2)
    # Three low pseudopods reaching forward/sideways.
    for angle, radius in ((-0.8, 0.0), (0.0, 0.03), (0.8, 0.0)):
        cx, cy = math.cos(angle) * 0.40, -0.22 + math.sin(angle) * 0.16
        builder.sphere((cx, cy, 0.075 + radius), (0.15, 0.13, 0.095), body, 6, 2)
        builder.sphere((cx + math.cos(angle) * 0.08, cy - 0.045,
                        0.060 + radius), (0.095, 0.085, 0.070), ridge, 5, 2)
    # Two amber eyes set high on the front; matte dark pupils.
    for sign in (-1, 1):
        builder.sphere((sign * 0.095, -0.265, 0.33), (0.050, 0.038, 0.052),
                       eye, 5, 2)
        builder.sphere((sign * 0.095, -0.296, 0.338), (0.020, 0.014, 0.021),
                       dark, 5, 2)
    # Raised back lumps.
    for ox, oy, oz, r in ((-0.18, 0.14, 0.33, 0.09), (0.17, 0.10, 0.31, 0.08),
                          (0.02, 0.22, 0.28, 0.10)):
        builder.sphere((ox, oy, oz), (r * 1.3, r, r * 0.8), ridge, 5, 2)


BUILDERS = {
    "iron_oathblade": build_weapon,
    "antler_guard_helm": build_helm,
    "bog_ooze": build_ooze,
}


def write_glb(builder: Builder, path: Path, meta: dict) -> None:
    """Write a small valid binary glTF 2.0 file with one mesh node."""
    bin_parts: list[bytes] = []
    buffer_views: list[dict] = []
    accessors: list[dict] = []
    materials: list[dict] = []
    primitives: list[dict] = []
    material_index: dict[tuple[int, int, int], int] = {}
    offset = 0

    def append_view(data: bytes, target: int) -> int:
        nonlocal offset
        pad = (-len(data)) % 4
        chunk = data + b"\x00" * pad
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data),
                             "target": target})
        bin_parts.append(chunk)
        offset += len(chunk)
        return len(buffer_views) - 1

    for color, group in sorted(builder.groups.items()):
        verts = group["vertices"]
        indices = group["indices"]
        if not verts or not indices:
            continue
        # Convert game Z-up -> glTF Y-up.
        positions = [(x, z, -y) for x, y, z in verts]
        pos_view = append_view(b"".join(struct.pack("<3f", *p) for p in positions), 34962)
        idx_view = append_view(struct.pack(f"<{len(indices)}I", *indices), 34963)
        accessors.append({"bufferView": pos_view, "componentType": 5126,
                          "count": len(positions), "type": "VEC3",
                          "min": [min(p[i] for p in positions) for i in range(3)],
                          "max": [max(p[i] for p in positions) for i in range(3)]})
        pos_accessor = len(accessors) - 1
        accessors.append({"bufferView": idx_view, "componentType": 5125,
                          "count": len(indices), "type": "SCALAR"})
        idx_accessor = len(accessors) - 1
        if color not in material_index:
            linear = [srgb_to_linear(c / 255.0) for c in color]
            materials.append({
                "name": "mat_%02x%02x%02x" % color,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [round(linear[0], 6), round(linear[1], 6),
                                        round(linear[2], 6), 1.0],
                    "metallicFactor": meta.get("metallic", 0.15),
                    "roughnessFactor": meta.get("roughness", 0.84),
                },
                "doubleSided": False,
            })
            material_index[color] = len(materials) - 1
        primitives.append({"attributes": {"POSITION": pos_accessor},
                           "indices": idx_accessor, "material": material_index[color],
                           "mode": 4})

    blob = b"".join(bin_parts)
    doc = {
        "asset": {"version": "2.0", "generator": "stack3d-local-procedural-pixel-bg-v1",
                  "extras": {"asset_id": meta.get("asset_id"),
                             "preset": meta.get("preset"),
                             "seed": meta.get("seed"),
                             "stack_commit": meta.get("stack_commit")}},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": meta.get("asset_id", "asset"), "mesh": 0}],
        "meshes": [{"name": meta.get("asset_id", "asset"), "primitives": primitives}],
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(blob)}],
    }
    json_bytes = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode("utf-8")
    json_bytes += b" " * ((-len(json_bytes)) % 4)
    total = 12 + 8 + len(json_bytes) + 8 + len(blob)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(struct.pack("<4sII", b"glTF", 2, total))
        handle.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        handle.write(json_bytes)
        handle.write(struct.pack("<I4s", len(blob), b"BIN\x00"))
        handle.write(blob)


def load_profiles():
    return json.loads(PROFILES.read_text(encoding="utf-8"))


def run(brief_path: Path, output: Path) -> dict:
    brief = json.loads(Path(brief_path).read_text(encoding="utf-8"))
    if brief.get("stage", "generate") != "generate":
        raise ValueError("Local procedural provider only supports the generate stage")
    inputs = brief.get("inputs") or {}
    profiles = load_profiles()
    preset = inputs.get("preset") or profiles["style_id"]
    if preset != profiles["style_id"]:
        raise ValueError(f"Unknown style preset: {preset}")
    category = inputs.get("category") or "prop"
    categories = profiles.get("categories") or {}
    if category not in categories:
        raise ValueError(f"Unknown category: {category}")
    asset_id = inputs.get("asset_id") or brief.get("asset_id")
    if asset_id not in BUILDERS:
        raise ValueError(f"No deterministic shape template for asset_id: {asset_id}")
    seed = int(inputs.get("seed", 0) or 0)
    rng = random.Random(seed)
    pal = material_palette(profiles)
    builder = Builder()
    BUILDERS[asset_id](builder, pal, rng)
    cat = categories[category]
    meta = {
        "asset_id": asset_id,
        "preset": preset,
        "seed": seed,
        "stack_commit": profiles["stack_commit"],
        "metallic": 0.16,
        "roughness": 0.84,
    }
    write_glb(builder, Path(output), meta)
    faces = sum(len(g["indices"]) // 3 for g in builder.groups.values())
    return {"asset_id": asset_id, "category": category, "preset": preset,
            "seed": seed, "faces": faces, "output": str(output),
            "prompt": inputs.get("prompt") or (profiles["prompt"] + ", " + cat["prompt"]),
            "negative_prompt": inputs.get("negative_prompt") or (profiles["negative_prompt"] + ", " + cat["negative_prompt"]),
            "kind": cat.get("kind", brief.get("kind", "prop")),
            "target_height": float(cat["target_height"]),
            "max_faces": int(cat.get("max_faces", profiles["limits"]["max_faces_default"])),
            "max_texture": int(profiles["limits"]["max_texture"]),
            "sha256": hashlib.sha256(Path(output).read_bytes()).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--summary", default="")
    args = parser.parse_args()
    result = run(Path(args.brief), Path(args.output))
    if args.summary:
        Path(args.summary).write_text(json.dumps(result, indent=2) + "\n",
                                      encoding="utf-8")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
