"""Articulated 3D whip: three selectable variants, LODs and chain animation.

Every variant shares one pivot and size convention:

* the palm grips the handle at local ``z = 0`` (handle bottom at -0.07, the
  lash starts at ``HANDLE_TOP``),
* the lash is a chain of tapered segments (7 on LOD0, 4 on LOD1) whose local
  origin is the joint and whose +Z is the segment direction,
* the ground/icon model is the same chain laid out in a gentle S curve and
  scaled so it rests on ``z = 0`` at the standard 0.80 weapon height.

Variants:
  A - Fonott bőr ostor: braided brown leather, brass rings, small cracker tip.
  B - Szegecselt / fémszálas ostor: dark leather with steel sleeves, steel
      collars and a heavy barbed steel counterweight.
  C - Szalagos ostor: two parallel strands per segment, gold collars and a
      soft glowing highlight line.
"""

from __future__ import annotations

import math

from game import whip_settings
from game.render3d.geometry import (
    Face, Mesh, box, cone, mix, shade, sphere,
)

HANDLE_TOP = 0.24
GROUND_HEIGHT = 0.80
LOD0_SEGMENTS = 7
LOD1_SEGMENTS = 4
_LOD0_LENGTHS = (0.11, 0.12, 0.13, 0.14, 0.15, 0.17, 0.20)
_LOD1_LENGTHS = (0.26, 0.26, 0.25, 0.25)

# Rest S-curve bends per joint: (around X = depth bend, around Y = side bend).
# Each variant gets its own silhouette: A a balanced classic S, B a compact
# heavy curve with a broader tip, C a wider flowing double curve.
_REST_BENDS: dict[str, dict[int, tuple[tuple[float, float], ...]]] = {
    "A": {
        7: ((0.14, 0.60), (0.10, 0.42), (0.02, -0.22), (-0.04, -0.72),
            (0.02, -0.55), (0.05, 0.16), (0.08, 0.42)),
        4: ((0.14, 0.60), (0.04, -0.35), (0.0, -0.72), (0.05, 0.38)),
    },
    "B": {
        7: ((0.10, 0.42), (0.08, 0.30), (-0.02, -0.30), (-0.06, -0.58),
            (-0.02, -0.34), (0.02, 0.22), (0.04, 0.46)),
        4: ((0.10, 0.42), (0.0, -0.42), (-0.04, -0.58), (0.02, 0.42)),
    },
    "C": {
        7: ((0.18, 0.80), (0.12, 0.50), (0.02, -0.28), (-0.04, -0.88),
            (0.02, -0.62), (0.06, 0.20), (0.10, 0.52)),
        4: ((0.18, 0.80), (0.04, -0.42), (0.0, -0.88), (0.06, 0.46)),
    },
}

_PALETTES = {
    "A": {
        "leather": (128, 84, 46), "leather_dark": (94, 60, 34),
        "leather_light": (160, 112, 66), "metal": (190, 152, 58),
        "metal_dark": (132, 102, 38), "tip": (206, 166, 108),
    },
    "B": {
        "leather": (62, 48, 40), "leather_dark": (44, 34, 30),
        "leather_light": (86, 68, 56), "metal": (178, 184, 196),
        "metal_dark": (112, 118, 130), "tip": (222, 228, 238),
    },
    "C": {
        "leather": (74, 48, 74), "leather_dark": (52, 32, 54),
        "leather_light": (112, 76, 106), "metal": (216, 176, 84),
        "metal_dark": (156, 122, 54), "tip": (242, 214, 132),
    },
}

_WHIP_SPRITES = frozenset({"item_whip_a", "item_whip_b", "item_whip_c"})

# ---------------------------------------------------------------------------
# Small transform helpers (row-major 3x3 tuples, same convention as renderer)
# ---------------------------------------------------------------------------

IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)


def _rot_x(angle: float):
    c, s = math.cos(angle), math.sin(angle)
    return (1.0, 0.0, 0.0, 0.0, c, -s, 0.0, s, c)


def _rot_y(angle: float):
    c, s = math.cos(angle), math.sin(angle)
    return (c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c)


def _rot_z(angle: float):
    c, s = math.cos(angle), math.sin(angle)
    return (c, -s, 0.0, s, c, 0.0, 0.0, 0.0, 1.0)


def mat_mul(a, b):
    a0, a1, a2, a3, a4, a5, a6, a7, a8 = a
    b0, b1, b2, b3, b4, b5, b6, b7, b8 = b
    return (
        a0 * b0 + a1 * b3 + a2 * b6,
        a0 * b1 + a1 * b4 + a2 * b7,
        a0 * b2 + a1 * b5 + a2 * b8,
        a3 * b0 + a4 * b3 + a5 * b6,
        a3 * b1 + a4 * b4 + a5 * b7,
        a3 * b2 + a4 * b5 + a5 * b8,
        a6 * b0 + a7 * b3 + a8 * b6,
        a6 * b1 + a7 * b4 + a8 * b7,
        a6 * b2 + a7 * b5 + a8 * b8,
    )


def _transform_mesh(mesh: Mesh, basis, offset) -> Mesh:
    ox, oy, oz = offset
    m0, m1, m2, m3, m4, m5, m6, m7, m8 = basis
    verts = [
        (ox + m0 * x + m1 * y + m2 * z,
         oy + m3 * x + m4 * y + m5 * z,
         oz + m6 * x + m7 * y + m8 * z)
        for x, y, z in mesh.vertices
    ]
    out = Mesh(verts, list(mesh.faces))
    out.face_parts = list(mesh.face_parts)
    return out


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def _tube(radius_bottom: float, radius_top: float, height: float, color,
          segments: int = 6, z0: float = 0.0, cap_end: bool = False,
          glow: float = 0.0) -> Mesh:
    """Tapered open tube (optionally capped at the top), wound outwards."""
    rb, rt = max(0.0005, radius_bottom), max(0.0005, radius_top)
    verts = []
    for z, r in ((z0, rb), (z0 + height, rt)):
        for i in range(segments):
            angle = math.tau * i / segments
            verts.append((math.cos(angle) * r, math.sin(angle) * r, z))
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        tone = 0.80 + 0.20 * (0.5 + 0.5 * math.cos(math.tau * (i + 0.5) / segments))
        faces.append(Face((i, j, segments + j, segments + i),
                          shade(color, tone), glow))
    if cap_end:
        centre = len(verts)
        verts.append((0.0, 0.0, z0 + height))
        for i in range(segments):
            j = (i + 1) % segments
            faces.append(Face((segments + i, segments + j, centre),
                              shade(color, 1.08), glow))
    return Mesh(verts, faces)


def _band(radius: float, height: float, color, segments: int = 8,
          z0: float = 0.0, glow: float = 0.0) -> Mesh:
    """Short collar band with a slight bevel and a darker inner face."""
    mesh = _tube(radius, radius * 0.94, height, color, segments, z0, False, glow)
    mesh.add(_tube(radius * 0.94, radius, height * 0.35, shade(color, 0.78),
                   max(4, segments - 2), z0 + height, False, glow), _record=False)
    return mesh


def _spike(radius: float, height: float, color, segments: int = 4,
           z0: float = 0.0, glow: float = 0.0) -> Mesh:
    return _tube(radius, 0.001, height, color, segments, z0, True, glow)


def _shift(mesh: Mesh, dx: float, dy: float = 0.0, dz: float = 0.0) -> Mesh:
    return mesh.translated((dx, dy, dz))


# ---------------------------------------------------------------------------
# Variant handles
# ---------------------------------------------------------------------------

def _handle_a(lod: int, pal) -> Mesh:
    leather, dark = pal["leather"], pal["leather_dark"]
    metal = pal["metal"]
    mesh = Mesh()
    seg = 4 if lod else 7
    # Wrapped leather grip running through the palm (z = 0).
    mesh.add(_tube(0.031, 0.028, 0.225, leather, seg, z0=-0.045, cap_end=False))
    mesh.add(sphere(0.036, 0.036, 0.030, metal, 4 if lod else 7,
                    2 if lod else 3, z0=-0.086))
    if not lod:
        for index, z in enumerate((-0.030, 0.018, 0.066, 0.114, 0.162)):
            mesh.add(_band(0.034, 0.013,
                           dark if index % 2 == 0 else shade(leather, 1.15),
                           7, z0=z), _record=False)
    # Brass guard ring and lash mount just under the first segment.
    mesh.add(_band(0.040, 0.022, metal, seg + 1, z0=0.194))
    mesh.add(_band(0.031, 0.026, dark, max(4, seg - 1), z0=0.214))
    if not lod:
        mesh.add(box(0.100, 0.020, 0.020, metal, z0=0.196), _record=False)
    return mesh


def _handle_b(lod: int, pal) -> Mesh:
    leather, dark = pal["leather_dark"], pal["leather"]
    metal, steel_dark = pal["metal"], pal["metal_dark"]
    mesh = Mesh()
    seg = 4 if lod else 7
    # Dark leather grip with a steel core and squared steel pommel.
    mesh.add(_tube(0.030, 0.028, 0.228, dark, seg, z0=-0.045))
    mesh.add(box(0.070, 0.070, 0.056, steel_dark, z0=-0.092))
    mesh.add(box(0.050, 0.050, 0.018, metal, z0=-0.108))
    if not lod:
        for z in (-0.026, 0.040, 0.108, 0.168):
            mesh.add(_band(0.034, 0.014, metal, 7, z0=z, glow=0.12),
                     _record=False)
    # Heavy steel cross-guard and disc collar.
    mesh.add(box(0.112, 0.048, 0.022, metal, z0=0.188))
    mesh.add(box(0.034, 0.086, 0.024, steel_dark, z0=0.188))
    mesh.add(_band(0.039, 0.026, metal, seg + 1, z0=0.210, glow=0.18))
    return mesh


def _handle_c(lod: int, pal) -> Mesh:
    leather, light = pal["leather"], pal["leather_light"]
    gold, gold_dark = pal["metal"], pal["metal_dark"]
    mesh = Mesh()
    seg = 4 if lod else 7
    mesh.add(_tube(0.029, 0.026, 0.222, leather, seg, z0=-0.045))
    mesh.add(sphere(0.035, 0.035, 0.030, gold, 4 if lod else 7, 3, z0=-0.084))
    if not lod:
        # Gold filigree bands and a small glowing gem in the pommel.
        for index, z in enumerate((-0.032, 0.024, 0.078, 0.132)):
            mesh.add(_band(0.033, 0.012,
                           gold if index % 2 == 0 else light,
                           7, z0=z, glow=0.16 if index % 2 == 0 else 0.0),
                     _record=False)
        gem = sphere(0.015, 0.015, 0.012, pal["tip"], 5, 3, z0=-0.064)
        gem = Mesh(list(gem.vertices), [Face(f.indices, f.color, 0.45)
                                        for f in gem.faces])
        mesh.add(gem, _record=False)
    # Flared gold guard and collar.
    mesh.add(_band(0.042, 0.024, gold, seg + 1, z0=0.192, glow=0.22))
    mesh.add(_band(0.030, 0.026, gold_dark, max(4, seg - 1), z0=0.214,
                   glow=0.14))
    return mesh


_HANDLE_BUILDERS = {"A": _handle_a, "B": _handle_b, "C": _handle_c}


# ---------------------------------------------------------------------------
# Variant lash segments (local origin = joint, +Z = segment direction)
# ---------------------------------------------------------------------------

def _lash_radius(index: int, count: int, variant: str) -> tuple[float, float]:
    t0 = index / max(1, count)
    t1 = (index + 1) / max(1, count)
    if variant == "A":
        r0 = 0.024 - 0.011 * t0
        r1 = 0.024 - 0.011 * t1
    elif variant == "B":
        r0 = 0.028 - 0.013 * t0
        r1 = 0.028 - 0.013 * t1
    else:
        r0 = 0.013 - 0.004 * t0
        r1 = 0.013 - 0.004 * t1
    return max(0.005, r0), max(0.004, r1)


def _segment_a(index: int, count: int, length: float, lod: int, pal) -> Mesh:
    mesh = Mesh()
    leather, dark, light = pal["leather"], pal["leather_dark"], pal["leather_light"]
    seg = 4 if lod else 6
    r0, r1 = _lash_radius(index, count, "A")
    body = leather if index % 2 == 0 else dark
    mesh.add(_tube(r0, r1, length, body, seg))
    if not lod:
        # Two slightly proud braid ridges per segment and a dark joint wrap.
        for frac, tone in ((0.28, 1.22), (0.62, 0.80)):
            rr = r0 + (r1 - r0) * frac + 0.0045
            mesh.add(_tube(rr, rr * 0.94, 0.024, shade(body, tone), seg,
                           z0=length * frac), _record=False)
        mesh.add(_tube(r0 + 0.004, r0 + 0.003, 0.018, shade(dark, 0.76),
                       seg), _record=False)
    if index == count - 1:
        tip = pal["tip"]
        s = 4 if lod else 6
        # Leather knot then the thin cracking end.
        mesh.add(_tube(r1 + 0.005, r1 + 0.004, 0.024, dark, s,
                       z0=length, cap_end=True), _record=False)
        mesh.add(_tube(r1 + 0.004, 0.009, 0.026, light, s,
                       z0=length + 0.022), _record=False)
        mesh.add(_spike(0.009, 0.082, tip, s, z0=length + 0.046), _record=False)
    return mesh


def _segment_b(index: int, count: int, length: float, lod: int, pal) -> Mesh:
    mesh = Mesh()
    leather = pal["leather_dark"] if index % 2 else pal["leather"]
    steel, steel_dark = pal["metal"], pal["metal_dark"]
    seg = 4 if lod else 6
    r0, r1 = _lash_radius(index, count, "B")
    mesh.add(_tube(r0, r1, length, leather, seg))
    if lod:
        # One steel sleeve on alternating links keeps the silhouette strong.
        if index % 2 == 0:
            mesh.add(_tube(r0 + 0.005, r1 + 0.005, length * 0.72, steel,
                           seg, z0=length * 0.14), _record=False)
    else:
        # Steel sleeve on every second link, steel collars on all joints.
        if index % 2 == 0:
            mesh.add(_tube(r0 + 0.0055, r1 + 0.0055, length * 0.70, steel,
                           seg, z0=length * 0.16), _record=False)
            mesh.add(_tube(r0 + 0.0065, r0 + 0.0060, 0.016, pal["tip"], seg,
                           z0=length * 0.31), _record=False)
        else:
            mesh.add(_tube(r0 + 0.005, r1 + 0.005, 0.016, steel_dark, seg,
                           z0=length * 0.40), _record=False)
        mesh.add(_band(r0 + 0.006, 0.019, steel, seg + 1, z0=0.0, glow=0.14),
                 _record=False)
    if index == count - 1:
        s = 4 if lod else 6
        bright = pal["tip"]
        # Prominent barbed steel counterweight: collar, cross barbs, spiked tip.
        mesh.add(_band(r1 + 0.010, 0.030, steel, s + 1,
                       z0=length - 0.010, glow=0.20), _record=False)
        mesh.add(box(0.092, 0.032, 0.032, bright, z0=length + 0.020),
                 _record=False)
        mesh.add(box(0.032, 0.092, 0.032, steel, z0=length + 0.020),
                 _record=False)
        mesh.add(_spike(0.022, 0.095, bright, 4, z0=length + 0.050,
                        glow=0.28), _record=False)
    return mesh


def _segment_c(index: int, count: int, length: float, lod: int, pal) -> Mesh:
    mesh = Mesh()
    gold, gold_dark = pal["metal"], pal["metal_dark"]
    main = pal["leather_light"] if index % 2 == 0 else pal["leather"]
    second = pal["leather_dark"]
    seg = 4 if lod else 5
    r0, r1 = _lash_radius(index, count, "C")
    angle = index * 0.42
    off = 0.017
    ox, oy = math.cos(angle) * off, math.sin(angle) * off
    # Two parallel strands (dual-strand whip) twisting gently segment to segment.
    mesh.add(_shift(_tube(r0, r1, length, main, seg, cap_end=True), ox, oy),
             _record=False)
    mesh.add(_shift(_tube(r0 * 0.9, r1 * 0.9, length, second, seg, cap_end=True),
                    -ox, -oy), _record=False)
    if lod:
        mesh.add(_shift(box(0.048, 0.018, 0.018, gold, z0=0.006), 0.0, 0.0),
                 _record=False)
    else:
        # Gold collar with a faint glow, plus a thin highlight rail that makes
        # the flowing motion line readable against dark floors.
        collar = _band(0.028, 0.020, gold, 6, z0=0.0, glow=0.30)
        mesh.add(collar, _record=False)
        rail = _tube(0.0055, 0.0045, length * 0.76, pal["tip"], 4,
                     z0=length * 0.12, glow=0.42)
        mesh.add(_shift(rail, math.cos(angle + math.pi / 2) * 0.022,
                        math.sin(angle + math.pi / 2) * 0.022), _record=False)
    if index == count - 1:
        s = 4 if lod else 6
        # Two strands gather into a gilded tassel ornament.
        mesh.add(_band(0.026, 0.024, gold, s + 1, z0=length, glow=0.34),
                 _record=False)
        mesh.add(sphere(0.022, 0.022, 0.017, pal["tip"], 4 if lod else 6,
                        2 if lod else 3, z0=length + 0.020), _record=False)
        mesh.add(_spike(0.013, 0.062, gold_dark, 4, z0=length + 0.054,
                        glow=0.18), _record=False)
    return mesh


_SEGMENT_BUILDERS = {"A": _segment_a, "B": _segment_b, "C": _segment_c}


# ---------------------------------------------------------------------------
# Chain container, static models, LODs
# ---------------------------------------------------------------------------

class WhipChain:
    """One cached variant chain: handle mesh plus local segment meshes."""

    __slots__ = ("variant", "lod", "handle", "segments", "lengths", "rest")

    def __init__(self, variant: str, lod: int, color=None) -> None:
        self.variant = variant
        self.lod = lod
        pal = _PALETTES[variant]
        if color is not None:
            # Tint the leather only; metal keeps the variant's identity.
            tinted = mix(pal["leather"], tuple(color)[:3], 0.20)
            pal = dict(pal)
            pal["leather"] = tinted
            pal["leather_dark"] = shade(tinted, 0.74)
            pal["leather_light"] = mix(tinted, (230, 210, 180), 0.25)
        self.handle = _HANDLE_BUILDERS[variant](lod, pal)
        count = LOD1_SEGMENTS if lod else LOD0_SEGMENTS
        lengths = _LOD1_LENGTHS if lod else _LOD0_LENGTHS
        builder = _SEGMENT_BUILDERS[variant]
        self.segments = tuple(
            builder(index, count, lengths[index], lod, pal)
            for index in range(count))
        self.lengths = tuple(lengths)
        self.rest = _REST_BENDS[variant][count]


_CHAIN_CACHE: dict[tuple, WhipChain] = {}
_STATIC_CACHE: dict[tuple, Mesh] = {}


def get_chain(variant: str | None = None, lod: int = 0, color=None) -> WhipChain:
    letter = whip_settings.normalize(variant) if variant is not None \
        else whip_settings.whip_variant()
    key = (letter, int(lod), tuple(color) if color is not None else None)
    chain = _CHAIN_CACHE.get(key)
    if chain is None:
        chain = WhipChain(letter, int(lod), color)
        _CHAIN_CACHE[key] = chain
    return chain


def pose_transforms(lengths, bends, start_z: float = HANDLE_TOP):
    """Cumulative (basis, position) for every segment in chain-local space."""
    basis = IDENTITY
    px, py, pz = 0.0, 0.0, start_z
    out = []
    for length, (bx, by) in zip(lengths, bends):
        basis = mat_mul(basis, mat_mul(_rot_y(by), _rot_x(bx)))
        out.append((basis, (px, py, pz)))
        px += basis[2] * length
        py += basis[5] * length
        pz += basis[8] * length
    return out


def _fit_ground(mesh: Mesh, height: float = GROUND_HEIGHT) -> Mesh:
    zs = [v[2] for v in mesh.vertices]
    low, high = min(zs), max(zs)
    if high - low <= 1e-6:
        return mesh
    scale = height / (high - low)
    out = Mesh([(x * scale, y * scale, (z - low) * scale)
                for x, y, z in mesh.vertices], list(mesh.faces))
    out.face_parts = list(mesh.face_parts)
    return out


def build_static(variant: str | None = None, lod: int = 0, color=None) -> Mesh:
    """Combined ground / icon / projector mesh resting on z = 0 (height 0.80)."""
    letter = whip_settings.normalize(variant) if variant is not None \
        else whip_settings.whip_variant()
    key = (letter, int(lod), tuple(color) if color is not None else None)
    cached = _STATIC_CACHE.get(key)
    if cached is not None:
        return cached
    chain = get_chain(letter, lod, color)
    mesh = Mesh()
    mesh.add(chain.handle)
    transforms = pose_transforms(chain.lengths, chain.rest)
    for segment, (basis, position) in zip(chain.segments, transforms):
        mesh.add(_transform_mesh(segment, basis, position), _record=False)
    mesh = _fit_ground(mesh, GROUND_HEIGHT)
    _STATIC_CACHE[key] = mesh
    return mesh


def lod_sprite(sprite: str) -> str | None:
    """Far-distance LOD1 sprite for a whip sprite, else None."""
    if sprite in _WHIP_SPRITES:
        return f"{sprite}_lod1"
    return None


# ---------------------------------------------------------------------------
# Articulated animation: idle, windup, strike with traveling wave and snap,
# recovery.  Bends are per-joint local rotations: (around X, around Y).
# ---------------------------------------------------------------------------

def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return low if value < low else high if value > high else value


def _smooth(t: float) -> float:
    t = _clamp(t)
    return t * t * (3.0 - 2.0 * t)


def _coil_offset(j: int, count: int, variant: str):
    """Extra windup curl per joint: the lash folds back before the strike."""
    lag = j / max(1, count - 1)
    strength = 1.12 if variant == "B" else 1.0
    bx = (0.24 + 0.085 * j) * strength * (0.55 + 0.45 * math.cos(j * 0.7))
    by = (0.30 * math.sin(j * 0.8 + 0.35) + 0.14 - 0.16 * lag) * strength
    return bx, by


def _strike_offsets(j: int, count: int, s: float, variant: str):
    """Traveling wave + sharp tip snap for one joint at strike phase ``s``."""
    lag = j / max(1, count - 1)
    # A full pulse of the wave travels handle -> tip over the strike.
    env = math.sin(math.pi * _clamp(s)) ** 0.72
    phase = math.tau * (s * 1.18) - j * 0.95
    amp = (0.15 + 0.40 * lag) * env * (1.15 if variant == "B" else 1.0)
    bx = amp * 0.92 * math.sin(phase) - 0.07 * lag * env
    by = amp * 0.78 * math.cos(phase * 0.9 + 0.35) + 0.10 * env * (lag - 0.25)
    # Whip-crack: the tip whips forward, snaps, then rebounds briefly.
    if s > 0.58 and lag > 0.34:
        sp = (s - 0.58) / 0.42
        window = math.sin(math.pi * _clamp(sp))
        pulse = math.exp(-((sp - 0.36) / 0.15) ** 2)
        rebound = math.exp(-((sp - 0.64) / 0.13) ** 2)
        tip = (lag - 0.34) / 0.66
        snap = (1.36 * pulse - 0.72 * rebound) * window * tip
        bx -= snap * 1.08
        by += snap * 0.62 * (1.0 if variant == "C" else 0.85)
    return bx, by


def fill_bends(out: list, count: int, time: float, moving: bool = False,
               sprint: bool = False, attack_progress: float | None = None,
               variant: str = "A") -> list:
    """Fill ``out`` (preallocated list of slots) with per-joint bends."""
    table = _REST_BENDS.get(whip_settings.normalize(variant), _REST_BENDS["A"])
    rest = table[LOD1_SEGMENTS if count == LOD1_SEGMENTS else LOD0_SEGMENTS]
    if attack_progress is None:
        speed = (11.2 if sprint else 8.4) if moving else 1.7
        motion = (1.45 if sprint else 1.0) if moving else 0.55
        for j in range(count):
            lag = j / max(1, count - 1)
            sway = (math.sin(time * speed - j * 0.55) * (0.030 + 0.050 * lag)
                    + math.sin(time * speed * 0.5 - j * 0.31 + 0.8)
                    * (0.016 + 0.024 * lag)) * motion
            # The trailing lash lags behind the handle while walking.
            out[j] = (rest[j][0] + sway * 0.55, rest[j][1] + sway)
        return out
    t = _clamp(attack_progress)
    if t < 0.32:
        ease = _smooth(t / 0.32)
        for j in range(count):
            cx, cy = _coil_offset(j, count, variant)
            out[j] = (rest[j][0] + cx * ease,
                      rest[j][1] * (1.0 - 0.35 * ease) + cy * ease)
        return out
    if t < 0.84:
        s = (t - 0.32) / 0.52
        fade = 1.0 - _smooth(s / 0.42)
        for j in range(count):
            cx, cy = _coil_offset(j, count, variant)
            sx, sy = _strike_offsets(j, count, s, variant)
            out[j] = (rest[j][0] + cx * fade + sx,
                      rest[j][1] + cy * fade + sy)
        return out
    # Recovery: damped settle from the rest shape back to the idle sway.
    r = _clamp((t - 0.84) / 0.16)
    damp = (1.0 - r) * (1.0 - r)
    for j in range(count):
        lag = j / max(1, count - 1)
        residual = math.sin(r * math.tau * 1.6 - j * 0.42) \
            * (0.045 + 0.065 * lag) * (1.0 - r) * damp
        out[j] = (rest[j][0] + residual * 0.5,
                  rest[j][1] + residual)
    return out


def chain_bends(count: int, time: float, moving: bool = False,
                sprint: bool = False, attack_progress: float | None = None,
                variant: str = "A") -> list[tuple[float, float]]:
    """Pure helper returning fresh bend pairs (used by tests and tooling)."""
    out: list[tuple[float, float]] = [(0.0, 0.0)] * count
    return fill_bends(out, count, time, moving, sprint, attack_progress, variant)


class WhipPose:
    """Preallocated per-frame pose storage for one chain (no mesh alloc)."""

    __slots__ = ("count", "lengths", "bends", "bases", "positions")

    def __init__(self, count: int, lengths) -> None:
        self.count = count
        self.lengths = tuple(lengths)
        self.bends: list[tuple[float, float]] = [(0.0, 0.0)] * count
        self.bases: list[tuple[float, ...]] = [IDENTITY] * count
        self.positions: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0)] * count

    def update(self, time: float, moving: bool = False, sprint: bool = False,
               attack_progress: float | None = None, variant: str = "A"):
        fill_bends(self.bends, self.count, time, moving, sprint,
                   attack_progress, variant)
        basis = IDENTITY
        px, py, pz = 0.0, 0.0, HANDLE_TOP
        for j in range(self.count):
            bx, by = self.bends[j]
            basis = mat_mul(basis, mat_mul(_rot_y(by), _rot_x(bx)))
            self.bases[j] = basis
            self.positions[j] = (px, py, pz)
            length = self.lengths[j]
            px += basis[2] * length
            py += basis[5] * length
            pz += basis[8] * length
        return self

    def tip(self) -> tuple[float, float, float]:
        """Position of the lash end in chain-local space."""
        if not self.count:
            return (0.0, 0.0, HANDLE_TOP)
        basis = self.bases[-1]
        lx, ly, lz = self.positions[-1]
        length = self.lengths[-1]
        return (lx + basis[2] * length, ly + basis[5] * length,
                lz + basis[8] * length)


_POSE_POOLS: dict[tuple[str, int, tuple | None], WhipPose] = {}


def get_pose_pool(variant: str, lod: int = 0, color=None) -> WhipPose:
    letter = whip_settings.normalize(variant)
    key = (letter, int(lod), tuple(color) if color is not None else None)
    pool = _POSE_POOLS.get(key)
    if pool is None:
        chain = get_chain(letter, lod, color)
        pool = WhipPose(len(chain.lengths), chain.lengths)
        _POSE_POOLS[key] = pool
    return pool


# ---------------------------------------------------------------------------
# Identification-gated blessed / cursed visual signature
# ---------------------------------------------------------------------------

def visual_signature(weapon_key: str | None, player=None):
    """Colour + strength for a *identified* whip upgrade or curse, else None.

    An unidentified whip never reveals its +N / -N level or curse through its
    appearance; only a fully identified piece gets the golden blessed sheen
    or the crimson cursed glow.
    """
    from game.data.items import (curse_level, gear_fully_identified,
                                 split_upgrade)
    base, upgrade = split_upgrade(str(weapon_key or ""))
    if base != "whip" or player is None:
        return None
    if not gear_fully_identified(weapon_key, player):
        return None
    curse = curse_level(weapon_key)
    if curse:
        return ((172, 26, 34), min(0.55, 0.22 + 0.11 * curse))
    if upgrade:
        return ((255, 214, 96), min(0.50, 0.10 + 0.08 * upgrade))
    return None


# ---------------------------------------------------------------------------
# Model registry installation
# ---------------------------------------------------------------------------

def _static_builder(variant: str, lod: int):
    def build(color, accent=None):
        return build_static(variant, lod, tuple(color) if color else None)
    return build


def install(models_module) -> None:
    """Register variant, LOD and alias builders on ``game.render3d.models``."""
    builders = models_module._BUILDERS
    for variant in whip_settings.VARIANTS:
        letter = variant.lower()
        builders[f"item_whip_{letter}"] = _static_builder(variant, 0)
        builders[f"item_whip_{letter}_lod1"] = _static_builder(variant, 1)
    # Legacy name still resolves (tests, old saves, direct build_model calls).
    builders["item_whip"] = _static_builder("A", 0)
    crafted = getattr(models_module, "_CRAFTED_WEAPONS", None)
    if isinstance(crafted, dict):
        crafted["whip"] = builders["item_whip"]
