"""Placement of the voxel 3D decoration props on generated floors.

All boss-room, sewer and region decoration placement lives here, apart from the
renderer's drawing code.  The generator plans the floor props (barrels and
region decorations) and stores them on the level, so collision and rendering
share the exact same tiles: floor props are solid obstacles.  A prop is placed
only on a plain FLOOR tile that is

* not a staircase, an arena prop or any other occupied tile,
* not on or next to a doorway (3x3 around every DOOR is protected),
* not next to a staircase for the region dressing,
* and a floor always picks the same props (the pick is deterministic).

The renderer calls the placement functions below directly.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from game.config import TILE
from game.core.world import DOOR, FLOOR, SOLID, WALL

#: Selected SPD 3.3.8 boss-room decoration variants (one per element).
BOSS_ROOM_DECOR_KEYS = {
    "dm300": "boss_decor_pylon_conduit_v1",
    "dwarf_king": "boss_decor_summoning_pedestal_v2",
    "yog_dzewa": "boss_decor_yog_shrine_v2",
    "candle_cluster": "boss_decor_candle_cluster_v2",
}

#: Chosen variant of each "missing" SPD 3.3.8 region decoration (3 exist).
REGION_DECOR_KEYS = {
    "alchemy_pot": "decor_alchemy_pot_v1",
    "sewer_pipe": "decor_sewer_pipe_v2",
    "stalagmite": "decor_stalagmite_v2",
    "mine_boulder": "decor_mine_boulder_v1",
    "hanging_cage": "decor_hanging_cage_v1",
    "flaming_brazier": "decor_flaming_brazier_v2",
    "ritual_banner": "decor_ritual_banner_v3",
}


def _tile_of(x: float, y: float) -> tuple[int, int]:
    return int(x // TILE), int(y // TILE)


def occupied_tiles(level) -> set[tuple[int, int]]:
    """Tiles a decoration prop must never share with something else."""
    avoid = {_tile_of(*level.stairs), _tile_of(*level.stairs_up),
             _tile_of(*level.start)}
    avoid.update(getattr(level, "altars", ()))
    avoid.update(getattr(level, "carpets", {}))
    avoid.update(getattr(level, "statues", ()))
    avoid.update(getattr(level, "torch_tiles", ()))
    avoid.update((v.tx, v.ty) for v in getattr(level, "vegetation", ()))
    avoid.update(getattr(level, "pylons", ()))
    avoid.update(getattr(level, "skull_pillars", ()))
    avoid.update((tx, ty) for tx, ty, _step in getattr(level, "dais", ()))
    avoid.update((tx, ty) for tx, ty, _kind, _h in getattr(level, "barricades", ()))
    well = getattr(level, "well", None)
    if well is not None:
        avoid.add(_tile_of(*well))
    for item in (*level.chests, *level.bone_piles,
                 *getattr(level, "items", ())):
        avoid.add(_tile_of(item.x, item.y))
    for trap in getattr(level, "traps", ()):
        avoid.add(_tile_of(trap.x, trap.y))
    throne = getattr(level, "throne", None)
    if throne is not None:
        avoid.add(throne)
    arena = getattr(level, "arena_room", None)
    if arena is not None:
        avoid.add(arena.center)
    avoid.update(getattr(level, "solid_props", ()))
    avoid.update((tx, ty) for tx, ty, *_rest in getattr(level, "decor_props", ()))
    avoid.update((tx, ty) for tx, ty, _count in getattr(level, "mushroom_blocks", ()))
    for entity in getattr(level, "entities", ()):
        if not getattr(entity, "is_player", False):
            avoid.add(_tile_of(entity.x, entity.y))
    for ty in range(level.h):
        for tx in range(level.w):
            if level.tile(tx, ty) != DOOR:
                continue
            for oy in (-1, 0, 1):
                for ox in (-1, 0, 1):
                    avoid.add((tx + ox, ty + oy))
    return avoid


def _near_door(level, tx: int, ty: int) -> bool:
    return any(level.tile(tx + ox, ty + oy) == DOOR
               for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))


def _near_stairs(level, tx: int, ty: int) -> bool:
    stairs = {_tile_of(*level.stairs), _tile_of(*level.stairs_up)}
    return any((tx + ox, ty + oy) in stairs
               for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))


def _wall_sides(level, tx: int, ty: int) -> int:
    return sum(1 for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
               if level.tile(tx + ox, ty + oy) == WALL)


WALL_FACING_DIRS = ((0, 1), (0, -1), (1, 0), (-1, 0))


def wall_facing(level, tx: int, ty: int) -> tuple[int, int]:
    """Direction from a prop tile toward the wall it must stand against.

    A sewer pipe's wall slab sits on its local +Y side and the pipe sticks
    out toward -Y.  The renderer turns the mesh so local +Y points at this
    wall, which also gives the 180-degree flip when the wall is on the other
    side.  Prefer a wall with an open tile opposite (a real room wall).
    """
    walls = [(ox, oy) for ox, oy in WALL_FACING_DIRS
             if level.tile(tx + ox, ty + oy) == WALL]
    if not walls:
        return 0, 1
    for ox, oy in walls:
        opposite = level.tile(tx - ox, ty - oy)
        if opposite != WALL and opposite not in SOLID:
            return ox, oy
    return walls[0]


def _has_open_wall(level, tx: int, ty: int) -> bool:
    return any(level.tile(tx + ox, ty + oy) == WALL
               and level.tile(tx - ox, ty - oy) != WALL
               and level.tile(tx - ox, ty - oy) not in SOLID
               for ox, oy in WALL_FACING_DIRS)


def _roll(level, tx: int, ty: int, salt: int = 0) -> int:
    return ((tx * 73856093) ^ (ty * 19349663)
            ^ ((level.seed or 0) * 83492791) ^ (salt * 2654435761)) & 0xFFFFFFFF


def _free_tile(level, tx: int, ty: int, avoid, reach: int = 2):
    """Nearest plain FLOOR tile to (tx, ty) that is not in ``avoid``."""
    for radius in range(reach + 1):
        for oy in range(-radius, radius + 1):
            for ox in range(-radius, radius + 1):
                if max(abs(ox), abs(oy)) != radius:
                    continue
                nx, ny = tx + ox, ty + oy
                if (nx, ny) in avoid:
                    continue
                if _near_door(level, nx, ny):
                    continue
                if level.tile(nx, ny) == FLOOR:
                    return nx, ny
    return None


def _pick_tiles(level, rooms, count: int, salt: int, avoid,
                require_wall: bool = False, wall_min: int = 1,
                accept: Callable[[int], bool] | None = None,
                require_open_wall: bool = False):
    """Deterministic pick of up to ``count`` free FLOOR tiles in ``rooms``."""
    candidates: list[tuple[int, int, int]] = []
    for room in rooms:
        if room is None or room is getattr(level, "shop_room", None):
            continue
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                if level.tile(tx, ty) != FLOOR or (tx, ty) in avoid:
                    continue
                if _near_door(level, tx, ty) or _near_stairs(level, tx, ty):
                    continue
                if require_wall and _wall_sides(level, tx, ty) < wall_min:
                    continue
                if require_open_wall and not _has_open_wall(level, tx, ty):
                    continue
                roll = _roll(level, tx, ty, salt)
                if accept is not None and not accept(roll):
                    continue
                candidates.append((roll, tx, ty))
    candidates.sort()
    picked = []
    for _roll_value, tx, ty in candidates[:count]:
        picked.append((tx, ty))
        avoid.add((tx, ty))
    return picked


# ---------------------------------------------------------------------------
# Boss-room decorations (selected SPD 3.3.8 variants)
# ---------------------------------------------------------------------------
def place_boss_room_decor(renderer, faces, level) -> None:
    """Chosen SPD 3.3.8 boss-room decorations (see ``BOSS_ROOM_DECOR_KEYS``).

    The Yog-Dzewa shrine skips the skull pillars, the dais and every other
    arena prop.
    """
    from game.data.zones import boss_for
    from game.core import amulet_hall
    from game.render3d.boss_decor_props import build_boss_decor_prop
    from game.render3d.models import build_model

    if level.floor >= amulet_hall.HALL:
        ring = build_boss_decor_prop(BOSS_ROOM_DECOR_KEYS["candle_cluster"])
        for tx, ty in amulet_hall.CANDLES:
            renderer._append_mesh(faces, ring, (tx, ty), (tx + 0.5, ty + 0.5, 0.0),
                                  "candle_cluster", glow=0.40)
        tx, ty = amulet_hall.AMULET_TILE
        renderer._append_mesh(faces, build_model("pedestal"), (tx, ty),
                              (tx + 0.5, ty + 0.5, 0.0), "pedestal", glow=0.10)
        return
    boss_key = boss_for(level.floor)
    arena = getattr(level, "arena_room", None)
    if boss_key is None or arena is None:
        return
    cx, cy = arena.center
    keys = BOSS_ROOM_DECOR_KEYS
    avoid = occupied_tiles(level)

    def put(key, tiles, kind: str, glow: float = 0.0) -> None:
        mesh = build_boss_decor_prop(key)
        for tx, ty in tiles:
            renderer._append_mesh(faces, mesh, (tx, ty),
                                  (tx + 0.5, ty + 0.5, 0.0), kind, glow=glow)

    if boss_key == "dm300":
        # Floor 15 has no sand-coloured crystal props or pylon conduits: the
        # four corner sockets carry only the blue Crystal entities.
        pass
    elif boss_key == "dwarf_king":
        tiles = []
        for ox, oy in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
            tile = _free_tile(level, cx + ox, cy + oy, avoid, 3)
            if tile is not None:
                tiles.append(tile)
                avoid.add(tile)
        put(keys["dwarf_king"], tiles, "summoning_pedestal", glow=0.32)
    elif boss_key == "yog_dzewa":
        # Keep the shrine off every skull pillar and its neighbours so no
        # pillar stands in front of it from the game camera.
        shrine_avoid = set(avoid)
        for tx, ty in getattr(level, "skull_pillars", ()):
            for ox in (-1, 0, 1):
                for oy in (-1, 0, 1):
                    shrine_avoid.add((tx + ox, ty + oy))
        shrine = _free_tile(level, cx, arena.y + 2, shrine_avoid, 5)
        if shrine is None:
            shrine = _free_tile(level, cx, arena.y + 1, shrine_avoid, 4)
        if shrine is not None:
            put(keys["yog_dzewa"], [shrine], "yog_shrine", glow=0.18)
            avoid.add(shrine)
        tiles = []
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            tile = _free_tile(level, cx + ox, cy + oy, avoid, 2)
            if tile is not None:
                tiles.append(tile)
                avoid.add(tile)
        put(keys["candle_cluster"], tiles, "candle_cluster", glow=0.40)


# ---------------------------------------------------------------------------
# Floor decor plan: sewer barrels + region decorations (solid props)
# ---------------------------------------------------------------------------
def plan_floor_decor(level, needs_pot: bool = False) -> list[tuple[int, int, str, str, float]]:
    """Deterministic solid decor plan: (tx, ty, mesh_key, kind, glow).

    Barrels stand on plain floor tiles against a room wall in the sewers;
    the seven SPD region decorations follow the biome.  Both share one
    ``avoid`` set, so two props never claim the same tile.  The generator
    stores this plan on the level and marks every tile as a solid prop.
    ``needs_pot``: the working alchemy pot of this region stands here, in the
    laboratory or, when no room could become one, in any ordinary room.
    """
    props: list[tuple[int, int, str, str, float]] = []
    avoid = occupied_tiles(level)
    keys = REGION_DECOR_KEYS
    zone = level.zone.key

    def add(element: str, tiles, kind: str, glow: float = 0.0) -> None:
        mesh_key = keys[element]
        for tx, ty in tiles:
            props.append((tx, ty, mesh_key, kind, glow))
            avoid.add((tx, ty))

    if needs_pot:
        lab = getattr(level, "special_rooms", {}).get("laboratory")
        rooms = [room for room in level.rooms if room not in (
            getattr(level, "start_room", None), getattr(level, "stairs_room", None),
            getattr(level, "diamond_room", None))]
        spot = (_pick_tiles(level, (lab,), 1, 21, avoid, require_wall=True)
                or _pick_tiles(level, (lab,), 1, 21, avoid)
                or _pick_tiles(level, rooms, 1, 21, avoid, require_wall=True)
                or _pick_tiles(level, level.rooms, 1, 21, avoid))
        add("alchemy_pot", spot, "alchemy_pot", glow=0.10)

    if zone == "sewers":
        picked = _pick_tiles(level, level.rooms, 4, 11, avoid,
                             require_wall=True,
                             accept=lambda roll: roll % 31 == 0)
        barrel_keys = ("boss_decor_sewer_barrel_v1",
                       "boss_decor_sewer_barrel_v3")
        for index, (tx, ty) in enumerate(picked):
            props.append((tx, ty, barrel_keys[index % 2], "sewer_barrel", 0.0))
        add("sewer_pipe", _pick_tiles(level, level.rooms, 2, 22, avoid,
                                      require_wall=True,
                                      require_open_wall=True), "sewer_pipe")
        return props

    if getattr(level, "boss_floor", False):
        return props
    if zone == "caves":
        add("stalagmite", _pick_tiles(level, level.rooms, 3, 23, avoid),
            "stalagmite")
        add("mine_boulder", _pick_tiles(level, level.rooms, 2, 24, avoid),
            "mine_boulder", glow=0.08)
    elif zone == "prison":
        add("hanging_cage", _pick_tiles(level, level.rooms, 2, 25, avoid,
                                        require_wall=True), "hanging_cage")
    elif zone in ("dwarven", "hell", "final"):
        add("flaming_brazier", _pick_tiles(level, level.rooms, 2, 26, avoid),
            "flaming_brazier", glow=0.35)
    if zone in ("dwarven", "hell"):
        add("ritual_banner", _pick_tiles(level, level.rooms, 2, 27, avoid,
                                         require_wall=True), "ritual_banner")
    return props


def _draw_planned(renderer, faces, level, kinds: set[str]) -> None:
    """Draw the planned solid decor props matching ``kinds``."""
    from game.render3d.boss_decor_props import build_boss_decor_prop
    from game.render3d import boss_models
    from game.render3d.decor_props import build_decor_prop

    props = getattr(level, "decor_props", None)
    if props is None:
        props = plan_floor_decor(level)
    cache: dict[str, object] = {}
    for tx, ty, mesh_key, kind, glow in props:
        if kind not in kinds:
            continue
        mesh = cache.get(mesh_key)
        if mesh is None:
            if mesh_key in boss_models.PROPS:
                mesh = boss_models.prop(mesh_key)
            elif mesh_key.startswith("boss_decor_"):
                mesh = build_boss_decor_prop(mesh_key)
            else:
                mesh = build_decor_prop(mesh_key)
            cache[mesh_key] = mesh
        offset = (tx + 0.5, ty + 0.5, 0.0)
        if mesh_key.startswith("decor_sewer_pipe") or kind == "sewer_pipe":
            # Stand the pipe against the adjacent wall: the wall slab is on
            # the mesh's local +Y side, so turn it toward that wall and press
            # it flush against the wall face.  With the wall on the opposite
            # side this is the requested 180-degree turn.
            ox, oy = wall_facing(level, tx, ty)
            angle = {(0, 1): 0.0, (0, -1): math.pi,
                     (1, 0): -math.pi / 2, (-1, 0): math.pi / 2}[(ox, oy)]
            mesh = mesh.rotated_z(angle)
            offset = (tx + 0.5 + ox * 0.11, ty + 0.5 + oy * 0.11, 0.0)
        renderer._append_mesh(faces, mesh, (tx, ty), offset, kind, glow=glow)


def place_sewer_barrels(renderer, faces, level) -> None:
    """Storage barrels (SPD sewer region deco): chosen variants v1 and v3."""
    _draw_planned(renderer, faces, level, {"sewer_barrel"})


def place_region_decors(renderer, faces, level) -> None:
    """Chosen variants of the 7 SPD region decorations, by biome."""
    _draw_planned(renderer, faces, level,
                  {"alchemy_pot", "sewer_pipe", "stalagmite", "mine_boulder",
                   "hanging_cage", "flaming_brazier", "ritual_banner",
                   "tengu_bars", "tengu_rack", "tengu_junk", "halls_spire"})


def plan_regional_signs(level) -> list[dict]:
    """Plan the floor's interactive signs once and store them on the level.

    Every sign keeps its tile, wall direction, region, variant and world
    anchor, so the renderer and the proximity/click handler share one truth.
    The choice follows the same protection rules as every other prop: never
    on or beside a door or staircase, never on an occupied tile.  Signs have
    no collision, but they carry a tip of their region.
    """
    from game.data.zones import boss_for
    if (boss_for(getattr(level, "floor", 0)) is not None
            or bool(getattr(level, "boss_floor", False))):
        # ALL boss floors forbid tip signs, their meshes, click colliders and
        # star emitters; strip stale entries restored from an old save too.
        try:
            level.signs = []
        except Exception:
            pass
        return []
    signs = getattr(level, "signs", None)
    if signs is not None:
        return signs
    from game.render3d import regional_assets as RA
    zone = level.zone
    if zone.key not in RA.ZONE_REGION:
        try:
            level.signs = []
        except Exception:
            pass
        return []
    avoid = occupied_tiles(level)
    picked = _pick_tiles(level, getattr(level, "rooms", ()), 3, 41, avoid,
                         require_wall=True,
                         accept=lambda roll: roll % 13 == 0)
    if not picked:
        # Every floor keeps at least one readable sign, even when the sparse
        # roll finds no candidate (the same wall and occupancy rules apply).
        picked = _pick_tiles(level, getattr(level, "rooms", ()), 1, 41, avoid,
                             require_wall=True)
    signs = []
    for tx, ty in picked:
        ox, oy = wall_facing(level, tx, ty)
        signs.append({
            "tx": tx, "ty": ty,
            "region": RA.ZONE_REGION[zone.key],
            "variant": RA.variant_at(tx, ty),
            "ox": ox, "oy": oy,
            "ax": tx + 0.5 + ox * 0.34,
            "ay": ty + 0.5 + oy * 0.34,
            "tip": 0,
        })
    try:
        level.signs = signs
    except Exception:
        pass
    return signs


def place_regional_signs(renderer, faces, level) -> None:
    """Regional signs standing against open walls (interactive props)."""
    from game.data.zones import boss_for
    from game.render3d import regional_assets as RA
    zone = level.zone
    if (zone.key not in RA.ZONE_REGION
            or boss_for(getattr(level, "floor", 0)) is not None
            or bool(getattr(level, "boss_floor", False))):
        return
    for sign in plan_regional_signs(level):
        mesh = RA.sign_mesh(zone.key, sign["variant"])
        # The sign's front faces local -Y; turn it away from the wall it leans on.
        mesh = mesh.rotated_z(math.atan2(-sign["ox"], sign["oy"]))
        offset = (sign["ax"], sign["ay"], 0.0)
        renderer._append_mesh(faces, mesh, (sign["tx"], sign["ty"]), offset, "sign")
