"""The barred way down of floor 5 and the wide steps of floor 10.

The grate is drawn among the creatures, because it swings; the steps are
ordinary floor geometry, one mesh per tile.  Rules: ``game.core.skull_key`` and
``game.core.stairwell``.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from game.core import skull_key
from game.core.stairwell import DROP, RUN
from game.render3d.geometry import Mesh, shade
from game.render3d.scenery_kit import Kit
from game.render3d.scenery_props import REGION

IRON, BRONZE, BONE, DARK = (96, 98, 106), (150, 104, 58), (206, 196, 168), (24, 20, 18)
#: The skull over the lock, one letter per pixel.
SKULL = (".bbbbb.", "bbbbbbb", "bddbddb", "bddbddb", "bbbdbbb", ".bbbbb.", ".bdbdb.")


@lru_cache(maxsize=4)
def leaf(side: int) -> Mesh:
    """Half a grate; it hangs at the origin and reaches towards ``side``."""
    kit, wide = Kit(), 0.445

    def span(a, b):
        return (a, b) if side > 0 else (-b, -a)

    for index in range(4):
        x0, x1 = span(0.045 + index * 0.115, 0.085 + index * 0.115)
        for z0, z1 in ((0.0, 0.20), (0.26, 0.74), (0.80, 1.16)):
            kit.box(x0, x1, -0.022, 0.022, z0, z1, IRON, "nswe")
        kit.part()
        mid = (x0 + x1) / 2
        kit.loft([(1.16, 0.036, 0.030, mid, 0.0), (1.30, 0.0, 0.0, mid, 0.0)], [shade(IRON, 1.2)], 4)
        kit.part()
    for z in (0.20, 0.74):
        kit.box(*span(0.0, wide), -0.034, 0.034, z, z + 0.06, shade(IRON, 1.16), "tbnswe")
        kit.part()
    return kit.done()


@lru_cache(maxsize=2)
def lock() -> Mesh:
    """The bronze plate with the skull, where the two halves meet."""
    kit = Kit()
    kit.box(-0.135, 0.135, -0.060, -0.036, 0.36, 0.68, BRONZE, "tbnswe")
    kit.box(-0.135, 0.135, 0.036, 0.060, 0.36, 0.68, BRONZE, "tbnswe")
    kit.part()
    colors = {"b": BONE, "d": DARK}
    kit.plate(SKULL, colors, (-0.095, -0.063, 0.43), (0.19, 0, 0), (0, 0, 0.21))
    kit.plate(SKULL, colors, (0.095, 0.063, 0.43), (-0.19, 0, 0), (0, 0, 0.21))
    return kit.done()


def flight(level, tile) -> Mesh:
    x, y, w, h = level.stairwell
    return _flight("prison", tile[1] - y, h, tile[0] == x, tile[0] == x + w - 1)


@lru_cache(maxsize=32)
def _flight(region: str, row: int, rows: int, west: bool, east: bool) -> Mesh:
    """The steps of one tile, with the shaft wall where it has one."""
    stone, light = REGION[region][:2]
    kit, per = Kit(), int(round(1 / RUN))
    left, right = -0.5 + (0.10 if west else 0.0), 0.5 - (0.10 if east else 0.0)
    for step in range(per):
        index = row * per + step
        fade = max(0.34, 1.0 - 0.062 * index)
        y0, z = -0.5 + RUN * step, -DROP * (index + 1)
        y1, lip = y0 + RUN, 0.07
        half = (left + right) / 2
        for number, (a, b) in enumerate(((left, half), (half, right))):
            tone = (1.0, 0.92, 1.05)[(index + number) % 3] * fade
            kit.face(((a, y0, z), (b, y0, z), (b, y1 - lip, z), (a, y1 - lip, z)), shade(stone, 1.06 * tone))
            kit.face(((a, y1 - lip, z), (b, y1 - lip, z), (b, y1, z), (a, y1, z)), shade(light, 1.12 * fade))
        # The front of the step above, seen on the way up.
        kit.face(((right, y0, z), (left, y0, z), (left, y0, z + DROP), (right, y0, z + DROP)), shade(stone, 0.72 * fade))
        for there, x, inner in ((west, -0.5, left), (east, 0.5, right)):
            if not there:
                continue
            top = z + DROP + 0.10               # a stepped kerb runs down along the wall
            ring = ((inner, y0, z), (inner, y1, z), (inner, y1, top), (inner, y0, top))
            cap = ((x, y0, top), (inner, y0, top), (inner, y1, top), (x, y1, top))
            end = ((inner, y1, z - DROP), (x, y1, z - DROP), (x, y1, top), (inner, y1, top))
            if x > 0:
                cap = cap[::-1]
                end = end[::-1]
            else:
                ring = ring[::-1]
            kit.face(ring[::-1], shade(stone, 0.80 * fade))
            kit.face(cap, shade(light, 0.98 * fade))
            kit.face(end, shade(stone, 0.66 * fade))
            if top < 0.0:
                for z0, z1, tone in ((top, top / 2, 0.58), (top / 2, 0.0, 0.74)):
                    side = ((x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1))
                    kit.face(side if x < 0 else side[::-1], shade(stone, tone * (0.4 + 0.6 * fade)))
    if row == rows - 1:                         # the dark mouth at the foot
        low = -DROP * rows * per
        kit.face(((0.5, 0.5, low), (-0.5, 0.5, low), (-0.5, 0.5, 0.0), (0.5, 0.5, 0.0)), (12, 11, 14))
    return kit.done().rotated_z(math.pi)        # the builder of the floor turns every stair round


def add_gates(renderer, faces, level, lights, fog) -> None:
    """The grate of floor 5, and the one before Tengu's locked cell."""
    from game.render3d.renderer3d import _mesh_arrays

    def stand(mesh, x, y, turn, tile):
        if tile not in level.visible or not renderer.camera.in_view((x, y, 0.5), 0.9):
            return
        verts, corners, counts, normals, centers, colors, own = _mesh_arrays(mesh)
        c, s = math.cos(turn), math.sin(turn)
        spin = np.array(((c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0)))
        start = len(faces)
        renderer._add_solid(faces, verts @ spin + (x, y, 0.0), normals @ spin, centers @ spin + (x, y, 0.0),
                            corners, counts, colors, own, lights, fog, True)
        if len(faces) > start:
            renderer._frame_groups.append((start, len(faces)))

    def gate(tx, ty, y, swing, seen):
        angle = 1.45 * swing * swing * (3.0 - 2.0 * swing)
        stand(leaf(1), tx + 0.05, y, -angle, seen)
        stand(leaf(-1), tx + 0.95, y, angle, seen)
        if swing <= 0.0:
            stand(lock(), tx + 0.5, y, 0.0, seen)

    if level.floor == skull_key.GOO_FLOOR and level.gate_open is not None:
        tx, ty = skull_key.gate_tile(level)
        gate(tx, ty, ty + 0.90, level.gate_open, (tx, ty + 1))
    fight = level.tengu_fight
    if fight is not None and fight.state == "start" and not fight.unlocked:
        from game.core.tengu_fight import CELL_DOOR
        tx, ty = CELL_DOOR
        gate(tx, ty, ty + 0.08, 0.0, (tx, ty - 1))
