"""The yellow exclamation mark of a surprise attack and the bolt of a door."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
import pygame

from game.render3d.geometry import Mesh, box


def _mark(stage, fx, x, y, u):
    """It jumps up tall, sinks back and fades within a second, as in SPD."""
    spot = stage.at(x, y, 1.25)
    if spot is None:
        return
    left = 1.0 - u
    size = stage.scale(x, y, 1.25)
    tall, wide = size * 0.46 * (1.0 + left), size * 0.15 * (1.0 + left / 4.0)
    half, high = int(wide) + 4, int(tall) + 8
    layer = pygame.Surface((half * 2, high), pygame.SRCALPHA)
    alpha, color = int(255 * math.sqrt(max(0.0, left))), fx["color"]
    for grow, tone in ((2.0, (70, 40, 8)), (0.0, color)):
        top, neck, dot = 4 - grow, tall * 0.68 + grow, tall * 0.90
        pygame.draw.polygon(layer, (*tone, alpha), (
            (half - wide * 0.52 - grow, top), (half + wide * 0.52 + grow, top),
            (half + wide * 0.24 + grow, neck), (half - wide * 0.24 - grow, neck)))
        pygame.draw.circle(layer, (*tone, alpha), (half, int(dot)), max(2, int(wide * 0.42 + grow)))
    pygame.draw.polygon(layer, (255, 250, 190, alpha), (
        (half - wide * 0.34, 6), (half - wide * 0.05, 6), (half - wide * 0.08, tall * 0.58),
        (half - wide * 0.18, tall * 0.58)))
    stage.surface.blit(layer, (spot[0] - half, spot[1] - high))


DRAW = {"surprise": _mark}


@lru_cache(maxsize=1)
def _bolt() -> Mesh:
    """An iron bar in two brackets with a brass lock, on both sides of the leaf."""
    iron, dark, brass = (150, 152, 162), (84, 84, 94), (226, 176, 72)
    mesh = Mesh()
    for side in (-1, 1):
        mesh.add(box(0.74, 0.05, 0.075, iron, z0=0.52), offset=(0.0, side * 0.085, 0.0))
        for x in (-0.24, 0.24):
            mesh.add(box(0.07, 0.07, 0.16, dark, z0=0.478), offset=(x, side * 0.095, 0.0))
        mesh.add(box(0.13, 0.05, 0.14, brass, z0=0.40), offset=(0.0, side * 0.125, 0.0))
        mesh.add(box(0.03, 0.02, 0.05, (60, 40, 20), z0=0.44), offset=(0.0, side * 0.152, 0.0))
    return mesh


def add_bolts(renderer, faces, level, lights, fog) -> None:
    from game.core.world import WALKABLE
    from game.render3d.renderer3d import _mesh_arrays
    for tx, ty in level.bolts:
        if (tx, ty) not in level.visible or not renderer.camera.in_view((tx + 0.5, ty + 0.5, 0.5), 0.9):
            continue
        across = level.tile(tx - 1, ty) in WALKABLE and level.tile(tx + 1, ty) in WALKABLE
        verts, corners, counts, normals, centers, colors, own = _mesh_arrays(_bolt())
        turn = math.pi / 2 if across else 0.0
        ca, sa = math.cos(turn), math.sin(turn)
        spin = np.array(((ca, sa, 0.0), (-sa, ca, 0.0), (0.0, 0.0, 1.0)))
        place, start = (tx + 0.5, ty + 0.5, 0.0), len(faces)
        renderer._add_solid(faces, verts @ spin + place, normals @ spin, centers @ spin + place,
                            corners, counts, colors, own, lights, fog, True)
        if len(faces) > start:
            renderer._frame_groups.append((start, len(faces)))


__all__ = ["DRAW", "add_bolts"]
