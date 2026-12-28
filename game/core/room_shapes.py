"""Room shapes after SPD's ``StandardRoom`` and ``ConnectionRoom`` classes.

A painter gets the interior of one carved room and rewrites it on a small
grid of single characters; :func:`paint` then repairs the result so that every
doorway and every open pocket stays connected, and writes the tiles back.
What is more than a tile (shelves, columns, grass, embers) is returned as
features and placed when the :class:`~game.core.world.Level` exists.

Grid letters::

    . floor        = paved floor     # wall           c chasm
    w water        p pillar          s statue         d regional decoration
    b bookcase     g tall grass      e embers         m hidden mine
"""

from __future__ import annotations

import heapq
import math
from collections import deque

from game.core.world import CHASM, FLOOR, PILLAR, STATUE, WALL, WATER

OPEN = frozenset(".=wgem")
TILE_OF = {".": FLOOR, "=": FLOOR, "#": WALL, "c": CHASM, "w": WATER, "p": PILLAR,
           "s": STATUE, "d": FLOOR, "b": WALL, "g": FLOOR, "e": FLOOR, "m": FLOOR}
#: Letters that become objects on the finished level.
FEATURES = frozenset("dbgem=")

#: SPD ``StandardRoom.chances``: the five shapes of a region ...
REGION_SHAPES: dict[str, dict[str, int]] = {
    "sewers": {"sewer_pipe": 16, "ring": 8, "water_bridge": 8, "region_deco_patch": 4,
               "circle_basin": 4},
    "prison": {"region_deco_line": 10, "segmented": 10, "pillars": 10,
               "chasm_bridge": 5, "cell_block": 5},
    "caves": {"cave": 16, "region_deco_bridge": 8, "caves_fissure": 8, "circle_pit": 4,
              "circle_wall": 4},
    "dwarven": {"hallway": 10, "library_hall": 10, "library_ring": 10, "statues": 5,
                "segmented_library": 5},
    "hell": {"ruins": 10, "region_deco_patch": 10, "chasm": 10, "skulls": 5,
             "ritual": 5},
}
#: ... and ten that turn up anywhere with weight 1 each.
COMMON_SHAPES: tuple[str, ...] = (
    "plants", "aquarium", "platform", "burned", "fissure", "grassy_grave", "striped",
    "study", "suspicious_chest", "minefield")
#: SPD spares the first floor fire, mines, piranhas, graves and mimics.
FIRST_FLOOR_SHAPES = ("plants", "platform", "fissure", "striped", "study")
SHAPES: tuple[str, ...] = tuple(dict.fromkeys(
    [key for table in REGION_SHAPES.values() for key in table] + list(COMMON_SHAPES)))
#: SPD ``EntranceRoom`` / ``ExitRoom``: shapes that can hold a staircase.
STAIR_SHAPES: dict[str, dict[str, int]] = {
    "sewers": {"water_bridge": 4, "region_deco_patch": 3, "ring": 2, "circle_basin": 1},
    "prison": {"region_deco_line": 4, "chasm_bridge": 3, "pillars": 2, "cell_block": 1},
    "caves": {"cave": 4, "region_deco_bridge": 3, "caves_fissure": 2, "circle_wall": 1},
    "dwarven": {"hallway": 4, "statues": 3, "library_hall": 2, "library_ring": 1},
    "hell": {"region_deco_patch": 4, "ruins": 3, "chasm": 2, "ritual": 1},
}
#: SPD ``ConnectionRoom.chances`` without the plain tunnels (our corridors).
JUNCTIONS: dict[str, dict[str, int]] = {
    "sewers": {"bridge": 1, "walkway": 2, "ring_tunnel": 2, "ring_bridge": 1},
    "prison": {"walkway": 3, "maze": 1},
    "caves": {"walkway": 5, "ring_tunnel": 5, "ring_bridge": 3},
    "dwarven": {"walkway": 3, "ring_tunnel": 3, "ring_bridge": 1},
    "hell": {"bridge": 4, "walkway": 2, "ring_tunnel": 3, "ring_bridge": 2},
}
# Interior sizes measured on 43 306 rooms of SPD seed maps: twelve evenly
# spaced samples per shape, walls taken off, 5..14 tiles.
SIZES: dict[str, tuple[tuple[int, int], ...]] = {
    "sewer_pipe": (
        (5,6), (5,7), (6,6), (8,5), (6,7), (7,6),
        (7,7), (7,8), (8,10), (10,9), (10,11), (14,13),
    ),
    "ring": (
        (5,6), (5,7), (6,6), (5,8), (6,7), (7,6),
        (6,8), (7,7), (7,8), (8,8), (9,11), (12,10),
    ),
    "water_bridge": (
        (5,5), (5,5), (5,5), (5,6), (5,6), (6,5),
        (6,5), (5,7), (7,5), (5,8), (6,7), (7,7),
    ),
    "region_deco_patch": (
        (5,5), (5,5), (5,5), (5,5), (5,6), (6,5),
        (6,5), (5,7), (7,5), (6,6), (8,5), (8,6),
    ),
    "circle_basin": (
        (9,9), (9,9), (9,9), (9,9), (9,11), (11,9),
        (11,9), (11,11), (11,11), (11,11), (13,13), (14,13),
    ),
    "region_deco_line": (
        (5,5), (5,5), (5,5), (5,5), (5,6), (5,6),
        (6,5), (5,7), (7,5), (6,6), (6,7), (8,6),
    ),
    "segmented": (
        (5,6), (5,7), (6,6), (5,8), (6,7), (7,6),
        (8,6), (7,7), (8,7), (11,8), (10,10), (14,12),
    ),
    "pillars": (
        (5,6), (5,7), (6,6), (6,6), (6,7), (7,6),
        (6,8), (7,7), (7,8), (9,9), (10,10), (13,13),
    ),
    "chasm_bridge": (
        (5,5), (5,5), (5,5), (5,5), (5,6), (5,6),
        (6,5), (5,7), (7,5), (6,6), (6,7), (7,7),
    ),
    "cell_block": (
        (8,9), (9,9), (8,11), (9,10), (8,12), (11,9),
        (10,10), (10,11), (10,12), (12,14), (14,13), (14,14),
    ),
    "cave": (
        (5,5), (5,5), (5,6), (5,6), (6,5), (7,5),
        (5,8), (7,6), (9,9), (11,9), (11,10), (13,14),
    ),
    "region_deco_bridge": (
        (5,5), (5,5), (5,5), (5,6), (6,5), (5,7),
        (7,5), (5,8), (7,7), (9,10), (11,9), (10,12),
    ),
    "caves_fissure": (
        (5,6), (5,7), (7,5), (6,6), (6,7), (7,6),
        (6,8), (7,7), (7,7), (9,8), (11,9), (14,12),
    ),
    "circle_pit": (
        (6,6), (7,6), (7,6), (7,7), (7,7), (7,8),
        (8,7), (8,8), (9,10), (10,10), (12,11), (14,14),
    ),
    "circle_wall": (
        (8,10), (9,9), (9,10), (10,9), (9,11), (10,10),
        (10,10), (11,10), (12,10), (12,13), (14,13), (14,14),
    ),
    "hallway": (
        (5,5), (5,5), (5,5), (5,5), (5,6), (5,6),
        (6,5), (5,7), (7,5), (6,6), (6,7), (8,6),
    ),
    "library_hall": (
        (5,6), (6,5), (6,6), (5,8), (6,7), (7,6),
        (8,6), (7,7), (8,8), (9,10), (10,10), (11,10),
    ),
    "library_ring": (
        (7,7), (7,7), (7,8), (7,8), (8,7), (8,7),
        (8,8), (8,8), (9,10), (10,10), (11,11), (14,14),
    ),
    "statues": (
        (5,6), (5,7), (6,6), (6,6), (6,7), (7,6),
        (6,8), (7,7), (7,8), (11,8), (10,10), (12,11),
    ),
    "segmented_library": (
        (8,10), (9,9), (9,10), (10,9), (10,10), (10,10),
        (10,11), (11,10), (12,10), (12,12), (13,14), (14,14),
    ),
    "ruins": (
        (5,5), (5,5), (5,5), (5,5), (6,5), (5,7),
        (6,6), (8,8), (9,10), (10,10), (12,11), (14,14),
    ),
    "chasm": (
        (5,5), (5,5), (5,6), (5,6), (6,5), (7,5),
        (8,5), (8,6), (9,10), (11,9), (12,10), (14,14),
    ),
    "skulls": (
        (9,8), (9,9), (9,10), (9,10), (12,8), (11,9),
        (10,10), (10,11), (11,11), (12,14), (13,14), (14,14),
    ),
    "ritual": (
        (7,7), (7,7), (7,8), (7,8), (8,7), (8,7),
        (8,8), (8,8), (9,10), (10,10), (12,10), (14,13),
    ),
    "plants": (
        (5,5), (5,5), (5,5), (5,6), (6,5), (5,7),
        (6,6), (6,7), (7,6), (8,11), (10,10), (11,10),
    ),
    "aquarium": (
        (5,6), (6,5), (7,5), (6,6), (6,7), (7,6),
        (6,8), (7,7), (8,7), (9,8), (9,11), (11,10),
    ),
    "platform": (
        (5,5), (5,6), (6,5), (5,7), (6,6), (8,5),
        (7,6), (8,9), (11,8), (11,9), (10,12), (14,14),
    ),
    "burned": (
        (5,5), (5,5), (5,5), (5,5), (5,5), (5,6),
        (6,5), (5,7), (6,6), (8,6), (10,9), (11,10),
    ),
    "fissure": (
        (5,5), (5,5), (5,5), (5,6), (6,5), (5,7),
        (6,6), (6,7), (8,8), (10,9), (10,11), (13,14),
    ),
    "grassy_grave": (
        (5,5), (5,5), (5,5), (5,5), (5,5), (5,5),
        (5,6), (5,6), (6,5), (5,7), (6,6), (6,7),
    ),
    "striped": (
        (5,5), (5,5), (5,5), (5,5), (5,6), (6,5),
        (7,5), (6,6), (7,6), (9,9), (11,9), (11,10),
    ),
    "study": (
        (5,6), (5,7), (6,6), (6,7), (6,7), (7,6),
        (6,8), (7,7), (7,8), (9,9), (10,9), (11,10),
    ),
    "suspicious_chest": (
        (5,5), (5,5), (5,5), (5,5), (5,6), (6,5),
        (6,5), (5,7), (6,6), (5,8), (6,7), (8,6),
    ),
    "minefield": (
        (5,5), (5,5), (5,5), (5,5), (5,5), (5,6),
        (6,5), (5,7), (6,6), (7,6), (9,10), (10,11),
    ),
}


def pick(rng, table: dict[str, int]) -> str:
    keys = list(table)
    return rng.choices(keys, weights=[table[key] for key in keys])[0]


def pick_shape(rng, zone_key: str, floor: int = 2) -> str:
    table = dict(REGION_SHAPES.get(zone_key, REGION_SHAPES["sewers"]))
    for key in COMMON_SHAPES if floor > 1 else FIRST_FLOOR_SHAPES:
        table[key] = table.get(key, 0) + 1
    return pick(rng, table)


def pick_size(rng, shape: str) -> tuple[int, int]:
    w, h = rng.choice(SIZES[shape])
    return (h, w) if rng.random() < 0.5 else (w, h)


class Grid:
    """The interior of one room while it is being painted."""

    def __init__(self, w: int, h: int, mouths) -> None:
        self.w, self.h = w, h
        self.cells = [["."] * w for _ in range(h)]
        self.mouths = list(mouths)          # interior cells beside an opening
        self.keep: set[tuple[int, int]] = set()

    @property
    def mid(self) -> tuple[int, int]:
        return self.w // 2, self.h // 2

    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.w and 0 <= y < self.h

    def get(self, x: int, y: int) -> str:
        return self.cells[y][x]

    def put(self, x: int, y: int, letter: str) -> None:
        if self.inside(x, y):
            self.cells[y][x] = letter

    def fill(self, margin: int, letter: str) -> None:
        for y in range(margin, self.h - margin):
            for x in range(margin, self.w - margin):
                self.cells[y][x] = letter

    def box(self, x0: int, y0: int, w: int, h: int, letter: str) -> None:
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                self.put(x, y, letter)

    def ellipse(self, margin: float, letter: str) -> None:
        """SPD ``Painter.fillEllipse``; margin 0 touches every side."""
        a, b = self.w / 2.0 - margin, self.h / 2.0 - margin
        if a <= 0.4 or b <= 0.4:
            return
        for y in range(self.h):
            for x in range(self.w):
                dx, dy = (x + 0.5 - self.w / 2.0) / a, (y + 0.5 - self.h / 2.0) / b
                if dx * dx + dy * dy <= 1.0:
                    self.cells[y][x] = letter

    def line(self, a, b, letter: str) -> None:
        """An L-shaped path, along the longer leg first."""
        (x, y), (tx, ty) = a, b
        self.put(x, y, letter)
        across = abs(tx - x) >= abs(ty - y)
        for axis in ((0, 1) if across else (1, 0)):
            while (x != tx) if axis == 0 else (y != ty):
                if axis == 0:
                    x += 1 if tx > x else -1
                else:
                    y += 1 if ty > y else -1
                self.put(x, y, letter)

    def inward(self, mouth, depth: int, letter: str) -> None:
        """Straight in from a doorway (SPD ``Painter.drawInside``)."""
        x, y = mouth
        dx, dy = self.inward_dir(mouth)
        for _ in range(depth):
            self.put(x, y, letter)
            x, y = x + dx, y + dy

    def inward_dir(self, mouth) -> tuple[int, int]:
        x, y = mouth
        gaps = ((x, (1, 0)), (self.w - 1 - x, (-1, 0)), (y, (0, 1)),
                (self.h - 1 - y, (0, -1)))
        return min(gaps)[1]

    def patch(self, rng, share: float, letter: str, only: str = ".") -> None:
        """Smoothed random blobs covering about ``share`` (SPD ``Patch``)."""
        field = [[rng.random() for _ in range(self.w)] for _ in range(self.h)]
        for _ in range(2):
            field = [[sum(field[j][i] for j in range(max(0, y - 1), min(self.h, y + 2))
                          for i in range(max(0, x - 1), min(self.w, x + 2)))
                      / ((min(self.h, y + 2) - max(0, y - 1))
                         * (min(self.w, x + 2) - max(0, x - 1)))
                      for x in range(self.w)] for y in range(self.h)]
        spots = sorted((field[y][x], x, y) for y in range(self.h) for x in range(self.w)
                       if self.cells[y][x] in only)
        for _value, x, y in spots[:int(len(spots) * share)]:
            self.cells[y][x] = letter


# ---------------------------------------------------------------------------
# Painters: the sewers
# ---------------------------------------------------------------------------
def _sewer_pipe(g, rng):
    """A wide pipe that winds from doorway to doorway through solid masonry."""
    g.fill(0, "#")
    hub = (min(g.w - 3, max(1, g.mid[0] + rng.randint(-1, 1))),
           min(g.h - 3, max(1, g.mid[1] + rng.randint(-1, 1))))
    for x, y in g.mouths or [(0, g.mid[1]), (g.w - 1, g.mid[1])]:
        for ox in (0, 1):
            for oy in (0, 1):
                g.line((min(g.w - 1, x + ox), min(g.h - 1, y + oy)),
                       (hub[0] + ox, hub[1] + oy), ".")
    g.box(hub[0] - 1, hub[1] - 1, 3, 3, ".")


def _ring(g, rng):
    """A passage around a solid core; a big core hides a small chamber."""
    wide = 1 + (min(g.w, g.h) >= 7) + (min(g.w, g.h) >= 12)
    g.fill(wide, "#")
    core_w, core_h = g.w - 2 * wide, g.h - 2 * wide
    if min(core_w, core_h) >= 5:
        g.fill(wide + 1, "=")
        side = rng.randrange(4)
        cx, cy = g.mid
        g.put(*((cx, wide), (cx, g.h - 1 - wide), (wide, cy), (g.w - 1 - wide, cy))[side], "=")


def _bridge_room(g, rng, letter, plank="="):
    """The room cut in two, with a one-tile crossing."""
    cx, cy = g.mid
    width = 1 + (max(g.w, g.h) >= 7) + (max(g.w, g.h) >= 10)
    horizontal = g.w >= g.h if g.w != g.h else rng.random() < 0.5
    if horizontal:
        x0 = cx - width // 2
        g.box(x0, 0, width, g.h, letter)
        cross = rng.randint(1, g.h - 2)
        g.box(x0, cross, width, 1, plank)
    else:
        y0 = cy - width // 2
        g.box(0, y0, g.w, width, letter)
        cross = rng.randint(1, g.w - 2)
        g.box(cross, y0, 1, width, plank)


def _circle_basin(g, rng):
    """An oval hall: a chasm in the middle, crossed by two walkways."""
    g.fill(0, "#")
    g.ellipse(0.0, ".")
    g.ellipse(2.2, "c")
    cx, cy = g.mid
    for x in range(g.w):
        if g.get(x, cy) == "c":
            g.put(x, cy, "=")
    for y in range(g.h):
        if g.get(cx, y) == "c":
            g.put(cx, y, "=")
    g.box(cx - 1, cy - 1, 3, 3, "=")
    g.put(cx, cy, "p")
    g.patch(rng, 0.45, "w")
    for mouth in g.mouths:
        g.inward(mouth, max(g.w, g.h) // 2, ".") if g.get(*mouth) == "#" else None


# ---------------------------------------------------------------------------
# The prison
# ---------------------------------------------------------------------------
def _region_deco_line(g, rng):
    """Regional pieces in a row along the wall with the fewest doorways."""
    sides = {"top": 0, "bottom": 0, "left": 0, "right": 0}
    for x, y in g.mouths:
        sides["top"] += y == 0
        sides["bottom"] += y == g.h - 1
        sides["left"] += x == 0
        sides["right"] += x == g.w - 1
    least = min(sides.values())
    side = rng.choice([key for key, count in sides.items() if count == least])
    row = ([(x, 0 if side == "top" else g.h - 1) for x in range(g.w)]
           if side in ("top", "bottom") else
           [(0 if side == "left" else g.w - 1, y) for y in range(g.h)])
    for x, y in row:
        g.put(x, y, "d")
    for mouth in g.mouths:
        g.inward(mouth, 1, ".")


def _split(g, rng, x0, y0, x1, y1, letter, least):
    """Recursive division with one opening per wall (SPD ``SegmentedRoom``)."""
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if w < 2 * least + 1 and h < 2 * least + 1:
        return
    if w >= h if w != h else rng.random() < 0.5:
        cut = rng.randint(x0 + least, x1 - least)
        for y in range(y0, y1 + 1):
            g.put(cut, y, letter)
        g.put(cut, rng.randint(y0, y1), "=")
        _split(g, rng, x0, y0, cut - 1, y1, letter, least)
        _split(g, rng, cut + 1, y0, x1, y1, letter, least)
    else:
        cut = rng.randint(y0 + least, y1 - least)
        for x in range(x0, x1 + 1):
            g.put(x, cut, letter)
        g.put(rng.randint(x0, x1), cut, "=")
        _split(g, rng, x0, y0, x1, cut - 1, letter, least)
        _split(g, rng, x0, cut + 1, x1, y1, letter, least)


def _segmented(g, rng):
    _split(g, rng, 0, 0, g.w - 1, g.h - 1, "#", 2)


def _pillars(g, rng):
    """Two or four stout blocks."""
    size = 1 + (min(g.w, g.h) >= 7) + (min(g.w, g.h) >= 11)
    inset = 1 + (min(g.w, g.h) >= 8)
    left, right = inset, g.w - inset - size
    top, bottom = inset, g.h - inset - size
    if min(g.w, g.h) < 6 or rng.random() < 0.4:
        spots = [(left, top), (right, bottom)] if rng.random() < 0.5 \
            else [(right, top), (left, bottom)]
    else:
        spots = [(left, top), (right, top), (left, bottom), (right, bottom)]
    for x, y in spots:
        g.box(x, y, size, size, "#" if size > 1 else "p")


def _cell_block(g, rng):
    """Small barred cells in the middle, a round-walk outside."""
    x0, y0, w, h = 2, 2, g.w - 4, g.h - 4
    if w < 4 or h < 4:
        return _pillars(g, rng)
    g.box(x0, y0, w, h, "#")
    columns, rows = max(1, (w - 1) // 3), max(1, (h - 1) // 3)
    for i in range(columns):
        for j in range(rows):
            cx0, cx1 = x0 + 1 + i * (w - 1) // columns, x0 + (i + 1) * (w - 1) // columns - 1
            cy0, cy1 = y0 + 1 + j * (h - 1) // rows, y0 + (j + 1) * (h - 1) // rows - 1
            g.box(cx0, cy0, cx1 - cx0 + 1, cy1 - cy0 + 1, "=")
            mx, my = (cx0 + cx1) // 2, (cy0 + cy1) // 2
            doors = [(mx, y0)] * (j == 0) + [(mx, y0 + h - 1)] * (j == rows - 1) \
                + [(x0, my)] * (i == 0) + [(x0 + w - 1, my)] * (i == columns - 1)
            if doors:
                g.put(*rng.choice(doors), "=")
            if rng.random() < 0.3:
                g.put(mx, my, "d")


# ---------------------------------------------------------------------------
# The caves
# ---------------------------------------------------------------------------
def _cave(g, rng):
    g.patch(rng, min(0.52, 0.22 + 0.022 * (g.w + g.h) / 2), "#")


def _deco_bridge(g, rng):
    _bridge_room(g, rng, "d")


def _caves_fissure(g, rng):
    """Two to four cracks run out from the middle, each with a plank."""
    cx, cy = g.mid
    turn = rng.uniform(0.0, math.tau)
    count = rng.randint(2, 4)
    wide = max(g.w, g.h)
    for k in range(count):
        angle = turn + math.tau * k / count + rng.uniform(-0.3, 0.3)
        crack = []
        for step in range(1, wide * 2):
            x = int(cx + 0.5 + math.cos(angle) * step * 0.5)
            y = int(cy + 0.5 + math.sin(angle) * step * 0.5)
            if not g.inside(x, y):
                break
            g.put(x, y, "c")
            if wide >= 9:
                g.put(x + (abs(math.sin(angle)) > 0.7), y + (abs(math.sin(angle)) <= 0.7), "c")
            crack.append((x, y))
        if len(crack) > 2:
            x, y = crack[len(crack) * 2 // 3]
            for i, j in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)):
                if g.inside(x + i, y + j) and g.get(x + i, y + j) == "c":
                    g.put(x + i, y + j, "=")
    if wide >= 9:
        g.box(cx - 1, cy - 1, 3, 3, "c")


def _circle_pit(g, rng):
    g.fill(0, "#")
    g.ellipse(0.0, ".")
    g.ellipse(max(1.6, min(g.w, g.h) / 2.0 - 2.2), "c")
    if rng.random() < 0.6:
        cx = g.mid[0]
        for y in range(1, g.h // 2 - 1):
            if g.get(cx, y) == ".":
                g.put(cx, y, "d")


def _circle_wall(g, rng):
    g.fill(0, "#")
    g.ellipse(0.0, ".")
    g.ellipse(2.4, "#")


# ---------------------------------------------------------------------------
# The dwarven city
# ---------------------------------------------------------------------------
def _hallway(g, rng):
    cx, cy = g.mid
    for mouth in g.mouths:
        g.line(mouth, (cx, cy), "=")
    g.box(cx - 1, cy - 1, 3, 3, "=")
    g.put(cx, cy, "s")


def _library_hall(g, rng):
    """Rows of free-standing bookcases."""
    tall = g.h >= g.w
    length, across = (g.h, g.w) if tall else (g.w, g.h)
    lanes = [1, across - 2] if across < 8 else [1, across // 2, across - 2]
    for lane in lanes:
        for step in range(1, length - 1):
            if step == length // 2 and length >= 7:
                continue                    # a gap to slip through
            g.put(*((lane, step) if tall else (step, lane)), "b")


def _library_ring(g, rng):
    """Bookcases along the walls and as an island in the middle."""
    g.fill(0, "b")
    g.fill(1, ".")
    if min(g.w, g.h) >= 7:
        g.fill(3, "b")
    if min(g.w, g.h) >= 11:
        g.fill(4, "=")
        g.put(g.mid[0], 3, "=")
        g.put(g.mid[0], g.h - 4, "=")
    for mouth in g.mouths:
        g.inward(mouth, 2, ".")


def _statues(g, rng):
    """A paved court with a statue in every corner."""
    parts = [(1, 1, g.w - 2, g.h - 2)]
    if g.w >= 11:
        half = (g.w - 3) // 2
        parts = [(1, 1, half, g.h - 2), (g.w - 1 - half, 1, half, g.h - 2)]
    elif g.h >= 11:
        half = (g.h - 3) // 2
        parts = [(1, 1, g.w - 2, half), (1, g.h - 1 - half, g.w - 2, half)]
    for x, y, w, h in parts:
        g.box(x, y, w, h, "=")
        for sx in (x, x + w - 1):
            for sy in (y, y + h - 1):
                g.put(sx, sy, "s")
        if min(w, h) >= 5:
            g.put(x + w // 2, y + h // 2, "d")


def _segmented_library(g, rng):
    g.fill(0, "=")
    _split(g, rng, 1, 1, g.w - 2, g.h - 2, "b", 2)
    for x in range(g.w):
        for y in range(g.h):
            if x in (0, g.w - 1) or y in (0, g.h - 1):
                g.put(x, y, "b")
    for mouth in g.mouths:
        g.inward(mouth, 2, "=")


# ---------------------------------------------------------------------------
# The demon halls
# ---------------------------------------------------------------------------
def _ruins(g, rng):
    _cave(g, rng)
    for y in range(g.h):
        for x in range(g.w):
            if g.get(x, y) == "#" and not any(
                    g.inside(x + i, y + j) and g.get(x + i, y + j) == "#"
                    for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                g.put(x, y, "d")            # lone stumps are rubble


def _region_deco_patch(g, rng):
    g.patch(rng, 0.10 + 0.012 * min(g.w, g.h), "d")


def _chasm(g, rng):
    g.patch(rng, min(0.50, 0.24 + 0.02 * (g.w + g.h) / 2), "c")


def _skulls(g, rng):
    g.fill(0, "#")
    g.ellipse(0.0, ".")
    g.ellipse(2.4, "s")
    g.ellipse(4.0, "#")


def _ritual(g, rng):
    """A burning altar in a circle of statues."""
    _region_deco_patch(g, rng)
    cx, cy = g.mid
    g.box(cx - 3, cy - 3, 7, 7, ".")
    g.box(cx - 1, cy - 1, 3, 3, "e")
    if min(g.w, g.h) >= 7:
        for x, y in ((-2, -1), (-2, 1), (2, -1), (2, 1), (-1, -2), (1, -2), (-1, 2), (1, 2)):
            g.put(cx + x, cy + y, "s")


# ---------------------------------------------------------------------------
# Shapes of every region
# ---------------------------------------------------------------------------
def _plants(g, rng):
    if min(g.w, g.h) >= 5:
        g.fill(1, "g")
    if min(g.w, g.h) >= 7:
        g.fill(2, ".")


def _aquarium(g, rng):
    g.fill(1, "=")
    g.fill(2, "w")


def _platform(g, rng):
    """One or two islands over the void, a plank from every doorway."""
    g.fill(0, "c")
    if g.w * g.h >= 49 and max(g.w, g.h) >= 8:
        if g.w >= g.h:
            half = (g.w - 3) // 2
            g.box(1, 1, half, g.h - 2, "=")
            g.box(g.w - 1 - half, 1, half, g.h - 2, "=")
            g.box(1, rng.randint(1, g.h - 2), g.w - 2, 1, "=")
        else:
            half = (g.h - 3) // 2
            g.box(1, 1, g.w - 2, half, "=")
            g.box(1, g.h - 1 - half, g.w - 2, half, "=")
            g.box(rng.randint(1, g.w - 2), 1, 1, g.h - 2, "=")
    else:
        g.fill(1, "=")
    for mouth in g.mouths:
        g.inward(mouth, 2, "=")


def _burned(g, rng):
    g.patch(rng, 0.62, "e")
    burnt = [(x, y) for y in range(g.h) for x in range(g.w) if g.get(x, y) == "e"]
    rng.shuffle(burnt)
    for x, y in burnt[:max(1, len(burnt) // 14)]:
        g.put(x, y, "m")


def _fissure(g, rng):
    """A ragged hole in the middle, floor along the walls."""
    cx, cy = g.mid
    for y in range(1, g.h - 1):
        for x in range(1, g.w - 1):
            edge = min(x, y, g.w - 1 - x, g.h - 1 - y)
            if rng.random() < min(1.0, 0.30 * edge):
                g.put(x, y, "c")
    g.put(cx, cy, "c")


def _grassy_grave(g, rng):
    g.patch(rng, 0.35, "g")


def _striped(g, rng):
    if max(g.w, g.h) >= 9 and rng.random() < 0.5:
        for ring in range((min(g.w, g.h) + 1) // 2):
            g.fill(ring, "=" if ring % 2 == 0 else "g")
        return
    for y in range(g.h):
        for x in range(g.w):
            g.put(x, y, "g" if (x if g.w > g.h else y) % 2 else "=")


def _study(g, rng):
    g.fill(0, "b")
    g.fill(1, "=")
    if min(g.w, g.h) >= 8:
        for x in (2, g.w - 3):
            for y in (2, g.h - 3):
                g.put(x, y, "b")
    for mouth in g.mouths:
        g.inward(mouth, 2, "=")


def _suspicious_chest(g, rng):
    cx, cy = g.mid
    g.box(cx - 1, cy - 1, 3, 3, "=")


def _minefield(g, rng):
    spots = [(x, y) for y in range(g.h) for x in range(g.w)]
    rng.shuffle(spots)
    for x, y in spots[:max(2, len(spots) // 16)]:
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                if g.inside(x + i, y + j) and g.get(x + i, y + j) == "." \
                        and rng.random() < 0.5:
                    g.put(x + i, y + j, "e")
        g.put(x, y, "m")


# ---------------------------------------------------------------------------
# Junctions: SPD's connection rooms
# ---------------------------------------------------------------------------
def _bridge(g, rng):
    g.fill(0, "c")
    for mouth in g.mouths:
        g.line(mouth, g.mid, "=")


def _around(g, letter, plank):
    g.fill(0, plank)
    g.fill(1, letter)


def _walkway(g, rng):
    """A ledge that runs along the walls of a pit, only as far as needed."""
    g.fill(0, "c")
    rim = ([(x, 0) for x in range(g.w)] + [(g.w - 1, y) for y in range(1, g.h)]
           + [(x, g.h - 1) for x in range(g.w - 2, -1, -1)]
           + [(0, y) for y in range(g.h - 2, 0, -1)])
    marks = sorted({min(range(len(rim)), key=lambda k: abs(rim[k][0] - x)
                        + abs(rim[k][1] - y)) for x, y in g.mouths}) or [0]
    gaps = [((marks[(k + 1) % len(marks)] - mark) % len(rim) or len(rim), k)
            for k, mark in enumerate(marks)]
    skip = max(gaps)[1] if len(marks) > 1 else None
    for k, mark in enumerate(marks):
        g.put(*rim[mark], "=")
        if k == skip or len(marks) == 1:
            continue
        for step in range(gaps[k][0] + 1):
            g.put(*rim[(mark + step) % len(rim)], "=")


def _ring_tunnel(g, rng):
    g.fill(0, "#")
    cx, cy = g.mid
    g.box(cx - 1, cy - 1, 3, 3, ".")
    g.put(cx, cy, "#")
    for x, y in g.mouths:
        g.line((x, y), (min(cx + 1, max(cx - 1, x)), min(cy + 1, max(cy - 1, y))), ".")


def _ring_bridge(g, rng):
    g.fill(0, "c")
    cx, cy = g.mid
    g.box(cx - 1, cy - 1, 3, 3, "=")
    g.put(cx, cy, "c")
    for x, y in g.mouths:
        g.line((x, y), (min(cx + 1, max(cx - 1, x)), min(cy + 1, max(cy - 1, y))), "=")


def _maze(g, rng):
    g.fill(0, "#")
    start = (0, 0)
    stack, seen = [start], {start}
    g.put(*start, ".")
    while stack:
        x, y = stack[-1]
        ways = [(i, j) for i, j in ((2, 0), (-2, 0), (0, 2), (0, -2))
                if g.inside(x + i, y + j) and (x + i, y + j) not in seen]
        if not ways:
            stack.pop()
            continue
        i, j = rng.choice(ways)
        g.put(x + i // 2, y + j // 2, ".")
        g.put(x + i, y + j, ".")
        seen.add((x + i, y + j))
        stack.append((x + i, y + j))


PAINTERS = {
    "sewer_pipe": _sewer_pipe, "ring": _ring,
    "water_bridge": lambda g, rng: _bridge_room(g, rng, "w"),
    "circle_basin": _circle_basin, "region_deco_line": _region_deco_line,
    "segmented": _segmented, "pillars": _pillars,
    "chasm_bridge": lambda g, rng: _bridge_room(g, rng, "c"),
    "cell_block": _cell_block, "cave": _cave, "region_deco_bridge": _deco_bridge,
    "caves_fissure": _caves_fissure, "circle_pit": _circle_pit,
    "circle_wall": _circle_wall, "hallway": _hallway, "library_hall": _library_hall,
    "library_ring": _library_ring, "statues": _statues,
    "segmented_library": _segmented_library, "ruins": _ruins,
    "region_deco_patch": _region_deco_patch, "chasm": _chasm, "skulls": _skulls,
    "ritual": _ritual, "plants": _plants, "aquarium": _aquarium, "platform": _platform,
    "burned": _burned, "fissure": _fissure, "grassy_grave": _grassy_grave,
    "striped": _striped, "study": _study, "suspicious_chest": _suspicious_chest,
    "minefield": _minefield, "bridge": _bridge, "walkway": _walkway,
    "ring_tunnel": _ring_tunnel, "ring_bridge": _ring_bridge, "maze": _maze,
}


# ---------------------------------------------------------------------------
# Repair and write-back
# ---------------------------------------------------------------------------
_COST = {"#": 6, "b": 6, "c": 4, "p": 5, "s": 5, "d": 3}


def _pockets(g: Grid) -> list[set[tuple[int, int]]]:
    seen, found = set(), []
    for y in range(g.h):
        for x in range(g.w):
            if (x, y) in seen or g.get(x, y) not in OPEN:
                continue
            pocket, queue = {(x, y)}, deque([(x, y)])
            while queue:
                cx, cy = queue.popleft()
                for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    spot = (cx + i, cy + j)
                    if g.inside(*spot) and spot not in pocket and g.get(*spot) in OPEN:
                        pocket.add(spot)
                        queue.append(spot)
            seen |= pocket
            found.append(pocket)
    return found


def _join(g: Grid, main: set, other: set, plank: str) -> None:
    """Open the cheapest way from one pocket to another."""
    cost = {spot: 0 for spot in main}
    back: dict = {}
    heap = [(0, spot) for spot in sorted(main)]
    while heap:
        far, spot = heapq.heappop(heap)
        if far != cost[spot]:
            continue
        if spot in other:
            while spot in back:
                if g.get(*spot) not in OPEN:
                    g.put(*spot, plank)
                spot = back[spot]
            return
        for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            step = (spot[0] + i, spot[1] + j)
            if not g.inside(*step):
                continue
            total = far + _COST.get(g.get(*step), 1)
            if total < cost.get(step, 1 << 30):
                cost[step] = total
                back[step] = spot
                heapq.heappush(heap, (total, step))


def mend(g: Grid) -> None:
    """Every doorway opens onto the room and the room is one piece."""
    for spot in [*g.mouths, *g.keep]:
        if g.get(*spot) not in OPEN:
            g.put(*spot, "." if g.get(*spot) != "c" else "=")
    wanted = set(g.mouths) | g.keep
    for _ in range(60):
        pockets = _pockets(g)
        if not pockets:
            g.put(*g.mid, ".")
            continue
        main = max(pockets, key=lambda p: (len(p & wanted), len(p)))
        rest = [p for p in pockets if p is not main]
        if not rest:
            return
        pocket = min(rest, key=lambda p: (not p & wanted, min(p)))
        if len(pocket) <= 2 and not pocket & wanted:
            # A leftover hole belongs to whatever surrounds it.
            x, y = min(pocket)
            around = [g.get(x + i, y + j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if g.inside(x + i, y + j) and g.get(x + i, y + j) not in OPEN]
            solid = "c" if "c" in around else "b" if "b" in around else "#"
            for spot in pocket:
                g.put(*spot, solid)
            continue
        _join(g, main, pocket, "=" if any("c" in row for row in g.cells) else ".")


def mouths_of(tiles, room) -> list[tuple[int, int]]:
    """Interior cells next to an opening in the room's wall ring."""
    found = []
    for x in range(room.w):
        if tiles[room.y - 1][room.x + x] != WALL:
            found.append((x, 0))
        if tiles[room.y + room.h][room.x + x] != WALL:
            found.append((x, room.h - 1))
    for y in range(room.h):
        if tiles[room.y + y][room.x - 1] != WALL:
            found.append((0, y))
        if tiles[room.y + y][room.x + room.w] != WALL:
            found.append((room.w - 1, y))
    return list(dict.fromkeys(found))


def paint(tiles, room, shape: str, rng, keep_middle: bool = False) -> None:
    """Paint one carved room and remember its shape and features."""
    g = Grid(room.w, room.h, mouths_of(tiles, room))
    PAINTERS[shape](g, rng)
    if keep_middle:                         # a staircase stands here
        cx, cy = g.mid
        g.box(cx - 1, cy - 1, 3, 3, ".")
        g.keep = {(cx + i, cy + j) for i in (-1, 0, 1) for j in (-1, 0, 1)
                  if g.inside(cx + i, cy + j)}
    mend(g)
    room.shape = shape
    room.features = {}
    for y in range(g.h):
        for x in range(g.w):
            letter = g.get(x, y)
            spot = (room.x + x, room.y + y)
            tiles[spot[1]][spot[0]] = TILE_OF[letter]
            if letter in FEATURES:
                room.features[spot] = letter
