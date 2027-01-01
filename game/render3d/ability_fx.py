"""Short-lived pictures of abilities and blows.

The engine only announces them (``CombatEngine.add_fx``): a kind, a place, an
age and a life.  Nothing here touches the rules.  Shapes are a handful of
polygons and lines; translucent ones share one small overlay per effect.
"""

from __future__ import annotations

import math
import random

import pygame

from game.config import TILE
from game.render3d import halls_fx, surprise_fx, wealth_fx
from game.render3d import talent_fx
from game.render3d import plant_fx


def _mix(a, b, t):
    return tuple(max(0, min(255, int(x + (y - x) * t))) for x, y in zip(a, b))


class _Stage:
    """Projection and drawing helpers of one frame."""

    def __init__(self, renderer, surface) -> None:
        self.camera = renderer.camera
        self.surface = surface
        self.time = renderer.time

    def at(self, x, y, z):
        point = self.camera.project((x, y, z))
        return None if point is None else (int(point[0]), int(point[1]))

    def scale(self, x, y, z=0.5) -> float:
        """Pixels of one tile at this place."""
        point = self.camera.project((x, y, z))
        return 0.0 if point is None else self.camera.focal / max(0.5, point[2])

    def poly(self, color, points) -> None:
        if None not in points and len(points) > 2:
            pygame.draw.polygon(self.surface, color, points)

    def line(self, color, a, b, width=1) -> None:
        if a is not None and b is not None:
            pygame.draw.line(self.surface, color, a, b, max(1, int(width)))

    def ring(self, color, x, y, z, radius, width=2, steps=28) -> None:
        points = [self.at(x + math.cos(i * math.tau / steps) * radius,
                          y + math.sin(i * math.tau / steps) * radius, z)
                  for i in range(steps)]
        if None not in points:
            pygame.draw.lines(self.surface, color, True, points, max(1, int(width)))

    def glass(self, shapes) -> None:
        """Translucent polygons / discs: ``(rgba, points)`` or ``(rgba, center, r)``."""
        shapes = [shape for shape in shapes if shape[1] is not None and
                  (len(shape) == 3 or None not in shape[1])]
        if not shapes:
            return
        xs, ys = [], []
        for shape in shapes:
            if len(shape) == 3:
                (cx, cy), r = shape[1], shape[2]
                xs += (cx - r, cx + r)
                ys += (cy - r, cy + r)
            else:
                xs += [p[0] for p in shape[1]]
                ys += [p[1] for p in shape[1]]
        box = pygame.Rect(min(xs) - 1, min(ys) - 1, max(xs) - min(xs) + 3,
                          max(ys) - min(ys) + 3).clip(self.surface.get_rect())
        if box.width < 1 or box.height < 1:
            return
        layer = pygame.Surface(box.size, pygame.SRCALPHA)
        for shape in shapes:
            if len(shape) == 3:
                pygame.draw.circle(layer, shape[0], (shape[1][0] - box.x,
                                                     shape[1][1] - box.y), int(shape[2]))
            else:
                pygame.draw.polygon(layer, shape[0],
                                    [(px - box.x, py - box.y) for px, py in shape[1]])
        self.surface.blit(layer, box.topleft)


# ---------------------------------------------------------------------------
# Weapon streaks
# ---------------------------------------------------------------------------

def draw_streak(stage: _Stage, points, color) -> None:
    """``points`` = [(inner, outer)] world pairs, newest first."""
    shapes = []
    count = len(points) - 1
    for i in range(count):
        (a0, a1), (b0, b1) = points[i], points[i + 1]
        fade = 1.0 - i / count
        thin = (i / count) * 0.75       # the tail narrows towards the edge
        thin2 = ((i + 1) / count) * 0.75
        inner = tuple(p + (q - p) * thin for p, q in zip(a0, a1))
        inner2 = tuple(p + (q - p) * thin2 for p, q in zip(b0, b1))
        shapes.append(((*color, int(165 * fade)),
                       [stage.at(*inner), stage.at(*a1), stage.at(*b1), stage.at(*inner2)]))
    stage.glass(shapes)


# ---------------------------------------------------------------------------
# Effects
# ---------------------------------------------------------------------------

def _hit(stage, fx, x, y, u):
    """Star of a landed blow."""
    size = (0.30 if fx.get("crit") else 0.20) * (0.5 + u)
    rng = random.Random(fx["seed"])
    color = _mix((255, 250, 226), fx["color"], u)
    for _ in range(7 if fx.get("crit") else 5):
        a, tilt = rng.random() * math.tau, rng.uniform(-0.6, 0.9)
        near, far = size * (0.25 + u * 0.6), size * (0.8 + u * 0.5)
        flat = math.cos(tilt)
        stage.line(color, stage.at(x + math.cos(a) * near * flat, y + math.sin(a) * near * flat,
                                   0.62 + near * math.sin(tilt)),
                   stage.at(x + math.cos(a) * far * flat, y + math.sin(a) * far * flat,
                            0.62 + far * math.sin(tilt)), 3 * (1.0 - u) + 1)


def _crack_faces(stage, fx, x, y, u, put):
    """The floor splits under a heavy blow (drawn under everyone's feet)."""
    rng = random.Random(fx["seed"])
    open_, fade = min(1.0, u * 5.0), max(0.0, 1.0 - u)
    radius = fx.get("radius", 1.3)
    dark, hot = (22, 17, 15), _mix((34, 25, 21), fx["color"], fade)
    close = 1.0 if u < 0.75 else max(0.0, (1.0 - u) / 0.25)
    for i in range(8):
        a = i * math.tau / 8 + rng.uniform(-0.25, 0.25)
        px, py, wide = x, y, 0.055
        for _step in range(3):
            a += rng.uniform(-0.45, 0.45)
            reach = radius * open_ * rng.uniform(0.18, 0.32)
            nx, ny = px + math.cos(a) * reach, py + math.sin(a) * reach
            sx, sy = -math.sin(a) * wide * close, math.cos(a) * wide * close
            thin = 0.45
            put([(px + sx, py + sy, 0.015), (nx + sx * thin, ny + sy * thin, 0.015),
                 (nx - sx * thin, ny - sy * thin, 0.015), (px - sx, py - sy, 0.015)], dark, 0.5)
            if fade > 0.3:
                put([(px + sx * 0.4, py + sy * 0.4, 0.02), (nx, ny, 0.02),
                     (px - sx * 0.4, py - sy * 0.4, 0.02)], hot, 0.52)
            px, py, wide = nx, ny, wide * thin


def _crack(stage, fx, x, y, u):
    """Stone chips thrown up by the blow."""
    if u >= 0.55:
        return
    rng = random.Random(fx["seed"] + 5)
    v = u / 0.55
    size = max(2, int(stage.scale(x, y) * 0.05))
    for _ in range(9):
        a, far, high = rng.random() * math.tau, rng.uniform(0.3, 1.0), rng.uniform(0.5, 1.1)
        point = stage.at(x + math.cos(a) * far * v, y + math.sin(a) * far * v,
                         high * 4.0 * v * (1.0 - v) * 0.6)
        if point is not None:
            stage.surface.fill(_mix((150, 138, 124), (92, 84, 76), rng.random()),
                               (point[0], point[1], size, size))


def _bash(stage, fx, x, y, u):
    """A pushing arc in front of the shield."""
    face = math.atan2(fx["dy"], fx["dx"])
    reach = 0.45 + 0.95 * (1.0 - (1.0 - u) ** 2)
    shapes = []
    for layer, power in ((0.0, 150), (0.16, 80)):
        for i in range(8):
            a, b = (face + (k - 4) * 0.20 for k in (i, i + 1))
            r = reach - layer
            corners = [(a, 0.25), (b, 0.25), (b, 1.05), (a, 1.05)]
            shapes.append(((*fx["color"], int(power * (1.0 - u))),
                           [stage.at(x + math.cos(t) * r, y + math.sin(t) * r, z)
                            for t, z in corners]))
    stage.glass(shapes)


def _shout(stage, fx, x, y, u):
    """Rings of sound from the hero's mouth."""
    for i in range(3):
        v = u * 1.5 - i * 0.22
        if 0.0 < v < 1.0:
            stage.ring(_mix(fx["color"], (90, 70, 50), v), x, y, 0.95 + 0.10 * v,
                       0.25 + 1.9 * v, 4 * (1.0 - v) + 1)


def _flames(stage, fx, x, y, u):
    """A red-hot aura licking upwards around the kensai."""
    power = math.sin(min(1.0, u * 1.2) * math.pi) if u < 0.84 else 0.0
    shapes = []
    for i in range(14):
        a = i * math.tau / 14 + stage.time * 1.8
        radius = 0.42 + 0.08 * math.sin(stage.time * 11 + i * 2.1)
        high = (0.75 + 0.55 * math.sin(stage.time * 14 + i * 1.7) ** 2) * power * 1.4
        cx, cy = x + math.cos(a) * radius, y + math.sin(a) * radius
        tx, ty = -math.sin(a) * 0.13, math.cos(a) * 0.13
        for shrink, color in ((1.0, fx["color"]), (0.55, (255, 196, 96))):
            shapes.append(((*color, int(150 * power)),
                           [stage.at(cx - tx * shrink, cy - ty * shrink, 0.03),
                            stage.at(cx + tx * shrink, cy + ty * shrink, 0.03),
                            stage.at(cx, cy, 0.05 + high * shrink)]))
    stage.glass(shapes)


def _nova(stage, fx, x, y, u):
    """Ice spikes burst from the floor in a widening ring."""
    radius = fx.get("radius", 3.4)
    front = radius * min(1.0, u * 2.6)
    stage.ring(_mix((235, 250, 255), fx["color"], u), x, y, 0.04, front, 5 * (1.0 - u) + 1, 36)


def _nova_faces(stage, fx, x, y, u, put):
    radius = fx.get("radius", 3.4)
    rng = random.Random(fx["seed"])
    for ring, count in ((0.34, 7), (0.62, 11), (0.92, 16)):
        for i in range(count):
            a = i * math.tau / count + rng.uniform(-0.15, 0.15)
            r = radius * (ring + rng.uniform(-0.06, 0.06))
            tall, late = rng.uniform(0.35, 0.80), ring * 0.38
            v = (u - late) / 0.12
            if v <= 0.0:
                continue
            tall *= min(1.0, v) * (1.0 if u < 0.72 else max(0.0, (1.0 - u) / 0.28))
            if tall < 0.03:
                continue
            sx, sy, w = x + math.cos(a) * r, y + math.sin(a) * r, 0.07 + 0.12 * tall
            tip = (sx + math.cos(a) * tall * 0.35, sy + math.sin(a) * tall * 0.35, tall)
            base = [(sx + math.cos(a + k * math.tau / 3) * w,
                     sy + math.sin(a + k * math.tau / 3) * w, 0.0) for k in range(3)]
            for k, tone in enumerate(((214, 242, 255), (146, 204, 240), (104, 168, 218))):
                put([base[k], base[(k + 1) % 3], tip], tone, 0.0)


def _jag(stage, a, b, rng, spread):
    """Points of a jagged line between two world places."""
    points, count = [a], 7
    for i in range(1, count):
        t = i / count
        points.append(tuple(p + (q - p) * t + rng.uniform(-spread, spread) for p, q in zip(a, b)))
    points.append(b)
    return [stage.at(*p) for p in points]


def _bolt(stage, fx, x, y, u):
    """Lightning jumping from target to target, redrawn as it crackles."""
    rng = random.Random(fx["seed"] + int(stage.time * 22))
    chain = [(x, y, 0.95)] + [(tx / TILE, ty / TILE, 0.55) for tx, ty in fx["points"]]
    fade = 1.0 - u
    for index, (a, b) in enumerate(zip(chain, chain[1:])):
        if u < index * 0.10:            # it takes a moment to leap on
            break
        for spread, color, width in ((0.16, _mix((30, 40, 80), fx["color"], fade), 5),
                                     (0.09, _mix(fx["color"], (255, 255, 255), fade), 2)):
            points = _jag(stage, a, b, rng, spread)
            if None not in points:
                pygame.draw.lines(stage.surface, color, False, points,
                                  max(1, int(width * fade + 0.6)))
        for _ in range(4):
            t = rng.random() * math.tau
            stage.line(fx["color"], stage.at(*b),
                       stage.at(b[0] + math.cos(t) * 0.32, b[1] + math.sin(t) * 0.32,
                                b[2] + rng.uniform(-0.3, 0.3)), 2 * fade)


def _slashx(stage, fx, x, y, u):
    """Two crossing cuts and a few drops."""
    camera_right = stage.camera.right_xz()
    rx, ry = camera_right
    shapes = []
    for index, slope in enumerate((1.0, -1.0)):
        v = min(1.0, max(0.0, u * 4.0 - index * 0.6))
        if v <= 0.0:
            continue
        size = fx.get("radius", 0.70)
        thick = 0.11 * (1.0 - u)

        def spot(t, off):
            return stage.at(x + rx * t * size, y + ry * t * size,
                            0.62 + slope * t * size * 0.8 + off)
        end = -1.0 + 2.0 * v
        shapes.append(((*_mix((255, 255, 255), fx["color"], min(1.0, u * 1.6)),
                        int(235 * (1.0 - u))),
                       [spot(-1.0, 0.0), spot((end - 1.0) / 2, thick), spot(end, 0.0),
                        spot((end - 1.0) / 2, -thick)]))
    stage.glass(shapes)
    rng = random.Random(fx["seed"])
    for _ in range(6):
        a, far = rng.random() * math.tau, rng.uniform(0.2, 0.7)
        point = stage.at(x + math.cos(a) * far * u, y + math.sin(a) * far * u,
                         0.6 + 0.8 * u - 1.6 * u * u)
        if point is not None:
            stage.surface.fill(_mix(fx["color"], (70, 12, 14), u), (point[0], point[1], 3, 3))


def _smoke(stage, fx, x, y, u):
    """Rolling grey puffs that swell and thin out."""
    rng = random.Random(fx["seed"])
    radius = fx.get("radius", 3.0)
    spread = 1.0 - (1.0 - min(1.0, u * 2.2)) ** 3
    unit = stage.scale(x, y)
    shapes = []
    for i in range(30):
        a, far = i * 2.399, math.sqrt((i + 0.5) / 30) * radius * 0.85
        far *= spread
        z = 0.25 + rng.random() * 0.7 + u * 0.35
        tone = 96 + (i * 37) % 92
        size = unit * rng.uniform(0.22, 0.44) * (0.45 + 0.75 * spread)
        shapes.append(((tone, tone, tone + 8, int(175 * (1.0 - u) ** 0.8)),
                       stage.at(x + math.cos(a + u * 0.6) * far, y + math.sin(a + u * 0.6) * far, z),
                       size))
    stage.glass(shapes)


def _step(stage, fx, x, y, u):
    """Shadows left along the way of a shadow step."""
    tx, ty = fx["tx"] / TILE, fx["ty"] / TILE
    unit = stage.scale(x, y)
    shapes = []
    for i in range(6):
        t = i / 5.0
        fade = max(0.0, 1.0 - u * (1.9 - 0.8 * t))
        cx, cy = x + (tx - x) * t, y + (ty - y) * t
        tone = _mix((26, 18, 40), fx["color"], 0.25 + 0.5 * t)
        for z, size in ((0.95, 0.15), (0.66, 0.22), (0.36, 0.20), (0.12, 0.15)):
            sway = math.sin(stage.time * 9 + i + z * 5) * 0.05 * (1 + 3 * u)
            shapes.append(((*tone, int(130 * fade)), stage.at(cx + sway, cy - sway, z + 0.25 * u),
                           unit * size * (1.0 + 0.5 * u)))
    stage.glass(shapes)


def _trap(stage, fx, x, y, u):
    """Iron jaws lie open, tremble and snap shut (the snap's sparks)."""
    snap = fx["delay"] / fx["life"]
    if u >= snap and u < snap + 0.18:
        _hit(stage, dict(fx, crit=True), x, y, (u - snap) / 0.18)


def _trap_faces(stage, fx, x, y, u, put):
    snap = fx["delay"] / fx["life"]
    if u < snap:
        shut = 0.06 * math.sin(stage.time * 60) if u > snap * 0.8 else 0.0
    else:
        shut = min(1.0, (u - snap) / 0.06)
    radius, iron, light = 0.36, (92, 94, 104), (196, 198, 206)
    put([(x + math.cos(i * math.tau / 8) * 0.13, y + math.sin(i * math.tau / 8) * 0.13, 0.05)
         for i in range(8)], (120, 88, 54), 0.4)
    for side in (-1, 1):
        lift = shut * 1.45
        spots = []
        for i in range(8):
            a = math.pi * i / 7
            out = math.sin(a) * radius
            spots.append((x + math.cos(a) * radius, y + side * out * math.cos(lift),
                          0.05 + out * math.sin(lift)))
        for p, q in zip(spots, spots[1:]):
            put([p, q, (q[0], q[1], q[2] + 0.06), (p[0], p[1], p[2] + 0.06)], iron, 0.3)
            put([(p[0], p[1], p[2] + 0.06), (q[0], q[1], q[2] + 0.06),
                 ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2 + 0.19)], light, 0.32)


def _sigil(stage, x, y, z, radius, color, turn):
    """Hunter's reticle: ring, four ticks and a centre."""
    rx, ry = stage.camera.right_xz()

    def spot(a, r):
        return stage.at(x + rx * math.cos(a) * r, y + ry * math.cos(a) * r, z + math.sin(a) * r)
    points = [spot(turn + i * math.tau / 20, radius) for i in range(20)]
    if None in points:
        return
    pygame.draw.lines(stage.surface, color, True, points, 2)
    for i in range(4):
        a = turn + i * math.tau / 4
        stage.line(color, spot(a, radius * 0.62), spot(a, radius * 1.35), 3)


def _mark(stage, fx, x, y, u):
    target = fx.get("target")
    if target is not None:
        x, y = target.x / TILE, target.y / TILE
    ease = 1.0 - (1.0 - min(1.0, u * 1.8)) ** 3
    _sigil(stage, x, y, 0.65, 1.5 - 1.05 * ease, _mix((255, 250, 220), fx["color"], ease),
           (1.0 - ease) * 3.0)


def _gather(stage, fx, x, y, u):
    """Motes stream into the caster's raised hand."""
    source = fx.get("target")
    if source is not None:
        x, y = source.x / TILE, source.y / TILE
        flat = math.hypot(*source.facing) or 1.0
        x, y = x + source.facing[0] / flat * 0.25, y + source.facing[1] / flat * 0.25
    size = max(2, int(stage.scale(x, y) * 0.035))
    for i in range(12):
        v = (u * 1.6 + i / 12.0) % 1.0
        a, r = i * 2.399 + v * 3.0, 0.95 * (1.0 - v)
        point = stage.at(x + math.cos(a) * r, y + math.sin(a) * r, 1.25 + math.sin(i * 1.9) * r * 0.7)
        if point is not None:
            stage.surface.fill(_mix(fx["color"], (255, 255, 255), v), (point[0], point[1], size, size))
    centre = stage.at(x, y, 1.25)
    stage.glass([((*fx["color"], int(90 * u)), centre, stage.scale(x, y) * 0.16 * u),
                 ((255, 255, 255, int(150 * u)), centre, stage.scale(x, y) * 0.07 * u)])


def _wave(stage, fx, x, y, u):
    """A standing wall of force racing outwards."""
    radius = fx.get("radius", 3.0) * (1.0 - (1.0 - u) ** 2)
    tall = 0.55 * (1.0 - u)
    shapes = []
    for i in range(24):
        a, b = i * math.tau / 24, (i + 1) * math.tau / 24
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        shapes.append(((*fx["color"], int(130 * (1.0 - u))),
                       [stage.at(x + ca * radius, y + sa * radius, 0.02),
                        stage.at(x + cb * radius, y + sb * radius, 0.02),
                        stage.at(x + cb * (radius + 0.12), y + sb * (radius + 0.12), tall),
                        stage.at(x + ca * (radius + 0.12), y + sa * (radius + 0.12), tall)]))
    stage.glass(shapes)
    if not fx.get("calm"):
        _crack(stage, fx, x, y, u)


def _flash(stage, fx, x, y, u):
    """Muzzle flash of a released shot or spell."""
    face = math.atan2(fx["dy"], fx["dx"])
    px, py = x + math.cos(face) * 0.45, y + math.sin(face) * 0.45
    for i in range(5):
        a = face + (i - 2) * 0.42
        r = 0.15 + 0.45 * u
        stage.line(_mix((255, 255, 240), fx["color"], u), stage.at(px, py, 0.62),
                   stage.at(px + math.cos(a) * r, py + math.sin(a) * r, 0.62 + (i % 2) * 0.12),
                   3 * (1.0 - u) + 1)


def _beam(stage, fx, x, y, u):
    """A wand's ray: a thick coloured core that thins out as it fades."""
    a = (x, y, 0.85)
    b = (fx.get("tx", fx["x"]) / TILE, fx.get("ty", fx["y"]) / TILE, 0.55)
    start, end = stage.at(*a), stage.at(*b)
    if start is None or end is None:
        return
    fade = 1.0 - u
    wide = float(fx.get("width", 1.0))
    for share, color in ((1.0, _mix((24, 20, 34), fx["color"], fade * 0.7)),
                         (0.6, fx["color"]),
                         (0.25, _mix(fx["color"], (255, 255, 255), 0.8))):
        pygame.draw.line(stage.surface, color, start, end,
                         max(1, int(9 * wide * share * fade + 0.5)))
    rng = random.Random(fx["seed"] + int(stage.time * 18))
    for _ in range(6):
        t = rng.random()
        spot = [p + (q - p) * t for p, q in zip(a, b)]
        stage.line(fx["color"], stage.at(*spot),
                   stage.at(spot[0] + rng.uniform(-0.2, 0.2),
                            spot[1] + rng.uniform(-0.2, 0.2),
                            spot[2] + rng.uniform(0.0, 0.3)), 2 * fade)


QUESTION_FADE = 0.30                    # the last share of its life


def _question(stage, fx, x, y, u):
    """One great question mark over a head; it pops up, hangs and fades out."""
    source = fx.get("target")
    if source is not None:
        x, y = source.x / TILE, source.y / TILE
    point = stage.at(x, y, 2.0 + 0.06 * math.sin(stage.time * 3.0) + 0.25 * max(0.0, u - 0.65))
    if point is None:
        return
    grown = min(1.0, u / 0.08)
    grown *= 1.0 + 0.25 * math.sin(min(1.0, u / 0.16) * math.pi)
    size = max(12, min(150, int(stage.scale(x, y, 1.9) * 1.15 * grown)))
    size -= size % 4                    # few sizes, so the pictures stay cached
    key = ("?", tuple(fx["color"]), size)
    sign = _PUFFS.get(key)
    if sign is None:
        from game.ui import theme
        font = theme.get_font(size, True)
        body = font.render("?", False, fx["color"])
        edge = max(2, size // 22)
        sign = pygame.Surface((body.get_width() + 2 * edge, body.get_height() + 2 * edge),
                              pygame.SRCALPHA)
        rim = font.render("?", False, (10, 24, 66))
        for ox, oy in ((0, 0), (2, 0), (0, 2), (2, 2), (1, 0), (0, 1), (2, 1), (1, 2)):
            sign.blit(rim, (ox * edge, oy * edge))
        sign.blit(body, (edge, edge))
        sign.blit(font.render("?", False, (132, 190, 255)), (edge, edge),
                  (0, 0, body.get_width(), body.get_height() * 2 // 5))
        _PUFFS[key] = sign
    left = min(1.0, (1.0 - u) / QUESTION_FADE)
    stage.glass([((*fx["color"], int(46 * left)), point, size * 0.75)])
    sign.set_alpha(int(255 * left))
    stage.surface.blit(sign, sign.get_rect(center=point))


def _rocks(stage, fx, x, y, u):
    """Blocks breaking out of the ceiling, and the dust where they land."""
    rng = random.Random(fx["seed"])
    for _ in range(5):
        ox, oy = rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4)
        start = rng.uniform(0.0, 0.35)
        fall = min(1.0, max(0.0, (u - start) / 0.4))
        size = rng.uniform(0.07, 0.15) * (1.0 if fall < 1.0 else max(0.0, 1.5 - u))
        z = 2.2 * (1.0 - fall * fall)
        tone = rng.uniform(0.7, 1.15)
        color = tuple(min(255, int(c * tone)) for c in fx["color"])
        if fall > 0.0 and size > 0.0:
            top = [stage.at(x + ox + sx * size, y + oy + sy * size, z + size)
                   for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            low = [stage.at(x + ox + sx * size, y + oy + sy * size, z - size)
                   for sx, sy in ((-1, 1), (1, 1))]
            stage.poly(_mix(color, (0, 0, 0), 0.35), [top[3], top[2], low[1], low[0]])
            stage.poly(color, top)
        if fall >= 1.0:
            stage.glass([((150, 140, 126, int(90 * (1.0 - u))),
                          stage.at(x + ox, y + oy, 0.12), stage.scale(x, y) * (0.12 + 0.3 * u))])


_PUFFS: dict = {}


def _puff(color, size: int):
    """A cached soft blob of one gas."""
    key = (color, size)
    puff = _PUFFS.get(key)
    if puff is None:
        if len(_PUFFS) > 160:
            _PUFFS.clear()
        puff = _PUFFS[key] = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
        rings = max(5, min(16, size // 4))
        for step in range(rings):
            u = (step + 1) / rings
            pygame.draw.circle(puff, (*_mix(_mix(color, (0, 0, 0), 0.35), color, u),
                                      int(200 * u * u * (3.0 - 2.0 * u))), (size, size),
                               max(1, int(size * (1.0 - step / rings))))
    return puff


def _gas_tiles(stage, tiles: dict, color) -> None:
    """A thick bank of gas: a haze on the floor and big puffs rolling over it.

    ``tiles`` holds how dense the gas is on every tile, from 0 to 1.
    """
    surface, now, camera = stage.surface, stage.time, stage.camera
    px, py = camera.position[0], camera.position[1]
    order = sorted((-(tx + 0.5 - px) ** 2 - (ty + 0.5 - py) ** 2, tx, ty) for tx, ty in tiles
                   if camera.in_view((tx + 0.5, ty + 0.5, 0.4), 0.9))
    for far, tx, ty in order:
        dense = tiles[(tx, ty)]
        if dense <= 0.02:
            continue
        seed = (tx * 73 + ty * 151) % 97
        cx, cy, scale = tx + 0.5, ty + 0.5, stage.scale(tx + 0.5, ty + 0.5)
        count = 4 if far > -30.0 else 3 if far > -80.0 else 2
        for k in range(count):
            phase = (now * 0.22 + k / count + seed / 97.0) % 1.0
            angle = seed + k * 2.6 + now * 0.35
            low = k == 0                        # the haze that never lifts
            point = stage.at(cx + math.cos(angle) * 0.24, cy + math.sin(angle) * 0.24,
                             0.16 if low else 0.18 + phase * 0.75)
            if point is None:
                continue
            size = min(96, max(6, int(scale * (0.92 if low else 0.55 + 0.25 * phase))))
            tone = _mix(color, (255, 255, 255), 0.10 * ((seed + k) % 3))
            puff = _puff(tone, size - size % 6)
            swell = 0.85 if low else math.sin((phase * 0.8 + 0.2) * math.pi)
            puff.set_alpha(int(235 * dense * swell))
            surface.blit(puff, (point[0] - puff.get_width() // 2,
                                point[1] - puff.get_height() // 2))


def draw_gas(renderer, surface, level, effect) -> None:
    """Gas of a thrown bottle, of a wand or of DM-300; it fades to nothing."""
    share = min(1.0, float(effect.get("age", 0.0)) / max(0.01, float(effect["life"])))
    fade = min(1.0, (1.0 - share) * 1.7) * min(1.0, 0.45 + float(effect.get("age", 0.0)) * 1.4)
    tiles = effect.get("tiles")
    if tiles is None:
        x, y, reach = effect["x"], effect["y"], effect["radius"]
        span = range(-int(reach // TILE) - 1, int(reach // TILE) + 2)
        tx, ty = int(x // TILE), int(y // TILE)
        tiles = effect["tiles"] = [
            (tx + ox, ty + oy) for oy in span for ox in span
            if math.hypot((tx + ox + 0.5) * TILE - x, (ty + oy + 0.5) * TILE - y) <= reach
            and not level.is_solid_tile(tx + ox, ty + oy)]
    _gas_tiles(_Stage(renderer, surface), {tuple(spot): fade for spot in tiles if spot in level.visible},
               tuple(effect.get("color") or (132, 180, 84)))


def draw_field(renderer, surface, level, field) -> None:
    """Gas, flames, sparks, frost or cracks on every tile a trap still holds."""
    stage, kind, now = _Stage(renderer, surface), field["field"], renderer.time
    if kind in ("toxic", "paralytic", "corrosive"):
        # Thin at the rim, and thinner everywhere as the cloud is used up.
        _gas_tiles(stage, {spot: min(1.0, amount / 8.0) for spot, amount in field["cells"].items()
                           if spot in level.visible}, tuple(field["color"]))
        return
    camera = renderer.camera
    color = tuple(field["color"])
    # Far tiles first, so that near flames stand in front of them.
    px, py = camera.position[0], camera.position[1]
    tiles = sorted((t for t in field["cells"] if t in level.visible),
                   key=lambda t: -((t[0] + 0.5 - px) ** 2 + (t[1] + 0.5 - py) ** 2))
    for tx, ty in tiles:
        if not camera.in_view((tx + 0.5, ty + 0.5, 0.3), 0.8):
            continue
        seed = (tx * 73 + ty * 151) % 97
        cx, cy, amount = tx + 0.5, ty + 0.5, field["cells"][(tx, ty)]
        if kind == "fire":
            for k in range(3):
                angle = seed + k * 2.1
                x, y = cx + math.cos(angle) * 0.25, cy + math.sin(angle) * 0.25
                high = 0.35 + 0.35 * abs(math.sin(now * 6.0 + seed + k * 1.7))
                for share, tone in ((1.0, (236, 92, 30)), (0.55, (255, 206, 96))):
                    stage.poly(tone, [stage.at(x - 0.13 * share, y, 0.03),
                                      stage.at(x + 0.13 * share, y, 0.03),
                                      stage.at(x, y, 0.05 + high * share)])
        elif kind == "shock":
            rng = random.Random(seed + int(now * 14.0))
            spots = [(cx + rng.uniform(-0.45, 0.45), cy + rng.uniform(-0.45, 0.45),
                      rng.uniform(0.03, 0.45)) for _ in range(4)]
            for a, b in zip(spots, spots[1:]):
                stage.line(color, stage.at(*a), stage.at(*b), 3)
                stage.line((240, 250, 255), stage.at(*a), stage.at(*b), 1)
        elif kind == "frost":
            stage.glass([((176, 220, 246, 70), [stage.at(cx + ox, cy + oy, 0.03) for ox, oy in (
                (-0.48, -0.48), (0.48, -0.48), (0.48, 0.48), (-0.48, 0.48))])])
            for k in range(3):
                phase = (now * 0.4 + k / 3.0 + seed / 97.0) % 1.0
                angle = seed + k * 2.1 + now * 0.3
                spot = stage.at(cx + math.cos(angle) * 0.34, cy + math.sin(angle) * 0.34,
                                0.75 * (1.0 - phase))
                if spot is not None:
                    surface.fill((236, 246, 255), (spot[0], spot[1], 3, 3))
        elif kind == "pit":
            rng = random.Random(seed)
            stage.glass([((0, 0, 0, 60 + int(50 * math.sin(now * 22.0))),
                          [stage.at(cx + ox, cy + oy, 0.03) for ox, oy in (
                              (-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))])])
            for _ in range(3):
                x, y = cx, cy
                for _ in range(3):
                    nx, ny = x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3)
                    stage.line((12, 10, 9), stage.at(x, y, 0.035), stage.at(nx, ny, 0.035), 3)
                    x, y = nx, ny


def _motes(stage, fx, x, y, u):
    """Sparks where a trap has just grown out of the floor."""
    size = max(2, int(stage.scale(x, y) * 0.05))
    for i in range(4):
        a = i * 1.57 + fx["seed"]
        point = stage.at(x + math.cos(a) * 0.26 * u, y + math.sin(a) * 0.26 * u, 0.05 + 0.6 * u)
        if point is not None:
            stage.surface.fill(_mix(fx["color"], (40, 60, 40), u), (*point, size, size))


def _blast(stage, fx, x, y, u):
    """Fire over every tile a bomb reached, then its smoke."""
    shapes = []
    for i, (tx, ty) in enumerate(fx.get("cells", ())):
        cx, cy = tx + 0.5, ty + 0.5
        late = math.hypot(cx - x, cy - y) * 0.09
        v = (u - late) / 0.7
        if not 0.0 < v < 1.0:
            continue
        size = stage.scale(cx, cy) * (0.50 + 0.42 * v)
        tone = _mix((255, 238, 180), fx["color"], v * 1.6) if v < 0.45 else \
            _mix((190, 96, 40), (70, 66, 64), (v - 0.45) * 2.0)
        shapes.append(((*tone, int(150 * (1.0 - v))),
                       stage.at(cx, cy, 0.25 + 0.7 * v + 0.12 * (i % 3)), size))
    stage.glass(shapes)
    _crack(stage, fx, x, y, u)


_DRAW = {"motes": _motes, "blast": _blast, "beam": _beam, "rocks": _rocks, "question": _question, "hit": _hit, "crack": _crack, "bash": _bash, "shout": _shout, "flames": _flames,
         "nova": _nova, "bolt": _bolt, "slashx": _slashx, "smoke": _smoke, "step": _step,
         "trap": _trap, "mark": _mark, "gather": _gather, "wave": _wave, "flash": _flash,
         **talent_fx.DRAW, **plant_fx.DRAW, **halls_fx.DRAW, **wealth_fx.DRAW, **surprise_fx.DRAW}


_FACES = {"crack": _crack_faces, "nova": _nova_faces, "trap": _trap_faces}


def _live(renderer, level, engine):
    """Effects to be shown now, with their place in tiles and progress."""
    for fx in getattr(engine, "fx", ()):
        if fx["age"] < 0.0 or not level.is_visible_px(fx["x"], fx["y"]):
            continue
        x, y = fx["x"] / TILE, fx["y"] / TILE
        if renderer.camera.in_view((x, y, 0.4), 4.0):
            yield fx, x, y, min(1.0, fx["age"] / fx["life"])


def add_faces(renderer, level, engine, faces) -> None:
    """Solid pieces that must stand among the creatures, sorted by depth."""
    stage = None
    project = renderer.camera.project_face
    for fx, x, y, u in _live(renderer, level, engine):
        kind = "crack" if fx["kind"] == "wave" and not fx.get("calm") else fx["kind"]
        make = _FACES.get(kind)
        if make is None:
            continue
        stage = stage or _Stage(renderer, None)

        def put(corners, color, nearer):
            projected = project(corners)
            if projected is not None:
                faces.append((projected[1] - nearer, projected[0], color))
        make(stage, fx, x, y, u, put)
    if getattr(level, "remains", None):
        def lay(corners, color, nearer):
            projected = project(corners)
            if projected is not None:
                faces.append((projected[1] - nearer, projected[0], color))
        talent_fx.add_remains(level, renderer.camera, lay)


def draw(renderer, surface, level, engine, streaks) -> None:
    stage = _Stage(renderer, surface)
    for points, color in streaks:
        draw_streak(stage, points, color)
    for fx, x, y, u in _live(renderer, level, engine):
        _DRAW[fx["kind"]](stage, fx, x, y, u)
    for entity in level.entities:       # marked prey keeps a small sigil
        if entity.alive and not entity.is_player and entity.statuses.has("marked") \
                and level.is_visible_px(entity.x, entity.y):
            _sigil(stage, entity.x / TILE, entity.y / TILE, 1.55, 0.13, (238, 158, 84),
                   renderer.time * 1.5)
        elif entity.alive and (entity.statuses.has("soul_mark")
                               or entity.statuses.has("sniper_mark")) \
                and level.is_visible_px(entity.x, entity.y):
            talent_fx.draw_marks(stage, entity, renderer.time)


def draw_spell(renderer, surface, projectile) -> None:
    """A spell in flight: bright head, tapering tail and loose sparks."""
    stage = _Stage(renderer, surface)
    x, y = projectile.x / TILE, projectile.y / TILE
    speed = math.hypot(projectile.vx, projectile.vy) or 1.0
    ux, uy = projectile.vx / speed, projectile.vy / speed
    z = 0.55
    size = 0.15 if projectile.radius >= 8 else 0.11
    color = tuple(projectile.color[:3])
    shapes = []
    for length, width, tone, alpha in ((1.05, 1.0, color, 90), (0.62, 0.70, color, 150),
                                       (0.32, 0.42, (255, 250, 235), 210)):
        wave = math.sin(renderer.time * 26.0) * 0.03
        shapes.append(((*tone, alpha),
                       [stage.at(x - uy * size * width, y + ux * size * width, z),
                        stage.at(x, y, z + size * width), stage.at(x - ux * length, y - uy * length, z + wave),
                        stage.at(x, y, z - size * width),
                        stage.at(x + uy * size * width, y - ux * size * width, z)]))
    unit = stage.scale(x, y, z)
    head = stage.at(x, y, z)
    shapes += [((*color, 120), head, unit * size * 1.5), ((*color, 255), head, unit * size),
               ((255, 252, 240, 255), head, unit * size * 0.5)]
    stage.glass(shapes)
    for i in range(4):
        v = (renderer.time * 3.0 + i * 0.27) % 1.0
        a = i * 1.7 + renderer.time * 9.0
        point = stage.at(x - ux * v * 1.1 + math.cos(a) * 0.10, y - uy * v * 1.1 + math.sin(a) * 0.10,
                         z + math.sin(a * 1.3) * 0.12)
        if point is not None:
            surface.fill(_mix(color, (255, 255, 255), 0.3), (point[0], point[1], 2, 2))
