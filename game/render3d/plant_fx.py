"""What it looks like when somebody steps on a plant: one show for each kind.

``draw(stage, fx, x, y, u)`` is an effect of :mod:`game.render3d.ability_fx`;
``fx["plant"]`` names the plant and ``u`` runs from 0 to 1.
"""

from __future__ import annotations

import math

import pygame

TAU = math.tau


def _luck(i: int) -> float:
    return (math.sin(i * 12.9898 + 4.1) * 43758.5453) % 1.0


def _out(u: float) -> float:
    """Fast at first, then coming to rest."""
    return 1.0 - (1.0 - min(1.0, max(0.0, u))) ** 3


def _around(stage, x, y, a, r, z):
    return stage.at(x + math.cos(a) * r, y + math.sin(a) * r, z)


def _dot(stage, point, size, color) -> None:
    if point is not None and size >= 0.6:
        pygame.draw.circle(stage.surface, color, point, max(1, int(size)))


def _star(point, size, turn, points=5, waist=0.45):
    return [(int(point[0] + math.cos(turn + i * math.pi / points) * size * (1.0 if i % 2 == 0 else waist)),
             int(point[1] + math.sin(turn + i * math.pi / points) * size * (1.0 if i % 2 == 0 else waist)))
            for i in range(2 * points)]


def _leaves(stage, x, y, u, color, count=10, reach=0.75, high=0.75) -> None:
    """Torn leaves tumble out of the crushed plant; every kind starts so."""
    unit, shapes = stage.scale(x, y), []
    for i in range(count):
        v = _out(u * 1.3)
        a = i * 2.399 + _luck(i)
        point = _around(stage, x, y, a, 0.12 + reach * (0.5 + 0.5 * _luck(i + 9)) * v,
                        max(0.03, 0.15 + high * math.sin(math.pi * min(1.0, u * 1.25)) * (0.5 + 0.5 * _luck(i + 3))))
        if point is None:
            continue
        spin, size = u * (6 + 5 * _luck(i)) + i, unit * 0.075
        dx, dy = math.cos(spin) * size, math.sin(spin) * size
        shade = 0.75 + 0.5 * _luck(i + 20)
        shapes.append(((*(min(255, int(c * shade)) for c in color), int(235 * (1.0 - u) ** 0.6)),
                       [(int(point[0] - dx), int(point[1] - dy)), (int(point[0] - dy * 0.4), int(point[1] + dx * 0.4)),
                        (int(point[0] + dx), int(point[1] + dy)), (int(point[0] + dy * 0.4), int(point[1] - dx * 0.4))]))
    stage.glass(shapes)


def _sungrass(stage, x, y, u):
    """A little green sun opens; warm motes climb out of the ground."""
    unit, shapes, fade = stage.scale(x, y), [], 1.0 - u
    for i in range(12):
        a, wide = i * TAU / 12 + u * 0.7, 0.09
        far = 0.35 + 0.75 * _out(u * 1.6)
        shapes.append(((150, 255, 96, int(120 * fade)),
                       [stage.at(x, y, 0.04), _around(stage, x, y, a - wide, far, 0.04), _around(stage, x, y, a + wide, far, 0.04)]))
    shapes.append(((226, 255, 150, int(150 * fade)), stage.at(x, y, 0.1), unit * 0.30 * _out(u * 3)))
    stage.glass(shapes)
    for i in range(18):
        v = min(1.0, max(0.0, u * 1.5 - 0.5 * _luck(i)))
        if 0.0 < v < 1.0:
            size = max(1.0, unit * 0.045 * math.sin(math.pi * v))
            point = _around(stage, x, y, i * 2.399 + v, 0.15 + 0.40 * _luck(i + 4), 0.1 + 1.5 * v)
            if point is not None:           # little crosses: healing
                color = (190, 255, 120) if i % 3 else (255, 236, 140)
                stage.line(color, (point[0] - int(size * 1.6), point[1]), (point[0] + int(size * 1.6), point[1]), size)
                stage.line(color, (point[0], point[1] - int(size * 1.6)), (point[0], point[1] + int(size * 1.6)), size)


def _fadeleaf(stage, x, y, u):
    """A pale whirlwind twists upwards and is gone."""
    for arm in range(3):
        last = None
        for k in range(22):
            t = k / 21
            if t > _out(u * 1.8):
                break
            point = _around(stage, x, y, arm * TAU / 3 + t * 7.0 + u * 9.0, 0.10 + 0.48 * t * (1.0 - 0.5 * u), 0.05 + 1.7 * t)
            tone = int(120 + 120 * (1.0 - u) * (1.0 - 0.4 * t))
            stage.line((tone - 10, tone + 8, tone), last, point, 3 - 2 * t)
            last = point


def _icecap(stage, x, y, u):
    """Crystals shoot out of the floor in a ring under falling snow."""
    unit, shapes = stage.scale(x, y), []
    grow = _out(u * 3.0) * min(1.0, (1.0 - u) * 3.0)
    for i in range(16):
        a, r = i * 2.399, 0.45 + 0.85 * _luck(i + 2)
        foot, w = (x + math.cos(a) * r, y + math.sin(a) * r), 0.12
        tip = stage.at(foot[0] + math.cos(a) * 0.16, foot[1] + math.sin(a) * 0.16, (0.40 + 0.60 * _luck(i)) * grow)
        middle = stage.at(*foot, 0.0)
        if tip is None or middle is None:
            continue
        left, right = ((middle[0] + int(s * unit * w), middle[1] - int(unit * 0.03)) for s in (-1, 1))
        shapes += [((150, 208, 250, 225), [left, tip, middle]), ((226, 246, 255, 235), [middle, tip, right])]
    for i in range(14):                         # cold mist creeps outwards
        shapes.append(((206, 234, 250, int(80 * (1.0 - u))), _around(stage, x, y, i * 2.399, (0.3 + 1.1 * _luck(i + 30)) * _out(u * 1.6), 0.10),
                       unit * (0.12 + 0.14 * _luck(i + 40))))
    stage.glass(shapes)
    for i in range(16):
        point = _around(stage, x, y, i * 2.399 + u, 1.1 * _luck(i + 50), 1.5 * (1.0 - (u * 1.1 + _luck(i + 60)) % 1.0))
        if point is not None:
            for arm in range(3):
                dx, dy = math.cos(u * 4 + arm * math.pi / 3) * unit * 0.05, math.sin(u * 4 + arm * math.pi / 3) * unit * 0.05
                stage.line((240, 250, 255), (int(point[0] - dx), int(point[1] - dy)), (int(point[0] + dx), int(point[1] + dy)))
    stage.ring((214, 240, 255), x, y, 0.03, 0.2 + 1.3 * _out(u * 1.6), 3 * (1.0 - u) + 1)


def _firebloom(stage, x, y, u):
    """The blossom bursts: a rolling ring of fire and a spray of embers."""
    unit, shapes = stage.scale(x, y), []
    far, fade = 0.15 + 1.15 * _out(u * 1.4), (1.0 - u) ** 0.8
    for i in range(18):
        a = i * TAU / 18 + 0.2 * math.sin(i * 3.0 + u * 8)
        high = (0.55 + 0.35 * math.sin(i * 2.1 + u * 20)) * fade
        for share, color in ((1.0, (240, 84, 20)), (0.6, (255, 178, 52)), (0.3, (255, 246, 190))):
            shapes.append(((*color, int(190 * fade)),
                           [_around(stage, x, y, a - 0.17 * share, far, 0.0), _around(stage, x, y, a, far + 0.05, high * share),
                            _around(stage, x, y, a + 0.17 * share, far, 0.0)]))
    stage.glass(shapes)
    for i in range(20):
        v = _out(u * 1.2)
        _dot(stage, _around(stage, x, y, i * 2.399, v * (0.4 + 0.9 * _luck(i)), 0.1 + 2.0 * _luck(i + 7) * u * (1.3 - u)),
             unit * 0.035 * fade, (255, 210, 90) if i % 2 else (250, 110, 30))


def _sorrowmoss(stage, x, y, u):
    """Purple spores roll low over the floor; heavy drops well up in them."""
    unit, shapes = stage.scale(x, y), []
    for i in range(22):
        v = _out(u * 1.5)
        a, r = i * 2.399, (0.15 + 0.85 * math.sqrt((i + 0.5) / 22)) * v
        shapes.append(((*((132, 74, 188) if i % 3 else (188, 128, 236)), int(120 * (1.0 - u))),
                       _around(stage, x, y, a + u * 0.8, r, 0.12 + 0.30 * _luck(i) * v), unit * (0.10 + 0.13 * _luck(i + 5))))
    for i in range(9):
        v = (u * 1.6 + _luck(i)) % 1.0
        shapes.append(((214, 170, 250, int(230 * (1.0 - u))), _around(stage, x, y, i * 2.0, 0.2 + 0.45 * _luck(i + 8), 0.9 * v),
                       unit * 0.045 * math.sin(math.pi * v)))
    stage.glass(shapes)


def _swiftthistle(stage, x, y, u):
    """A clock face lights up on the floor; its hands race, then stand still."""
    fade = 1.0 - u ** 3
    gold = tuple(int(c * fade) for c in (255, 236, 92))
    size = 0.95 * _out(u * 3.0)
    stage.ring(gold, x, y, 0.04, size, 3)
    stage.ring(tuple(int(c * 0.7) for c in gold), x, y, 0.04, size * 0.82, 1)
    for i in range(12):
        a = i * TAU / 12
        stage.line(gold, _around(stage, x, y, a, size * 0.84, 0.04), _around(stage, x, y, a, size * (0.66 if i % 3 == 0 else 0.76), 0.04), 2)
    turn = TAU * 2.0 * _out(u * 1.5)
    for reach, rate, width in ((0.70, 1.0, 2), (0.45, 1 / 6, 4)):
        stage.line(gold, stage.at(x, y, 0.05), _around(stage, x, y, turn * rate - math.pi / 2, size * reach, 0.05), width)
    for i in range(10):
        a = i * TAU / 10 + u * 3
        stage.line(gold, _around(stage, x, y, a, 0.45, 0.2 + 0.9 * u), _around(stage, x, y, a + 0.5, 0.45, 0.3 + 0.9 * u), 1)


def _blindweed(stage, x, y, u):
    """A white flash with hard rays."""
    unit, shapes = stage.scale(x, y), []
    flash = max(0.0, 1.0 - u * 2.2)
    for i in range(14):
        a = i * TAU / 14 + 0.3 * _luck(i)
        far = (0.5 + 1.3 * _luck(i + 2)) * _out(u * 3.0)
        shapes.append(((255, 255, 246, int(200 * (1.0 - u) ** 2)),
                       [stage.at(x, y, 0.5), _around(stage, x, y, a - 0.06, far, 0.5 + 0.5 * math.sin(i * 1.7)),
                        _around(stage, x, y, a + 0.06, far, 0.5 + 0.5 * math.sin(i * 1.7))]))
    for share, alpha in ((1.0, 70), (0.7, 110), (0.42, 210)):       # a glare, not a ball
        shapes.append(((255, 255, 250, int(alpha * flash)), stage.at(x, y, 0.55), unit * share * (0.35 + 0.45 * _out(u * 3))))
    for i in range(16):                         # what dances before the eyes afterwards
        v = min(1.0, u * 1.2)
        shapes.append(((250, 250, 238, int(220 * math.sin(math.pi * v))), _around(stage, x, y, i * 2.399 + u * 2, 0.25 + 0.5 * _luck(i + 9), 0.3 + 1.1 * _luck(i + 5)),
                       unit * 0.028))
    stage.glass(shapes)
    stage.ring((236, 236, 240), x, y, 0.05, 0.2 + 1.5 * _out(u * 1.4), 2)


def _stormvine(stage, x, y, u):
    """Vines of lightning wind round each other and reel."""
    beat = int(u * 26)
    for arm in range(4):
        last, tone = None, (120, 196, 255) if (beat + arm) % 3 else (236, 248, 255)
        for k in range(13):
            t = k / 12
            jump = 0.10 * (_luck(beat * 17 + arm * 31 + k) - 0.5)
            point = _around(stage, x, y, arm * TAU / 4 + t * 4.2 - u * 7.0, (0.15 + 0.65 * math.sin(math.pi * t)) * (1.0 - 0.4 * u) + jump, 1.6 * t)
            if (k + beat) % 7:
                stage.line(tuple(int(c * (1.0 - 0.7 * u)) for c in tone), last, point, 2)
            last = point


def _earthroot(stage, x, y, u):
    """Thick roots burst out of the floor and bend over whoever stands there."""
    unit = stage.scale(x, y)
    grow, sink = _out(u * 2.2), max(0.0, u - 0.75) * 4.0
    for i in range(8):
        a, last = i * TAU / 8 + 0.2 * _luck(i), None
        for k in range(9):
            t = k / 8
            if t > grow:
                break
            point = _around(stage, x, y, a + 0.35 * t, 0.62 - 0.38 * t * t, (0.95 + 0.3 * _luck(i)) * math.sin(t * 2.1) * (1.0 - sink))
            stage.line((104 + 12 * (i % 3), 78 + 9 * (i % 3), 46), last, point, unit * 0.085 * (1.05 - t))
            last = point
    for i in range(12):
        v = _out(u * 1.4)
        _dot(stage, _around(stage, x, y, i * 2.399, 0.3 + 0.7 * v * _luck(i), 0.9 * math.sin(math.pi * min(1.0, u * 1.4)) * _luck(i + 6)),
             unit * 0.045 * (1.0 - u), (138, 108, 70))


def _mageroyal(stage, x, y, u):
    """Rose petals rise in a double spiral and wash everything off."""
    unit, shapes = stage.scale(x, y), []
    for i in range(26):
        v = min(1.0, max(0.0, u * 1.45 - 0.45 * i / 26))
        if not 0.0 < v < 1.0:
            continue
        point = _around(stage, x, y, i * 2.399 + v * 6.0, 0.42 + 0.12 * math.sin(v * 5), 0.1 + 1.6 * v)
        if point is None:
            continue
        size, spin = unit * 0.075 * math.sin(math.pi * v) ** 0.5, v * 8 + i
        dx, dy = math.cos(spin) * size, math.sin(spin) * size
        shapes.append(((*((255, 108, 214) if i % 2 else (255, 190, 240)), 235),
                       [(int(point[0] - dx), int(point[1] - dy)), (int(point[0] - dy * 0.55), int(point[1] + dx * 0.55)),
                        (int(point[0] + dx), int(point[1] + dy)), (int(point[0] + dy * 0.55), int(point[1] - dx * 0.55))]))
    stage.glass(shapes)
    stage.ring((255, 150, 226), x, y, 0.04, 0.2 + 0.75 * _out(u * 1.5), 2)


def _starflower(stage, x, y, u):
    """The night opens: golden stars climb in a column of light."""
    unit, shapes, fade = stage.scale(x, y), [], 1.0 - u
    foot, top = stage.at(x, y, 0.0), stage.at(x, y, 2.3)
    if foot is not None and top is not None:
        for share, alpha in ((0.46, 45), (0.32, 55), (0.16, 70)):
            w = int(unit * share)
            shapes.append(((255, 236, 140, int(alpha * fade)), [(foot[0] - w, foot[1]), (top[0] - w, top[1]), (top[0] + w, top[1]), (foot[0] + w, foot[1])]))
    for i in range(12):
        v = min(1.0, max(0.0, u * 1.5 - 0.5 * _luck(i)))
        point = _around(stage, x, y, i * 2.399 + v * 1.5, 0.15 + 0.45 * _luck(i + 3), 0.1 + 1.9 * v) if 0.0 < v < 1.0 else None
        if point is not None:
            size = unit * (0.07 + 0.06 * _luck(i + 11)) * math.sin(math.pi * v)
            shapes.append(((255, 226, 96, 245), _star(point, size, v * 4 + i)))
            shapes.append(((255, 252, 220, 255), _star(point, size * 0.45, v * 4 + i)))
    stage.glass(shapes)


def _dewcatcher(stage, x, y, u):
    """Its cup spills: clear drops leap out in arcs."""
    unit, shapes = stage.scale(x, y), []
    for i in range(16):
        v = min(1.0, u * (1.2 + 0.5 * _luck(i)))
        a, far = i * 2.399, 0.3 + 0.9 * _luck(i + 4)
        point = _around(stage, x, y, a, far * v, 0.35 + 3.4 * v * (1.0 - v) * (0.6 + 0.4 * _luck(i + 2)) - 0.35 * v)
        if v < 1.0:
            shapes += [((96, 214, 236, 230), point, unit * 0.055), ((236, 254, 255, 250), point, unit * 0.022)]
        else:
            stage.ring((150, 232, 244), x + math.cos(a) * far, y + math.sin(a) * far, 0.02, 0.05 + 0.25 * max(0.0, u - 0.6), 1, 12)
    stage.glass(shapes)


def _seedpod(stage, x, y, u):
    """The pod pops and seeds of every colour fly."""
    unit = stage.scale(x, y)
    colors = ((52, 226, 46), (255, 126, 10), (112, 180, 255), (176, 108, 240), (224, 214, 30), (255, 84, 208))
    for i in range(18):
        v = min(1.0, u * 1.35)
        point = _around(stage, x, y, i * 2.399, (0.3 + 0.8 * _luck(i)) * v, 0.25 + 3.0 * v * (1.0 - v) * (0.5 + 0.5 * _luck(i + 3)) - 0.22 * v)
        _dot(stage, point, unit * 0.045 * (1.0 if u < 0.75 else 4.0 * (1.0 - u)), colors[i % 6])
    if u < 0.35:
        stage.ring((214, 246, 190), x, y, 0.25, 0.1 + 1.6 * u, 2)


SHOWS = {
    "sungrass": (_sungrass, (74, 186, 62)), "fadeleaf": (_fadeleaf, (110, 156, 124)), "icecap": (_icecap, (126, 190, 238)),
    "firebloom": (_firebloom, (222, 96, 32)), "sorrowmoss": (_sorrowmoss, (118, 84, 160)),
    "swiftthistle": (_swiftthistle, (190, 184, 50)), "blindweed": (_blindweed, (206, 214, 200)),
    "stormvine": (_stormvine, (48, 104, 140)), "earthroot": (_earthroot, (112, 104, 58)),
    "mageroyal": (_mageroyal, (222, 80, 176)), "starflower": (_starflower, (70, 70, 88)),
    "dewcatcher": (_dewcatcher, (70, 170, 160)), "seedpod": (_seedpod, (84, 160, 80)),
}


def draw(stage, fx, x, y, u) -> None:
    show, leaf = SHOWS[fx.get("plant", "sungrass")]
    _leaves(stage, x, y, u, leaf)
    show(stage, x, y, u)


DRAW = {"plant": draw}

__all__ = ["DRAW", "SHOWS", "draw"]
