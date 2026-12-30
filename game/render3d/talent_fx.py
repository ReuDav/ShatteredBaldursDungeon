"""Pictures of the Harcos, Varázsló and Kóborló talents.

Same rules as :mod:`game.render3d.ability_fx`, which calls these painters:
they read an effect's progress ``u`` (0..1) and never touch the game.
"""

from __future__ import annotations

import math
import random

from game.config import TILE

TAU = math.tau


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(p + (q - p) * t) for p, q in zip(a, b))


def leap(stage, fx, x, y, u):
    """The arc of a great jump, drawn as fading after-images."""
    tx, ty = fx.get("tx", fx["x"] + TILE) / TILE, fx.get("ty", fx["y"]) / TILE
    shapes = []
    for i in range(12):
        t = i / 11
        fade = max(0.0, 1.0 - u * 1.2 - 0.03 * (11 - i))
        spot = stage.at(x + (tx - x) * t, y + (ty - y) * t, 0.5 + 5.6 * t * (1.0 - t))
        size = stage.scale(tx, ty) * (0.10 + 0.12 * t)
        shapes.append(((*fx["color"], int(150 * fade)), spot, max(2, size)))
    stage.glass(shapes)


def wind(stage, fx, x, y, u):
    """A crescent of cut air racing along its line."""
    tx, ty = fx.get("tx", fx["x"] + TILE) / TILE, fx.get("ty", fx["y"]) / TILE
    length = math.hypot(tx - x, ty - y) or 1.0
    ux, uy = (tx - x) / length, (ty - y) / length
    head = min(1.0, u * 1.7)
    shapes = []
    for echo in range(4):
        t = head - echo * 0.09
        if t <= 0.0:
            continue
        cx, cy = x + ux * length * t, y + uy * length * t
        fade = (1.0 - u) * (1.0 - echo * 0.22)
        outer, inner = [], []
        for i in range(9):
            a = (i - 4) / 4
            bow = 0.42 * (1.0 - a * a)
            for line, back in ((outer, 0.0), (inner, 0.20 * (1.0 - a * a))):
                line.append(stage.at(cx + ux * (bow - back) - uy * a * 0.62,
                                     cy + uy * (bow - back) + ux * a * 0.62, 0.62))
        shapes.append(((*_mix((255, 255, 255), fx["color"], echo * 0.3), int(200 * fade)),
                       outer + inner[::-1]))
    stage.glass(shapes)


def sparks(stage, fx, x, y, u):
    """Fire sprayed in a 60 degree cone."""
    rng = random.Random(fx["seed"])
    face, reach = math.atan2(fx.get("dy", 0.0), fx.get("dx", 1.0)), fx.get("radius", 2.0)
    shapes = []
    for i in range(110):
        a = face + rng.uniform(-0.52, 0.52)
        v = u * 1.5 - rng.random() * 0.5
        if not 0.0 < v < 1.0:
            continue
        far = 0.35 + reach * v * rng.uniform(0.75, 1.0)
        spot = stage.at(x + math.cos(a) * far, y + math.sin(a) * far,
                        0.75 - 0.55 * v + rng.uniform(-0.12, 0.25))
        size = stage.scale(x, y) * (0.04 + 0.07 * v) * (1.0 if i % 3 else 1.6)
        tone = _mix((255, 246, 176), (255, 96, 24), v)
        shapes.append(((*tone, int(245 * (1.0 - v * v))), spot, max(1, size)))
    stage.glass(shapes)


def vortex(stage, fx, x, y, u):
    """Dark arms wind up and drag everything to the middle."""
    radius, turn = fx.get("radius", 2.0), stage.time * 6.0
    pull = 1.0 - 0.75 * u
    for arm in range(5):
        points = []
        for i in range(12):
            t = i / 11
            a = arm * TAU / 5 + turn + t * 2.6
            points.append(stage.at(x + math.cos(a) * radius * t * pull,
                                   y + math.sin(a) * radius * t * pull, 0.06 + 0.5 * (1 - t)))
        for index, (p, q) in enumerate(zip(points, points[1:])):
            stage.line(_mix((236, 216, 255), fx["color"], index / 8 + u), p, q,
                       4 * (1.0 - index / 14) * (1.0 - u * 0.6))
    size = stage.scale(x, y)
    beat = math.sin(math.pi * min(1.0, u * 1.1))
    stage.glass([((26, 10, 44, int(210 * beat)), stage.at(x, y, 0.45), size * 0.32),
                 ((*fx["color"], int(90 * beat)), stage.at(x, y, 0.45), size * 0.50)])


def meteor(stage, fx, x, y, u):
    """A burning rock falls, then its fire rolls over the circle."""
    age = u * fx["life"]
    fall = fx.get("fall", 0.6 * fx["life"])
    size = stage.scale(x, y)
    if age < fall:
        t = (age / fall) ** 1.6
        height = 7.0 * (1.0 - t)
        shapes = []
        for i in range(9, -1, -1):
            up = i * 0.32
            spot = stage.at(x - up * 0.35, y - up * 0.35, height + 0.3 + up)
            tone = _mix((255, 240, 180), (214, 62, 20), i / 7)
            shapes.append(((*tone, 230 - 20 * i), spot, max(2, size * (0.34 - 0.026 * i))))
        shapes.append(((74, 48, 40, 255), stage.at(x, y, height + 0.3), max(2, size * 0.24)))
        stage.glass(shapes)
        return
    v = min(1.0, (age - fall) / max(0.05, fx["life"] - fall))
    rng = random.Random(fx["seed"])
    shapes = []
    for i in range(34):
        a, far = rng.random() * TAU, fx.get("radius", 2.0) * math.sqrt(rng.random())
        w = min(1.0, max(0.0, v * 1.5 - far / fx.get("radius", 2.0) * 0.4))
        if 0.0 < w < 1.0:
            tone = _mix((255, 240, 186), (206, 64, 24), w * 1.5) if w < 0.6 else (84, 74, 70)
            shapes.append(((*tone, int(190 * (1.0 - w))),
                           stage.at(x + math.cos(a) * far, y + math.sin(a) * far,
                                    0.2 + 1.2 * w), size * (0.22 + 0.36 * w)))
    stage.glass(shapes)


def bones(stage, fx, x, y, u):
    """Splinters of a skeleton fly apart."""
    rng = random.Random(fx["seed"])
    size = max(2, int(stage.scale(x, y) * 0.05))
    for _ in range(26):
        a, far = rng.random() * TAU, fx.get("radius", 2.0) * rng.uniform(0.4, 1.0) * min(1.0, u * 1.4)
        z = max(0.03, 0.6 + rng.uniform(0.8, 2.2) * u - 3.2 * u * u)
        px, py, turn = x + math.cos(a) * far, y + math.sin(a) * far, rng.random() * 6 + u * 9
        stage.line(_mix((244, 236, 214), fx["color"], u), stage.at(px, py, z),
                   stage.at(px + math.cos(turn) * 0.13, py + math.sin(turn) * 0.13,
                            z + 0.08 * math.sin(turn)), size)


def arrows(stage, fx, x, y, u):
    """Arrows come down on a circle and stay stuck in the floor."""
    rng = random.Random(fx["seed"])
    age, life = u * fx["life"], fx["life"]
    radius = fx.get("radius", 2.0)
    fade = min(1.0, (life - age) / 0.4)
    if radius > 1.0:
        stage.ring(_mix((60, 50, 36), fx["color"], fade), x, y, 0.03, radius, 2)
    count = fx.get("count", 12) if radius < 1.0 else 60
    for i in range(count):
        start = rng.random() * (life - 0.5) if radius > 1.0 else 0.0
        a, far = rng.random() * TAU, radius * math.sqrt(rng.random())
        px, py, t = x + math.cos(a) * far, y + math.sin(a) * far, (age - start) / 0.22
        if t < 0.0 or (radius > 1.0 and age - start > 1.2):
            continue
        z = max(0.0, 3.4 * (1.0 - t))
        foot = stage.at(px, py, z)
        head = stage.at(px + 0.10, py - 0.05, z + 0.62)
        stage.line((132, 98, 60), foot, head, 2)
        stage.line(fx["color"], stage.at(px + 0.08, py - 0.04, z + 0.50), head, 4)


def thorns(stage, fx, x, y, u):
    """Seeds on the ground, then a thicket that shoots up and withers."""
    rng = random.Random(fx["seed"])
    age, delay = u * fx["life"], fx.get("delay", 0.3 * fx["life"])
    stage.ring(_mix((40, 56, 24), fx["color"], 1.0 - u), x, y, 0.03, fx.get("radius", 2.0), 2)
    grow = min(1.0, max(0.0, (age - delay) / 0.14))
    wither = max(0.0, (age - delay - 0.9) / 0.7)
    for _ in range(44):
        a, far = rng.random() * TAU, fx.get("radius", 2.0) * math.sqrt(rng.random())
        px, py = x + math.cos(a) * far, y + math.sin(a) * far
        tall = (0.05 + rng.uniform(0.35, 0.75) * grow) * (1.0 - wither)
        lean = rng.uniform(-0.18, 0.18)
        color = _mix(_mix((64, 96, 40), fx["color"], rng.random()), (92, 70, 44), wither)
        left, right = stage.at(px - 0.05, py, 0.0), stage.at(px + 0.05, py, 0.0)
        stage.poly(color, [left, right, stage.at(px + lean, py, tall)])


DRAW = {"leap": leap, "wind": wind, "sparks": sparks, "vortex": vortex, "meteor": meteor,
        "bones": bones, "arrows": arrows, "thorns": thorns}


def add_remains(level, camera, put) -> None:
    """Bones a Nekromanta may raise: a skull and three ribs on the floor."""
    for x, y in getattr(level, "remains", ()):
        if not level.is_visible_px(x, y) or not camera.in_view((x / TILE, y / TILE, 0), 1.0):
            continue
        cx, cy, seed = x / TILE, y / TILE, (x * 7 + y * 13) % TAU
        for index in range(4):
            a = seed + index * 1.45
            px, py = cx + math.cos(a) * 0.20, cy + math.sin(a) * 0.20
            along = (0.13, 0.026) if index else (0.07, 0.065)
            c, s = math.cos(a + 0.8), math.sin(a + 0.8)
            corners = [(px + c * dx * along[0] - s * dy * along[1],
                        py + s * dx * along[0] + c * dy * along[1], 0.035)
                       for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            put(corners, (206, 198, 174) if index else (226, 220, 198), 0.05)


def draw_marks(stage, entity, now: float) -> None:
    """Small floating signs of a soul mark and a sniper's mark."""
    x, y = entity.x / TILE, entity.y / TILE
    if entity.statuses.has("soul_mark"):
        spot = stage.at(x, y, 1.62 + 0.05 * math.sin(now * 4.0))
        size = stage.scale(x, y) * 0.10
        if spot is not None:
            stage.glass([((178, 78, 206, 120), spot, size * 1.7),
                         ((240, 206, 255, 230), spot, max(2, size * 0.7))])
    if entity.statuses.has("sniper_mark"):
        stage.ring((236, 92, 76), x, y, 1.55, 0.20, 2, 16)
        for a in range(4):
            c, s = math.cos(a * TAU / 4 + now), math.sin(a * TAU / 4 + now)
            stage.line((255, 190, 170), stage.at(x + c * 0.13, y + s * 0.13, 1.55),
                       stage.at(x + c * 0.30, y + s * 0.30, 1.55), 2)
