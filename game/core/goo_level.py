"""Floor 5, a different one for every seed (SPD's ``SewerBossLevel``).

Two loops of rooms cross in Goo's hall: the entrance lies on one, the barred
way down on the other, so nobody gets past it.  The hall is one of four: a
diamond, a walled court, a pool between thin walls or between thick pillars.
The result is a ``BossLayoutSpec`` like the hand-drawn floors use.

No pygame here.
"""

from __future__ import annotations

import heapq
import math
import random
from dataclasses import dataclass
from functools import lru_cache

from game.data.spd_boss_layouts import BossLayoutSpec

CANVAS = 58
#: Goo is nearly two tiles wide and walks from tile to tile: every passage in
#: its hall is three tiles wide, so that there is no corner to hide in.
HALLS = ("diamond", "walled", "thin", "thick")
_STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


@dataclass
class _Box:
    """A room by its inside, without the walls."""
    x: int
    y: int
    w: int
    h: int
    kind: str

    @property
    def middle(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2

    def near(self, other: "_Box", gap: int) -> bool:
        return (self.x - gap < other.x + other.w and other.x - gap < self.x + self.w
                and self.y - gap < other.y + other.h and other.y - gap < self.y + self.h)

    def holds(self, x: int, y: int, edge: int = 0) -> bool:
        return self.x - edge <= x < self.x + self.w + edge and self.y - edge <= y < self.y + self.h + edge


@lru_cache(maxsize=256)
def build(seed: int) -> BossLayoutSpec | None:
    """The floor of this seed; always the same one."""
    for attempt in range(80):
        rng = random.Random(f"{seed}:goo:{attempt}")
        spec = _try(rng, seed)
        if spec is not None:
            return spec
    return None


def _try(rng: random.Random, seed: int) -> BossLayoutSpec | None:
    hall = _Box(0, 0, rng.randint(15, 18), rng.randint(13, 16), rng.choice(HALLS))
    hall.x, hall.y = (CANVAS - hall.w) // 2, (CANVAS - hall.h) // 2
    wanted = [("entrance", 6, 8), ("exit", 6, 8), *[("plain", 4, 8)] * rng.randint(2, 3)]
    boxes: list[_Box] = []
    for kind, low, high in wanted:
        box = _place(rng, hall, boxes, kind, low, high)
        if box is None:
            return None
        boxes.append(box)
    # Around the hall, cut into two neighbouring groups: one loop each.
    cx, cy = hall.middle
    ring = sorted(boxes, key=lambda b: math.atan2(b.middle[1] - cy, b.middle[0] - cx))
    at = {box.kind: i for i, box in enumerate(ring) if box.kind != "plain"}
    n = len(ring)
    cuts = [(i, j) for i in range(n) for j in range(1, n)
            if (at["entrance"] - i) % n < j <= (at["exit"] - i) % n]
    i, j = min(cuts, key=lambda cut: (abs(2 * cut[1] - n), rng.random()))
    loops = [[ring[(i + k) % n] for k in range(j)], [ring[(i + k) % n] for k in range(j, n)]]

    grid = [["W"] * CANVAS for _ in range(CANVAS)]
    for box in (hall, *boxes):
        for y in range(box.y, box.y + box.h):
            for x in range(box.x, box.x + box.w):
                grid[y][x] = "."
    _furnish_hall(rng, grid, hall)
    if not _no_hiding_place(grid, hall):
        return None
    everything = [hall, *boxes]
    dug: list[set] = [set(), set()]
    for side, loop in enumerate(loops):
        stops = [hall, *loop, hall]
        for a, b in zip(stops, stops[1:]):
            if not _tunnel(rng, grid, everything, a, b, dug[side], dug[1 - side]):
                return None
    den = _place(rng, hall, boxes, "den", 3, 4, tries=60)
    if den is not None:                         # the rat king's corner: a blind alley
        for y in range(den.y, den.y + den.h):
            for x in range(den.x, den.x + den.w):
                grid[y][x] = "."
        host = min(boxes, key=lambda b: math.dist(b.middle, den.middle))
        side = 0 if host in loops[0] else 1
        if not _tunnel(rng, grid, [*everything, den], den, host, dug[side], dug[1 - side]):
            for y in range(den.y, den.y + den.h):
                for x in range(den.x, den.x + den.w):
                    grid[y][x] = "W"

    entrance = next(box for box in boxes if box.kind == "entrance")
    way_out = next(box for box in boxes if box.kind == "exit")
    _grow(rng, grid, hall)
    start = _entrance(rng, grid, entrance)
    stairs = _niche(grid, way_out)
    if not _only_through_the_hall(grid, hall, start, (stairs[0], stairs[1] + 1)):
        return None
    return _crop(grid, hall, start, stairs, seed)


def _place(rng, hall, boxes, kind, low, high, tries=220) -> _Box | None:
    for _ in range(tries):
        box = _Box(0, 0, rng.randint(low, high), rng.randint(low, high), kind)
        angle, gap = rng.uniform(0.0, math.tau), rng.uniform(0.0, 5.0)
        rx, ry = (hall.w + box.w) / 2 + 4 + gap, (hall.h + box.h) / 2 + 4 + gap
        reach = min(rx / max(1e-6, abs(math.cos(angle))), ry / max(1e-6, abs(math.sin(angle))))
        box.x = int(hall.middle[0] + math.cos(angle) * reach - box.w / 2)
        box.y = int(hall.middle[1] + math.sin(angle) * reach - box.h / 2)
        if box.x < 3 or box.y < 3 or box.x + box.w > CANVAS - 3 or box.y + box.h > CANVAS - 3:
            continue
        if any(box.near(other, 4) for other in (hall, *boxes)):
            continue
        if kind == "exit" and any(other.kind == "entrance" and math.dist(other.middle, box.middle) < 20 for other in boxes):
            continue
        return box
    return None


# --- Goo's hall ------------------------------------------------------------------
def _furnish_hall(rng, grid, hall: _Box) -> None:
    w, h = hall.w, hall.h
    left, top, right, bottom = hall.x, hall.y, hall.x + w - 1, hall.y + h - 1
    mx, my = left + (w - 1) / 2, top + (h - 1) / 2

    def fill(x, y, wide, tall, char):
        for ty in range(y, y + tall):
            for tx in range(x, x + wide):
                grid[ty][tx] = char
    if hall.kind in ("diamond", "walled"):
        for ty in range(top, bottom + 1):       # the nest: a pool with cut corners
            for tx in range(left, right + 1):
                dx, dy = abs(tx - mx), abs(ty - my)
                if dx <= 2.6 and dy <= 2.6 and dx + dy < 4.2:
                    grid[ty][tx] = "A"
                elif hall.kind == "diamond" and dx / (w / 2) + dy / (h / 2) > 1.32:
                    grid[ty][tx] = "W"
        if hall.kind == "walled":
            arm_x, arm_y = (w - 9) // 2, (h - 9) // 2
            for x0, step in ((left + 3, 1), (right - 3, -1)):
                for y0, down in ((top + 3, 1), (bottom - 3, -1)):
                    for k in range(arm_x):
                        grid[y0][x0 + step * k] = "W"
                    for k in range(arm_y):
                        grid[y0 + down * k][x0] = "W"
        return
    # A flooded hall with a dry walk along the walls.
    fill(left, top, w, h, "A")
    for tx in range(left, right + 1):
        grid[top][tx] = grid[bottom][tx] = "."
    for ty in range(top, bottom + 1):
        grid[ty][left] = grid[ty][right] = "."
    if hall.kind == "thin":
        long_x, long_y = 2 + w % 2, 2 + h % 2
        fill(left + (w - long_x) // 2, top + 3, long_x, 1, "W")
        fill(left + (w - long_x) // 2, bottom - 3, long_x, 1, "W")
        fill(left + 3, top + (h - long_y) // 2, 1, long_y, "W")
        fill(right - 3, top + (h - long_y) // 2, 1, long_y, "W")
    else:
        size_x, size_y = (w - 9) // 2, (h - 9) // 2
        for x0 in (left + 3, right - 2 - size_x):
            for y0 in (top + 3, bottom - 2 - size_y):
                fill(x0, y0, size_x, size_y, "W")


def _no_hiding_place(grid, hall: _Box) -> bool:
    """Can the blob, three tiles wide as it walks, get at every tile of its hall?"""
    def roomy(x, y):
        return all(grid[y + oy][x + ox] != "W" for ox in (-1, 0, 1) for oy in (-1, 0, 1))
    first = hall.middle
    if not roomy(*first):
        return False
    places, queue = {first}, [first]
    while queue:
        x, y = queue.pop()
        for ox, oy in _STEPS:
            near = x + ox, y + oy
            if near not in places and hall.holds(*near) and roomy(*near):
                places.add(near)
                queue.append(near)
    return all(grid[y][x] == "W" or any((x + ox, y + oy) in places for ox in (-1, 0, 1) for oy in (-1, 0, 1))
               for y in range(hall.y, hall.y + hall.h) for x in range(hall.x, hall.x + hall.w))


# --- tunnels ---------------------------------------------------------------------
def _gates(box: _Box, grid) -> list:
    """(door, first tunnel tile) all round a room; only where it is open inside."""
    found = []
    for x in range(box.x + 1, box.x + box.w - 1):
        found += [((x, box.y - 1), (x, box.y - 2), (x, box.y)), ((x, box.y + box.h), (x, box.y + box.h + 1), (x, box.y + box.h - 1))]
    for y in range(box.y + 1, box.y + box.h - 1):
        found += [((box.x - 1, y), (box.x - 2, y), (box.x, y)), ((box.x + box.w, y), (box.x + box.w + 1, y), (box.x + box.w - 1, y))]
    return [(door, out) for door, out, inside in found if grid[inside[1]][inside[0]] != "W"
            and grid[door[1]][door[0]] == "W"
            and not any(grid[door[1] + oy][door[0] + ox] == "D" for ox, oy in _STEPS)]


def _tunnel(rng, grid, boxes, a: _Box, b: _Box, mine: set, other: set) -> bool:
    """The cheapest way through the rock; it keeps clear of the other loop."""
    starts = {out: door for door, out in rng.sample(_gates(a, grid), len(_gates(a, grid)))}
    goals = {out: door for door, out in rng.sample(_gates(b, grid), len(_gates(b, grid)))}
    jitter = rng.random()
    shut = {(x + ox, y + oy) for x, y in other for ox in (-1, 0, 1) for oy in (-1, 0, 1)}
    for box in boxes:
        shut.update((x, y) for x in range(box.x - 1, box.x + box.w + 1) for y in range(box.y - 1, box.y + box.h + 1))

    def free(x, y):
        return 2 <= x < CANVAS - 2 and 2 <= y < CANVAS - 2 and (x, y) not in shut

    def left(x, y):                             # no way is shorter than this
        return 0.3 * (max(b.x - x, 0, x - b.x - b.w + 1) + max(b.y - y, 0, y - b.y - b.h + 1))
    best, came, heap = {}, {}, []
    for out in starts:
        if free(*out):
            best[out] = 0.0
            heapq.heappush(heap, (left(*out), 0.0, out))
    end = None
    while heap:
        _guess, cost, spot = heapq.heappop(heap)
        if cost > best[spot]:
            continue
        if spot in goals:
            end = spot
            break
        for ox, oy in _STEPS:
            near = spot[0] + ox, spot[1] + oy
            if not free(*near):
                continue
            rough = (math.sin(near[0] * 12.9898 + near[1] * 78.233 + jitter * 43.0) * 43758.5453) % 1.0
            price = cost + 1.0 + 1.6 * rough - (0.7 if near in mine else 0.0)
            if price < best.get(near, 1e9):
                best[near], came[near] = price, spot
                heapq.heappush(heap, (price + left(*near), price, near))
    if end is None:
        return False
    way = [end]
    while way[-1] in came:
        way.append(came[way[-1]])
    for x, y in way:
        grid[y][x] = "."
        mine.add((x, y))
    for x, y in (goals[end], starts[way[-1]]):
        grid[y][x] = "D"
        mine.add((x, y))
    return True


# --- water, grass, the two ends -----------------------------------------------------
def _grow(rng, grid, hall: _Box) -> None:
    """Puddles over half of the floor, grass over a fifth, in soft patches."""
    def patches(share, rounds):
        field = [[rng.random() < share for _ in range(CANVAS)] for _ in range(CANVAS)]
        for _ in range(rounds):
            field = [[sum(field[min(CANVAS - 1, max(0, y + oy))][min(CANVAS - 1, max(0, x + ox))]
                          for oy in (-1, 0, 1) for ox in (-1, 0, 1)) >= 5 for x in range(CANVAS)] for y in range(CANVAS)]
        return field
    water, grass = patches(0.46, 4), patches(0.40, 3)
    for y in range(CANVAS):
        for x in range(CANVAS):
            if grid[y][x] != ".":
                continue
            inside = hall.holds(x, y)
            if water[y][x] and not inside:
                grid[y][x] = "A"
            elif grass[y][x] and not (inside and hall.kind in ("thin", "thick")):
                grid[y][x] = "G"


def _entrance(rng, grid, box: _Box) -> tuple[int, int]:
    for x in range(box.x, box.x + box.w):       # water runs down the back wall
        grid[box.y][x] = "A"
    start = rng.randint(box.x + 2, box.x + box.w - 3), rng.randint(box.y + 2, box.y + box.h - 3)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            if grid[start[1] + oy][start[0] + ox] == "G":
                grid[start[1] + oy][start[0] + ox] = "."
    grid[start[1]][start[0]] = "S"
    return start


def _niche(grid, box: _Box) -> tuple[int, int]:
    """A block of masonry with the steps in its front; the grate goes there."""
    cx, cy = box.middle
    for x in (cx - 1, cx, cx + 1):
        for y in (cy - 1, cy):
            grid[y][x] = "W"
        grid[cy + 1][x] = "."
    grid[cy][cx] = "S"
    return cx, cy


def _only_through_the_hall(grid, hall: _Box, start, goal) -> bool:
    def reached(shut: bool) -> bool:
        seen, queue = {start}, [start]
        while queue:
            x, y = queue.pop()
            for ox, oy in _STEPS:
                near = x + ox, y + oy
                if near in seen or grid[near[1]][near[0]] == "W" or (shut and hall.holds(*near)):
                    continue
                seen.add(near)
                queue.append(near)
        return goal in seen
    return reached(False) and not reached(True)


def _crop(grid, hall: _Box, start, stairs, seed: int) -> BossLayoutSpec:
    open_x = [x for row in grid for x, char in enumerate(row) if char != "W"]
    open_y = [y for y, row in enumerate(grid) if any(char != "W" for char in row)]
    x0, y0, x1, y1 = min(open_x) - 2, min(open_y) - 2, max(open_x) + 3, max(open_y) + 3
    rows = tuple("".join(row[x0:x1]) for row in grid[y0:y1])
    return BossLayoutSpec(
        floor=5, boss_key="goo", reference=f"{hall.kind} hall of seed {seed}", rows=rows,
        start=(start[0] - x0, start[1] - y0), stairs=(stairs[0] - x0, stairs[1] - y0),
        boss_tile=(hall.middle[0] - x0, hall.middle[1] - y0), arena=(hall.x - x0, hall.y - y0, hall.w, hall.h))
