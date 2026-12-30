"""Puts the voxel scenery into the world renderer.

``install(renderer3d)`` is called once from the last line of
``renderer3d.py``.  Nothing in the editor registry changes: models with a
saved override keep using their old, editable version.
"""

from __future__ import annotations

import math
import random

from game.render3d import scenery_props as props, scenery_speed, scenery_tiles as tiles
from game.render3d.geometry import shade

# Ornaments that become part of a wall side.
WALL_KINDS = frozenset(("vine", "waterfall", "ore", "rune", "grate", "broken"))
# Ground covers that replace the floor picture instead of lying on it.
COVER_KINDS = frozenset(("carpet", "dais", "broken", "grass", "bookshelf", "ember"))

# The camera starts on the +Y side of its target; free-standing models show it
# their front.
FACING_KINDS = frozenset((
    "stairs", "stairs_up", "stairs_down", "statue", "throne", "skull_pillar",
    "hanging_cage", "yog_shrine", "sewer_exit", "ritual_banner",
    "sewer_barrel", "tengu_bars", "tengu_rack", "tengu_junk", "halls_spire"))
# Everything else that hangs on or stands against a wall.  One wall side never
# carries more than one of all these (``wall_claims``).
_SIDES = ((0, 1), (0, -1), (1, 0), (-1, 0))
# Shafts: the floor is left open above them.
SHAFT_KINDS = frozenset(("stairs", "stairs_down"))

#: The blue water of a used well of wisdom sinks in this many steps.
WELL_STEPS = 40
WISDOM_WATER = (66, 132, 220)

_SINGLE = {
    "pylon": props.pylon, "well": props.well,
    "well_wisdom": lambda: props.well(WISDOM_WATER),
    **{f"well_wisdom_{step}": (lambda step=step: props.well(WISDOM_WATER, step / WELL_STEPS))
       for step in range(WELL_STEPS)}, "stone_column": props.stone_column,
    "bone_pile": props.bone_pile, "torch": props.torch,
    "torch_small": lambda: props.torch(True), "throne": props.throne,
    "hanging_skeleton": props.hanging_skeleton, "skull_pillar": props.skull_pillar,
    "pedestal": props.pedestal,
}
# The zone's own wall tone is almost black, so carved stone is lit up from it.
_TINTED = {"pillar": lambda color: props.pillar(shade(color, 1.9)),
           "dwarf_statue": lambda color: props.statue(shade(color, 2.0))}

DECOR = {
    "decor_alchemy_pot_v1": props.alchemy_pot, "decor_sewer_pipe_v2": props.sewer_pipe,
    "decor_stalagmite_v2": props.stalagmite, "decor_mine_boulder_v1": props.mine_boulder,
    "decor_hanging_cage_v1": props.hanging_cage,
    "decor_flaming_brazier_v2": props.flaming_brazier,
    "decor_ritual_banner_v3": props.ritual_banner,
}
BOSS_DECOR = {
    "boss_decor_goo_nest_v2": props.goo_nest, "boss_decor_sewer_exit_v3": props.sewer_exit,
    "boss_decor_pylon_conduit_v1": props.pylon_conduit,
    "boss_decor_summoning_pedestal_v2": props.summoning_pedestal,
    "boss_decor_yog_shrine_v2": props.yog_shrine,
    "boss_decor_candle_cluster_v2": props.candle_cluster,
    "boss_decor_sewer_barrel_v1": props.barrel,
    "boss_decor_sewer_barrel_v3": lambda: props.barrel(True),
}


def wall_claims(level) -> dict:
    """Wall sides already taken by a prop: ``{(wall tile, side): owner}``.

    Shelves and hanging skeletons own the side they are mounted on, torches,
    signs and solid props the side(s) they stand against.  Whatever comes
    later (vines, trickles, ore, runes, grates, chips) gets only free sides,
    so a wall side shows at most one decoration.
    """
    from game.core.world import CHASM, DOOR, FLOOR, WALL, WATER
    from game.render3d.decor_placement import plan_regional_signs, wall_facing

    claims: dict = {}

    def stand(tx, ty, owner, sides=_SIDES) -> None:
        for ox, oy in sides:
            if level.tile(tx + ox, ty + oy) == WALL:
                claims.setdefault(((tx + ox, ty + oy), (-ox, -oy)), owner)

    for shelf in getattr(level, "bookshelves", ()):
        side = (int(round(shelf.ox)), int(round(shelf.oy)))
        claims.setdefault(((shelf.tx, shelf.ty), side), "bookshelf")
    for x, y in getattr(level, "torches", ()):
        stand(int(x // 32), int(y // 32), "torch")
    for tx, ty, _mesh, kind, _glow in getattr(level, "decor_props", None) or ():
        stand(tx, ty, kind, (wall_facing(level, tx, ty),)
              if kind == "sewer_pipe" else _SIDES)
    for sign in plan_regional_signs(level):
        stand(sign["tx"], sign["ty"], "sign", ((sign["ox"], sign["oy"]),))
    for tx, ty in getattr(level, "hanging_skeletons", ()):
        for ox, oy in _SIDES:
            if level.tile(tx + ox, ty + oy) in (FLOOR, DOOR, WATER, CHASM):
                claims.setdefault(((tx, ty), (ox, oy)), "skeleton_hang")
                break
    return claims


def _install_regions(regional) -> None:
    """Regional tiles, doors, stairs, barricades, grass, signs and ash."""
    region_of = regional.region_of
    regional.floor_mesh = lambda zone, variant, decorated=False: (
        tiles.decorated_tile if decorated else tiles.floor_tile)(region_of(zone), variant)
    regional.wall_mesh = lambda zone, variant, mask: tiles.wall_tile(
        region_of(zone), variant, mask)
    regional.stairs_mesh = lambda zone, direction, variant: props.stairs(
        region_of(zone), direction, variant)
    regional.door_mesh = lambda zone, state, variant: props.door(
        region_of(zone), state, variant)
    regional.barricade_mesh = lambda zone, variant: props.barricade(
        region_of(zone), variant)
    regional.tall_vegetation_mesh = lambda zone, variant, height: props.tall_grass(
        region_of(zone), variant, max(0.4, min(1.3, round(float(height), 1))))
    regional.trampled_mesh = lambda zone, variant: tiles.trampled_tile(
        region_of(zone), variant)
    regional.sign_mesh = lambda zone, variant: props.sign(region_of(zone), variant)
    regional.ash_mesh = lambda zone, variant: tiles.ash_tile(region_of(zone), variant)


def _install_decor() -> None:
    from game.render3d import boss_decor_props, decor_props
    cache = {}

    def swapped(original, table):
        def build(key, *args, **kwargs):
            if key not in table:
                return original(key, *args, **kwargs)
            if key not in cache:
                cache[key] = table[key]()
            return cache[key]
        build.scenery = True
        return build

    if not hasattr(decor_props.build_decor_prop, "scenery"):
        decor_props.build_decor_prop = swapped(decor_props.build_decor_prop, DECOR)
        boss_decor_props.build_boss_decor_prop = swapped(
            boss_decor_props.build_boss_decor_prop, BOSS_DECOR)


def install(renderer) -> None:
    regional = renderer.RA
    _install_regions(regional)
    _install_decor()
    world = renderer.Renderer3D
    StaticFace = renderer.StaticFace

    # --- single models ----------------------------------------------------
    old_model, old_shelf, made = renderer.build_model, renderer._bookshelf_visual, {}

    def build_model(sprite, color=(180, 160, 130), *args, **kwargs):
        if sprite in _SINGLE or sprite in _TINTED:
            if not renderer.has_overrides(sprite):
                key = (sprite, tuple(color) if sprite in _TINTED else None)
                if key not in made:
                    made[key] = (_TINTED[sprite](tuple(color)) if sprite in _TINTED
                                 else _SINGLE[sprite]())
                return made[key]
        return old_model(sprite, color, *args, **kwargs)

    def bookshelf_visual(variant, state, frame):
        if state == "ash":
            return tiles.ash_tile("city", variant)
        if renderer.has_overrides("bookshelf_burning" if state == "burning"
                                  else "bookshelf"):
            return old_shelf(variant, state, frame)
        return props.bookshelf(variant, state, frame if state == "burning" else 0)

    bookshelf_visual.cache_clear = old_shelf.cache_clear
    renderer.build_model = build_model
    renderer._bookshelf_visual = bookshelf_visual
    renderer._vegetation_mesh = lambda color: props.tuft(tuple(color))
    whole, card = props.mushroom(), props.mushroom_card()
    renderer._mushroom_mesh = lambda detail=True: whole
    renderer._mushroom_silhouette = lambda: card
    # Distant props: the old silhouette was two boxes stuck into each other,
    # and a far pedestal looked like a heap of stones.
    old_lod = renderer._lod_mesh
    stand_color = tuple(props.pedestal().faces[0].color)
    distant = {}

    def lod_mesh(kind, color):
        if kind != "pile":
            return old_lod(kind, color)
        color = tuple(color)
        if color not in distant:
            distant[color] = (props.pedestal_far() if color == stand_color
                              else props.pile_far(color))
        return distant[color]

    renderer._lod_mesh = lod_mesh
    hanging = props.stalactite()
    renderer._stalactite_mesh = lambda: hanging
    # Carved ornaments are part of the wall: they must not fade out on their
    # own, or the wall would show holes.
    renderer.FINE_DETAIL_KINDS = frozenset(("stalactite",))

    # --- world assembly ---------------------------------------------------
    old_build, old_mesh = world._build_static, world._append_mesh
    old_wall, old_quad = world._append_wall_tile, world._append_quad
    old_inset, old_pack = world._append_inset_quad, world._pack_static
    old_floor = world._append_floor_tile

    def _build_static(self, level):
        self._scenery_level, self._scenery_walls = level, {}
        self._scenery_claims, self._scenery_done = wall_claims(level), set()
        self._scenery_blood = blood_tiles(level)
        self._scenery_dais = {(tx, ty): 0.10 + 0.09 * step
                              for tx, ty, step in getattr(level, "dais", ())}
        faces = old_build(self, level)
        dressed = self._scenery_walls
        if dressed:
            # Only now every ornament is known: cut them into their walls.
            faces = [face for face in faces
                     if not (face.kind == "wall" and face.tile in dressed)]
            for tx, ty in sorted(dressed):
                self._append_wall_tile(faces, level, tx, ty, level.zone, (tx, ty),
                                       ornaments=True)
        return faces

    def _append_wall_tile(self, faces, level, tx, ty, zone, tile_key,
                          ornaments=False):
        dressed = getattr(self, "_scenery_walls", {}).get((tx, ty))
        if not dressed or zone.key not in regional.ZONE_REGION:
            return old_wall(self, faces, level, tx, ty, zone, tile_key)
        region, variant = regional.region_of(zone.key), regional.variant_at(tx, ty)
        mask, sides = 0, {}
        for bit, ox, oy in ((1, 0, -1), (2, 0, 1), (4, -1, 0), (8, 1, 0)):
            if self._solid_tile(level, tx + ox, ty + oy):
                continue
            mask |= bit
            if (ox, oy) in dressed:
                sides[(ox, oy)] = bit
        plain = mask & ~sum(sides.values())
        # Cap and plain sides; the cap depends on the full mask.
        full = tiles.wall_tile(region, variant, mask)
        for face in full.faces:
            points = [full.vertices[i] for i in face.indices]
            flat = min(p[2] for p in points) >= tiles.WALL_TOP - 1e-6
            if not flat:
                bit = next(b for b, axis, edge in ((1, 1, -0.5), (2, 1, 0.5),
                                                   (4, 0, -0.5), (8, 0, 0.5))
                           if all(abs(p[axis] - edge) < 1e-6 for p in points))
                if not plain & bit:
                    continue
            _put(faces, [(x + tx + 0.5, y + ty + 0.5, z) for x, y, z in points],
                 face.color, tile_key, "wall", face.glow)
        for ox, oy in sides:
            for points, color, glow, kind in tiles.ornate_side(
                    region, variant, tuple(dressed[(ox, oy)])):
                if kind != "wall" and not ornaments:
                    continue
                # Along the wall, seen from the open tile in front of it.
                _put(faces, [(tx + 0.5 + ox * (0.5 + out) - oy * (along - 0.5),
                              ty + 0.5 + oy * (0.5 + out) + ox * (along - 0.5), z)
                             for along, out, z in points],
                     color, tile_key, kind, glow)

    def _put(faces, points, color, tile_key, kind, glow=0.0, two_sided=False):
        points = tuple(points)
        normal, center = renderer._normal_and_center(points)
        faces.append(StaticFace(points, color, normal, center, tile_key, kind, glow,
                                two_sided))

    def _append_mesh(self, faces, mesh, tile_key, offset, kind, glow=0.0,
                     two_sided=False):
        tx, ty = tile_key
        dx, dy = offset[0] - tx - 0.5, offset[1] - ty - 0.5
        aside = max(abs(dx), abs(dy)) > 0.2
        side = ((1 if dx > 0 else -1, 0) if abs(dx) > abs(dy)
                else (0, 1 if dy > 0 else -1))
        if aside and (kind in WALL_KINDS or kind in ("skeleton_hang", "stalactite")) \
                and hasattr(self, "_scenery_claims"):
            # At most one decoration per wall side: the first owner keeps it.
            place = ((tx, ty), side)
            owner = self._scenery_claims.setdefault(place, kind)
            if owner != kind or place in self._scenery_done:
                return
            self._scenery_done.add(place)
        if aside and kind in WALL_KINDS and hasattr(self, "_scenery_walls"):
            self._scenery_walls.setdefault((tx, ty), {}).setdefault(side, []).append(
                (kind, (tx * 7 + ty * 13) % 6))
            return
        if kind == "skeleton_hang" and aside:
            ox, oy = ((1 if dx > 0 else -1, 0) if abs(dx) > abs(dy)
                      else (0, 1 if dy > 0 else -1))
            mesh = mesh.rotated_z(math.atan2(ox, -oy))
            offset = (tx + 0.5 + ox * 0.5, ty + 0.5 + oy * 0.5, offset[2])
        elif kind == "stalactite" and aside:
            # Clear of the wall: the teeth hang over the open tile.
            ox, oy = (round(dx / 0.3), round(dy / 0.3))
            mesh = mesh.rotated_z(math.atan2(ox, -oy))
            offset = (tx + 0.5 + ox * 0.70, ty + 0.5 + oy * 0.70, offset[2])
        elif kind == "ember":
            region = regional.region_of(self._scenery_level.zone.key)
            burnt = (tx, ty) in getattr(self._scenery_level, "burned_decor", {})
            mesh = tiles.ember_tile(region, regional.select_floor(region, tx, ty),
                                    *tiles.ember_look(tx, ty), cracked=not burnt)
            glow = 0.0
            offset = (tx + 0.5, ty + 0.5, 0.0)
        elif kind == "rubble":
            key = ("rubble", tuple(self._scenery_level.zone.wall))
            if key not in made:
                made[key] = props.rubble(shade(self._scenery_level.zone.wall, 1.5))
            mesh = made[key]
        elif kind == "dais":
            heights = self._scenery_dais
            mesh = props.dais(heights, tx, ty, heights[(tx, ty)], shade(
                tiles.floor_light(regional.region_of(self._scenery_level.zone.key)), 0.82))
        elif kind in FACING_KINDS and not renderer.has_overrides(kind):
            mesh = mesh.rotated_z(math.pi)
        old_mesh(self, faces, mesh, tile_key, offset, kind, glow, two_sided)

    def _append_quad(self, faces, tx, ty, z, color, tile_key, kind, glow=0.0):
        if kind not in ("water", "lava", "sludge"):
            return old_quad(self, faces, tx, ty, z, color, tile_key, kind, glow)
        if kind == "sludge" and regional.region_of(self._scenery_level.zone.key) == "sewers":
            # Slime puddles on ordinary cobbles instead of a solid green block.
            old_mesh(self, faces, tiles.stained_tile(
                "sewers", regional.select_floor("sewers", tx, ty),
                *tiles.stain_look(tx, ty)), tile_key, (tx + 0.5, ty + 0.5, z), kind,
                glow, True)
            return
        for x0, y0, x1, y1, tone in tiles.liquid(kind, tuple(color), tx * 5 + ty * 3):
            _put(faces, ((tx + x0, ty + y0, z), (tx + x1, ty + y0, z),
                         (tx + x1, ty + y1, z), (tx + x0, ty + y1, z)),
                 tone, tile_key, kind, glow, True)

    def _append_inset_quad(self, faces, tx, ty, inset, z, color, tile_key,
                           kind="carpet", glow=0.0):
        if kind != "sludge_gloss":      # the gloss is part of the sludge picture
            old_inset(self, faces, tx, ty, inset, z, color, tile_key, kind, glow)

    def blood_tiles(level) -> set:
        """Floor tiles with dried blood in the prison and the dwarven city.

        Decoration only: nothing in the level changes.  The choice depends on the
        floor number and the tile, so it is the same after loading a game.
        """
        region = regional.region_of(level.zone.key)
        if region not in ("prison", "city"):
            return set()
        spots = [(int(x // renderer.TILE), int(y // renderer.TILE))
                 for x, y in (level.stairs, level.stairs_up)]
        well = getattr(level, "well", None)
        if well is not None:
            spots.append((int(well[0] // renderer.TILE), int(well[1] // renderer.TILE)))
        shop = getattr(level, "shop_room", None)

        def free(tx, ty):
            return (level.tile(tx, ty) == renderer.FLOOR and (tx, ty) not in spots
                    and not regional.decorated_floor_at(level, tx, ty)
                    and not (shop is not None and shop.contains(tx, ty)))

        # Every tile has its own fixed roll, so a wall that burns down later
        # does not move the other stains.
        salt = level.floor * 1299709 + spots[0][0] * 31 + spots[0][1]
        rolls = []
        for ty in range(level.h):
            for tx in range(level.w):
                if level.tile(tx, ty) == renderer.FLOOR and free(tx, ty):
                    rolls.append((random.Random(tx * 7919 + ty * 104729 + salt).random(),
                                  tx, ty))
        out, wanted = set(), 14 + salt % 12
        for roll, tx, ty in sorted(rolls):
            if len(out) >= wanted:
                break
            out.add((tx, ty))
            # Half of them spread to one neighbour.
            step = int(roll * 1e7) % 8
            if step < 4:
                ox, oy = ((1, 0), (0, 1), (-1, 0), (0, -1))[step]
                if free(tx + ox, ty + oy):
                    out.add((tx + ox, ty + oy))
        return out

    def _append_floor_tile(self, faces, level, tx, ty, zone, tile_key):
        if (tx, ty) not in getattr(self, "_scenery_blood", ()):
            return old_floor(self, faces, level, tx, ty, zone, tile_key)
        old_mesh(self, faces, tiles.stained_tile(
            regional.region_of(zone.key), regional.select_floor(zone.key, tx, ty),
            *tiles.stain_look(tx, ty)), tile_key, (tx + 0.5, ty + 0.5, 0.0), "floor",
            0.0, True)
        return True

    def _append_carpet(self, faces, tx, ty, variant, tile_key):
        laid = getattr(self._scenery_level, "carpets", {})
        edges = sum(bit for bit, ox, oy in ((1, 0, -1), (2, 0, 1), (4, -1, 0), (8, 1, 0))
                    if (tx + ox, ty + oy) not in laid)
        old_mesh(self, faces, tiles.carpet(variant, edges), tile_key,
                 (tx + 0.5, ty + 0.5, 0.0), "carpet")

    def _pack_static(bucket):
        """Leave the floor out of the draw list where a cover hides all of it."""
        covered = 0.0
        for face in bucket:
            if face.kind in COVER_KINDS and face.normal[2] > 0.99:
                covered += world._face_area(face)
        if covered > 0.999 or any(face.kind in SHAFT_KINDS for face in bucket):
            bucket = [face for face in bucket if face.kind != "floor"]
        return old_pack(bucket)

    world._build_static = _build_static
    world._append_wall_tile = _append_wall_tile
    world._append_mesh = _append_mesh
    world._append_quad = _append_quad
    world._append_inset_quad = _append_inset_quad
    world._append_carpet = _append_carpet
    world._append_floor_tile = _append_floor_tile
    world._pack_static = staticmethod(_pack_static)
    scenery_speed.install(renderer)
