"""Tengu's tools and the changing prison, drawn from the state of the fight.

``add_faces`` puts the solid things among the creatures (gate, bombs, lightning
crystals); ``draw`` paints what glows on the floor.  Nothing here has rules.
"""

from __future__ import annotations

import math
import random

import numpy as np

from game.config import TILE
from game.render3d import ability_fx, boss_models

CRYSTAL_BLUE = (140, 226, 255)
_CORNERS = ((-0.47, -0.47), (0.47, -0.47), (0.47, 0.47), (-0.47, 0.47))


def _state(level):
    """The fight and its Tengu, or two times nothing."""
    fight = getattr(level, "tengu_fight", None)
    boss = fight.boss if fight is not None else getattr(level, "boss", None)
    if boss is None or getattr(boss, "boss_key", "") != "tengu" or not boss.alive:
        return fight, None
    return fight, boss


def _flight(thing, left: float, whole: float):
    """Place and height of something thrown that lands in ``left`` seconds."""
    t = 1.0 - max(0.0, left) / whole
    (x0, y0), (x1, y1) = thing["from"], (thing["x"], thing["y"])
    return (x0 + (x1 - x0) * t) / TILE, (y0 + (y1 - y0) * t) / TILE, \
        0.7 * (1.0 - t) + 1.5 * math.sin(t * math.pi)


def add_faces(renderer, faces, level, lights, fog) -> None:
    fight, boss = _state(level)
    if fight is None and boss is None:
        return
    from game.render3d.renderer3d import _mesh_arrays

    def stand(mesh, x, y, z=0.0, turn=0.0, tip=0.0, glow=0.0):
        tile = (int(x), int(y))
        if tile not in level.visible or not renderer.camera.in_view((x, y, z + 0.4), 0.9):
            return
        verts, corners, counts, normals, centers, colors, own = _mesh_arrays(mesh)
        ca, sa, ct, st = math.cos(turn), math.sin(turn), math.cos(tip), math.sin(tip)
        spin = np.array(((1.0, 0.0, 0.0), (0.0, ct, st), (0.0, -st, ct))) @ \
            np.array(((ca, sa, 0.0), (-sa, ca, 0.0), (0.0, 0.0, 1.0)))
        start = len(faces)
        renderer._add_solid(faces, verts @ spin + (x, y, z), normals @ spin,
                            centers @ spin + (x, y, z), corners, counts, colors,
                            own + glow, lights, fog, True)
        if len(faces) > start:
            renderer._frame_groups.append((start, len(faces)))

    now = renderer.time
    for tx, ty in getattr(level, "locked_doors", ()):
        if (tx, ty) in level.bolts:
            continue                            # the hero's own bolt
        # Bolted from the inside, on the side of whoever is locked in.
        stand(boss_models.gate(int(level.seed) % 3), tx + 0.5, ty + 0.86, turn=math.pi)
    scene = fight.scene if fight is not None else None
    if scene is not None and scene["phase"] in ("fly", "fuse"):
        from game.core.tengu_fight import BANG_AT, LAND_AT, THROW_AT
        mesh = boss_models.bomb(int(level.seed) % 3)
        if scene["phase"] == "fly":
            thing = {"from": scene["from"], "x": scene["to"][0], "y": scene["to"][1]}
            x, y, z = _flight(thing, LAND_AT - scene["t"], LAND_AT - THROW_AT)
            stand(mesh, x, y, z, turn=now * 5.0, tip=now * 11.0)
        else:
            u = (scene["t"] - LAND_AT) / (BANG_AT - LAND_AT)
            hop = 0.22 * abs(math.sin(u * 7.0)) * (1.0 - u)
            stand(mesh, scene["to"][0] / TILE, scene["to"][1] / TILE, hop,
                  glow=1.2 * u if int(scene["t"] * 14) % 2 else 0.0)
    if boss is None or boss.concealed:
        return
    for bomb in boss.bombs:
        mesh = boss_models.bomb(bomb["variant"])
        if bomb["fly"] > 0.0:
            x, y, z = _flight(bomb, bomb["fly"], 0.45)
            stand(mesh, x, y, z, turn=now * 5.0, tip=now * 12.0)
        else:
            blink = bomb["left"] < 1.0 or int(bomb["left"] * 6) % 3 == 0
            stand(mesh, bomb["x"] / TILE, bomb["y"] / TILE, glow=0.9 if blink else 0.0)
    for crystal in boss.shockers:
        mesh = boss_models.crystal(crystal["variant"])
        if crystal["fly"] > 0.0:
            x, y, z = _flight(crystal, crystal["fly"], 0.45)
            stand(mesh, x, y, z, turn=now * 6.0)
        else:
            stand(mesh, crystal["x"] / TILE, crystal["y"] / TILE,
                  turn=crystal["variant"] * 0.9,
                  glow=0.25 + max(0.0, 1.0 - crystal["struck"] * 3.0))


def _floor(stage, tile, z=0.028, inset=0.0):
    cx, cy, k = tile[0] + 0.5, tile[1] + 0.5, 1.0 - inset
    return [stage.at(cx + ox * k, cy + oy * k, z) for ox, oy in _CORNERS]


def draw(renderer, surface, level) -> None:
    _fight, boss = _state(level)
    if boss is None or boss.concealed:
        return
    stage, now, seen = ability_fx._Stage(renderer, surface), renderer.time, level.visible
    for bomb in boss.bombs:
        if bomb["fly"] > 0.0:
            continue
        # The danger zone reddens while the fuse burns down; smoke hangs in it.
        ripe = 1.0 - bomb["left"] / 3.0
        beat = 0.5 + 0.5 * math.sin(now * (5.0 + 12.0 * ripe))
        tiles = [tile for tile in bomb["cells"] if tile in seen]
        stage.glass([((236, 96, 40, int(46 + 70 * ripe + 34 * beat)), _floor(stage, tile))
                     for tile in tiles])
        puffs = []
        for index, tile in enumerate(tiles):
            v = (now * 0.5 + index * 0.37) % 1.0
            x, y = tile[0] + 0.5 + 0.2 * math.sin(index * 2.1), tile[1] + 0.5
            puffs.append(((120, 116, 112, int(80 * (1.0 - v))), stage.at(x, y, 0.1 + 0.5 * v),
                          max(2, int(stage.scale(x, y) * (0.12 + 0.16 * v)))))
        stage.glass(puffs)
    for wave in boss.waves:
        warm = [tile for tile in wave["warm"] if tile in seen]
        beat = 0.5 + 0.5 * math.sin(now * 16.0)
        stage.glass([((255, 170, 60, int(80 + 70 * beat)), _floor(stage, tile, inset=0.08))
                     for tile in warm])
        if wave["burning"]:
            ability_fx.draw_field(renderer, surface, level, {
                "field": "fire", "color": (240, 116, 40),
                "cells": dict.fromkeys(wave["burning"], 2)})
    for crystal in boss.shockers:
        if crystal["fly"] <= 0.0:
            _crystal_lines(stage, level, boss, crystal, now)
        if crystal["tile"] in seen:
            _sparks(stage, crystal, now)


def _sparks(stage, crystal, now) -> None:
    """The crystal never rests: small arcs, flying sparks and a pale shine."""
    x, y, z = crystal["x"] / TILE, crystal["y"] / TILE, 0.40
    if crystal["fly"] > 0.0:
        x, y, z = _flight(crystal, crystal["fly"], 0.45)
        z += 0.3
    seed = crystal["tile"][0] * 31 + crystal["tile"][1] * 7
    blow = max(0.0, 1.0 - crystal["struck"] * 2.5)      # right after a strike
    size = stage.scale(x, y)
    beat = 0.5 + 0.5 * math.sin(now * 7.0 + seed)
    shine = size * (0.30 + 0.04 * beat + 0.16 * blow)       # soft: five discs, fainter outside
    stage.glass([((150, 220, 255, int((10 + 14 * ring) * (0.7 + 0.3 * beat + blow))),
                  stage.at(x, y, z), max(2, int(shine * (1.0 - ring * 0.19)))) for ring in range(5)])
    rng = random.Random(int(now * 16) * 97 + seed)
    for _ in range(3 + int(4 * blow)):                  # arcs lick at the floor
        a, reach = rng.random() * math.tau, rng.uniform(0.28, 0.52) + 0.3 * blow
        points = ability_fx._jag(stage, (x, y, z + rng.uniform(-0.1, 0.2)), (
            x + math.cos(a) * reach, y + math.sin(a) * reach, max(0.02, z - 0.38)), rng, 0.05)
        if None not in points:
            for color, width in (((74, 150, 236), 3), ((232, 250, 255), 1)):
                for p, q in zip(points, points[1:]):
                    stage.line(color, p, q, width)
    for index in range(10):                             # sparks jump off and fall
        v = (now * 1.5 + index * 0.137 + seed * 0.11) % 1.0
        a = index * 2.4 + int(now * 1.5 + index * 0.137 + seed * 0.11) * 1.7
        out = (0.30 + 0.35 * blow) * v + 0.06
        spot = stage.at(x + math.cos(a) * out, y + math.sin(a) * out,
                        max(0.02, z + 0.1 + 0.9 * v - 1.35 * v * v))
        if spot is not None:
            dot = max(1, int(size * 0.035 * (1.2 - v)))
            stage.surface.fill(ability_fx._mix((255, 255, 255), (96, 176, 255), v),
                               (*spot, dot, dot))


def _crystal_lines(stage, level, boss, crystal, now) -> None:
    x, y = crystal["x"] / TILE, crystal["y"] / TILE

    def ends(axis):
        line = boss.crystal_line(level, crystal, axis)
        return min(line), max(line)
    # Next line: thin and dotted, brighter as its second runs out.
    near = 1.0 - max(0.0, crystal["timer"])
    line = [t for t in boss.crystal_line(level, crystal, crystal["axis"]) if t in level.visible]
    stage.glass([((110, 190, 255, int(24 + 76 * near * near)), _floor(stage, tile, inset=0.14))
                 for tile in line])
    if crystal["struck"] > 0.28:
        return
    # The strike of this second.
    fade = 1.0 - crystal["struck"] / 0.28
    rng = random.Random(int(now * 24) + crystal["tile"][0] * 31)
    for end in ends(crystal["last"]):
        a, b = (x, y, 0.38), (end[0] + 0.5, end[1] + 0.5, 0.16)
        for spread, color, width in ((0.13, (60, 110, 210), 6), (0.08, (226, 246, 255), 2)):
            points = ability_fx._jag(stage, a, b, rng, spread)
            if None not in points:
                for p, q in zip(points, points[1:]):
                    stage.line(color, p, q, width * fade + 1)
