"""Verified regional dungeon assets from the Meshy hand-over.

Every builder in the ``meshy_*`` modules is a faithful copy of the native
Mesh/Face prototype from the Meshy project.  See
``docs/MESHY_DUNGEON_INTEGRATION.md`` for the source paths and digests.

Rules kept here:
* every native tile variant has at least 50 Face records and is never swapped
  for a reduced far-distance LOD;
* the sewers keep their dark mood (floor tone 0.80, wall tone 0.50, matching
  the live zone palette);
* wall tiles only emit the sides that face an open neighbour, so hidden
  masonry never wastes polygons while a visible tile keeps >= 50 faces.
"""

from __future__ import annotations

from functools import lru_cache

from game.render3d import (
    meshy_ash, meshy_barricades, meshy_cave_tiles, meshy_city_tiles,
    meshy_decorated_floors, meshy_doors, meshy_halls_tiles, meshy_prison_tiles,
    meshy_sewers_tiles, meshy_sewers_wall, meshy_signs, meshy_stairs,
    meshy_tall_vegetation, meshy_trampled,
)
from game.render3d.geometry import Face, Mesh

#: Source zone key -> hand-over region name.
ZONE_REGION = {
    "sewers": "sewers",
    "prison": "prison",
    "caves": "caves",
    "dwarven": "city",
    "hell": "halls",
    # Floor 26 keeps the final chamber but borrows the Halls stone family.
    "final": "halls",
}

SEWERS_FLOOR_TONE = 0.80
SEWERS_WALL_TONE = 0.50

# Wall mask bits: which side of the tile faces an open neighbour.
SIDE_NORTH = 1   # -Y
SIDE_SOUTH = 2   # +Y
SIDE_WEST = 4    # -X
SIDE_EAST = 8    # +X


def _toned(mesh: Mesh, factor: float) -> Mesh:
    if factor == 1.0:
        return mesh
    faces = [Face(face.indices,
                  tuple(max(0, min(255, int(round(c * factor))))
                        for c in face.color),
                  face.glow)
             for face in mesh.faces]
    return Mesh(list(mesh.vertices), faces)


def _clean_floor(mesh: Mesh) -> Mesh:
    """Drop the hidden vertical perimeter skirts between floor tiles.

    Every remaining variant still has >= 50 native faces (the lowest is the
    50-face city floor, which has no skirt at all).
    """
    kept = []
    for face in mesh.faces:
        verts = [mesh.vertices[i] for i in face.indices]
        xs = [v[0] for v in verts]
        ys = [v[1] for v in verts]
        zs = [v[2] for v in verts]
        on_edge = (max(xs) <= -0.499 or min(xs) >= 0.499
                   or max(ys) <= -0.499 or min(ys) >= 0.499)
        vertical = (max(zs) - min(zs)) > 0.001
        if on_edge and vertical:
            continue
        kept.append(face)
    return Mesh(list(mesh.vertices), kept)


@lru_cache(maxsize=64)
def floor_mesh(zone_key: str, variant: int, decorated: bool = False) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    if decorated:
        mesh = meshy_decorated_floors.build_tile(region, variant)
    elif region == "sewers":
        mesh = meshy_sewers_tiles.build_tile("floor", variant)
    elif region == "prison":
        mesh = meshy_prison_tiles.build_tile("floor", variant)
    elif region == "caves":
        mesh = meshy_cave_tiles.build_tile("floor", variant)
    elif region == "city":
        mesh = meshy_city_tiles.build_tile("floor", variant)
    else:
        mesh = meshy_halls_tiles.build_tile("floor", variant)
    if region == "sewers":
        mesh = _toned(mesh, SEWERS_FLOOR_TONE)
    return _clean_floor(mesh)


@lru_cache(maxsize=16)
def sludge_mesh(variant: int) -> Mesh:
    """Sewers pilot sludge tile (kept available; live sludge stays legacy
    because the pilot's painter-occlusion issue is still open)."""
    return meshy_sewers_tiles.build_tile("sludge", variant)


@lru_cache(maxsize=32)
def _wall_base(region: str, variant: int) -> Mesh:
    if region == "sewers":
        return _toned(meshy_sewers_wall.build_wall(variant), SEWERS_WALL_TONE)
    if region == "prison":
        return meshy_prison_tiles.build_tile("wall", variant)
    if region == "caves":
        return meshy_cave_tiles.build_tile("wall", variant)
    if region == "city":
        return meshy_city_tiles.build_tile("wall", variant)
    return meshy_halls_tiles.build_tile("wall", variant)


def _face_normal_center(mesh: Mesh, face: Face):
    verts = [mesh.vertices[i] for i in face.indices]
    ax, ay, az = verts[0]
    bx, by, bz = verts[1]
    cx, cy, cz = verts[2]
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    length = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
    count = len(verts)
    center = (sum(v[0] for v in verts) / count,
              sum(v[1] for v in verts) / count,
              sum(v[2] for v in verts) / count)
    return (nx / length, ny / length, nz / length), center


@lru_cache(maxsize=256)
def wall_mesh(zone_key: str, variant: int, mask: int) -> Mesh:
    """One regional wall tile with only the exposed sides emitted."""
    region = ZONE_REGION.get(zone_key, "halls")
    base = _wall_base(region, variant)
    kept = []
    for face in base.faces:
        verts = [base.vertices[i] for i in face.indices]
        xs = [v[0] for v in verts]
        ys = [v[1] for v in verts]
        # A face belongs to a tile side only when it lies entirely in that
        # side's boundary band.  Corner strips can belong to two sides and are
        # kept while either of those sides is exposed.
        candidates = []
        if max(ys) <= -0.40:
            candidates.append(SIDE_NORTH)
        if min(ys) >= 0.40:
            candidates.append(SIDE_SOUTH)
        if max(xs) <= -0.40:
            candidates.append(SIDE_WEST)
        if min(xs) >= 0.40:
            candidates.append(SIDE_EAST)
        if candidates and not any(mask & side for side in candidates):
            continue
        kept.append(face)
    return Mesh(list(base.vertices), kept)


@lru_cache(maxsize=64)
def stairs_mesh(zone_key: str, direction: str, variant: int) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    return meshy_stairs.build_tile(region, direction, variant)


@lru_cache(maxsize=64)
def door_mesh(zone_key: str, state: str, variant: int) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    return meshy_doors.build_door(region, state, variant)


@lru_cache(maxsize=64)
def barricade_mesh(zone_key: str, variant: int) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    return meshy_barricades.build_barricade(region, variant)


@lru_cache(maxsize=64)
def tall_vegetation_mesh(zone_key: str, variant: int, height: float) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    clamped = max(0.4, min(1.3, round(float(height), 2)))
    return meshy_tall_vegetation.build_tall_vegetation(region, variant, clamped)


@lru_cache(maxsize=64)
def trampled_mesh(zone_key: str, variant: int) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    return meshy_trampled.build_trampled(region, variant)


@lru_cache(maxsize=64)
def sign_mesh(zone_key: str, variant: int) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    return meshy_signs.build_sign(region, variant)


@lru_cache(maxsize=64)
def ash_mesh(zone_key: str, variant: int) -> Mesh:
    region = ZONE_REGION.get(zone_key, "halls")
    return meshy_ash.build_ash(region, variant)


def select_floor(zone_key: str, tx: int, ty: int) -> int:
    """Stable per-tile base floor variant 1..3, no RNG state."""
    zone_code = {"sewers": 1, "prison": 2, "caves": 3, "dwarven": 4,
                 "hell": 5, "final": 6}.get(zone_key, 6)
    z = (int(tx) * 0x1f123bb5 + int(ty) * 0x5f356495
         + zone_code * 0x9e3779b9) & 0xFFFFFFFF
    z ^= z >> 16
    z = (z * 0x7feb352d) & 0xFFFFFFFF
    z ^= z >> 15
    z = (z * 0x846ca68b) & 0xFFFFFFFF
    z ^= z >> 16
    return (z % 3) + 1


def decorated_floor_at(level, tx: int, ty: int) -> bool:
    """True only on the altar, statue and carpet tiles of the level."""
    tile = (int(tx), int(ty))
    if tile in getattr(level, "statues", ()):
        return True
    carpets = getattr(level, "carpets", None) or {}
    if tile in carpets:
        return True
    return tile in (getattr(level, "altars", ()) or ())


def variant_at(tx: int, ty: int) -> int:
    """Deterministic 1..3 variant choice for props, doors, stairs, signs."""
    return ((int(tx) * 7 + int(ty) * 11) % 3) + 1


def region_of(zone_key: str) -> str:
    return ZONE_REGION.get(zone_key, "halls")
