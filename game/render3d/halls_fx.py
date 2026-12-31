"""Pictures of the demon halls: the ripper's mark, the orb and the evil eye."""

from __future__ import annotations

import math

TAU = math.tau
RED = (236, 22, 18)


def _luck(i: float) -> float:
    return math.sin(i * 127.1 + 311.7) * 43758.5453 % 1.0


def _leap_mark(stage, fx, x, y, u):
    """A red cross on the tile where a ripper is about to land."""
    beat = 0.5 + 0.5 * math.sin(u * TAU * 4.0)
    size = 0.46 - 0.05 * beat
    glow = int(150 + 90 * beat)
    shapes = [((90, 0, 0, 90), [stage.at(x + math.cos(i * TAU / 20) * 0.56, y + math.sin(i * TAU / 20) * 0.56, 0.02)
                                for i in range(20)])]
    for wide, tone in ((0.17, (70, 0, 0, 220)), (0.11, (*RED, glow)), (0.035, (255, 170, 150, glow))):
        for turn in (1, -1):
            # A bar across the tile and the two corners of its half width.
            ax, ay = size * 0.72, size * 0.72 * turn
            nx, ny = -turn * wide * 0.5, wide * 0.5
            shapes.append((tone, [stage.at(x - ax + nx, y - ay + ny, 0.04), stage.at(x + ax + nx, y + ay + ny, 0.04),
                                  stage.at(x + ax - nx, y + ay - ny, 0.04), stage.at(x - ax - nx, y - ay - ny, 0.04)]))
    stage.glass(shapes)
    # A ring closes in: it touches the cross when the demon comes down.
    stage.ring(RED, x, y, 0.05, 0.34 + 0.75 * (1.0 - u), 3)


def _spawner_burst(stage, fx, x, y, u):
    """The orb of flesh bursts: a flash, a wave and gobbets of blood."""
    shapes, fade = [], 1.0 - u
    middle = stage.at(x, y, 0.75)
    pixel = stage.scale(x, y)
    if u < 0.35:
        v = 1.0 - u / 0.35
        shapes += [((255, 80, 40, int(190 * v)), middle, pixel * (0.35 + 2.6 * u)),
                   ((255, 226, 180, int(230 * v)), middle, pixel * (0.20 + 1.3 * u))]
    for i in range(34):
        a, speed = i * 2.399, 0.7 + 1.9 * _luck(i)
        r = speed * (1.0 - (1.0 - u) ** 2)
        z = max(0.03, 0.75 + (1.0 + 1.4 * _luck(i + 40)) * u * 1.6 - 4.4 * u * u)
        tone = (150 + int(90 * _luck(i + 9)), 14, 12, int(255 * min(1.0, fade * 2.0)))
        shapes.append((tone, stage.at(x + math.cos(a) * r, y + math.sin(a) * r, z),
                       max(1.0, pixel * (0.035 + 0.05 * _luck(i + 70)))))
    for i in range(7):                          # smoke of the torn gate
        v = min(1.0, u * 1.3)
        shapes.append(((60, 10, 12, int(120 * math.sin(math.pi * v))),
                       stage.at(x + math.cos(i * 0.9) * 0.6 * v, y + math.sin(i * 0.9) * 0.6 * v, 0.5 + 0.9 * v),
                       pixel * (0.16 + 0.30 * v)))
    stage.glass(shapes)
    stage.ring((240, 60, 40), x, y, 0.06, 0.4 + 2.3 * math.sqrt(u), max(1, int(5 * fade)))


DRAW = {"leap_mark": _leap_mark, "spawner_burst": _spawner_burst}


# ---------------------------------------------------------------------------
# Around living creatures
# ---------------------------------------------------------------------------
def orb_aura(spot, now: float) -> None:
    """Embers fall upwards into the orb over a seal burnt into the floor."""
    stage, shapes = spot.stage, []
    beat = 0.5 + 0.5 * math.sin(now * 2.3)
    for r, alpha in ((0.92, 70), (0.62, 90)):
        shapes.append(((120, 8, 8, alpha), [spot.at(i * TAU / 24, r, 0.02) for i in range(24)]))
    for i in range(5):                          # a five pointed seal, one point for every hall
        a, b = i * TAU / 5 + now * 0.12, (i + 2) * TAU / 5 + now * 0.12
        stage.line((214, 40 + int(40 * beat), 26), spot.at(a, 0.88, 0.03), spot.at(b, 0.88, 0.03), spot.px(0.018))
    for i in range(22):
        v = (now * (0.35 + 0.25 * _luck(i)) + _luck(i + 20)) % 1.0
        a, r = i * 2.399 + v * 2.6, 0.86 * (1.0 - v) + 0.30 * v
        shapes.append(((255, 90 + int(90 * v), 40, int(230 * math.sin(math.pi * v))),
                       spot.at(a, r, 0.05 + 0.62 * v), spot.px(0.026)))
    stage.glass(shapes)
    stage.ring((170, 20, 18), spot.x, spot.y, 0.03, 0.90 * spot.size, 2)


def eye_charge(spot, eye, share: float, now: float) -> None:
    """Violet light streams into the eye and swells until the ray leaves it."""
    stage, shapes = spot.stage, []
    flat = math.hypot(*eye.facing) or 1.0
    ux, uy = eye.facing[0] / flat, eye.facing[1] / flat
    ex, ey, ez = spot.x + ux * 0.36, spot.y + uy * 0.36, 0.90
    pixel = spot.pixel
    for i in range(30):
        v = (now * 1.5 + _luck(i)) % 1.0
        if _luck(i + 60) > 0.35 + share:
            continue
        a, tilt, r = i * 2.399 + v * 1.6, math.sin(i * 1.7), (0.30 + 0.75 * _luck(i + 30)) * (1.0 - v)
        shapes.append(((214, 140 + int(100 * v), 255, int(240 * min(1.0, v * 3.0))),
                       stage.at(ex + math.cos(a) * r, ey + math.sin(a) * r, max(0.05, ez + tilt * r)),
                       max(1.0, pixel * (0.020 + 0.018 * (1.0 - v)))))
    middle = stage.at(ex, ey, ez)
    flicker = 1.0 + 0.10 * math.sin(now * 40.0)
    shapes += [((150, 60, 240, int(60 + 80 * share)), middle, pixel * (0.12 + 0.34 * share) * flicker),
               ((226, 150, 255, int(90 + 130 * share)), middle, pixel * (0.06 + 0.17 * share) * flicker),
               ((255, 250, 255, int(120 + 135 * share)), middle, pixel * (0.02 + 0.09 * share))]
    stage.glass(shapes)
    if share > 0.75:                            # the last warning: the whole eye flares
        turn = now * 9.0
        for i in range(6):
            a = i * TAU / 6 + turn
            stage.line((255, 214, 255), middle, stage.at(ex + math.cos(a) * 0.5 * uy, ey - math.cos(a) * 0.5 * ux,
                                                         ez + math.sin(a) * 0.5), 2)


__all__ = ["DRAW", "eye_charge", "orb_aura"]
