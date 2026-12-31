"""Living light around the elementals, and the hearts of a charmed hero.

Like :mod:`fist_fx` these are only pictures worked out from the clock: nothing
is stored, no rule is touched.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.render3d import ability_fx, halls_fx
from game.render3d.fist_fx import _luck

TAU = math.tau
_mix = ability_fx._mix


class _Spot:
    """Where a creature stands, in tiles and in pixels."""

    def __init__(self, stage, entity) -> None:
        self.stage = stage
        self.x, self.y = entity.x / TILE, entity.y / TILE
        self.size = max(0.55, min(2.0, entity.radius / 11.0))
        self.pixel = stage.scale(self.x, self.y)

    def at(self, angle: float, r: float, z: float):
        return self.stage.at(self.x + math.cos(angle) * r * self.size, self.y + math.sin(angle) * r * self.size,
                             z * self.size)

    def px(self, share: float) -> int:
        return max(1, int(self.pixel * share * self.size))

    def flame(self, angle, r, z, high, wide, sway):
        foot = self.at(angle, r, z)
        if foot is None:
            return None
        w, h = self.pixel * wide * self.size, self.pixel * high * self.size
        lean = self.pixel * sway * self.size
        return [(int(foot[0] - w), foot[1]), (int(foot[0] - w * 0.7 + lean * 0.4), int(foot[1] - h * 0.5)),
                (int(foot[0] + lean), int(foot[1] - h)), (int(foot[0] + w * 0.7 + lean * 0.4), int(foot[1] - h * 0.45)),
                (int(foot[0] + w), foot[1])]


def _fire(spot: _Spot, now: float) -> None:
    stage, shapes = spot.stage, []
    for i in range(15):                         # tongues lick up along the body
        beat = 0.5 + 0.5 * math.sin(now * (8 + 4 * _luck(i)) + i * 2.1)
        a, sway = i * 2.399 + now * 0.5, 0.10 * math.sin(now * 5 + i)
        for share, color, alpha in ((1.0, (240, 82, 20), 120), (0.62, (255, 176, 50), 165), (0.32, (255, 246, 190), 200)):
            leaf = spot.flame(a, 0.24, 0.34 + 0.30 * _luck(i + 5), (0.24 + 0.26 * beat) * share, 0.055 * share, sway * share)
            if leaf:
                shapes.append(((*color, alpha), leaf))
    stage.glass(shapes)
    for i in range(20):                         # embers drift up and go out
        v = (now * (0.5 + 0.4 * _luck(i)) + _luck(i + 40)) % 1.0
        point = spot.at(i * 2.1 + v * 2.0, 0.16 + 0.30 * _luck(i + 8), 0.25 + 1.35 * v)
        if point:
            size = spot.px(0.050 * (1.2 - v))
            stage.surface.fill(_mix((255, 240, 160), (240, 70, 20), v), (*point, size, size))


def _frost(spot: _Spot, now: float) -> None:
    stage, shapes = spot.stage, []
    for i in range(9):                          # cold mist rolls off it
        v = (now * 0.35 + _luck(i)) % 1.0
        shapes.append(((196, 232, 250, int(86 * math.sin(math.pi * v))),
                       spot.at(i * 2.399, 0.22 + 0.45 * v, 0.34 - 0.30 * v), spot.px(0.11 + 0.13 * v)))
    for i in range(5):                          # a glint runs over the crystals
        v = (now * 0.9 + _luck(i + 9)) % 1.0
        shapes.append(((255, 255, 255, int(220 * math.sin(math.pi * v))),
                       spot.at(i * 1.7, 0.26, 0.55 + 0.35 * _luck(i + 3)), spot.px(0.035)))
    stage.glass(shapes)
    for i in range(18):                         # snow flakes whirl around it
        v = (now * 0.30 + _luck(i + 20)) % 1.0
        point = spot.at(i * 2.2 + now * 1.6, 0.42 + 0.14 * math.sin(now + i), 1.15 * (1.0 - v))
        if point:
            size = spot.px(0.055)
            tone = _mix((255, 255, 255), (150, 210, 250), v)
            for dx, dy in ((1.0, 0.0), (0.5, 0.86), (0.5, -0.86)):
                stage.line(tone, (int(point[0] - dx * size), int(point[1] - dy * size)),
                           (int(point[0] + dx * size), int(point[1] + dy * size)))


def _shock(spot: _Spot, now: float) -> None:
    stage = spot.stage
    turn = int(now * 11.0)
    for i in range(5):                          # new bolts eleven times a second
        a = _luck(turn + i * 7) * TAU
        z = 0.35 + 0.45 * _luck(turn + i)
        points = [spot.at(a, 0.18, z)]
        for k in range(1, 6):
            a += (_luck(turn * 3 + i * 11 + k) - 0.5) * 1.1
            z += (_luck(turn * 5 + i * 13 + k) - 0.6) * 0.22
            points.append(spot.at(a, 0.18 + 0.10 * k, max(0.03, z)))
        if None in points:
            continue
        for p, q in zip(points, points[1:]):
            stage.line((255, 206, 60), p, q, spot.px(0.030))
            stage.line((255, 255, 236), p, q, spot.px(0.012))
    shapes = []
    for i in range(10):
        v = (now * 1.6 + _luck(i)) % 1.0
        shapes.append(((255, 250, 190, int(230 * (1 - v))), spot.at(i * 2.399 + now, 0.30 + 0.25 * v, 0.5 + 0.4 * math.sin(i * 1.7 + now * 3)),
                       spot.px(0.030)))
    beat = 0.5 + 0.5 * math.sin(now * 14)
    shapes.append(((255, 240, 130, int(40 + 40 * beat)), spot.at(0, 0, 0.55), spot.px(0.42 + 0.05 * beat)))
    stage.glass(shapes)


def _chaos(spot: _Spot, now: float) -> None:
    stage, shapes = spot.stage, []
    tones = ((255, 86, 170), (96, 232, 170), (250, 214, 90), (120, 150, 255))
    for arm in range(4):                        # four comets with tails of light
        for lag in range(9):
            t = now * 2.2 - lag * 0.07
            a = t + arm * TAU / 4
            shapes.append(((*tones[arm], 210 - 22 * lag),
                           spot.at(a, 0.46 + 0.10 * math.sin(t * 1.7 + arm), 0.55 + 0.32 * math.sin(t * 1.3 + arm * 1.9)),
                           spot.px(0.060 - 0.0055 * lag)))
    for i in range(10):                         # tears open and close
        v = (now * 0.7 + _luck(i)) % 1.0
        middle = spot.at(i * 2.399 - now * 0.4, 0.30, 0.30 + 0.60 * _luck(i + 4))
        if middle:
            w, h = spot.px(0.020 + 0.03 * math.sin(math.pi * v)), spot.px(0.11 * math.sin(math.pi * v))
            shapes.append(((*tones[(i + int(now)) % 4], 200),
                           [(middle[0] - w, middle[1]), (middle[0], middle[1] - h), (middle[0] + w, middle[1]), (middle[0], middle[1] + h)]))
    stage.glass(shapes)


_AURA = {"elemental_fire": _fire, "elemental_frost": _frost, "elemental_shock": _shock, "elemental_chaos": _chaos,
         "demon_spawner": halls_fx.orb_aura}


def heart_shape(x: float, y: float, size: float, tilt: float = 0.0) -> list[tuple[int, int]]:
    ca, sa = math.cos(tilt), math.sin(tilt)
    out = []
    for i in range(14):
        t = TAU * i / 14
        px = 0.95 * math.sin(t) ** 3
        py = -(0.80 * math.cos(t) - 0.34 * math.cos(2 * t) - 0.13 * math.cos(3 * t) - 0.05 * math.cos(4 * t))
        out.append((int(x + (px * ca - py * sa) * size), int(y + (px * sa + py * ca) * size)))
    return out


def charm_hearts(stage, hero, now: float) -> None:
    """Little hearts circle a charmed hero and rise from him."""
    spot, shapes = _Spot(stage, hero), []
    for i in range(7):
        a = now * 1.7 + i * TAU / 7
        point = spot.at(a, 0.46, 1.02 + 0.10 * math.sin(now * 3 + i * 1.8))
        if point:
            size = spot.px(0.070 * (1.0 + 0.18 * math.sin(now * 7 + i)))
            shapes.append(((214, 34, 110, 235), heart_shape(*point, size * 1.25, 0.25 * math.sin(now * 2 + i))))
            shapes.append(((255, 128, 184, 255), heart_shape(*point, size * 0.85, 0.25 * math.sin(now * 2 + i))))
    for i in range(9):
        v = (now * 0.45 + _luck(i)) % 1.0
        point = spot.at(i * 2.4 + 0.6 * math.sin(now + i), 0.16 + 0.24 * _luck(i + 5), 0.35 + 1.35 * v)
        if point:
            shapes.append(((255, 96, 160, int(230 * math.sin(math.pi * v))), heart_shape(*point, spot.px(0.030 + 0.045 * v), 0.4 * math.sin(now * 3 + i * 2))))
    stage.glass(shapes)


def snow_over(stage, hero, now: float) -> None:
    """Snow sinks from above a numb hero's head and settles round his feet."""
    spot, dust = _Spot(stage, hero), []
    for i in range(6):                          # his breath of cold on the ground
        v = (now * 0.4 + _luck(i)) % 1.0
        dust.append(((206, 234, 250, int(90 * math.sin(math.pi * v))), spot.at(i * 1.05, 0.18 + 0.30 * v, 0.06), spot.px(0.10 + 0.08 * v)))
    stage.glass(dust)
    for i in range(26):
        v = (now * (0.34 + 0.16 * _luck(i + 7)) + _luck(i + 31)) % 1.0
        a, r = i * 2.399 + 0.5 * math.sin(now * 1.3 + i), 0.08 + 0.40 * _luck(i + 3)
        point = spot.at(a, r + 0.05 * math.sin(now * 2 + i * 1.7), 2.15 - 2.10 * v)
        if point is None:
            continue
        size = spot.px(0.030 + 0.028 * _luck(i + 50)) * min(1.0, 5.0 * v, 6.0 * (1.0 - v))
        if size < 1.0:
            continue
        spin = now * (1.0 + _luck(i)) + i
        for arm in range(3):
            dx, dy = math.cos(spin + arm * math.pi / 3) * size, math.sin(spin + arm * math.pi / 3) * size
            stage.line((248, 252, 255) if i % 3 else (190, 226, 250), (int(point[0] - dx), int(point[1] - dy)),
                       (int(point[0] + dx), int(point[1] + dy)))


def draw(renderer, surface, level, player) -> None:
    stage = None
    for entity in level.entities:
        aura = _AURA.get(getattr(entity, "sprite", ""))
        charge = getattr(entity, "gathering", None)
        if (aura is None and charge is None) or not entity.alive or not level.is_visible_px(entity.x, entity.y) \
                or not renderer.camera.in_view((entity.x / TILE, entity.y / TILE, 0.5), 1.2):
            continue
        stage = stage or ability_fx._Stage(renderer, surface)
        if charge is not None:
            halls_fx.eye_charge(_Spot(stage, entity), entity, 1.0 - max(0.0, charge[0]) / charge[1], renderer.time)
        if aura is not None:
            aura(_Spot(stage, entity), renderer.time + ((getattr(entity, "uid", None) or 0) % 97) * 0.37)
    if player is not None and player.alive and player.statuses.has("charm"):
        stage = stage or ability_fx._Stage(renderer, surface)
        charm_hearts(stage, player, renderer.time)
    if player is not None and player.alive and player.statuses.has("chill"):
        snow_over(stage or ability_fx._Stage(renderer, surface), player, renderer.time)


__all__ = ["draw", "heart_shape", "charm_hearts", "snow_over"]
