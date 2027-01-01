"""The pieces of a creature that burst (``game.core.gore``).

Its own mesh is torn into clumps the moment it dies: every clump keeps the
skin outside and shows flesh inside, gobbets and splinters of bone fly along.
All of them are thrown, bounce once, stop at walls, drop into chasms and then
lie still.  The whole heap is one set of arrays: while it flies a frame costs a
few array operations, afterwards nothing at all.
"""

from __future__ import annotations

import math

import numpy as np

from game.config import TILE
from game.core.world import CHASM, LAVA, WATER

GRAVITY = 9.5
_RIM = 9                        # corners of a stain
_LOOKS = {                      # inside, its shade, splinters, stain
    "flesh": ((168, 34, 36), (112, 18, 22), (226, 216, 190), (74, 8, 11)),
    "bone": ((206, 196, 166), (150, 140, 112), (232, 224, 200), None),
    "stone": ((118, 110, 102), (76, 70, 66), (160, 150, 138), None),
    "spark": ((255, 214, 120), (220, 120, 40), (255, 240, 190), None),
}
#: A lump of eight corners and twelve sides.
_CUBE = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=np.float64)
_SIDES = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])


def _spin(axis, angle):
    """Rotation matrices (n, 3, 3), to be used as ``point @ matrix``."""
    x, y, z = axis.T
    c, s = np.cos(angle), np.sin(angle)
    k = 1.0 - c
    return np.stack((np.stack((c + x * x * k, x * y * k + z * s, x * z * k - y * s), 1),
                     np.stack((x * y * k - z * s, c + y * y * k, y * z * k + x * s), 1),
                     np.stack((x * z * k + y * s, y * z * k - x * s, c + z * z * k), 1)), 1)


class Heap:
    """Every piece of one creature, ready for ``Renderer3D._add_solid``."""

    def __init__(self, arrays, level, push, stuff: str, seed: int) -> None:
        rng = np.random.default_rng(seed & 0xFFFFFFFF)
        self.still = None
        inner, dark, chip, stain = _LOOKS[stuff]
        verts, normals, centers, corners, counts, colors, glow = arrays
        width = max(4, corners.shape[1])
        pad = lambda rows: np.concatenate((rows, np.repeat(rows[:, -1:], width - rows.shape[1], 1)), 1)
        corners = pad(corners)
        middle, low = centers.mean(0), float(verts[:, 2].min())
        size = max(0.25, float(np.ptp(centers, axis=0).max()))

        # Clumps: seeds far from each other, every face joins the nearest one.
        number = int(np.clip(len(corners) // 16, 6, 12))
        picks = [int(np.argmax(centers[:, 2]))]
        far = np.linalg.norm(centers - centers[picks[0]], axis=1)
        while len(picks) < number:
            picks.append(int(np.argmax(far * rng.uniform(0.7, 1.0, len(far)))))
            far = np.minimum(far, np.linalg.norm(centers - centers[picks[-1]], axis=1))
        owner = np.argmin(np.linalg.norm(centers[:, None] - centers[picks][None], axis=2), axis=1)

        points, ids, sides, turned, tints, lights, whose, starts = [], [], [], [], [], [], [], []
        base = 0

        def add(cloud, rows, count, normal, tint, shine, piece):
            nonlocal base
            points.append(cloud)
            ids.append(pad(rows) + base)
            sides.append(count)
            turned.append(normal)
            tints.append(tint)
            lights.append(shine)
            whose.append(np.full(len(cloud), piece))
            base += len(cloud)

        def lump(at, radius, tint, piece, long=1.0):
            cloud = _CUBE * radius * rng.uniform(0.6, 1.15, (8, 3)) * (1.0, 1.0, long)
            faces = cloud[_SIDES]
            normal = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
            normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-9)[:, None]
            outward = np.sign((normal * faces.mean(1)).sum(1))[:, None]
            tone = np.array(tint, dtype=np.float64) * rng.uniform(0.78, 1.12, (6, 1))
            add(cloud, _SIDES, np.full(6, 4), normal * outward, tone,
                np.full(6, 0.8 if stuff == "spark" else 0.0), piece)
            if len(starts) <= piece:
                starts.append(np.array(at, dtype=np.float64))

        pieces = 0
        for clump in range(number):
            mine = np.flatnonzero(owner == clump)
            if not len(mine):
                continue
            at = centers[mine].mean(0)
            starts.append(at)
            skin = verts[corners[mine]].reshape(-1, 3) - at
            rows = np.arange(len(mine) * width).reshape(-1, width)
            add(skin, rows, counts[mine], normals[mine], colors[mine], glow[mine], pieces)
            add(skin * 0.96, rows, counts[mine], -normals[mine],        # the torn inside
                np.array(inner, dtype=np.float64) * rng.uniform(0.7, 1.0, (len(mine), 1)),
                np.zeros(len(mine)), pieces)
            spread = float(np.linalg.norm(skin, axis=1).mean())
            lump(at, min(0.11, 0.42 * spread), inner if clump % 2 else dark, pieces)
            pieces += 1
        self.clumps = pieces
        for index in range(16):
            at = middle + rng.normal(0.0, 0.16 * size, 3)
            lump(at, rng.uniform(0.018, 0.045), inner if index % 3 else dark, pieces)
            pieces += 1
        for _ in range(6):                              # splinters
            lump(middle + rng.normal(0.0, 0.14 * size, 3), rng.uniform(0.012, 0.020), chip, pieces, long=4.0)
            pieces += 1

        self.drops = pieces
        for _ in range(46 if stain is not None else 18):        # fine spray
            lump(middle + rng.normal(0.0, 0.10 * size, 3), rng.uniform(0.007, 0.017),
                 inner if rng.random() < 0.6 else dark, pieces, long=1.6)
            pieces += 1

        self.points, self.corners = np.concatenate(points), np.concatenate(ids)
        self.counts, self.normals = np.concatenate(sides), np.concatenate(turned)
        self.colors, self.glow = np.concatenate(tints), np.concatenate(lights)
        self.whose = np.concatenate(whose)
        self.face_of = self.whose[self.corners[:, 0]]
        self.start = np.array(starts)
        self.ground = low

        # --- the throw -------------------------------------------------------
        away = self.start[:, :2] - middle[:2] + rng.normal(0.0, 0.10, (pieces, 2))
        away /= np.maximum(np.linalg.norm(away, axis=1), 1e-6)[:, None]
        speed = rng.uniform(0.5, 2.3, (pieces, 1))
        self.velocity = away * speed + np.array(push) * rng.uniform(0.5, 2.4, (pieces, 1))
        self.up = rng.uniform(1.6, 4.2, pieces)
        fine = np.arange(pieces) >= self.drops          # the spray goes farther and higher
        self.velocity[fine] *= rng.uniform(1.0, 1.9, (int(fine.sum()), 1))
        self.up[fine] = rng.uniform(1.2, 5.4, int(fine.sum()))
        axis = rng.normal(0.0, 1.0, (pieces, 3))
        self.axis = axis / np.linalg.norm(axis, axis=1)[:, None]
        self.angle = rng.uniform(2.5, 9.0, pieces) * rng.choice((-1.0, 1.0), pieces)
        lying = self._turn(self.angle)
        self.rest = np.full(pieces, np.inf)
        np.minimum.at(self.rest, self.whose, lying[:, 2])
        self.rest = low - self.rest + 0.004             # the lowest corner touches the floor
        drop = self.start[:, 2] - self.rest
        self.first = (self.up + np.sqrt(np.maximum(0.0, self.up ** 2 + 2 * GRAVITY * drop))) / GRAVITY
        self.hop = 0.30 * self.up
        self.last = self.first + 2.0 * self.hop / GRAVITY
        # Walls stop a piece; over a chasm it goes on falling.
        self.reach, self.lost = np.empty(pieces), np.zeros(pieces, dtype=bool)
        for i in range(pieces):
            x, y = self.start[i, :2]
            vx, vy = self.velocity[i]
            end, t = float(self.first[i] + 0.45 * (self.last[i] - self.first[i])), 0.0
            while t < end:
                step = t + 0.04
                if level.is_solid_tile(int(x + vx * (step + 0.03)), int(y + vy * (step + 0.03))):
                    break
                t = step
            self.reach[i] = min(t, end)
            spot = level.tile(int(x + vx * self.reach[i]), int(y + vy * self.reach[i]))
            self.lost[i] = spot in (CHASM, LAVA)
        self.over = float(self.last.max())

        # --- stains ------------------------------------------------------------
        def dry(x, y):
            """No ground for a stain."""
            return level.tile(int(x), int(y)) in (CHASM, LAVA, WATER) or level.is_solid_tile(int(x), int(y))

        self.stains = []
        if stain is not None:
            spots = [(*middle[:2], 0.30 * size + 0.10, 0.05)] + [
                (*(self.start[i, :2] + self.velocity[i] * self.reach[i]),
                 rng.uniform(0.05, 0.13) if i < self.clumps else rng.uniform(0.014, 0.05), self.first[i])
                for i in range(pieces) if not self.lost[i] and (i < self.clumps or i % 2)]
            for x, y, radius, when in spots:
                if dry(x, y):
                    continue
                turn = np.linspace(0.0, math.tau, _RIM, endpoint=False) + rng.uniform(0.0, 1.0)
                ring = np.stack((np.cos(turn), np.sin(turn), np.zeros(_RIM)), 1) * (
                    radius * rng.uniform(0.62, 1.18, (_RIM, 1)))
                for spot in ring:                       # never up a wall or over an edge
                    while dry(x + spot[0], y + spot[1]) and abs(spot).max() > 0.01:
                        spot *= 0.7
                self.stains.append((np.array((x, y, low + 0.006)), ring, when,
                                    np.array(stain) * rng.uniform(0.75, 1.1)))

    def _turn(self, angle):
        """All points turned around the middle of their own piece."""
        return np.einsum("ni,nij->nj", self.points, _spin(self.axis, angle)[self.whose])

    def at(self, age: float):
        """``(vertices, normals, centres, corners, counts, colours, glow)`` at this moment."""
        if self.still is not None:
            return self.still
        t = np.minimum(age, self.last)
        flight = np.minimum(t, self.reach)
        place = self.start.copy()
        place[:, :2] += self.velocity * flight[:, None]
        first = self.start[:, 2] + self.up * t - 0.5 * GRAVITY * t * t
        again = t - self.first
        second = self.rest + self.hop * again - 0.5 * GRAVITY * again * again
        place[:, 2] = np.where(t < self.first, first, np.maximum(second, self.rest))
        sunk = self.lost & (age > self.first)
        place[sunk, 2] = self.rest[sunk] - 0.5 * GRAVITY * (age - self.first[sunk]) ** 2
        share = np.clip(t / self.last, 0.0, 1.0)
        matrices = _spin(self.axis, self.angle * share * (2.0 - share))
        verts = np.einsum("ni,nij->nj", self.points, matrices[self.whose]) + place[self.whose]
        solid = ~self.lost[self.whose]
        verts[solid, 2] = np.maximum(verts[solid, 2], self.ground + 0.004)
        normals = np.einsum("ni,nij->nj", self.normals, matrices[self.face_of])
        corners, counts, colors, glow = self.corners, self.counts, self.colors, self.glow
        keep = ~(self.lost & (age > self.first + 0.5))[self.face_of]
        rows = [(verts, normals[keep], corners[keep], counts[keep], colors[keep], glow[keep])]
        base, width = len(verts), corners.shape[1]
        for middle, ring, when, color in self.stains:
            grown = min(1.0, max(0.0, (age - when) / 0.5))
            if grown <= 0.0:
                continue
            fan = np.concatenate((middle[None], middle + ring * grown ** 0.5))
            sides = np.array([(0, 1 + i, 1 + (i + 1) % _RIM) + (1 + (i + 1) % _RIM,) * (width - 3)
                              for i in range(_RIM)])
            rows.append((fan, np.tile((0.0, 0.0, 1.0), (_RIM, 1)), sides + base, np.full(_RIM, 3),
                         np.tile(color, (_RIM, 1)), np.zeros(_RIM)))
            base += _RIM + 1
        verts, normals, corners, counts, colors, glow = (np.concatenate(part) for part in zip(*rows))
        out = (verts, normals, verts[corners].mean(1), corners, counts, colors, glow)
        if age > self.over + 0.6:
            self.still = out
        return out


def add_faces(renderer, faces, level, lights, fog) -> None:
    for remains in renderer._engine.remains:
        entity = remains.entity
        x, y = entity.x / TILE, entity.y / TILE
        active = renderer._tile_is_active((int(x), int(y)))
        if not active and not renderer._tile_is_discovered(level, (int(x), int(y))) \
                or not renderer.camera.in_view((x, y, 0.3), 3.0):
            continue
        if remains.pieces is None:
            piece = renderer._fallen_piece(level, entity, 0.0)
            if piece is None or not len(piece[0][3]):
                continue
            remains.pieces = Heap(piece[0], level, remains.push, remains.stuff, remains.seed)
        start, fade = len(faces), remains.fade
        renderer._add_solid(faces, *remains.pieces.at(remains.age), lights, fog, bool(active),
                            alpha=0 if fade > 0.98 else max(1, int(255 * fade)))
        if len(faces) > start:
            renderer._frame_groups.append((start, len(faces)))


__all__ = ["Heap", "add_faces"]
