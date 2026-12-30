"""What burns, grows, rots, rusts and shines on Yog's fists.

Only pictures, worked out from the clock alone: nothing is stored and no rule
is touched.  Particles behind the fist are left out, because this is painted
over the finished creatures.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.render3d import ability_fx, enemy_anim

TAU = math.tau
_SMALL = 34.0       # pixels per tile; below them half the particles do
_mix = ability_fx._mix


def _luck(number: float) -> float:
    """The same 'random' share for the same number, every frame."""
    return (math.sin(number * 127.1 + 11.7) * 43758.5453) % 1.0


class _Body:
    """The fist as the effects see it: a middle, a radius and a height."""

    def __init__(self, stage, fist) -> None:
        self.stage, self.fist = stage, fist
        self.x, self.y = fist.x / TILE, fist.y / TILE
        size = float(getattr(fist, "scale", 1.5))
        self.r, self.top = 0.50 * size, 0.98 * size
        # It rears up and slams down: everything that clings to it goes along.
        self.lift = 0.0
        elapsed = float(getattr(fist, "attack_anim_elapsed", -1.0))
        if elapsed >= 0.0:
            up, down = enemy_anim.attack_weights(elapsed, float(fist.attack_anim_windup),
                                                 float(fist.attack_anim_total))
            tall = 1.05 * size
            self.lift = 0.95 * up * tall
            ahead = (0.30 * down - 0.10 * up) * tall
            fx, fy = fist.attack_facing
            length = math.hypot(fx, fy) or 1.0
            self.x += fx / length * ahead
            self.y += fy / length * ahead
        middle = stage.camera.project((self.x, self.y, self.top * 0.5 + self.lift))
        self.depth = middle[2] if middle else None
        self.middle = middle[0] if middle else 0.0
        self.pixel = stage.scale(self.x, self.y)
        self.few = self.pixel < _SMALL
        self.seed = int(fist.radius) + len(fist.kind) * 3

    def count(self, number: int) -> int:
        return number // 2 if self.few else number

    def at(self, a, r, z):
        """Screen place on the ring ``r`` times as wide as the fist, if in front."""
        x, y = self.x + math.cos(a) * r * self.r, self.y + math.sin(a) * r * self.r
        # What grows out of the floor (z = 0) stays there.
        point = self.stage.camera.project((x, y, z + self.lift if z > 0.0 else 0.0))
        if point is None:
            return None
        if z < self.top and point[2] > self.depth + 0.12 \
                and abs(point[0] - self.middle) < self.pixel * self.r * 1.02:
            return None                 # hidden by the fist itself
        return int(point[0]), int(point[1])

    def px(self, share: float) -> int:
        return max(1, int(self.pixel * share))

    def tongue(self, a, r, z, high, wide, sway=0.0):
        """Upright leaf or flame: a triangle that always faces the viewer."""
        foot = self.at(a, r, z)
        if foot is None:
            return None
        half = self.pixel * wide
        return [(int(foot[0] - half), foot[1]), (int(foot[0] + half), foot[1]),
                (int(foot[0] + sway * self.pixel), int(foot[1] - high * self.pixel))]


def _burning(body: _Body, now: float) -> None:
    stage, shapes, tongues = body.stage, [], body.count(54)
    for i in range(tongues):
        on_top = i % 3 == 0
        a = i * 2.399 + (0.0 if on_top else now * 0.35)
        r, z = (0.15 + 0.7 * _luck(i + 9), body.top * 0.97) if on_top else \
            (1.02 + 0.10 * _luck(i), 0.02 + body.top * 0.62 * _luck(i + 9))
        beat = 0.55 + 0.45 * math.sin(now * (9.0 + 3 * _luck(i)) + i * 1.9) ** 2
        high = (0.62 if on_top else 0.50) * beat * (0.7 + 0.6 * _luck(i + 3))
        sway = 0.09 * math.sin(now * 6.0 + i)
        for share, color, alpha in ((1.0, (232, 74, 20), 170), (0.68, (255, 154, 34), 205),
                                    (0.36, (255, 236, 140), 235)):
            leaf = body.tongue(a, r, z, high * share, 0.085 * share, sway * share)
            if leaf:
                shapes.append(((*color, alpha), leaf))
    for i in range(body.count(9)):              # smoke above the flames
        v = (now * 0.45 + _luck(i + 40)) % 1.0
        spot = body.at(i * 1.7, 0.5 + 0.4 * v, body.top + 0.35 + 0.9 * v)
        shapes.append(((58, 48, 46, int(95 * (1.0 - v))), spot, body.px(0.10 + 0.17 * v)))
    stage.glass(shapes)
    for i in range(body.count(46)):             # embers fly up and go out
        v = (now * (0.5 + 0.4 * _luck(i)) + _luck(i + 70)) % 1.0
        spot = body.at(i * 2.1 + v * 1.6, 0.55 + 0.75 * _luck(i + 8), 0.2 + 2.1 * v)
        if spot:
            size = body.px(0.075 * (1.25 - v))
            stage.surface.fill(_mix((255, 236, 150), (255, 92, 24), v), (*spot, size, size))


def _soiled(body: _Body, now: float) -> None:
    stage, shapes = body.stage, []
    greens = ((74, 128, 44), (104, 158, 58), (134, 184, 74), (88, 112, 42))
    for i in range(body.count(110)):            # grass sways round it and on it
        on_top = i % 4 == 0
        a = i * 2.399
        r, z = (0.25 + 0.6 * _luck(i), body.top * 0.96) if on_top else (1.0 + 0.62 * _luck(i), 0.0)
        leaf = body.tongue(a, r, z, 0.20 + 0.30 * _luck(i + 5), 0.030,
                           0.09 * math.sin(now * 1.8 + a) + 0.10 * (_luck(i + 2) - 0.5))
        if leaf:
            shapes.append(((*greens[i % 4], 255), leaf))
    for i in range(body.count(22)):             # leaves whirl down
        v = (now * 0.22 + _luck(i + 20)) % 1.0
        a = i * 1.3 + now * 0.9
        spot = body.at(a, 1.15 + 0.35 * math.sin(v * 9.0 + i), body.top * 1.35 * (1.0 - v))
        if spot:
            turn, size = now * 4.0 + i, body.pixel * 0.075
            ax, ay = math.cos(turn) * size, math.sin(turn) * size * 0.6
            shapes.append(((*((168, 132, 48) if i % 3 == 0 else greens[1 + i % 2]), 240),
                           [(int(spot[0] - ax), int(spot[1] - ay)),
                            (int(spot[0] + ay * 0.5), int(spot[1] - ax * 0.5)),
                            (int(spot[0] + ax), int(spot[1] + ay)),
                            (int(spot[0] - ay * 0.5), int(spot[1] + ax * 0.5))]))
    stage.glass(shapes)
    for i in range(body.count(34)):             # pollen and crumbs of earth
        v = (now * 0.4 + _luck(i + 50)) % 1.0
        if i % 2:
            spot, color = body.at(i * 2.2 + now * 0.3, 1.25, 0.3 + 1.5 * v), (206, 226, 112)
        else:
            spot, color = body.at(i * 2.2, 1.0 + 0.2 * v, body.top * 0.6 * (1.0 - v * v)), (70, 44, 22)
        if spot:
            size = body.px(0.026)
            stage.surface.fill(color, (*spot, size, size))


def _rotting(body: _Body, now: float) -> None:
    stage, shapes = body.stage, []
    for i in range(body.count(38)):             # foul gas wells up
        v = (now * 0.32 + _luck(i)) % 1.0
        spot = body.at(i * 2.399 + now * 0.25, 0.95 + 0.4 * v, 0.1 + 1.75 * v)
        shapes.append(((*((126, 176, 52) if i % 3 else (164, 206, 84)),
                        int(120 * math.sin(math.pi * v))), spot, body.px(0.10 + 0.20 * v)))
    for i in range(body.count(16)):             # slime runs down, drops off
        v = (now * 0.35 + _luck(i + 30)) % 1.0
        a = i * 0.393 + 0.3
        head = body.at(a, 1.03, max(0.02, body.top * (0.85 - 0.95 * v)))
        tail = body.at(a, 1.03, body.top * 0.85)
        if head and tail:
            stage.line((150, 190, 70), tail, head, body.px(0.03))
            shapes.append(((176, 214, 86, 235), head, body.px(0.045)))
    for i in range(body.count(14)):             # blisters swell and burst
        v = (now * 0.8 + _luck(i + 60)) % 1.0
        spot = body.at(i * 1.9, 0.25 + 0.5 * _luck(i), body.top)
        shapes.append(((206, 226, 120, 220 if v < 0.85 else 90), spot,
                       body.px(0.02 + 0.055 * v + (0.05 if v >= 0.85 else 0.0))))
    stage.glass(shapes)
    for i in range(body.count(22)):             # flies
        a = now * (2.4 + 1.6 * _luck(i)) * (1 if i % 2 else -1) + i
        spot = body.at(a, 1.15 + 0.25 * math.sin(now * 5.0 + i * 2),
                       body.top * (0.65 + 0.5 * _luck(i + 8)) + 0.10 * math.sin(now * 11 + i))
        if spot:
            size = body.px(0.036)
            stage.surface.fill((24, 26, 18), (*spot, size, size))
            stage.surface.fill((190, 200, 180), (spot[0] - size // 2, spot[1] - size // 2,
                                                 size * 2, max(1, size // 3)))


def _rusted(body: _Body, now: float) -> None:
    stage, shapes = body.stage, []
    for i in range(body.count(24)):             # dust it grinds out of the floor
        v = (now * 0.6 + _luck(i)) % 1.0
        shapes.append(((*((132, 122, 114) if i % 2 else (176, 98, 52)), int(130 * (1.0 - v))),
                       body.at(i * 2.399, 1.0 + 0.45 * v, 0.04 + 0.22 * v),
                       body.px(0.07 + 0.11 * v)))
    stage.glass(shapes)
    for i in range(body.count(60)):             # flakes of rust rain off
        v = (now * (0.45 + 0.3 * _luck(i)) + _luck(i + 12)) % 1.0
        spot = body.at(i * 2.399 + 0.5 * v, 1.02 + 0.22 * v, body.top * (1.0 - v * v))
        if spot:
            size = body.px(0.032 + 0.03 * _luck(i + 4))
            stage.surface.fill(((206, 104, 44), (158, 78, 38), (178, 176, 178))[i % 3],
                               (*spot, size, max(1, size * 2 // 3)))
    # Wounds it has put off make it crackle: more sparks, more often.
    hurt = min(1.0, float(getattr(body.fist, "deferred", 0.0)) / 60.0)
    pause = 0.6 - 0.25 * hurt
    turn = int(now / pause)
    v = (now % pause) / 0.45
    if v < 1.0:
        a0 = _luck(turn) * TAU
        z0 = body.top * (0.25 + 0.6 * _luck(turn + 5))
        for i in range(16 + int(12 * hurt)):
            a, out = a0 + (_luck(turn + i) - 0.5) * 1.3, 0.3 + 0.7 * _luck(turn + i * 3)
            points = [body.at(a, 1.05 + out * t, z0 + (_luck(i + turn * 2) * 1.4 - 0.2) * t - 1.3 * t * t)
                      for t in (max(0.0, v - 0.16), v)]
            if None not in points:
                stage.line(_mix((255, 244, 190), (240, 110, 30), v), *points, body.px(0.024))


def _bright(body: _Body, now: float) -> None:
    stage, shapes = body.stage, []
    heart = stage.at(body.x, body.y, body.top * 1.28 + body.lift)
    if heart:                                   # rays turn slowly round its halo
        for i in range(16):
            a = i * TAU / 16 + now * 0.5
            far = body.pixel * (1.75 if i % 2 else 1.20) * (0.88 + 0.12 * math.sin(now * 3.0 + i))
            shapes.append(((255, 226, 130, 105), [heart] + [
                (int(heart[0] + math.cos(a + s) * far), int(heart[1] + math.sin(a + s) * far * 0.8))
                for s in (-0.10, 0.10)]))
        beat = 0.5 + 0.5 * math.sin(now * 4.0)
        shapes.append(((255, 240, 176, int(150 + 50 * beat)), heart, body.px(0.17 + 0.04 * beat)))
    stage.glass(shapes)
    for i in range(body.count(38)):             # stars twinkle around it
        v = (now * 0.7 + _luck(i)) % 1.0
        spot = body.at(i * 2.399 + now * 0.4, 1.12 + 0.4 * _luck(i + 3),
                       body.top * (0.1 + 1.25 * _luck(i + 6)) + 0.15 * v)
        if spot:
            size = body.px(0.12 * math.sin(math.pi * v))
            color = _mix((255, 226, 130), (255, 255, 246), v)
            stage.line(color, (spot[0] - size, spot[1]), (spot[0] + size, spot[1]), size // 4)
            stage.line(color, (spot[0], spot[1] - size), (spot[0], spot[1] + size), size // 4)


def _dark(body: _Body, now: float) -> None:
    stage, shapes = body.stage, []
    for i in range(body.count(46)):             # shadow boils up along it
        v = (now * 0.42 + _luck(i)) % 1.0
        spot = body.at(i * 2.399 - now * 0.5, 1.06 + 0.22 * math.sin(v * 5.0 + i), 1.9 * v)
        shapes.append(((*((22, 10, 32) if i % 3 else (108, 48, 156)),
                        int(150 * math.sin(math.pi * v))), spot, body.px(0.22 - 0.09 * v)))
    for i in range(body.count(26)):             # feelers of darkness at its foot
        a = i * TAU / 26 + 0.2 * math.sin(now + i)
        leaf = body.tongue(a, 1.12, 0.0, 0.34 + 0.26 * math.sin(now * 2.6 + i * 1.7) ** 2, 0.05,
                           0.16 * math.sin(now * 3.1 + i))
        if leaf:
            shapes.append(((58, 24, 84, 225), leaf))
    for i in range(9):                          # violet lights circle it, with tails
        for lag in range(3):
            t = now - lag * 0.07
            spot = body.at(t * 1.9 + i * TAU / 9, 1.32,
                           body.top * (0.55 + 0.35 * math.sin(t * 1.4 + i * 1.3)))
            shapes.append(((196, 104, 255, 210 - 70 * lag), spot, body.px(0.066 - 0.016 * lag)))
    stage.glass(shapes)


_AURA = {"burning": _burning, "soiled": _soiled, "rotting": _rotting,
         "rusted": _rusted, "bright": _bright, "dark": _dark}

#: Light a fist throws on its surroundings: colour, strength, reach.
GLOW = {"burning": ((255, 146, 56), 0.95, 4.6), "bright": ((255, 240, 190), 0.95, 5.0),
        "rotting": ((150, 200, 80), 0.35, 3.0), "dark": ((170, 80, 230), 0.45, 3.4)}


def fists_of(level) -> list:
    """Living fists the hero can see."""
    boss = getattr(level, "boss", None)
    return [fist for fist in getattr(boss, "fists", ())
            if fist.alive and getattr(fist, "kind", "") in _AURA
            and (int(fist.x // TILE), int(fist.y // TILE)) in level.visible]


def draw(renderer, surface, level) -> None:
    fists = fists_of(level)
    if not fists:
        return
    stage, camera = ability_fx._Stage(renderer, surface), renderer.camera
    for fist in fists:
        if not camera.in_view((fist.x / TILE, fist.y / TILE, 0.7), 1.6):
            continue
        body = _Body(stage, fist)
        if body.depth is not None:
            _AURA[fist.kind](body, renderer.time + body.seed)
