"""The hero's death: gear bursts away, the body turns to ash, the skull falls.

Timeline (seconds)::

    0.0  weapon, armour, shield, helmet and a few potions fly onto the 8 tiles
         around; what flies over a chasm falls into it
    0.5  the hero lifts a hand and looks at it while it turns grey
    1.2  the hand crumbles, fingertips first, then both arms
    2.2  legs, body and face follow; the hero sinks, a skull appears
    3.6  the skull drops into the middle of the ash, bounces and tips over
    4.8  over: the end screen may fade in

Only a show: it changes nothing on the level.  The meshes are cut into small
faces once, when the show starts; after that every frame is a few array
operations, and once the skull lies still only skull, ash and gear are left.
"""

from __future__ import annotations

import math

import numpy as np

from game.config import TILE
from game.core.world import CHASM
from game.data.items import POTION_KEYS
from game.render3d.armor_models import _loft
from game.render3d.geometry import Face, Mesh

DURATION = 4.8
#: Until then a click is still meant for the fight that has just been lost.
CLICK_SKIPS_AFTER = 2.6
KEY_SKIPS_AFTER = 0.8
MAX_POTIONS = 3
SKULL_FREE = 3.55               # from here on the skull falls by itself
SKULL_REST = 0.15
_AROUND = ((0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1))
_NECK = np.array((0.0, 0.0, 0.87))
SKULL_SIZE = 1.5
_CELL = 0.05                    # longest edge of a flake


def _smooth(a: float, b: float, x: float) -> float:
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3.0 - 2.0 * x)


# ----------------------------------------------------------------------
def skull_mesh() -> Mesh:
    """A bare skull around its own middle, looking along -Y."""
    bone, dark, shadow = (216, 206, 176), (20, 14, 16), (168, 152, 122)
    mesh = Mesh()
    mesh.add(_loft([(-0.112, 0.036, 0.030, 0.0, -0.040), (-0.070, 0.050, 0.046, 0.0, -0.032),
                    (-0.045, 0.066, 0.074, 0.0, -0.008), (0.005, 0.078, 0.092, 0.0, 0.004),
                    (0.055, 0.080, 0.096, 0.0, 0.006), (0.094, 0.058, 0.072, 0.0, 0.006),
                    (0.112, 0.026, 0.034, 0.0, 0.006)],
                   [shadow, bone, bone, bone, bone, bone], cut=0.030))

    def patch(points, color):
        mesh.add(Mesh(list(points), [Face(tuple(range(len(points))), color, 0.0)]))

    for side in (-1, 1):
        x = side * 0.034
        patch([(x - 0.021, -0.0945, 0.004), (x + 0.021, -0.0945, 0.004),
               (x + 0.019, -0.0985, 0.040), (x - 0.019, -0.0985, 0.040)], dark)
    patch([(-0.011, -0.0915, -0.022), (0.011, -0.0915, -0.022), (0.0, -0.0960, 0.002)], dark)
    patch([(-0.034, -0.0815, -0.068), (0.034, -0.0815, -0.068), (0.034, -0.0835, -0.062),
           (-0.034, -0.0835, -0.062)], dark)
    for x in (-0.024, -0.008, 0.008, 0.024):
        patch([(x - 0.0018, -0.084, -0.076), (x + 0.0018, -0.084, -0.076),
               (x + 0.0018, -0.087, -0.052), (x - 0.0018, -0.087, -0.052)], shadow)
    return mesh


def _shreds(arrays) -> tuple:
    """Quads and fans cut into flakes: (corner points n x 4 x 3, normals, colours)."""
    verts, corners, counts, normals, _centers, colors, _glow = arrays
    points, normal, color = [], [], []
    for ids, count, n, c in zip(corners, counts, normals, colors):
        ring = verts[ids[:count]]
        quads = [ring] if count == 4 else [
            np.array((ring[0], ring[i], ring[i + 1], ring[i + 1])) for i in range(1, count - 1)] \
            if count != 3 else [np.array((ring[0], ring[1], ring[2], ring[2]))]
        for quad in quads:
            a, b, c3, d = quad
            across = max(np.linalg.norm(b - a), np.linalg.norm(c3 - d))
            along = max(np.linalg.norm(d - a), np.linalg.norm(c3 - b))
            nu = min(8, max(1, math.ceil(across / _CELL)))
            nv = min(8, max(1, math.ceil(along / _CELL)))
            u, v = np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)
            grid = ((a[None, None] * (1 - u[:, None, None]) + b[None, None] * u[:, None, None])
                    * (1 - v[None, :, None])
                    + (d[None, None] * (1 - u[:, None, None]) + c3[None, None]
                       * u[:, None, None]) * v[None, :, None])
            cells = np.stack((grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]), 2)
            cells = cells.reshape(-1, 4, 3)
            points.append(cells)
            normal.append(np.repeat(n[None], len(cells), 0))
            color.append(np.repeat(c[None], len(cells), 0))
    return np.concatenate(points), np.concatenate(normal), np.concatenate(color)


#: part: (first flake falls, last flake falls, from below or from the tip)
_WHEN = {"arm_r": (1.20, 2.15), "arm_l": (1.65, 2.45), "leg_l": (2.25, 3.00),
         "leg_r": (2.15, 2.95), "torso": (2.60, 3.45), "head": (2.45, 3.45)}


class HeroDeath:
    """State of one death scene; ``time`` runs from 0 to the end screen."""

    def __init__(self, player, level) -> None:
        self.time = 0.0
        self.player = player
        self.at = (player.x / TILE, player.y / TILE)
        self.facing = player.facing
        self.gear = self._scatter(level)
        self._parts = None
        self._noted: set[str] = set()

    # --- time -----------------------------------------------------------------
    @property
    def finished(self) -> bool:
        return self.time >= DURATION

    @property
    def over_for(self) -> float:
        """Seconds since the scene ended; the end screen fades in with it."""
        return self.time - DURATION

    def may_skip(self, click: bool) -> bool:
        return self.time >= (CLICK_SKIPS_AFTER if click else KEY_SKIPS_AFTER)

    def skip(self) -> None:
        self.time = max(self.time, DURATION)
        self._noted.update(("land", "crumble", "skull"))

    def update(self, dt: float) -> list[str]:
        """Advance; returns the sounds that start in this step."""
        self.time += max(0.0, min(0.1, dt))
        sounds = []
        for name, moment, sound in (("land", 0.80, "hit_crush"), ("crumble", 1.30, "burning"),
                                    ("skull", self._impact(), "bones")):
            if self.time >= moment and name not in self._noted:
                self._noted.add(name)
                sounds.append(sound)
        return sounds

    # --- gear -----------------------------------------------------------------
    def _scatter(self, level) -> list[tuple]:
        """``(item key, x, y, start, falls)``: worn things, then some potions."""
        player = self.player
        keys = [getattr(player, name, None) for name in
                ("weapon_key", "armor_key", "active_shield_key", "helm_key")]
        potions = [key for key, count in dict(getattr(player, "inventory", {})).items()
                   if count and key in POTION_KEYS and key not in keys]
        keys = [key for key in keys if key] + potions[:MAX_POTIONS]
        tx, ty = int(self.at[0]), int(self.at[1])
        free = [(dx, dy) for dx, dy in _AROUND if not self._blocked(level, tx + dx, ty + dy)]
        out = []
        for index, key in enumerate(keys):
            if index < len(free):
                dx, dy = free[index]
                x, y = tx + 0.5 + dx, ty + 0.5 + dy
            else:               # walls all around: it stays on the hero's own tile
                angle = index * 2.4
                x = tx + 0.5 + 0.36 * math.cos(angle)
                y = ty + 0.5 + 0.36 * math.sin(angle)
            falls = level.tile(int(x), int(y)) == CHASM
            out.append((key, x, y, 0.04 + 0.045 * index, falls))
        return out

    @staticmethod
    def _blocked(level, tx: int, ty: int) -> bool:
        return level.is_solid_tile(tx, ty)

    # --- body -----------------------------------------------------------------
    def _build(self, build_parts, mesh_arrays) -> None:
        player = self.player
        parts = build_parts(player.sprite, player.color, getattr(player, "accent_color", None),
                            None, None, None)
        rng = np.random.default_rng(11)
        self._parts = {}
        for name, (first, last) in _WHEN.items():
            mesh, offset = parts[name]
            if mesh is None or not mesh.faces:
                continue
            points, normals, colors = _shreds(mesh_arrays(mesh))
            height = points[:, :, 2].mean(1)
            low, high = height.min(), height.max()
            order = (height - low) / max(1e-6, high - low)
            moment = first + (last - first) * order + rng.normal(0, 0.07, len(order))
            self._parts[name] = (points, normals, colors, moment, np.array(offset, float))
        points, offset = self._parts["head"][0], self._parts["head"][4]
        # The skull sits inside the face: middle of everything above the chin.
        top = points[:, :, 2].max()
        self._skull_at = offset + (0.0, float(points[:, :, 1].mean()) * 0.5, min(top - 0.13,
                                                                                1.045))
        self._skull = mesh_arrays(skull_mesh())
        self._heap = mesh_arrays(_loft([(0.004, 0.30, 0.26), (0.035, 0.20, 0.17),
                                        (0.060, 0.08, 0.07)], [(98, 94, 92), (124, 119, 116)],
                                       cut=0.09, bottom=False))

    def _drop(self) -> float:
        """How far the crumbling legs have let the body sink."""
        t = self.time
        return 0.40 * _smooth(2.35, 3.10, t) + 0.30 * _smooth(2.90, SKULL_FREE, t)

    def _impact(self) -> float:
        # The fall starts where the sunken body held the skull.
        height = 1.045 - 0.70 - SKULL_REST
        return SKULL_FREE + math.sqrt(2 * height / 7.0)

    def _pitches(self) -> dict[str, float]:
        """Right hand up before the eyes, head bent to it, then all goes limp."""
        t = self.time
        lift = _smooth(0.35, 0.95, t)
        tremble = 0.035 * math.sin(t * 31) * _smooth(0.8, 1.2, t)
        return {"arm_r": -1.45 * lift + tremble, "arm_l": -0.35 * _smooth(1.2, 1.8, t),
                "head": 0.30 * lift - 0.12 * _smooth(2.2, 2.8, t)}

    def add_faces(self, renderer, faces, lights, fog, tools) -> None:
        """Append everything of this moment to the renderer's face list."""
        if self._parts is None:
            self._build(tools.build_parts, tools.mesh_arrays)
        yaw = tools.yaw(self.facing)
        c, s = math.cos(yaw), math.sin(yaw)
        turn = np.array(((c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0)))
        place = np.array((self.at[0], self.at[1], 0.0))
        t = self.time
        self._add_gear(renderer, faces, lights, fog, tools)

        def solid(arrays, basis, offset, way=turn, cull=True):
            verts, corners, counts, normals, centers, colors, glow = arrays
            m = basis @ way
            renderer._add_solid(faces, verts @ m + offset, normals @ m, centers @ m + offset,
                                corners, counts, colors, glow, lights, fog, True, None, 0, cull)

        heap = _smooth(1.6, 3.6, t)
        if heap > 0.02:
            verts, corners, counts, normals, centers, colors, glow = self._heap
            size = (0.35 + 0.65 * heap, 0.35 + 0.65 * heap, heap)
            solid((verts * size, corners, counts, normals, centers * size, colors, glow),
                  np.eye(3), place)

        drop = self._drop()
        if t < 3.9:
            self._add_body(renderer, faces, lights, fog, turn, place, drop)
        if t > 2.45:
            # Free fall, one bounce, then it tips over onto its side.
            z = float(self._skull_at[2]) - drop
            impact = self._impact()
            tip = 0.0
            if t > SKULL_FREE:
                z -= 3.5 * (t - SKULL_FREE) ** 2
            if t > impact:
                hop = t - impact
                z = SKULL_REST + 0.03 * heap + max(0.0, 0.85 * hop - 3.5 * hop * hop)
                tip = _smooth(0.05, 0.55, hop) + 0.10 * math.sin(hop * 9) * math.exp(-hop * 4)
            ca, sa = math.cos(0.62 * tip), math.sin(0.62 * tip)
            cb, sb = math.cos(-0.25 * tip), math.sin(-0.25 * tip)
            roll = np.array(((ca, 0.0, -sa), (0.0, 1.0, 0.0), (sa, 0.0, ca)))
            nod = np.array(((1.0, 0.0, 0.0), (0.0, cb, sb), (0.0, -sb, cb)))
            # While it still sits in the head it nods with it.
            bend = self._pitches()["head"] * (1 - _smooth(0, 0.3, t - SKULL_FREE))
            cn, sn = math.cos(bend), math.sin(bend)
            bow = np.array(((1.0, 0.0, 0.0), (0.0, cn, sn), (0.0, -sn, cn)))
            seat = (self._skull_at - _NECK) @ bow + _NECK
            offset = np.array((seat[0], seat[1] * (1 - tip), 0.0)) @ turn
            # Lying still, the empty eyes stare at the one who watches.
            eye = renderer.camera._position
            toward = tools.yaw((eye[0] - self.at[0], eye[1] - self.at[1])) + 0.35
            delta = (toward - yaw + math.pi) % math.tau - math.pi
            angle = yaw + delta * _smooth(impact - 0.1, impact + 0.6, t)
            cy, sy = math.cos(angle), math.sin(angle)
            way = np.array(((cy, sy, 0.0), (-sy, cy, 0.0), (0.0, 0.0, 1.0)))
            size = 0.84 + (SKULL_SIZE - 0.84) * _smooth(SKULL_FREE - 0.4, impact, t)
            solid(self._skull, size * (roll @ nod @ bow),
                  place + offset + (0.0, 0.0, z + float(seat[2] - self._skull_at[2])), way)

    def _add_body(self, renderer, faces, lights, fog, turn, place, drop) -> None:
        t = self.time
        pitches = self._pitches()
        flakes = []
        for name, (points, normals, colors, moment, offset) in self._parts.items():
            left = moment - t                       # seconds this flake still holds
            near = left > -0.95
            if not near.any():
                continue
            angle = pitches.get(name, 0.0)
            ca, sa = math.cos(angle), math.sin(angle)
            tilt = np.array(((1.0, 0.0, 0.0), (0.0, ca, sa), (0.0, -sa, ca)))
            m = tilt @ turn
            pivot = _NECK if name == "head" else 0.0
            world = (points[near] - pivot) @ m + pivot + (offset @ turn + place - (0.0, 0.0, drop))
            normal, left = normals[near] @ m, left[near]
            middle = world.mean(1)
            grey = np.clip((1.0 - left) / 0.55, 0.0, 1.0)[:, None]
            color = colors[near]
            ash = color.mean(1, keepdims=True) * 0.42 + np.array((92.0, 89.0, 87.0))
            color = color * (1 - grey) + ash * grey
            glow = np.zeros(len(left))
            ember = (left < 0.09) & (left > 0)
            color[ember] = color[ember] * 0.3 + np.array((226.0, 92.0, 30.0)) * 0.7
            glow[ember] = 0.7
            holds = (left > 0) & (middle[:, 2] > 0.012)
            if holds.any():
                count = int(holds.sum())
                # Once it has holes the shell shows its inside as well.
                closed = bool((moment > t).all())
                renderer._add_solid(faces, world[holds].reshape(-1, 3), normal[holds],
                                    middle[holds], np.arange(count * 4).reshape(-1, 4),
                                    np.full(count, 4), color[holds], glow[holds], lights, fog,
                                    True, None, 0, closed)
            gone = (left <= 0) & (np.arange(len(left)) % 3 == 0)
            if gone.any():
                flakes.append((middle[gone], -left[gone], color[gone]))
        for middle, age, color in flakes:
            self._add_flakes(renderer, faces, middle, age, color)

    def _add_flakes(self, renderer, faces, middle, age, color) -> None:
        """Loose ash: lifted by the draught for a moment, then it settles."""
        camera = renderer.camera
        phase = middle[:, 0] * 57 + middle[:, 1] * 91 + middle[:, 2] * 133
        spot = middle + np.stack((0.26 * age + 0.05 * np.sin(phase + age * 7),
                                  0.16 * age * np.cos(phase),
                                  0.34 * age - 1.05 * age * age), 1)
        spot[:, 2] = np.maximum(spot[:, 2], 0.015)
        size = max(1, int(camera._focal * 0.0016))
        for (x, y, z), a, tone in zip(spot.tolist(), age.tolist(), color.tolist()):
            seen = camera.project((x, y, z))
            if seen is None:
                continue
            px, py, depth = int(seen[0]), int(seen[1]), seen[2]
            r = size if a < 0.6 else max(1, size - 1)
            light = 1.75 - 0.6 * a
            faces.append((depth, [(px - r, py), (px, py - r), (px + r, py), (px, py + r)],
                          tuple(int(min(255, max(0, v * light))) for v in tone)))

    def _add_gear(self, renderer, faces, lights, fog, tools) -> None:
        for index, (key, x, y, start, falls) in enumerate(self.gear):
            u = (self.time - start) / 0.62
            if u <= 0:
                continue
            arrays, two_sided = tools.item(key, self.player)
            verts, corners, counts, normals, centers, colors, glow = arrays
            if u < 1:
                px = self.at[0] + (x - self.at[0]) * u
                py = self.at[1] + (y - self.at[1]) * u
                z = 0.70 + (0.16 - 0.70) * u + 2.6 * u * (1 - u) * 0.62
                spin = (1 - u) * (5.0 + index % 3)
            elif falls:
                # Nothing to land on: it keeps falling, tumbling, out of sight.
                drop = (u - 1) * 0.62
                px, py, spin = x, y, 9.0 * drop
                z = 0.16 - 1.6 * drop - 4.0 * drop * drop
                if z < -2.4:
                    continue
            else:
                px, py, spin = x, y, 0.0
                hop = min(1.0, (u - 1) / 0.45)
                z = 0.16 + 0.11 * 4 * hop * (1 - hop)
            ca, sa = math.cos(spin), math.sin(spin)
            if index % 2:
                m = np.array(((1.0, 0.0, 0.0), (0.0, ca, sa), (0.0, -sa, ca)))
            else:
                m = np.array(((ca, 0.0, -sa), (0.0, 1.0, 0.0), (sa, 0.0, ca)))
            at = np.array((px, py, z))
            renderer._add_solid(faces, verts @ m + at, normals @ m, centers @ m + at, corners,
                                counts, colors, np.full(len(glow), 0.5), lights, fog, True, None,
                                0, not two_sided)


__all__ = ["HeroDeath", "DURATION", "skull_mesh"]
